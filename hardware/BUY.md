# Where to buy

Shopping lists for the desk prototype and the wall mockup (see
[PARTS.md](PARTS.md) for what each part is for). Exact manufacturer part numbers
(MPN) are given where they matter; otherwise the links are searches, because
marketplace listings change. Check stock and the exact variant (especially
**touch** vs non-touch) before ordering.

## Which store for what

| Store | Best for | Notes |
|---|---|---|
| **Waveshare** (waveshare.com) | The ESP32-S3 screen board | The maker. Ships from China (about 1-2 weeks) unless you pick a US warehouse item. |
| **Amazon** | The board (Waveshare's own store), encoder modules, knobs, jumpers, filament | Fastest for hobby parts. Quality of no-name encoders varies. |
| **Mouser** / **DigiKey** | Brand-name encoders (Bourns, Alps), connectors, anything going toward the product | Exact parts, datasheets, ships in 1-2 days. Same parts you'd use in production. |
| **Micro Center** | Same-day pickup: jumpers, breadboards, USB-C cables, filament, sometimes Waveshare/ESP32 boards | Good if one is near you. Check the store's stock online first. |
| **Adafruit** | Encoder breakout boards and knobs that just work | Well documented, US stock. |

## Desk prototype

| Part | Qty | Amazon | Mouser / DigiKey | Other |
|---|---|---|---|---|
| Waveshare ESP32-S3-Touch-LCD-1.9 (**touch** version) | 1 | [search](https://www.amazon.com/s?k=Waveshare+ESP32-S3+Touch+LCD+1.9) | [DigiKey search](https://www.digikey.com/en/products/result?keywords=ESP32-S3-Touch-LCD-1.9) | [Waveshare](https://www.waveshare.com/product/esp32-related/boards-kits/esp32-s3/esp32-s3-lcd-1.9.htm) (pick the Touch option) |
| Rotary encoder with push switch, 24 detents, 6 mm D shaft: **Bourns PEC11R-4220F-S0024** | 1-3 | — | [Mouser](https://www.mouser.com/c/?q=PEC11R-4220F-S0024) · [DigiKey](https://www.digikey.com/en/products/result?keywords=PEC11R-4220F-S0024) | Equivalent: Alps EC11E series with switch |
| *or* EC11 encoder module (encoder already on a small board with pins) | 1-3 | [search](https://www.amazon.com/s?k=EC11+rotary+encoder+module+push+button) | — | [Adafruit rotary encoder + breakout](https://www.adafruit.com/search?q=rotary+encoder) |
| Knob cap, 6 mm D shaft, aluminium | 1-3 | [search](https://www.amazon.com/s?k=6mm+D+shaft+aluminum+knob) | [Mouser knobs](https://www.mouser.com/c/electromechanical/knobs-dials/) | |
| Female-female jumper wires | 1 pack | [search](https://www.amazon.com/s?k=dupont+jumper+wires+female+female) | | Micro Center |
| Half-size breadboard (only for the bare encoder) | 1 | [search](https://www.amazon.com/s?k=half+size+breadboard) | | Micro Center |
| USB-C data cable | 1 | | | Micro Center |

## The US route (one cart, one shop)

Electronics from **DigiKey** (Minnesota): the display (Newhaven, Illinois), encoders,
DevKitC-1, Kilo knobs (Utah), standoffs (Keystone NY or RAF CT, US-made), foam tape and
OCA. Plate and box from Home Depot or Lowe's. Made parts from **SendCutSend** (Nevada,
Kentucky, Texas): acrylic cover laser-cut, straps and bracket in black Delrin, knob
faces CNC-milled in anodised aluminium. See PARTS.md for the details.

## Wall mockup

| Part | Qty | Where |
|---|---|---|
| Newhaven 2.9" touch display, **NHD-2.9-376960AF-ASXP-CTP** | 1 | [Mouser](https://www.mouser.com/c/?q=NHD-2.9-376960AF-ASXP-CTP) · [DigiKey](https://www.digikey.com/en/products/result?keywords=NHD-2.9-376960AF-ASXP-CTP) · [Newhaven](https://newhavendisplay.com/2-9-bar-type-tft-376x960px-ips-display-capacitive-touchscreen/) |
| Espressif ESP32-S3-DevKitC-1-N16R8 | 1 | [Mouser](https://www.mouser.com/c/?q=ESP32-S3-DevKitC-1-N16R8) · [DigiKey](https://www.digikey.com/en/products/result?keywords=ESP32-S3-DevKitC-1-N16R8) |
| 44-pin ESP32-S3 screw-terminal expansion board (fits the DevKitC-1, 25.4 mm row spacing) | 1 | [Amazon search](https://www.amazon.com/s?k=ESP32-S3+44+pin+expansion+board+screw+terminal) |
| Bourns PEC11R-4215F-S0024 encoder (15 mm shaft) | 1 per knob | [Mouser](https://www.mouser.com/c/?q=PEC11R-4215F-S0024) · [DigiKey](https://www.digikey.com/en/products/result?keywords=PEC11R-4215F-S0024) |
| Kilo OEDNI-90 knurled knob, 6 mm | 1 per knob | [Kilo International](https://www.kilointernational.com/) |
| Right-angle Micro-USB cable | 1 | Amazon |
| Constant-current LED driver, 6 V 100 mA (the display's backlight) | 1 | DigiKey, Amazon |
| M2.5 brass heat-set inserts, 3.6 × 3 mm | 4 per gang + 4 | McMaster-Carr |
| *Option:* Adafruit Qualia ESP32-S3 for RGB-666 displays (#5800) | 1 | [Adafruit](https://www.adafruit.com/product/5800) (replaces the DevKitC-1, expansion board, FPC adapter and backlight driver once its pinout is checked) |
| 40-pin 0.5 mm FPC adapter board, 6-pin 1.0 mm for the touch ribbon | 1 each | Amazon (FPC to DIP adapter), or the Molex 54104-4031 / 52271-0679 connectors on a small board |
| 2 mm smoked (dark gray tint) acrylic, laser-cut to the opening (`print/screen-glass.dxf`) | 1 | Acrylic sheet (Amazon, TAP Plastics) on a laser cutter, or a laser-cutting service (SendCutSend, Ponoko) |
| M2.5 × 16 mm male-female standoffs (4); M2.5 × 6 mm (4 per gang) and × 5 mm (4) pan-head screws; 1 mm and 3 mm double-sided foam tape | as listed | Amazon (an M2.5 standoff kit has all of it), Micro Center |
| Optically clear adhesive (OCA) sheet, 0.2 mm | 1 | Amazon ("OCA film" for phone screen repair) |
| PETG filament (black for the screen gang, silver gray for the knob faces) | 1 spool each | Amazon, Micro Center (or print at a library / makerspace) |
| Female-to-male jumper wires (the male end into the screw terminals) | 5 per knob + about 20 | Pololu (US), Amazon, Micro Center |
| Decora wall plate, 2-gang (3- or 4-gang for more knobs): Leviton 80409, or screwless Leviton 80309-S / Lutron Claro | 1 | Home Depot / Lowe's / Amazon. Premium: Buster + Punch |
| Old-work electrical box, 2-gang: Carlon B225R or similar | 1 | Home Depot / Lowe's |
| #6-32 × 1" device screws (2 per knob, into the box) and #6-32 × 3/8" plate screws (2 per gang) | as listed | Come with most boxes and plates; else any hardware store |

## Not yet

Production parts (custom PCB, certified power module, display behind glass)
are in [PARTS.md](PARTS.md) section C. Those come from Mouser / DigiKey or a
contract manufacturer once the board is designed.
