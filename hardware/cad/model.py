"""3D models of the Model 01 wall mockup (hardware/PARTS.md, section B).

Builds every part with CadQuery and writes:
  hardware/models/*.stl          every part, for the 3D viewer
  hardware/models/print/*.stl    the parts you 3D-print or laser-cut
  hardware/models/print/*.step   the same, for Fusion / Onshape / SolidWorks
  hardware/models/print/*.dxf    each part's profile, for a laser cutter or CNC mill
  hardware/models/parts.json     where each part sits, its colour and how it explodes
                                 (the viewer reads this, so it can't drift from the CAD)

Run:  uv run --no-project --python 3.13 --with cadquery hardware/cad/model.py
(CadQuery is big, so it isn't a project dependency; uv keeps it in its own cached
environment. --python 3.13: CadQuery's OCP wheels lag new Python releases.)

Coordinates in millimetres: X across the wall, Y up, Z out of the wall.
The wall surface is Z = 0; the electrical box is behind it (Z < 0).

Made parts (strap and face per gang, the cover, one bracket across the panel)
are designed here. Bought parts are drawn from their makers' datasheets
(source links in hardware/datasheets/README.md: the encoder, knob, plate, box, DevKitC-1, standoffs and
screw heads), with their real outlines and the features that matter for fit.
Dimensions marked APPROX have no drawing yet (the expansion board, the FPC
adapter, the USB plug): check them against the real part.

Assembly, front to back: the plate; the faces (a knob face holds its encoder in
a pocket, clamped by the nut); the straps (knobs screw to the box; the screen's
hangs on the plate screws); the display behind the plate; the bracket, screwed
to every strap; the FPC adapter on foam tape; the expansion board on four
standoffs, with the DevKitC-1 plugged in and every wire on its terminals.

The screen is a 2.9" bar display (Newhaven NHD-2.9-376960AF-ASXP-CTP) with its
touch glass bonded on. It's taller than the opening, so it sits behind the wall
plate with its glass against the plate's back. In front of it, one piece of
smoked acrylic cut to the opening (bonded to the display with optically clear
adhesive) sits flush with the knob faces, so the screen gang is a single black
face; touch works through it. The screen's strap and bracket are black to match.

Every part we make is a flat profile with straight walls (2.5D), so it can be
laser-cut, CNC-milled (aluminium, Delrin) or 3D-printed; each has a DXF.
Everything else is bought.
"""

import json
from pathlib import Path

import cadquery as cq

OUT = Path(__file__).resolve().parent.parent / "models"

# ---- Standards -------------------------------------------------------------
GANG = 46.04            # Decora gang spacing (1.8125"; Leviton's drawing rounds it to 46)
BOX_SCREWS = 83.34      # device-to-box screw spacing (3.281"; Carlon B225R drawing: 83.4)
PLATE_SCREWS = 96.84    # wall-plate-to-device screw spacing (3.8125"; Leviton 80409: 96.8)
OPENING_W, OPENING_H = 33.3, 66.8   # Decora opening in the wall plate (Leviton 80409: 33.4 x 66.9)
# The wall plate: Leviton 80409 (2-gang Decora), from its drawing (see hardware/datasheets/README.md): 115.9 x 114.3,
# 6.4 deep. 3- and 4-gang: one gang pitch wider each (computed, APPROX)
PLATE_H = 114.3
PLATE_W = {2: 115.9, 3: 115.9 + GANG, 4: 115.9 + 2 * GANG}
PLATE_D = 6.4           # plate depth off the wall
PLATE_SKIN = 1.6        # plate front thickness (APPROX; not on the drawing)

# ---- Our made parts ----------------------------------------------------------
STRAP_W, STRAP_H, STRAP_T = 44.0, 104.0, 2.5    # strap (yoke)
FACE_W, FACE_H = OPENING_W - 0.6, OPENING_H - 0.6   # 0.3 mm clearance each side
FACE_Z0, FACE_Z1 = STRAP_T, PLATE_D + 0.4        # face pokes 0.4 mm proud of the plate
SCREW_HOLE = 3.6        # clearance for #6-32
FACE_SKIN = 1.5         # the knob face's front, between the encoder and its washer
BRACKET_T, BRACKET_H = 3.0, 68.0                 # one bracket across the panel, inside the box's opening

