"""Description of a phyphox experiment and generation of its XML.

The XML follows what the phyphox Arduino library 2.0 generates (file format 1.20).
"""

phyphoxBleNData = 5       # data channels, board -> phone
phyphoxBleNInputs = 16    # input channels, phone -> board

_SUFFIX = "-30f7-4671-8b43-5e40ba53514a"
_DATA_CHAR = "cddf1002" + _SUFFIX
_INPUT_CHAR = "cddf20%02x" + _SUFFIX     # input channel k (phone -> board)
_STYLES = ("lines", "dots", "vbars", "hbars", "map")
_LAYOUTS = ("auto", "extend", "fixed")


def _esc(text):
    return (str(text).replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;").replace('"', "&quot;"))


def _val(v):
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, float):
        return "%g" % v
    return _esc(v)


def _color(c):
    if len(c) != 6 or any(x not in "0123456789abcdefABCDEF" for x in c):
        raise ValueError("color: 6 hexadecimal digits expected")
    return c


def _data_channel(c):
    if not 0 <= c <= phyphoxBleNData:
        raise ValueError("data channel must be 0...5")
    return c


class _Node:
    def __init__(self):
        self._attr = {}
        self._xml = ""

    def _set(self, name, value):
        self._attr[name] = value

    def _attrs(self):
        s = "".join(' %s="%s"' % (k, _val(v)) for k, v in self._attr.items())
        return s + (" " + self._xml if self._xml else "")

    def setLabel(self, text):
        self._set("label", text)

    def setXMLAttribute(self, text):
        """Raw attribute text, not escaped nor validated."""
        self._xml = (self._xml + " " + text).strip()


class Element(_Node):
    def __init__(self, label=None):
        super().__init__()
        self._visibility = 0
        if label is not None:
            self.setLabel(label)

    def setVisibility(self, inputChannel):
        """Show the element only while that input channel is > 0."""
        self._visibility = inputChannel

    def _attrs(self):
        s = super()._attrs()
        if self._visibility:
            s += ' visibility="in%d"' % self._visibility
        return s


class Subgraph:
    def __init__(self, x=0, y=1, color=None):
        self._style = {}
        self.setChannel(x, y)
        if color:
            self.setColor(color)

    def setChannel(self, x, y):
        self._x = _data_channel(x)
        self._y = _data_channel(y)

    def setColor(self, color):
        self._style["color"] = _color(color)

    def setStyle(self, style):
        if style not in _STYLES:
            raise ValueError("style: " + ", ".join(_STYLES))
        self._style["style"] = style

    def setLinewidth(self, width):
        self._style["lineWidth"] = width

    def _inputs(self):
        s = "".join(' %s="%s"' % (k, _val(v)) for k, v in self._style.items())
        return ('\t\t\t<input axis="x">CH%d</input>\n'
                '\t\t\t<input axis="y"%s>CH%d</input>\n') % (self._x, s, self._y)


class Graph(Element):
    def __init__(self, label=None):
        super().__init__(label)
        self._first = Subgraph()
        self._more = []

    def setChannel(self, x, y):
        self._first.setChannel(x, y)

    def setColor(self, color):
        self._first.setColor(color)

    def setStyle(self, style):
        self._first.setStyle(style)

    def setLinewidth(self, width):
        self._first.setLinewidth(width)

    def addSubgraph(self, subgraph):
        self._more.append(subgraph)

    def addChannel(self, x, y, color=None):
        self._more.append(Subgraph(x, y, color))

    def setLabelX(self, v): self._set("labelX", v)
    def setLabelY(self, v): self._set("labelY", v)
    def setUnitX(self, v): self._set("unitX", v)
    def setUnitY(self, v): self._set("unitY", v)
    def setUnitYperX(self, v): self._set("unitYperX", v)
    def setXPrecision(self, v): self._set("xPrecision", v)
    def setYPrecision(self, v): self._set("yPrecision", v)
    def setTimeOnX(self, v): self._set("timeOnX", bool(v))
    def setTimeOnY(self, v): self._set("timeOnY", bool(v))
    def setSystemTime(self, v): self._set("systemTime", bool(v))
    def setLinearTime(self, v): self._set("linearTime", bool(v))
    def setLogX(self, v): self._set("logX", bool(v))
    def setLogY(self, v): self._set("logY", bool(v))
    def setFollowX(self, v): self._set("followX", bool(v))
    def setPartialUpdate(self, v): self._set("partialUpdate", bool(v))
    def setHideTimeMarkers(self, v): self._set("hideTimeMarkers", bool(v))
    def setSuppressScientificNotation(self, v): self._set("suppressScientificNotation", bool(v))
    def setShowColorScale(self, v): self._set("showColorScale", bool(v))
    def setAspectRatio(self, v): self._set("aspectRatio", v)

    def _limit(self, name, value, layout):
        if layout not in _LAYOUTS:
            raise ValueError("layout: " + ", ".join(_LAYOUTS))
        self._set("scale" + name, layout)
        self._set(name[0].lower() + name[1:], value)

    def setMinX(self, v, layout="fixed"): self._limit("MinX", v, layout)
    def setMaxX(self, v, layout="fixed"): self._limit("MaxX", v, layout)
    def setMinY(self, v, layout="fixed"): self._limit("MinY", v, layout)
    def setMaxY(self, v, layout="fixed"): self._limit("MaxY", v, layout)

    def _write(self, out):
        out.append("\t\t<graph%s>\n" % self._attrs())
        for curve in [self._first] + self._more:
            out.append(curve._inputs())
        out.append("\t\t</graph>\n")


