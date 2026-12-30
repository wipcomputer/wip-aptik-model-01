# Parts list

Shopping links by store (Amazon, Mouser, DigiKey, Micro Center...): [BUY.md](BUY.md).

Three stages: a desk prototype to develop the firmware on, a wall mockup
that fits a real electrical box, and the product. Prices are approximate (USD,
late 2026) and only meant for budgeting.

## A. Desk prototype (firmware development)

Everything the firmware in `firmware/` targets. No soldering if you buy an
encoder module with pins.

| Qty | Part | Notes | ~Price |
|---|---|---|---|
| 1 | **Waveshare ESP32-S3-Touch-LCD-1.9** (the *touch* version) | ESP32-S3R8, Wi-Fi + Bluetooth 5, 16 MB flash, 8 MB PSRAM, 1.9" 170×320 IPS screen (ST7789V2) with capacitive touch (CST816), USB-C. [Product docs](https://docs.waveshare.com/ESP32-S3-LCD-1.9) | $20 |
| 1-3 | **Rotary encoder with push switch and detents**, EC11 type, 20-30 detents per turn | Alps EC11E or Bourns PEC11R series, or an "EC11 encoder module" breakout with pull-ups (easiest). One per knob; get 3 to try the 3-knob panel. | $2-5 each |
| 1-3 | Knob cap for a 6 mm shaft | Any aluminium knob for now. The product uses a premium knurled knob. | $2-10 each |
| 1 | Jumper wires (female-female) and a small breadboard | Encoder: A, B, push switch and ground, per knob. | $5 |
| 1 | *(Optional)* NTAG215 NFC stickers | To try the "tap your iPhone to unlock" flow: the tag holds the panel's unlock link; the ESP32 needs no NFC hardware. | $5 for 10 |
| 1 | USB-C data cable | Power, flashing and logs. | — |

**Total: about $35 for one knob.**

Before wiring: check the board's GPIO pins against Waveshare's schematic or
demo code (Resources page) and set them with `idf.py menuconfig` → *Wall
Volume Panel → Pins*. The defaults in the firmware are unverified.

## B. Wall mockup (fits a real box)

To see and use it on a wall. Made by 3D printing the parts a Decora device has.