# ---- Bought parts (source links in hardware/datasheets/README.md; APPROX where marked) --------
# The display: Newhaven NHD-2.9-376960AF-ASXP-CTP, 2.9" 376x960 IPS, ST7701S (RGB + SPI),
# FT5426 capacitive touch. From its mechanical drawing (2025-09-15): outline, thickness
# (touch glass 1.40 + adhesive + TFT 2.2), and the picture (viewing area), centred across and
# 2.6 mm from the top. Its ribbon (FPC, 40 pins, 0.5 mm) leaves the bottom.
LCD_W, LCD_H, LCD_T = 32.6, 78.7, 3.78
VA_W, VA_H, VA_TOP = 27.51, 68.68, 2.6
FPC_W = 20.5
LCD_Y = -(LCD_H / 2 - VA_TOP - VA_H / 2)        # module centre, so the picture is centred in the opening
LCD_Z1 = PLATE_D - PLATE_SKIN                    # glass front against the back of the plate
LCD_Z0 = LCD_Z1 - LCD_T
COVER_T = FACE_Z1 - LCD_Z1                       # the cover: from the display's glass to flush with the faces (2 mm)
RIBBON_IN_Y = -32.5                              # the ribbon folds back under the display and enters the box here
# The encoder: Bourns PEC11R-4215F-S0024 (PEC11R datasheet): body 12.5 x 13.4 x 6.5, M7 x 0.75
# bushing 7 long, 6 mm shaft 15 from the mounting surface (the 20 mm one would come out of the
# knob's top), D flat 4.5 across. Pins rear-facing, 3.7 past the body. Nut 10 across flats x 2,
# washer 12 / 7.1 x 0.5.
ENC_BODY = (12.5, 13.4, 6.5)
ENC_BUSHING_D, ENC_BUSHING_L = 7.0, 7.0
ENC_SHAFT_D, ENC_SHAFT_L, ENC_FLAT = 6.0, 15.0, 4.5
ENC_MOUNT_Z = FACE_Z1 - FACE_SKIN                # its mounting surface, against the back of the face's skin
ENC_PINS = [(-2.5, -7.5), (0, -7.5), (2.5, -7.5), (-2.5, 7.0), (2.5, 7.0)]   # A, C, B; the switch's two (x, y)
# The knob: Kilo OEDNI-90 (knurled aluminium, Kilo's drawing): 23.4 across, 15.9 tall, a recess
# 18 across x 4 deep underneath for the nut, a 6 mm bore 13 deep, a 6-32 set screw.
KNOB_D, KNOB_L, KNOB_RECESS = 23.4, 15.9, (18.0, 4.0)
KNOB_Z = FACE_Z1 + 0.5                           # a little above the face
# The box: Carlon B225R 2-gang old-work box (Thomas & Betts drawing WSD-AC02072): body 96.5 wide,
# 73.7 tall between its screw bosses, 70.7 deep; bosses 83.4 apart; 3- and 4-gang APPROX.
BOX_W, BOX_H, BOX_D, BOX_WALL = 96.5, 73.7, 70.7, 2.5
# The brain: Espressif ESP32-S3-DevKitC-1 (N16R8; its DXF): 62.74 x 25.40, two 22-pin rows 22.86
# apart, the ESP32-S3-WROOM-1 module (18 x 25.5 x 3.1) at one end with its antenna past the
# edge, two Micro-USB ports at the other. No mounting holes, so it plugs into a 44-pin
# screw-terminal expansion board (about 80 x 58, 3 mm holes near the corners: APPROX, measure
# one) that screws to the bracket on four M2.5 x 16 standoffs (Harwin R25-3001602: 5 across
# flats, male thread 5).
DEV_L, DEV_W, PCB_T = 62.74, 25.40, 1.6
CARRIER_W, CARRIER_H, CARRIER_HOLE = 80.0, 58.0, (36.5, 25.5)
SOCKET_H = 8.5                                   # the expansion board's female headers
CARRIER_Z1 = -BRACKET_T - 16.0                   # its front: 16 mm standoffs behind the bracket
DEV_Z0 = CARRIER_Z1 + SOCKET_H                   # the DevKitC's PCB, its parts facing the bracket
TERM_Y = CARRIER_H / 2 - 4                       # the screw terminals, along the long edges
TERM_PITCH = 3.81
ADAPTER = (26.0, 16.0)                           # 40-pin 0.5 mm FPC to 2.54 mm adapter, on the bracket's back
ADAPTER_TAPE = 3.0                               # on 3 mm foam tape: the ribbon runs between it and the bracket
ADAPTER_Y = -17.0
CARRIER_X = {2: 0.0, 3: 0.0, 4: 0.0}             # the expansion board, centred in the box
BRACKET_SCREW_Y = 31.5                           # the bracket's screws near its edges, clear of the standoffs
INSERT_D, INSERT_L = 3.6, 3.0                    # M2.5 brass heat-set inserts in the bracket (threads in plastic strip)
BACKLIGHT = (20.0, 12.0)                         # the display's constant-current backlight driver (6 V, 100 mA), APPROX
BACKLIGHT_Y = 22.0


def adapter_dx(x, cx=0.0):
    """Where the adapter sits beside the screen's centre: 3 mm left, unless that lands on one of
    the expansion board's standoffs, then 6.5 mm right (the screen moves out with more knobs)."""
    lo, hi = x - 3.0 - ADAPTER[0] / 2, x - 3.0 + ADAPTER[0] / 2
    hits = any(lo < h + 3.0 and hi > h - 3.0 for h in (cx - CARRIER_HOLE[0], cx + CARRIER_HOLE[0]))
    return 6.5 if hits else -3.0


def ribbon_dx(x, cx=0.0):
    """How far the ribbon moves over under the display, toward the adapter (within the strap's window)."""
    return max(-6.0, min(6.0, adapter_dx(x, cx)))


def gang_x(i, gangs):
    return (i - (gangs - 1) / 2) * GANG


