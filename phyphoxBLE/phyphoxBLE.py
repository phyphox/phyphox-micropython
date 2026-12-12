"""phyphox BLE peripheral for MicroPython (ESP32, Raspberry Pi Pico W).

The experiment is sent from a soft timer: no thread, no poll() needed.
"""
import bluetooth
import struct
import sys
import time
from machine import Timer
from micropython import const

from .ble_advertising import advertising_payload
from .experiment import Experiment, View, Graph, Value, Button

try:
    from binascii import crc32
except ImportError:
    def crc32(data):
        c = 0xFFFFFFFF
        for b in data:
            c ^= b
            for _ in range(8):
                c = (c >> 1) ^ (0xEDB88320 if c & 1 else 0)
        return c ^ 0xFFFFFFFF

_IRQ_CENTRAL_CONNECT = const(1)
_IRQ_CENTRAL_DISCONNECT = const(2)
_IRQ_GATTS_WRITE = const(3)

_SUFFIX = "-30f7-4671-8b43-5e40ba53514a"

_PACKET = const(20)
_TICK_MS = const(15)       # one packet per tick while the experiment is sent
_START_DELAY_MS = const(150)
_STALL_MS = const(3000)

# The Raspberry Pi Pico W firmware (BTstack) has a fixed GATT table of 512 bytes and silently
# drops whatever does not fit. With the services below, 4 input channels (128-bit UUIDs) fit.
# A firmware built with a larger MAX_ATT_DB_SIZE (btstack_config_common.h) lifts the limit.
_MAX_INPUTS = 4 if sys.platform == "rp2" else 16


def _uuid(short):
    return bluetooth.UUID(short + _SUFFIX)