| Qty | Part | Notes | ~Price |
|---|---|---|---|
| — | **Made Decora parts**: every one a flat profile with straight walls, so laser-cut, CNC-milled (aluminium, Delrin) or 3D-printed (PETG, PLA); a DXF, STL and STEP of each in `hardware/models/print/` | Per gang: a mounting strap and a face that fills the Decora opening (33.3 × 66.8 mm). Knob gang: the strap screws into the box (Decora device screw holes are 3.28" / 83.3 mm apart) and has a window the encoder's body passes through; the face (silver gray, like the plate) has a pocket behind that holds the encoder square, and a 1.5 mm skin in front with a hole for its M7 bushing, clamped by the nut and washer. Screen gang, all **black** to match the display: the strap has a window the display sits in (it reaches past the box screws, so this strap hangs on the plate's screws). One flat 3 mm **bracket** across the whole panel (`print/bracket-N-gang`), inside the box's opening, screws to every strap; it presses the display's glass against the back of the plate (four foam-tape pads) and carries the expansion board on four M2.5 standoffs. | filament or stock |
| 1 | **Smoked acrylic cover**, 2 mm, laser-cut to the opening (32.7 × 66.2 mm, 1 mm corners; `print/screen-glass.dxf`) | The screen gang's face, flush with the knob faces: one black surface. Nothing to paint: the display's own black border disappears behind the tint. Bond it to the display with an optically clear adhesive (OCA) sheet, like a screen protector: no air gap, so touch works through it. | $5 |
| 4 | M2.5 × 16 mm male-female standoffs: Keystone Electronics (NY) or RAF Electronic Hardware (CT), US-made; Harwin R25-3001602 (UK) is the drawing we modeled | Thread into the bracket's inserts and carry the expansion board. | $3 |
| 4 per gang + 4 | M2.5 brass heat-set inserts (3.6 × 3 mm), McMaster-Carr | In the bracket: a printed bracket's own threads would strip. In Delrin or aluminium, tap the holes instead. | $5 |
| 4 per gang | M2.5 × 6 mm pan-head screws | Each strap to the bracket, from the front (hidden under the plate). | $2 |
| 4 | M2.5 × 5 mm pan-head screws | The expansion board onto the standoffs. | $2 |
| 4 + 2 | 1 mm and 3 mm double-sided foam tape | 1 mm pads between the bracket and the display, pressing it forward; 3 mm under the FPC adapter. | $3 a roll |
| 2 per knob | #6-32 × 1" device screws | Knob strap to the electrical box (the screen's strap hangs on the plate screws). Binding head, 7.37 across × 2.21 tall (ASME B18.6.3). | with the box |
| 2 per gang | #6-32 × 3/8" wall plate screws | Plate (or a screwless plate's subplate) to each strap. Oval head, 82°, 6.65 across (ASME B18.6.3). | with the plate |
| 1 per knob | M7 nut and washer | Hold the encoder in its face; they come with the encoder. | with the encoder |
| 1 | **Newhaven NHD-2.9-376960AF-ASXP-CTP**: 2.9" 376×960 IPS, capacitive touch glass bonded on | Picture 27.5 × 68.7 mm, outline 32.6 × 78.7 × 3.8 mm, so it fills the opening top to bottom. ST7701S (24-bit RGB, set up over SPI), FT5426 touch (I2C), 40-pin 0.5 mm ribbon + 6-pin touch ribbon, backlight 6 V. [Datasheet](https://newhavendisplay.com/content/specs/NHD-2.9-376960AF-ASXP-CTP.pdf). Same panel, cheaper: BuyDisplay ER-TFT2.86-1 with its touch option. | $37 |
| 1 | **Espressif ESP32-S3-DevKitC-1-N16R8** | The brain: drives the display over RGB (about 20 pins and a frame buffer in PSRAM) and reads the knobs. No mounting holes, two Micro-USB ports. | $15 |
| 1 | **44-pin ESP32-S3 screw-terminal expansion board** (about 80 × 58 mm, for the DevKitC-1's 25.4 mm row spacing) | The DevKitC-1 plugs into it; every wire screws into a terminal (no breadboard, no soldering); its corner holes screw onto the standoffs. Hole positions in the model are approximate: measure one. Parker's pick (2026-10-17). | $8 |
| 1 | 40-pin 0.5 mm FPC to 2.54 mm adapter board (+ 6-pin 1.0 mm for the touch ribbon) | The display's ribbon plugs into it; jumpers run to the expansion board. | $5 |
| 1 | Constant-current LED driver for the display's backlight (6 V, 100 mA) | Not on the FPC adapter: its own small board, on foam tape beside it. | $5 |
| 5 per knob, ~20 | Female-to-male jumper wires (Pololu, Las Vegas, makes them in the US) | The male end goes in the screw terminal (female-female won't clamp): encoder pins (5 per knob), the adapter's pins (about 20). | $5 |
| 1 per knob | **Bourns PEC11R-4215F-S0024** encoder | 15 mm D shaft (the 20 mm one sticks out of the knob), push switch, 24 detents. [Datasheet](https://www.bourns.com/docs/Product-Datasheets/PEC11R.pdf) | $3 |
| 1 per knob | **Kilo OEDNI-90** knurled aluminium knob, 6 mm | 23.4 × 15.9; its nut recess clears the encoder's nut and washer. [Drawing](https://www.kilointernational.com/s/OED_PNB_fv3_v.png) | $10 |
| 1 | Decora wall plate, 2-gang (3- or 4-gang for more knobs): **Leviton 80409** or any brand; screwless: Leviton 80309-S, Lutron Claro | Modeled on the 80409 (115.9 × 114.3 × 6.4). | $5-60 |
| 1 | Old-work electrical box, 2-gang (3- or 4-gang for more knobs): **Carlon B225R** or similar | Its opening is about 74 mm tall between the screw bosses: the bracket fits inside. | $5 |
| — | Right-angle Micro-USB cable | Power for the mockup; it turns back into the box. No mains wiring. | $5 |

**Pins (approximate; check before wiring).** The display takes about 20 (16-bit RGB:
16 data + clock, HSYNC, VSYNC, DE), its SPI setup 3, the backlight 1, touch 4 (I2C,
INT, RST), and each knob 3 (A, B, switch): about 31 with one knob, 37 with three. The
DevKitC-1-N16R8 gives up GPIO 35-37 to its octal PSRAM and a few strapping and USB
pins, so a three-knob panel is short: it needs an I/O expander, or the Qualia below.

**Where to buy, in the US** (from the parts review, 2026-10-17):
- Electronics, one cart: **DigiKey** (Thief River Falls, Minnesota) stocks the
  Newhaven display (made by Newhaven, Elgin, Illinois), the Bourns encoders, the
  DevKitC-1, Kilo knobs (Kilo International, Provo, Utah), standoffs, 3M foam tape
  and OCA. The plate and box: Home Depot or Lowe's (US-made boxes: Carlon, Arlington).
- Made parts, one shop: **SendCutSend** (Reno NV, Paris KY, Texas): the acrylic cover
  laser-cut; the straps and bracket laser-cut in black Delrin (tapped, or with
  inserts); the knob faces CNC-milled in aluminium and anodised silver gray (the
  pocket behind the face's skin can't be laser-cut). Printed PETG instead: Slant 3D
  (Idaho), black only; colours: Xometry or Protolabs.

**An option, not the design yet: the Adafruit Qualia ESP32-S3** (#5800, made in New
York). An ESP32-S3 (16 MB flash, 8 MB PSRAM) with a 40-pin 0.5 mm RGB display
connector, a constant-current backlight driver, an I/O expander for the display's
reset and SPI setup lines, and a STEMMA QT port for touch. It would replace the
DevKitC-1, the expansion board, the FPC adapter and the backlight driver, and Adafruit
publishes its drawings. Open: check that the Newhaven's 40-pin pinout matches (it's
built for RGB-666 panels), and the touch's 6-pin ribbon still needs a small breakout.

## C. Product (Aptik Model 1): for reference, not yet designed

| Part | Notes |
|---|---|
| Custom PCB in two modules | Module A (encoder gang, no mains) and Module B (screen gang: ESP32-S3 module, display, power), per docs/PRODUCT_PLAN.md. |
| ESP32-S3 module | e.g. ESP32-S3-WROOM-1 (N16R8), certified radio module so the product doesn't need its own radio certification. |
| Display | A 2.9" 376×960 bar display (as in the wall mockup) under one custom cover-glass touch panel cut to the Decora opening, with the black border printed on: flush, one black face. Buy the display without touch and have the touch glass made. |
| Mains power (wired version) | A certified, enclosed AC-DC module (e.g. Hi-Link HLK-PM01, 5 V). Line + neutral. Needs electrical safety certification (UL / ETL) before sale. |
| Battery (desktop version) | A rechargeable Li-ion cell with USB-C charging, not a 9 V battery: a 9 V holds about 500 mAh, and Wi-Fi plus a screen would drain it in hours. |
| Knob | Premium knurled aluminium on a 6 mm shaft (standard, so customers can swap in plate-maker knobs). |
