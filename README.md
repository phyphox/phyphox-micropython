# phyphox MicroPython BLE

Use [phyphox](https://phyphox.org) to plot sensor data from your microcontroller, and to send settings back to it.

The library runs on a board with [MicroPython](https://micropython.org/) and Bluetooth Low Energy. It describes an experiment in Python, transfers it to the phyphox app on your phone, then streams your measurements to it. In the other direction, the edit fields, sliders, toggles, dropdowns and buttons you put in the experiment send their values to your program. It is a port of the [phyphox Arduino BLE library](https://github.com/phyphox/phyphox-arduino) (version 2.0 features: more graph and value options, input elements, more reliable experiment transfer).

## Supported boards

- ESP32 (tested on an ESP32-C3 with MicroPython 1.29.0)
- Raspberry Pi Pico W (tested with MicroPython 1.29.0, see "Limits" below)

Tested with the phyphox app on Android. iOS has not been tested.

## Concept of phyphox

phyphox is an open source app developed at RWTH Aachen University. It is available on Android and iOS and primarily aims at making the phone's sensors available for physics experiments. The app is based on a very flexible file format that defines data sources, visualizations (values and graphs) and data analysis. This file format also allows to define Bluetooth Low Energy devices to exchange data from and to.

This library generates an experiment configuration in this file format and lets phyphox connect to your microcontroller. It transfers the configuration (including graph configurations, axis labels, etc.) to phyphox, sends the values you want to plot, and receives the values entered in the app.

## Installation

Copy the `phyphoxBLE` folder to the board, for example with [mpremote](https://docs.micropython.org/en/latest/reference/mpremote.html):

```
mpremote cp -r phyphoxBLE :
```

## Usage

In phyphox, press the "+" button on the main screen and scan for Bluetooth devices. Your board appears under the name you gave to `start()`. Use a different name for each board if you work with several.

The easiest way to learn the library is to read the examples in the `examples` folder.

### randomNumbers.py

The minimal example: start the server and write values.

```python
from phyphoxBLE import PhyphoxBLE
import time
import random

p = PhyphoxBLE()
p.start()                                  # start the BLE server

while True:
    p.write(random.randint(0, 100))        # send a value to phyphox
    time.sleep_ms(500)
```

### createExperiment.py

Defines an experiment with a title, a category, a description, views (tabs in phyphox) and graphs.

### internalSensor.py and allInputs.py

Input elements and display options, using the chip's internal temperature sensor. `internalSensor.py` runs on every supported board. `allInputs.py` uses every kind of input element (6 input channels) and needs an ESP32.

### getDataFromSmartphone.py

The phyphox file format is more powerful than what this library's interface offers. This example uses a phyphox file to read a sensor of the phone on the microcontroller. See the [phyphox wiki](https://phyphox.org/wiki/index.php/Phyphox_file_format) for the file format.

## Data channels and input channels

Two kinds of channels exist, with independent numbering.

**Data channels** go from the board to the phone. `p.write(a, b, c)` sends up to 5 values, which phyphox receives as channels 1 to 5. Channel 0 is the time at which phyphox receives the values. Graphs, values and exports refer to these channels, for example `graph.setChannel(0, 1)` plots channel 1 over time.

**Input channels** go from the phone to the board. Each edit field, slider, toggle, dropdown or button is attached to one input channel, numbered from 1:

```python
slider = Experiment.Slider("Threshold", 10, 40, 0.5, 3)   # label, min, max, step, input channel
slider.onChange(lambda value: print(value))
```

Elements that are not buttons may share a channel. A button needs its own channel. An edit field submitted with a button (`edit.submitWith(button)`) is sent only when the button is pressed, and then uses the two channels of the field and of the button.

Values are read in three ways: with a callback (`onChange` on the element, or `p.onChange(channel, function)` and `p.onPress(channel, function)`), by polling (`p.read()`, `p.readChannel(channel)`, `p.read_array(n)`, `p.changed(channel)`), or with `p.on_write(callback)`, called after any value received.

The experiment must be running in phyphox (play button) for the values to be sent to the board.

## Limits

- 5 data channels.
- 16 input channels, but only **4 on a Raspberry Pi Pico W**. The MicroPython firmware for this board has a fixed attribute table of 512 bytes (`MAX_ATT_DB_SIZE` in BTstack), and anything that does not fit is dropped silently, which phyphox reports as "descriptor failed". The library refuses an experiment that needs more and says so. A firmware built with a larger table lifts the limit.
- Device name: 26 bytes at most.
- Text sent to phyphox (labels, units, titles) is escaped, so characters such as `&`, `<` and `"` are fine.

## Experiment methods

| Target       | Method                                           | Explanation |
| ------------ | ------------------------------------------------ | ----------- |
| Experiment   | `Experiment(title, category, description)`       | Creates an experiment. `setTitle`, `setCategory`, `setDescription`, `setColor` also exist |
| Experiment   | `addView(view)`, `addExportSet(exportSet)`       | Adds a view (a tab) or an export set |
| View         | `View(label)`, `addElement(element)`             | A tab and its elements |
| Graph        | `Graph(label)`                                   | A graph |
| Graph        | `setChannel(x, y)`, `addChannel(x, y, color)`    | Data channels of the curve, and more curves on the same graph |
| Graph        | `setLabelX/Y`, `setUnitX/Y`, `setXPrecision`, `setYPrecision` | Axis labels, units and digits |
| Graph        | `setLogX/Y`, `setMinX/MaxX/MinY/MaxY`, `setFollowX`, `setTimeOnX`, `setColor`, `setStyle`, `setLinewidth` | Axis options and style |
| Value        | `Value(label, channel)`                          | Shows the last value of a data channel |
| Value        | `setPrecision`, `setUnit`, `setColor`, `setSize`, `setFactor`, `setScientific` | Display options |
| Value        | `addMap(min, max, text)`, `addMapBelow`, `addMapAbove` | Shows a text instead of the number in a range |
| Edit         | `Edit(label, channel)`                           | Input field. `setUnit`, `setSigned`, `setDecimal`, `setMin`, `setMax`, `setFactor`, `setDefault`, `submitWith(button)` |
| Slider       | `Slider(label, min, max, step, channel)`         | Slider. `setPrecision`, `setShowValue`, `setColor`, `setDefault` |
| Toggle       | `Toggle(label, channel)`                         | Switch, sends 0 or 1 |
| Dropdown     | `Dropdown(label, channel)`, `addOption(text, value)` | Choice of one value |
| Button       | `Button(label, channel)`, `setValue`, `onPress(function)` | Button, sends a value when pressed |
| Any element  | `setVisibility(channel)`                         | Shows the element only while the value of that input channel is above 0 |
| InfoField    | `InfoField(text)`                                | Text. `setColor`, `setSize`, `setAlign`, `setBold`, `setItalic` |
| Separator    | `Separator()`, `setHeight`, `setColor`           | A line between elements |
| ExportSet    | `ExportSet(label)`, `addElement(exportData)`     | Data offered for export (CSV, Excel...) |
| ExportData   | `ExportData(label, channel)`                     | One channel of an export set |
| Everything   | `setLabel(text)`, `setXMLAttribute(text)`        | A label, or a custom attribute e.g. `setXMLAttribute('lineWidth="3"')` |

Colors are 6-digit hexadecimal codes such as `"ff7e22"`.

If the app shows an error such as "ERROR FOUND: ERR_X":
* ERR_01: The input was too long
* ERR_02: The value exceeds the upper limit
* ERR_03: The input was not a 6-digit hexadecimal code
* ERR_04: The input does not match with a valid value

## Differences from version 0.1

- The experiment is sent by a timer in small steps and retried when the Bluetooth stack is busy. No thread is used, and `poll()` is optional. This makes the transfer more reliable, in particular on the Pico W.
- The experiment is sent when you call `addExperiment()` (or at the first `write()`).
- New elements: `Edit`, `Slider`, `Toggle`, `Dropdown`, `Button`, `InfoField` with visibility, many graph and value options.
- The Arduino library 2.0 features that rely on the phone's sensors, events and block sending are not ported yet.

## Missing features

- Sensors of the phone as input, events and sending data in blocks (Arduino library 2.0)
- Compression for the transfer of the experiment
- Option to request a larger MTU size
- Tests on iOS

If you can help with this, we are happy to receive a pull request. You can contact us via contact@phyphox.org if you plan on a large addition to this library and want to make sure that it does not collide with anything we are already working on.

## Credits

This library has been developed by the phyphox team at RWTH Aachen University. It is a port of our [Arduino BLE library](https://github.com/phyphox/phyphox-arduino) and has been developed by Edward Leier and Marcel Hagedorn. The Arduino 2.0 features, the input elements and the more reliable transfer were ported with the help of an AI assistant (Claude, by Anthropic) and tested on hardware by the contributor.

## Contact

Contact us any time at contact@phyphox.org and learn more about phyphox on https://phyphox.org.

## Licence

This library is released under the GNU Lesser General Public Licence v3.0 (or newer).

Note that it uses MicroPython and uses code from its Bluetooth examples (specifically [ble_advertising.py](https://github.com/micropython/micropython/blob/master/examples/bluetooth/ble_advertising.py), which are licenced under the MIT licence as listed at the end of this readme

## Third-party licences

MicroPython is licenced under the MIT licence.

The MIT License (MIT)

Copyright (c) 2013-2022 Damien P. George

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in
all copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN
THE SOFTWARE.