def strap(x, opening=None):
    """The strap (yoke): holds the face; the wall plate screws into it, like a real Decora device.
    `opening` is what passes through it: ("encoder",) for a knob, whose strap also screws into
    the box; or ("rect", w, h, y) for the display, which reaches past the box screws, so that
    strap hangs on the plate's screws. Both have the bracket's two tapped holes."""
    s = cq.Workplane("XY").rect(STRAP_W, STRAP_H).extrude(STRAP_T).edges("|Z").fillet(2)
    if opening[0] == "encoder":
        s = s.cut(cq.Workplane("XY").rect(ENC_BODY[0] + 1.0, ENC_BODY[1] + 1.0).extrude(STRAP_T))   # the body passes
        for y in (BOX_SCREWS / 2, -BOX_SCREWS / 2):
            s = s.cut(cq.Workplane("XY").center(0, y).slot2D(8, SCREW_HOLE, 0).extrude(STRAP_T))
    else:
        s = s.cut(cq.Workplane("XY").center(0, opening[3]).rect(opening[1], opening[2]).extrude(STRAP_T))
        s = s.cut(cq.Workplane("XY").center(0, LCD_Y - LCD_H / 2 - 1.2).rect(FPC_W + 14, 3.0).extrude(STRAP_T))  # the ribbon's fold (it angles over)
    for sx in (-1, 1):                                # the bracket's screws go through here (M2.5 clearance)
        for sy in (-1, 1):
            s = s.cut(cq.Workplane("XY").center(sx * 19.5, sy * BRACKET_SCREW_Y).circle(1.4).extrude(STRAP_T))
    for y in (PLATE_SCREWS / 2, -PLATE_SCREWS / 2):   # plate screws thread into these (#6-32 pilot)
        s = s.cut(cq.Workplane("XY").center(0, y).circle(1.4).extrude(STRAP_T))
    return s.translate((x, 0, 0))


def cover_glass(x):
    """The screen gang's face: 2 mm smoked (dark tint) acrylic, laser-cut to the
    Decora opening, flush with the knob faces. Nothing to paint: the display's
    own black border disappears behind the tint, so it reads as one black face.
    An optically clear adhesive sheet bonds it to the display's touch glass (no
    air gap, so touch works through it), applied like a screen protector."""
    return (cq.Workplane("XY").workplane(offset=LCD_Z1).rect(FACE_W, FACE_H)
            .extrude(COVER_T).edges("|Z").fillet(1.0).translate((x, 0, 0)))


def knob_face(x):
    """Face for a knob gang: fills the opening. A pocket from behind takes the encoder's body
    (and keeps it from turning); a 1.5 mm skin is left in front, with a hole for the M7 bushing,
    so the nut and washer clamp it."""
    f = (cq.Workplane("XY").workplane(offset=FACE_Z0).rect(FACE_W, FACE_H)
         .extrude(FACE_Z1 - FACE_Z0).edges("|Z").fillet(1.0))
    f = f.cut(cq.Workplane("XY").workplane(offset=FACE_Z0).rect(ENC_BODY[0] + 0.4, ENC_BODY[1] + 0.4)
              .extrude(ENC_MOUNT_Z - FACE_Z0))
    f = f.cut(cq.Workplane("XY").workplane(offset=FACE_Z0).circle(ENC_BUSHING_D / 2 + 0.2).extrude(10))
    return f.translate((x, 0, 0))


def bracket(gangs):
    """One flat 3 mm bracket across the panel, inside the box's opening (between its screw
    bosses): two screws into each strap; windows for the encoders; a slot for the display's
    ribbon; four tapped holes for the expansion board's standoffs. Laser-cut, milled or printed."""
    w = gangs * GANG - 6
    b = cq.Workplane("XY").workplane(offset=-BRACKET_T).rect(w, BRACKET_H).extrude(BRACKET_T).edges("|Z").fillet(2)
    for i in range(gangs):
        gx = gang_x(i, gangs)
        for sx in (-1, 1):
            for sy in (-1, 1):
                b = b.cut(cq.Workplane("XY").workplane(offset=-BRACKET_T).center(gx + sx * 19.5, sy * BRACKET_SCREW_Y)
                          .circle(INSERT_D / 2).extrude(BRACKET_T))         # a heat-set insert: the strap's screw
        if i < gangs - 1:                                                  # a knob: its encoder and pins
            b = b.cut(cq.Workplane("XY").workplane(offset=-BRACKET_T).center(gx, 0).rect(16, 18).extrude(BRACKET_T))
        else:                                                              # the screen: its ribbon
            b = b.cut(cq.Workplane("XY").workplane(offset=-BRACKET_T).center(gx + ribbon_dx(gx, CARRIER_X[gangs]), RIBBON_IN_Y)
                      .rect(FPC_W + 2, 3.5).extrude(BRACKET_T))
    for sx in (-1, 1):
        for sy in (-1, 1):
            b = b.cut(cq.Workplane("XY").workplane(offset=-BRACKET_T).center(CARRIER_X[gangs] + sx * CARRIER_HOLE[0], sy * CARRIER_HOLE[1])
                      .circle(INSERT_D / 2).extrude(BRACKET_T))             # a heat-set insert: the standoff threads in
    return b