class PhyphoxBLE:
    def __init__(self, name="phyphox"):
        self.debug = False
        self._name = name
        self._ble = None
        self._connections = set()
        self._write_callback = None
        self._experiment = None
        self._xml = None
        self._start_requested = False
        self._values = {}
        self._updates = {}
        self._seen = {}
        self._change = {}
        self._press = {}
        self._user_change = {}
        self._user_press = {}
        self._inputs = {}        # characteristic handle -> channel
        self._conn = None        # connection receiving the experiment
        self._timer = None

    # ------------------------------------------------------------ setup

    def start(self, device_name="phyphox"):
        """The radio starts at addExperiment(), or at the first write(), poll() or
        is_connected() when the default experiment is used."""
        if len(device_name.encode()) > 26:
            raise ValueError("device name: 26 bytes at most")
        self._name = device_name
        self._start_requested = True
        if self._experiment:
            self._ensure_started()

    def addExperiment(self, experiment):
        channels = experiment.inputs()
        if len(channels) > _MAX_INPUTS:
            raise ValueError("%d input channels used, this board allows %d (each edit, slider, "
                             "toggle, dropdown or button needs one; elements may share a channel, "
                             "buttons may not)" % (len(channels), _MAX_INPUTS))
        if self._ble and any(k not in self._inputs.values() for k in channels):
            raise RuntimeError("call addExperiment() before the first write() or poll()")
        self._experiment = experiment
        self._xml = None
        self._change, self._press, self._values = {}, {}, {}
        for k, elements in channels.items():
            for e in elements:
                if isinstance(e, Button):
                    if e._press:
                        self._press[k] = e._press
                else:
                    if e._default is not None:
                        self._values[k] = e._default
                    if e._callback:
                        self._change[k] = e._callback
        if self._start_requested:
            self._ensure_started()
            self._build()

    def _default_experiment(self):
        experiment = Experiment()
        view = View("Data")
        graph = Graph("Graph")
        graph.setLabelX("time")
        graph.setUnitX("s")
        graph.setLabelY("value")
        view.addElement(graph)
        view.addElement(Value("value"))
        experiment.addView(view)
        return experiment

    def _build(self):
        self._xml = self._experiment.toXML(self._name)
        self._crc = crc32(self._xml) & 0xFFFFFFFF

    def _ensure_started(self):
        if self._ble:
            return True
        if not self._start_requested:
            return False
        if not self._experiment:
            self._experiment = self._default_experiment()
        self._build()
        channels = sorted(self._experiment.inputs())
        rw = bluetooth.FLAG_READ | bluetooth.FLAG_WRITE
        notify = bluetooth.FLAG_READ | bluetooth.FLAG_NOTIFY
        data = [(_uuid("cddf1002"), notify)]
        data += [(_uuid("cddf20%02x" % k), rw) for k in channels]
        # the experiment service comes first: it must never be truncated
        services = (
            (_uuid("cddf0001"), ((_uuid("cddf0002"), notify | bluetooth.FLAG_WRITE),
                                 (_uuid("cddf0003"), rw))),
            (_uuid("cddf1001"), tuple(data)),
        )
        self._ble = bluetooth.BLE()
        self._ble.active(True)
        self._ble.irq(self._irq)
        (self._h_experiment, self._h_control), handles = self._ble.gatts_register_services(services)
        self._h_data = handles[0]
        self._inputs = dict(zip(handles[1:], channels))
        try:
            self._ble.config(gap_name=self._name)
        except (ValueError, OSError):
            pass
        self._payload = advertising_payload(services=[_uuid("cddf0001")])
        self._resp = advertising_payload(name=self._name.encode())
        self._advertise()
        return True

    def _advertise(self, interval_us=500000):
        self._ble.gap_advertise(interval_us, adv_data=self._payload, resp_data=self._resp)

    # ------------------------------------------------------------ events

    def _irq(self, event, data):
        if event == _IRQ_CENTRAL_CONNECT:
            self._connections.add(data[0])
        elif event == _IRQ_CENTRAL_DISCONNECT:
            self._connections.discard(data[0])
            if data[0] == self._conn:
                self._end_transfer()
            self._advertise()
        elif event == _IRQ_GATTS_WRITE:
            conn, handle = data
            value = self._ble.gatts_read(handle)
            if handle == self._h_control:
                if value[:1] == b"\x01":
                    self._begin_transfer(conn)
                elif conn == self._conn:
                    self._end_transfer()
                    self._advertise()
            elif handle in self._inputs and len(value) >= 4:
                self._deliver(self._inputs[handle], struct.unpack("<f", value[:4])[0])

    def _deliver(self, channel, value):
        self._values[channel] = value
        self._updates[channel] = self._updates.get(channel, 0) + 1
        if self.debug:
            print("input", channel, value)
        for table in (self._change, self._user_change):
            if channel in table:
                table[channel](value)
        for table in (self._press, self._user_press):
            if channel in table:
                table[channel]()
        if self._write_callback:
            self._write_callback()

    # ------------------------------------------------------------ transfer of the experiment

    def _begin_transfer(self, conn):
        if self._conn is not None:
            return
        self._conn = conn
        self._offset = -1                    # header first
        now = time.ticks_ms()
        self._not_before = time.ticks_add(now, _START_DELAY_MS)
        self._progress = now
        self._ble.gap_advertise(None)
        try:
            self._timer = Timer(-1)     # virtual timer (rp2)
        except Exception:
            self._timer = Timer(0)      # hardware timer (esp32)
        self._timer.init(period=_TICK_MS, mode=Timer.PERIODIC, callback=self._tick)
        if self.debug:
            print("sending experiment:", len(self._xml), "bytes")

    def _end_transfer(self):
        self._conn = None
        if self._timer:
            self._timer.deinit()
            self._timer = None

    def _tick(self, _=None):
        if self._conn is None:
            return
        now = time.ticks_ms()
        if time.ticks_diff(now, self._not_before) < 0:
            return
        if time.ticks_diff(now, self._progress) > _STALL_MS:
            if self.debug:
                print("transfer abandoned")
            self._end_transfer()
            self._advertise()
            return
        if self._offset < 0:
            packet = b"phyphox" + struct.pack(">II", len(self._xml), self._crc) + bytes(5)
        else:
            packet = self._xml[self._offset:self._offset + _PACKET]
        try:
            self._ble.gatts_notify(self._conn, self._h_experiment, packet)
        except OSError:
            return                           # stack busy: same packet at the next tick
        self._progress = now
        self._offset = 0 if self._offset < 0 else self._offset + len(packet)
        if self._offset >= len(self._xml):
            self._end_transfer()
            self._advertise()
            if self.debug:
                print("experiment sent")

    # ------------------------------------------------------------ data

    def poll(self):
        """Optional: starts the radio if needed."""
        self._ensure_started()

    def is_connected(self):
        self._ensure_started()
        return len(self._connections) > 0

    def write(self, *values):
        """Send up to 5 values. Returns False if the Bluetooth stack refused them."""
        if not self._ensure_started():
            return False
        if len(values) > 5:
            raise ValueError("5 values at most")
        data = struct.pack("<%df" % len(values), *values)
        ok = True
        for conn in tuple(self._connections):
            if conn == self._conn:
                continue                     # busy receiving the experiment
            try:
                self._ble.gatts_notify(conn, self._h_data, data)
            except OSError:
                ok = False
        return ok

    def readChannel(self, channel):
        """Last value of an input channel, else its default, else nan."""
        return self._values.get(channel, float("nan"))

    def changed(self, channel):
        """True once per new value."""
        n = self._updates.get(channel, 0)
        new = n != self._seen.get(channel, 0)
        self._seen[channel] = n
        return new

    def read(self):
        return self.readChannel(1)

    def read_array(self, array_size):
        return tuple(self.readChannel(k) for k in range(1, array_size + 1))

    def onChange(self, channel, function):
        self._user_change[channel] = function

    def onPress(self, channel, function):
        self._user_press[channel] = function

    def on_write(self, callback):
        """callback() after any value received from the phone."""
        self._write_callback = callback