class Value(Element):
    def __init__(self, label=None, channel=1):
        super().__init__(label)
        self._maps = []
        self.setChannel(channel)

    def setChannel(self, channel): self._channel = _data_channel(channel)
    def setPrecision(self, v): self._set("precision", v)
    def setUnit(self, v): self._set("unit", v)
    def setColor(self, v): self._set("color", _color(v))
    def setSize(self, v): self._set("size", v)
    def setFactor(self, v): self._set("factor", v)
    def setScientific(self, v): self._set("scientific", bool(v))

    def addMap(self, minimum, maximum, text):
        """Show text instead of the number while minimum <= value <= maximum."""
        self._maps.append((minimum, maximum, text))

    def addMapBelow(self, maximum, text): self.addMap(None, maximum, text)
    def addMapAbove(self, minimum, text): self.addMap(minimum, None, text)

    def _write(self, out):
        out.append("\t\t<value%s>\n\t\t\t<input>CH%d</input>\n" % (self._attrs(), self._channel))
        for lo, hi, text in self._maps:
            a = "" if lo is None else ' min="%s"' % _val(lo)
            b = "" if hi is None else ' max="%s"' % _val(hi)
            out.append("\t\t\t<map%s%s>%s</map>\n" % (a, b, _esc(text)))
        out.append("\t\t</value>\n")


class InputElement(Element):
    """An element that sends a value to the board."""
    _tag = ""

    def __init__(self, label=None, channel=None):
        super().__init__(label)
        self._channel = None
        self._default = None
        self._callback = None
        self._submit = None
        if channel is not None:
            self.setChannel(channel)

    def setChannel(self, channel):
        if not 1 <= channel <= phyphoxBleNInputs:
            raise ValueError("input channel must be 1...16")
        self._channel = channel

    def setDefault(self, value):
        self._default = value

    def onChange(self, function):
        """function(value) is called when the phone sends a new value."""
        self._callback = function

    def _children(self):
        return ""

    def _write(self, out):
        d = "" if self._default is None else ' default="%s"' % _val(self._default)
        out.append("\t\t<%s%s%s>\n\t\t\t<output>in%d</output>\n%s\t\t</%s>\n" % (
            self._tag, self._attrs(), d, self._channel, self._children(), self._tag))


class Edit(InputElement):
    _tag = "edit"

    def __init__(self, label=None, channel=1):
        super().__init__(label, channel)

    def setUnit(self, v): self._set("unit", v)
    def setSigned(self, v): self._set("signed", bool(v))
    def setDecimal(self, v): self._set("decimal", bool(v))
    def setMin(self, v): self._set("min", v)
    def setMax(self, v): self._set("max", v)
    def setFactor(self, v): self._set("factor", v)

    def submitWith(self, button):
        """Send the field only when that button is pressed."""
        if button._channel is None:
            raise ValueError("set the button's channel before submitWith()")
        self._submit = button