def inserts(gangs):
    """The bracket's brass heat-set inserts (M2.5, 3.6 across x 3): two per strap screw pair's side,
    and four for the standoffs."""
    pts = [(gang_x(i, gangs) + sx * 19.5, sy * BRACKET_SCREW_Y) for i in range(gangs) for sx in (-1, 1) for sy in (-1, 1)]
    pts += [(CARRIER_X[gangs] + sx * CARRIER_HOLE[0], sy * CARRIER_HOLE[1]) for sx in (-1, 1) for sy in (-1, 1)]
    p = None
    for (px, py) in pts:
        q = (cq.Workplane("XY").workplane(offset=-BRACKET_T).center(px, py).circle(INSERT_D / 2).circle(1.1)
             .extrude(INSERT_L))
        p = q if p is None else p.union(q)
    return p


def backlight(x, cx=0.0):
    """The display's backlight driver: a small constant-current LED board (APPROX) on 3 mm foam tape
    on the bracket's back, beside the adapter."""
    z1 = -BRACKET_T - ADAPTER_TAPE
    b = cq.Workplane("XY").workplane(offset=z1 - PCB_T).center(0, BACKLIGHT_Y).rect(*BACKLIGHT).extrude(PCB_T)
    b = b.union(cq.Workplane("XY").workplane(offset=z1 - PCB_T - 1.2).center(-4, BACKLIGHT_Y).rect(4, 4).extrude(1.2))   # the driver chip
    return b.translate((x + adapter_dx(x, cx), 0, 0))


def foam_pads(x):
    """Four pads of 1 mm foam tape between the bracket and the display's back (drawn
    squeezed to the gap); they press the display forward and take up tolerances."""
    p = None
    for sx in (-1, 1):
        for sy in (-1, 1):
            q = (cq.Workplane("XY").center(sx * (LCD_W / 2 - 3), LCD_Y + (26 if sy > 0 else -15))   # clear of the ribbon
                 .rect(4, 10).extrude(LCD_Z0))
            p = q if p is None else p.union(q)
    return p.translate((x, 0, 0))


def standoffs(cx):
    """Four M2.5 x 16 mm male-female standoffs (Harwin R25-3001602: 5 across flats): the male
    end threads into the bracket, the expansion board screws onto the female end."""
    p = None
    for sx in (-1, 1):
        for sy in (-1, 1):
            hx, cy = cx + sx * CARRIER_HOLE[0], sy * CARRIER_HOLE[1]
            q = cq.Workplane("XY").workplane(offset=CARRIER_Z1).center(hx, cy).polygon(6, 5.0 / 0.866).extrude(16.0)
            q = q.union(cq.Workplane("XY").workplane(offset=-BRACKET_T).center(hx, cy).circle(1.2).extrude(BRACKET_T))
            p = q if p is None else p.union(q)
    return p


# ---- Fasteners (bought): each a group of the same screw, with how many ------------
def screws(points, head_d, head_h, shank_d, length, toward=-1):
    """Screws with their heads at the given (x, y, z) points (head face against the part) and the
    shank going toward -Z (into the wall) or +Z. A rounded head and a plain shank."""
    s = None
    for (x, y, z) in points:
        head = cq.Workplane("XY").workplane(offset=z if toward < 0 else z - head_h).center(x, y).circle(head_d / 2).extrude(head_h)
        head = head.edges(">Z" if toward < 0 else "<Z").fillet(head_h * 0.45)
        shank = (cq.Workplane("XY").workplane(offset=z - length if toward < 0 else z).center(x, y)
                 .circle(shank_d / 2).extrude(length))
        one = head.union(shank)
        s = one if s is None else s.union(one)
    return s


def nut_and_washer(x):
    """The encoder's M7 nut (10 across flats x 2) and washer (12 / 7.1 x 0.5) on the face's front."""
    washer = cq.Workplane("XY").workplane(offset=FACE_Z1).center(x, 0).circle(6.0).circle(3.55).extrude(0.5)
    nut = cq.Workplane("XY").workplane(offset=FACE_Z1 + 0.5).center(x, 0).polygon(6, 10.0 / 0.866).circle(3.5).extrude(2.0)
    return washer.union(nut)


# ---- Stand-ins for bought parts ---------------------------------------------

def display(x):
    """The 2.9" display: the TFT with its touch glass bonded on (one block, black)."""
    return (cq.Workplane("XY").workplane(offset=LCD_Z0).center(0, LCD_Y).rect(LCD_W, LCD_H)
            .extrude(LCD_T).edges("|Z").fillet(0.5).translate((x, 0, 0)))


