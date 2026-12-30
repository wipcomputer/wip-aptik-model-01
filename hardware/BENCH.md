# Set up on the table: the bench rack

Plan (Parker, 2026-10-15). Nothing here is built yet.

## The idea

Buy, say, three Aptiks with one knob each. Before anyone opens a wall, sit
down at the kitchen table, plug them all into one small stand, and set them
up: name each panel, give each knob its device, pick fonts and brightness.
Then take each one off the stand and install it. It comes up in the wall
already knowing who it is.

Like a Eurorack case for modular synths: a frame with rails and a power bus,
and modules that slot in side by side, each one powered from the bus.

## The stand ("Aptik Rack")

- **A desktop frame** (aluminium extrusion or a folded sheet), angled like a
  synth case, with slots that take a panel's back module (the part that goes
  in the wall box) at the same 46 mm gang pitch as a Decora plate. One size
  for 3 panels, extendable.
- **One power brick** (USB-C PD, 45-65 W) feeding a **power bus** along the
  back: each slot has a low-voltage connector, so every panel runs without
  mains wiring.
- **The connector** on each panel's back module, used both on the stand and in
  the wall (where a certified AC-DC module or a low-voltage feed drives it):
  - USB-C (5 V) is the simplest: every panel already has one for flashing and
    logs (the Waveshare board does today).
  - Or pogo pins / a keyed edge connector, so a panel drops into a slot with no
    cable, like Eurorack's busboard. Carry power only at first; maybe a serial
    line later for flashing several at once.
- **Low voltage only.** The stand never touches mains. Mains wiring in the
  wall stays a job for an electrician, and the in-wall power module needs
  UL / ETL certification before sale (hardware/PARTS.md).

## Setting them up on the stand

1. Plug the stand in; each panel boots (the boot sequence) and shows "Hello."
   with its setup code.
2. Scan each code with the phone (or click it in the web page): Wi-Fi, then
   its Panel Name ("Kitchen wall"), each knob's device, Location and Device
   Names. The knob + / − sets how many knobs a panel has, as in the demo.
3. The phone scan in step 2 is what joins each panel to your home (SECURITY.md:
   joining a home), so devices set up on one sync to the others. Sitting on
   the same stand proves nothing: the power bus (or a serial line, if added)
   never carries trust, and flashing over it has to respect the chip's secure
   download mode once production eFuses are burned.
4. Optional: label each panel's back ("Kitchen wall") from the phone, or have
   its screen show its name when lifted off the stand.
5. Take a panel off, install it, power it from the wall: it reconnects with
   everything it learned on the table.

The web demo already works this way: "+ Add panel" adds panels side by side,
each set up on its own and sharing the home's devices.

## To work out

- The back module's connector (USB-C on the side vs pogo pins at the bottom)
  and how it lines up with the wall box and the faceplate screws.
- Power per panel (screen + Wi-Fi + speaker control, about 1-2 W) and the
  brick size for 3, 6 or 9 panels.
- Whether the stand also flashes firmware to all panels at once (a USB hub or
  serial lines on the bus), useful for makers on the "Yours" path.
- The in-wall power options: a certified AC-DC module (Hi-Link HLK-PM01), a
  low-voltage run from a transformer, or PoE.
- Price: a stand that's cheap to make (3D-printed ends + extrusion) vs a
  premium machined version to go with a titanium faceplate.