class Slider(InputElement):
    _tag = "slider"

    def __init__(self, label=None, minValue=0, maxValue=1, stepSize=None, channel=None):
        super().__init__(label, channel)
        self.setMinValue(minValue)
        self.setMaxValue(maxValue)
        if stepSize is not None:
            self.setStepSize(stepSize)

    def setMinValue(self, v): self._set("minValue", v)
    def setMaxValue(self, v): self._set("maxValue", v)
    def setStepSize(self, v): self._set("stepSize", v)
    def setPrecision(self, v): self._set("precision", v)
    def setShowValue(self, v): self._set("showValue", bool(v))
    def setColor(self, v): self._set("color", _color(v))


class Toggle(InputElement):
    _tag = "toggle"


class Dropdown(InputElement):
    _tag = "dropdown"

    def __init__(self, label=None, channel=None):
        super().__init__(label, channel)
        self._options = []

    def addOption(self, text, value):
        self._options.append((text, value))

    def setColor(self, v): self._set("color", _color(v))

    def _children(self):
        return "".join('\t\t\t<map value="%s">%s</map>\n' % (_val(v), _esc(t))
                       for t, v in self._options)


class Button(InputElement):
    _tag = "button"

    def __init__(self, label=None, channel=None):
        super().__init__(label, channel)
        self._value = 1
        self._press = None
        self._trigger = False

    def setValue(self, v):
        self._value = v

    def onPress(self, function):
        """function() is called once per press."""
        self._press = function

    def _write(self, out):
        t = "\t\t\t<trigger>btn%d</trigger>\n" % self._channel if self._trigger else ""
        out.append('\t\t<button%s>\n\t\t\t<input type="value">%s</input>\n'
                   '\t\t\t<output>in%d</output>\n%s\t\t</button>\n' % (
                       self._attrs(), _val(self._value), self._channel, t))


class InfoField(Element):
    def __init__(self, text=None):
        super().__init__(text)

    def setInfo(self, v): self._set("label", v)
    def setColor(self, v): self._set("color", _color(v))
    def setSize(self, v): self._set("size", v)
    def setAlign(self, v): self._set("align", v)
    def setBold(self, v): self._set("bold", bool(v))
    def setItalic(self, v): self._set("italic", bool(v))

    def _write(self, out):
        out.append("\t\t<info%s></info>\n" % self._attrs())


class Separator(Element):
    def setHeight(self, v): self._set("height", v)
    def setColor(self, v): self._set("color", _color(v))

    def _write(self, out):
        out.append("\t\t<separator%s></separator>\n" % self._attrs())


class View(_Node):
    def __init__(self, label=None):
        super().__init__()
        self._elements = []
        if label is not None:
            self.setLabel(label)

    def addElement(self, element):
        self._elements.append(element)


class ExportData(_Node):
    def __init__(self, label="data", channel=1):
        super().__init__()
        self.setLabel(label)
        self.setDatachannel(channel)

    def setLabel(self, text): self._set("name", text)
    def setDatachannel(self, channel): self._channel = _data_channel(channel)


class ExportSet(_Node):
    def __init__(self, label="mySet"):
        super().__init__()
        self._elements = []
        self.setLabel(label)

    def setLabel(self, text): self._set("name", text)
    def addElement(self, data): self._elements.append(data)


