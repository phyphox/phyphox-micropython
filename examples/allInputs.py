"""Every input element (6 input channels), using the chip's internal temperature sensor.

For an ESP32 (adapt LED_PIN / LED_INVERTED to your board). A Raspberry Pi Pico W allows 4 input
channels only, see internalSensor.py for a version that fits (and README.md for the limit).
Press play in phyphox, or the settings have no effect.
"""
import sys
import time
from machine import Pin
from phyphoxBLE import PhyphoxBLE, Experiment

if sys.platform == "rp2":
    from machine import ADC
    sensor = ADC(4)
    led = Pin("LED", Pin.OUT)
    LED_INVERTED = False

    def read_temperature():
        voltage = sensor.read_u16() * 3.3 / 65535
        return 27 - (voltage - 0.706) / 0.001721
else:
    import esp32
    LED_PIN = 8             # ESP32-C3 SuperMini: blue LED on GPIO8, lit when the pin is low
    LED_INVERTED = True
    led = Pin(LED_PIN, Pin.OUT)

    def read_temperature():
        return esp32.mcu_temperature()

period = 1           # s
threshold = 25       # degC
offset = 0           # 0: degC, 273.15: K
maximum = None
measure_now = True


def set_period(value):
    global period, measure_now
    period = max(1, int(value))
    measure_now = True
    print("period:", period, "s")


def set_threshold(value):
    global threshold, measure_now
    threshold = value
    measure_now = True
    print("threshold:", value)


def set_led(value):
    led.value((value > 0.5) != LED_INVERTED)
    print("LED:", value)


def set_unit(value):
    global offset, measure_now
    offset = value
    measure_now = True
    print("offset:", value)


def reset_maximum():
    global maximum, measure_now
    maximum = None
    measure_now = True
    print("maximum reset")


# --- View "Measurement": data channels 1 (temperature), 2 (threshold), 3 (maximum), 4 (state)
temperature = Experiment.Value("Temperature", 1)
temperature.setPrecision(1)
temperature.setSize(2)

state = Experiment.Value("State", 4)
state.addMapBelow(0.5, "below threshold")
state.addMapAbove(0.5, "above threshold")

graph = Experiment.Graph("Temperature and threshold")
graph.setLabelX("t")
graph.setUnitX("s")
graph.setLabelY("T")
graph.setChannel(0, 1)
graph.setColor("ff7e22")
graph.addChannel(0, 2, "39a2ff")

measurement = Experiment.View("Measurement")
for element in (temperature, state, graph):
    measurement.addElement(element)

# --- View "Settings": input channels 1 to 6
validate = Experiment.Button("Apply period", 5)

period_field = Experiment.Edit("Period (s)", 1)
period_field.setDefault(period)
period_field.setSigned(False)
period_field.setDecimal(False)
period_field.setMin(1)
period_field.setMax(3600)
period_field.submitWith(validate)        # sent only when the button is pressed
period_field.onChange(set_period)

slider = Experiment.Slider("Threshold", 10, 40, 0.5, 2)
slider.setDefault(threshold)
slider.setPrecision(1)
slider.onChange(set_threshold)

toggle = Experiment.Toggle("LED", 3)
toggle.setDefault(0)
toggle.onChange(set_led)

hint = Experiment.InfoField("This text is only visible while the LED is on.")
hint.setVisibility(3)

unit = Experiment.Dropdown("Unit", 4)
unit.addOption("degC", 0)
unit.addOption("K", 273.15)
unit.setDefault(0)
unit.onChange(set_unit)

reset = Experiment.Button("Reset maximum", 6)
reset.onPress(reset_maximum)

show_maximum = Experiment.Value("Maximum", 3)
show_maximum.setPrecision(1)

settings = Experiment.View("Settings")
for element in (period_field, validate, slider, toggle, hint, Experiment.Separator(),
                unit, show_maximum, reset):
    settings.addElement(element)

# --- Experiment
experiment = Experiment("All inputs", "MicroPython experiments",
                        "Every input element, with the internal temperature sensor")
experiment.addView(measurement)
experiment.addView(settings)

export = Experiment.ExportSet("Measurements")
export.addElement(Experiment.ExportData("t (s)", 0))
export.addElement(Experiment.ExportData("T", 1))
export.addElement(Experiment.ExportData("Threshold", 2))
experiment.addExportSet(export)

p = PhyphoxBLE()
p.start("phyphox-" + sys.platform)       # a different name per board avoids mix-ups
p.addExperiment(experiment)

last = time.ticks_ms()
while True:
    if measure_now or time.ticks_diff(time.ticks_ms(), last) >= period * 1000:
        measure_now = False
        last = time.ticks_ms()
        t = read_temperature()
        maximum = t if maximum is None else max(maximum, t)
        p.write(t + offset, threshold + offset, maximum + offset, 1 if t > threshold else 0)
    time.sleep_ms(50)