def ribbon(x, cx=0.0):
    """The display's 40-pin ribbon: out of its bottom, folded back under the display, up to
    where the box opens, back through the bracket's slot and round the adapter's lower edge into
    its connector on the back."""
    t, y0 = 0.3, LCD_Y - LCD_H / 2
    zf, zb = LCD_Z0 + 0.3, 0.3                               # the exit, and the run under the display
    za = -BRACKET_T - 0.6                                    # just behind the bracket, in front of the adapter
    yb = y0 - 1.2                                            # the fold
    seg = lambda cx, cy, w, h, z, d: cq.Workplane("XY").workplane(offset=z).center(cx, cy).rect(w, h).extrude(d)
    r = seg(0, (y0 + yb) / 2, FPC_W, y0 - yb, zf, t)                          # out of the display
    r = r.union(seg(0, yb, FPC_W, t, zb, zf + t - zb))                        # the fold
    rx, dx = ribbon_dx(x, cx), adapter_dx(x, cx)            # it angles over toward the adapter
    r = r.union(seg(rx / 2, (yb + RIBBON_IN_Y) / 2, FPC_W + abs(rx), RIBBON_IN_Y - yb, zb, t))   # under the display
    r = r.union(seg(rx, RIBBON_IN_Y, FPC_W, t, za, zb + t - za))                 # back through the bracket
    conn_y = ADAPTER_Y + ADAPTER[1] / 2 - 4
    r = r.union(seg((rx + dx) / 2, (RIBBON_IN_Y + conn_y) / 2, FPC_W + abs(dx - rx), conn_y - RIBBON_IN_Y, za, t))   # to the connector
    return r.translate((x, 0, 0))


def adapter(x, cx=0.0):
    """The FPC adapter: a small board with the 40-pin 0.5 mm connector and a 2.54 mm pin row,
    on 3 mm foam tape on the bracket's back, its connector facing the bracket (APPROX)."""
    z1 = -BRACKET_T - ADAPTER_TAPE
    a = cq.Workplane("XY").workplane(offset=z1 - PCB_T).center(0, ADAPTER_Y).rect(*ADAPTER).extrude(PCB_T)
    a = a.union(cq.Workplane("XY").workplane(offset=z1).center(0, ADAPTER_Y + ADAPTER[1] / 2 - 4)
                .rect(FPC_W + 3, 4).extrude(2.0))                            # the connector, on the front, near the top
    for i in range(8):                                                    # a right-angle pin row, out of the bottom edge
        a = a.union(cq.Workplane("XY").workplane(offset=z1 - PCB_T / 2 - 0.32)
                    .center((i - 3.5) * 2.54, ADAPTER_Y - ADAPTER[1] / 2 - 3).rect(0.64, 6.0).extrude(0.64))
    return a.translate((x + adapter_dx(x, cx), 0, 0))


def adapter_pin(i, x, cx=0.0):
    return (x + adapter_dx(x, cx) + (i - 3.5) * 2.54, ADAPTER_Y - ADAPTER[1] / 2 - 6, -BRACKET_T - ADAPTER_TAPE - PCB_T / 2)


def carrier(cx):
    """The 44-pin screw-terminal expansion board (about 80 x 58, APPROX): the DevKitC's two
    female headers in the middle, terminal blocks along the long edges, 3 mm corner holes."""
    c = (cq.Workplane("XY").workplane(offset=CARRIER_Z1 - PCB_T).rect(CARRIER_W, CARRIER_H).extrude(PCB_T)
         .edges("|Z").fillet(1.5))
    for sx in (-1, 1):
        for sy in (-1, 1):
            c = c.cut(cq.Workplane("XY").workplane(offset=CARRIER_Z1 - PCB_T).center(sx * CARRIER_HOLE[0], sy * CARRIER_HOLE[1])
                      .circle(1.5).extrude(PCB_T))
    for sy in (-1, 1):
        c = c.union(cq.Workplane("XY").workplane(offset=CARRIER_Z1).center(0, sy * 22.86 / 2).rect(56.0, 2.5).extrude(SOCKET_H))
        c = c.union(cq.Workplane("XY").workplane(offset=CARRIER_Z1).center(0, sy * TERM_Y).rect(66.0, 7.0).extrude(7.0))
    return c.translate((cx, 0, 0))


def term(k, row, cx):
    """Where the k-th screw terminal (of a row, -1 bottom / +1 top) takes its wire."""
    return (cx + (k - 8.5) * TERM_PITCH, row * TERM_Y, CARRIER_Z1 + 7.0)


def devkit(cx):
    """Espressif ESP32-S3-DevKitC-1 (its DXF): 62.74 x 25.40, along the expansion board; the
    WROOM-1 module at one end (its antenna past the edge), two Micro-USB ports at the other."""
    d = cq.Workplane("XY").workplane(offset=DEV_Z0).rect(DEV_L, DEV_W).extrude(PCB_T).edges("|Z").fillet(0.5)
    d = d.union(cq.Workplane("XY").workplane(offset=DEV_Z0 + PCB_T).center(DEV_L / 2 - 25.5 / 2 + 6.3, 0)
                .rect(25.5, 18.0).extrude(3.1))                               # the module and its antenna
    for uy in (6.0 - DEV_W / 2, 19.4 - DEV_W / 2):                          # two Micro-USB
        d = d.union(cq.Workplane("XY").workplane(offset=DEV_Z0 + PCB_T).center(-DEV_L / 2 + 2.5, uy)
                    .rect(5.0, 7.5).extrude(2.6))
    return d.translate((cx, 0, 0))


def wire(points, r=0.45):
    """A wire through the given points: a swept circle."""
    path = cq.Workplane("XY").spline(points, includeCurrent=False)
    return cq.Workplane(cq.Plane(origin=points[0], xDir=(1, 0, 0), normal=(0, 0, -1))).circle(r).sweep(path)