class Experiment:
    def __init__(self, title="phyphox-Experiment", category="phyphox mpy Experiments",
                 description="An experiment created with the phyphox BLE library for MicroPython."):
        self._title = title
        self._category = category
        self._description = description
        self._color = None
        self._views = []
        self._exports = []

    def setTitle(self, v): self._title = v
    def setCategory(self, v): self._category = v
    def setDescription(self, v): self._description = v
    def setColor(self, v): self._color = _color(v)
    def addView(self, view): self._views.append(view)
    def addExportSet(self, exportSet): self._exports.append(exportSet)

    def inputs(self):
        """{channel: [elements]} for every input channel in use."""
        channels = {}
        for view in self._views:
            for e in view._elements:
                if isinstance(e, InputElement):
                    if e._channel is None:
                        raise ValueError("input element without channel")
                    channels.setdefault(e._channel, []).append(e)
        for k, elements in channels.items():
            if len(elements) > 1 and any(isinstance(e, Button) for e in elements):
                raise ValueError("a button needs its own channel (%d)" % k)
        return channels

    def toXML(self, deviceName):
        inputs = self.inputs()
        channels = sorted(inputs)
        for k in channels:
            if isinstance(inputs[k][0], Button):
                inputs[k][0]._trigger = False
        defaults, buttons, submit = {}, [], {}
        for k in channels:
            for e in inputs[k]:
                if isinstance(e, Button):
                    buttons.append(k)
                    continue
                if e._default is not None:
                    defaults[k] = e._default
                if e._submit is not None:
                    submit[k] = e._submit._channel
                    if e._submit not in inputs.get(e._submit._channel, []):
                        raise ValueError("submitWith(): the button is not in any view")
                    e._submit._trigger = True
        name = _esc(deviceName)

        out = ['<phyphox version="1.20">\n<title>%s</title>\n<category>%s</category>\n' %
               (_esc(self._title), _esc(self._category))]
        if self._color:
            out.append("<color>%s</color>\n" % self._color)
        out.append("<description>%s</description>\n<data-containers>\n" % _esc(self._description))
        for c in range(phyphoxBleNData + 1):
            out.append('\t<container size="0">CH%d</container>\n' % c)
        for k in channels:
            init = ' init="%s"' % _val(defaults[k]) if k in defaults else ""
            out.append('\t<container size="1"%s>in%d</container>\n' % (init, k))
            if k not in buttons:
                out.append('\t<container size="1"%s>last%d</container>\n' % (init, k))
                out.append('\t<container size="1">send%d</container>\n' % k)
        out.append('</data-containers>\n<input>\n\t<bluetooth name="%s" id="phyphoxBLE" '
                   'mode="notification" subscribeOnStart="false">\n' % name)
        for c in range(1, phyphoxBleNData + 1):
            out.append('\t\t<output char="%s" conversion="float32LittleEndian" offset="%d">CH%d</output>\n'
                       % (_DATA_CHAR, (c - 1) * 4, c))
        out.append('\t\t<output char="%s" extra="time">CH0</output>\n\t</bluetooth>\n</input>\n' % _DATA_CHAR)

        out.append('<output>\n\t<bluetooth id="phyphoxBLE" name="%s">\n' % name)
        for k in channels:
            trigger = ' triggerId="btn%d"' % submit[k] if k in submit else ""
            out.append('\t\t<input char="%s" conversion="float32LittleEndian" keep="false"%s>%s%d</input>\n'
                       % (_INPUT_CHAR % k, trigger, "in" if k in buttons else "send", k))
        out.append('\t</bluetooth>\n</output>\n<analysis sleep="0">\n')
        # only changed values are sent to the board
        for k in channels:
            if k in buttons:
                continue
            out.append('\t<if less="true" greater="true">\n'
                       '\t\t<input as="a" keep="true">in%d</input>\n'
                       '\t\t<input as="b" keep="true">last%d</input>\n'
                       '\t\t<input as="true" keep="true">in%d</input>\n'
                       '\t\t<output as="result">send%d</output>\n\t</if>\n'
                       '\t<append>\n\t\t<input as="in" keep="true">in%d</input>\n'
                       '\t\t<output as="out">last%d</output>\n\t</append>\n' % (k, k, k, k, k, k))
        out.append("</analysis>\n<views>\n")
        for view in self._views:
            out.append("\t<view%s>\n" % view._attrs())
            for e in view._elements:
                e._write(out)
            out.append("\t</view>\n")
        out.append("</views>\n<export>\n")
        exports = self._exports
        if not exports:
            default = ExportSet()
            for c in range(phyphoxBleNData + 1):
                default.addElement(ExportData("myData%d" % c, c))
            exports = [default]
        for s in exports:
            out.append("\t<set%s>\n" % s._attrs())
            for d in s._elements:
                out.append("\t\t<data%s>CH%d</data>\n" % (d._attrs(), d._channel))
            out.append("\t</set>\n")
        out.append("</export>\n</phyphox>\n")
        return "".join(out).encode("utf-8")


# keep the Experiment.Graph() notation
for _c in (Element, View, Graph, Subgraph, Value, Edit, Slider, Toggle, Dropdown, Button,
           InfoField, Separator, ExportSet, ExportData):
    setattr(Experiment, _c.__name__, _c)
Graph.Subgraph = Subgraph