def enc_pin(k, x):
    """Where an encoder's k-th pin ends, behind it (in panel coordinates)."""
    px, py = ENC_PINS[k]
    return (x + px, py, ENC_MOUNT_Z - ENC_BODY[2] - 3.7)


def harness(knob_x, first_term, row, cx):
    """One knob's five jumper wires, from its encoder's pins to five screw terminals, round the
    DevKitC (out past its edge, then down to the terminals)."""
    h = None
    for k in range(5):
        a, b = enc_pin(k, knob_x), term(first_term + k, row, cx)
        pts = [a, (a[0], a[1] + row * 4, -4.4), (a[0], row * 15.5, -4.4),
               ((a[0] + b[0]) / 2, row * 21, -7.0), (b[0], b[1] - row * 2, b[2] + 2.0), b]
        w = wire(pts)
        h = w if h is None else h.union(w)
    return h


def display_wires(x, cx):
    """Eight of the display's jumper wires (the ribbon's RGB, SPI and backlight lines go through the
    adapter; drawn as eight), from the adapter's pin row to the bottom row of terminals."""
    h = None
    for i in range(8):
        a, b = adapter_pin(i, x, cx), term(10 + i, -1, cx)                      # the terminals nearest the screen
        pts = [a, (a[0], a[1] - 0.8, a[2] - 2.0), (a[0] - 1.0, -31.0, -9.0), ((a[0] + b[0]) / 2, -30.5, -11.0),
               (b[0] + 1.0, -29.0, -11.5), (b[0], b[1] - 2.5, b[2] + 1.5), b]
        w = wire(pts, 0.4)
        h = w if h is None else h.union(w)
    return h


def usb_cable(cx):
    """A right-angle Micro-USB cable into the DevKitC's end port, turning back into the box."""
    ux, uy, uz = -DEV_L / 2 + 2.5, 6.0 - DEV_W / 2, DEV_Z0 + PCB_T + 1.3
    plug = cq.Workplane("XY").workplane(offset=uz - 3.5).center(ux - 4.0, uy).rect(8.0, 10.0).extrude(7.0).edges("|Z").fillet(1.5)
    edge = -CARRIER_W / 2 - 3.0                              # out past the expansion board's edge, then back
    run = cq.Workplane("YZ", origin=(ux - 8.0, uy, uz)).circle(2.0).extrude(edge - (ux - 8.0))
    down = cq.Workplane("XY").workplane(offset=-BOX_D + BOX_WALL + 4).center(edge, uy).circle(2.0).extrude(uz + BOX_D - BOX_WALL - 4)
    return plug.union(run).union(down).translate((cx, 0, 0))


def encoder(x):
    """Bourns PEC11R-4215F (its datasheet): body, M7 bushing, D shaft, five rear-facing pins."""
    bw, bh, bd = ENC_BODY
    z = ENC_MOUNT_Z
    body = cq.Workplane("XY").workplane(offset=z - bd).rect(bw, bh).extrude(bd)
    bushing = cq.Workplane("XY").workplane(offset=z).circle(ENC_BUSHING_D / 2).extrude(ENC_BUSHING_L)
    shaft = cq.Workplane("XY").workplane(offset=z + ENC_BUSHING_L).circle(ENC_SHAFT_D / 2).extrude(ENC_SHAFT_L - ENC_BUSHING_L)
    shaft = shaft.cut(cq.Workplane("XY").workplane(offset=z + ENC_SHAFT_L - 7)
                      .center(ENC_SHAFT_D / 2 - (ENC_SHAFT_D - ENC_FLAT) / 2, 0).rect(ENC_SHAFT_D - ENC_FLAT, ENC_SHAFT_D).extrude(7))
    e = body.union(bushing).union(shaft)
    for px, py in ENC_PINS:
        e = e.union(cq.Workplane("XY").workplane(offset=z - bd - 3.7).center(px, py).rect(0.8, 0.3).extrude(3.7))
    return e.translate((x, 0, 0))


def knob(x):
    """Kilo OEDNI-90 (Kilo's drawing): 23.4 across x 15.9 tall, knurled, a nut recess
    underneath, a 6 mm bore."""
    k = cq.Workplane("XY").workplane(offset=KNOB_Z).circle(KNOB_D / 2).extrude(KNOB_L).edges(">Z").fillet(0.8)
    for i in range(60):                                                   # the knurl
        a = i * 6.0
        k = k.cut(cq.Workplane("XY").workplane(offset=KNOB_Z + 1.5).transformed(rotate=(0, 0, a))
                  .center(KNOB_D / 2, 0).rect(0.7, 0.5).extrude(KNOB_L - 3.0))
    k = k.cut(cq.Workplane("XY").workplane(offset=KNOB_Z).circle(KNOB_RECESS[0] / 2).extrude(KNOB_RECESS[1]))
    k = k.cut(cq.Workplane("XY").workplane(offset=KNOB_Z).circle(3.0).extrude(13.0))
    return k.translate((x, 0, 0))


def wall_plate(gangs):
    w = PLATE_W[gangs]
    p = cq.Workplane("XY").rect(w, PLATE_H).extrude(PLATE_D).edges("|Z").fillet(2.0)
    p = p.cut(cq.Workplane("XY").rect(w - 2 * 1.6, PLATE_H - 2 * 1.6).extrude(PLATE_D - PLATE_SKIN))
    for i in range(gangs):
        p = p.cut(cq.Workplane("XY").center(gang_x(i, gangs), 0).rect(OPENING_W, OPENING_H).extrude(PLATE_D))
    return p


def electrical_box(gangs):
    """Carlon B225R (its drawing): the body behind the wall, and per gang the two screw bosses
    at its top and bottom edges, 83.4 apart. Wider boxes: a gang pitch per gang (APPROX)."""
    w = BOX_W + (gangs - 2) * GANG
    b = cq.Workplane("XY").workplane(offset=-BOX_D).rect(w, BOX_H).extrude(BOX_D)
    b = b.cut(cq.Workplane("XY").workplane(offset=-BOX_D + BOX_WALL).rect(w - 2 * BOX_WALL, BOX_H - 2 * BOX_WALL)
              .extrude(BOX_D))
    for i in range(gangs):
        for sy in (-1, 1):
            boss = (cq.Workplane("XY").workplane(offset=-12.0).center(gang_x(i, gangs), sy * BOX_SCREWS / 2)
                    .rect(9.0, 10.0).extrude(12.0))
            boss = boss.cut(cq.Workplane("XY").workplane(offset=-12.0).center(gang_x(i, gangs), sy * BOX_SCREWS / 2)
                            .circle(1.4).extrude(12.0))
            b = b.union(boss)
    return b


# ---- Assembly ---------------------------------------------------------------

SILVER = "#b9bdc2"      # the wall plate and the knob faces
STEEL = "#8c9096"       # screws, nuts, standoffs
GRAY = "#7d828a"        # the knobs
BLACK = "#141516"       # the screen's made parts, to match the display


def assembly(knobs=1):
    """Every part of a panel with `knobs` knobs and one screen, in place.
    Each entry: (file name, shape, colour, explode distance along Z, made?, label[, part of[, how many[, how it's made]]]).
    "part of" marks a piece of a bought part drawn on its own (the display's ribbon)."""
    gangs = knobs + 1
    cx = CARRIER_X[gangs]
    parts = [("box", electrical_box(gangs), "#9aa0a6", -80, False, f"Electrical box, {gangs}-gang old-work (Carlon B225R or similar)"),
             ("plate", wall_plate(gangs), SILVER, 70, False, f"Decora wall plate, {gangs}-gang (Leviton 80409 or any brand)")]
    for i in range(knobs):
        x = gang_x(i, gangs)
        n = i + 1
        row, first = 1, 1 + 5 * i                  # the knobs on the top row of terminals, the display the bottom
        parts += [
            (f"knob{n}-strap", strap(x, ("encoder",)), "#30343a", 0, True, f"Knob {n}: strap", None, 1, "laser-cut Delrin, or printed"),
            (f"knob{n}-encoder", encoder(x), "#b08d57", -12, False, f"Knob {n}: rotary encoder, Bourns PEC11R-4215F-S0024"),
            (f"knob{n}-face", knob_face(x), SILVER, 22, True, f"Knob {n}: face", None, 1, "CNC-milled aluminium, or printed"),
            (f"knob{n}-knob", knob(x), GRAY, 92, False, f"Knob {n}: knob, Kilo OEDNI-90 (knurled, 6 mm)"),
            (f"knob{n}-wires", harness(x, first, row, cx), "#c2402f", -40, False, f"Knob {n}: jumper wires (female-to-male), encoder to terminals", None, 5),
            (f"knob{n}-boxscrews", screws([(x, y, STRAP_T) for y in (BOX_SCREWS / 2, -BOX_SCREWS / 2)], 7.37, 2.2, 3.5, 25.4),
             STEEL, 8, False, f'Knob {n}: #6-32 × 1" screws, strap to box', None, 2),
            (f"knob{n}-nut", nut_and_washer(x), STEEL, 60, False, f"Knob {n}: M7 nut and washer (with the encoder)"),
        ]
    x = gang_x(gangs - 1, gangs)
    parts += [
        ("screen-strap", strap(x, ("rect", LCD_W + 0.6, LCD_H + 0.6, LCD_Y)), BLACK, 0, True, "Screen: strap", None, 1, "laser-cut Delrin, or printed"),
        ("screen-pads", foam_pads(x), "#3a3d42", -18, False, "Screen: 1 mm foam tape pads", None, 4),
        ("screen-display", display(x), "#050505", 10, False, "Screen: Newhaven 2.9\" touch display (NHD-2.9-376960AF-ASXP-CTP)"),
        ("screen-ribbon", ribbon(x, cx), "#c8962e", -20, False, "Screen: the display's ribbon", "screen-display"),
        ("screen-glass", cover_glass(x), "#0a0a0b", 30, True, "Screen: smoked acrylic cover, cut to the opening", None, 1, "laser-cut acrylic"),
        ("screen-adapter", adapter(x, cx), "#1f4f8f", -34, False, "Screen: 40-pin 0.5 mm FPC to 2.54 mm adapter board"),
        ("screen-wires", display_wires(x, cx), "#3d7bd9", -42, False, "Screen: jumper wires (female-to-male), adapter to expansion board", None, 20),
        ("screen-backlight", backlight(x, cx), "#7a3fa0", -36, False, "Screen: backlight driver, constant-current LED (6 V, 100 mA)"),
        ("bracket", bracket(gangs), BLACK, -30, True, "Bracket (across the panel)", None, 1, "laser-cut Delrin, or printed"),
        ("inserts", inserts(gangs), "#c9a227", -26, False, "M2.5 brass heat-set inserts, in the bracket", None, 4 * gangs + 4),
        ("bracketscrews", screws([(gang_x(i, gangs) + sx * 19.5, sy * BRACKET_SCREW_Y, STRAP_T) for i in range(gangs) for sx in (-1, 1) for sy in (-1, 1)],
                                 5.0, 2.0, 2.5, 6.0),
         STEEL, 4, False, "M2.5 × 6 mm screws, straps to bracket (from the front, under the plate)", None, 4 * gangs),
        ("standoffs", standoffs(cx), "#a8acb2", -44, False, "M2.5 × 16 mm male-female standoffs (Keystone or RAF, US-made)", None, 4),
        ("carrier", carrier(cx), "#2f6b3a", -52, False, "44-pin screw-terminal expansion board for the DevKitC-1 (about 80 × 58 mm)"),
        ("carrierscrews", screws([(cx + sx * CARRIER_HOLE[0], sy * CARRIER_HOLE[1], CARRIER_Z1 - PCB_T) for sx in (-1, 1) for sy in (-1, 1)],
                                 5.0, 2.0, 2.5, 5.0, toward=1),
         STEEL, -58, False, "M2.5 × 5 mm screws, expansion board to standoffs", None, 4),
        ("devkit", devkit(cx), "#1a1c20", -48, False, "Espressif ESP32-S3-DevKitC-1-N16R8"),
        ("cable", usb_cable(cx), "#2b2d31", -64, False, "Right-angle Micro-USB cable"),
    ]
    # the wall plate's screws, two per gang, into each strap (#6-32 oval head, usually with the plate)
    parts += [("platescrews", screws([(gang_x(i, gangs), y, PLATE_D) for i in range(gangs) for y in (PLATE_SCREWS / 2, -PLATE_SCREWS / 2)],
                                     6.65, 1.4, 3.5, 9.5),
               STEEL, 76, False, 'Wall plate screws, #6-32 × 3/8" (usually with the plate)', None, 2 * gangs)]
    return parts


def main():
    (OUT / "print").mkdir(parents=True, exist_ok=True)
    manifest, written = {}, set()
    for knobs in (1, 2, 3):
        entries = []
        for name, shape, colour, explode, printed, label, *more in assembly(knobs):
            of = [more[0]] if more and more[0] else []
            qty = more[1] if len(more) > 1 else 1
            process = more[2] if len(more) > 2 else None
            file = f"{knobs}k-{name}.stl"
            written.add(file)
            # thin wires and cables at a coarse mesh: fine detail there only makes huge files
            coarse = name.endswith(("wires", "cable"))
            small = name.endswith(("screws", "nut", "standoffs"))   # small round parts: a medium mesh is plenty
            cq.exporters.export(shape, str(OUT / file), tolerance=0.3 if coarse else 0.1 if small else 0.05,
                                angularTolerance=0.8 if coarse else 0.5 if small else 0.1)
            entries.append({"file": file, "name": name, "label": label, "color": colour,
                            "explode": explode, "made": printed, **({"process": process} if process else {}),
                            **({"part_of": of[0]} if of else {}), **({"qty": qty} if qty > 1 else {})})
            # Made parts: their files, once each (the bracket's width follows the gang count)
            if printed and (knobs == 1 or name.startswith("knob") or name == "bracket"):
                if name == "bracket":
                    stem = f"bracket-{knobs + 1}-gang"
                else:
                    base = name.split("-", 1)[1] if name.startswith(("knob", "screen")) else name
                    stem = f"{'screen' if name.startswith('screen') else 'knob'}-{base}"
                written.add(f"print/{stem}")
                moved = shape.translate((-shape.val().Center().x, 0, 0))
                cq.exporters.export(moved, str(OUT / "print" / f"{stem}.stl"), tolerance=0.02, angularTolerance=0.05)
                cq.exporters.export(moved, str(OUT / "print" / f"{stem}.step"))
                bb = shape.val().BoundingBox()                # its profile, through the middle of its thickness
                mid = shape.val().translate(cq.Vector(-shape.val().Center().x, 0, -(bb.zmin + bb.zmax) / 2))
                cq.exporters.export(cq.Workplane("XY").add(mid).section(), str(OUT / "print" / f"{stem}.dxf"))
        manifest[str(knobs)] = {"plate_width": PLATE_W[knobs + 1], "parts": entries}
        print(f"{knobs} knob(s): {len(entries)} parts")
    (OUT / "parts.json").write_text(json.dumps(manifest, indent=2) + "\n")
    # files from parts that no longer exist
    for f in OUT.glob("*.stl"):
        if f.name not in written:
            f.unlink()
    for f in (OUT / "print").iterdir():
        if f"print/{f.stem}" not in written:
            f.unlink()
    print(f"wrote {OUT}")


if __name__ == "__main__":
    main()
