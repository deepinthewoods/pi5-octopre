#!/usr/bin/env python3
"""Place the single-board R4 AFE + HAT prototype for a Hammond 1590XX.

The script starts from the generated, unrouted integrated board and reuses the
verified local geometry of the cost AFE and HAT layouts.  The AFE is rotated
through 90 degrees into the west side of the enclosure and the HAT is moved
into the north-east side.  A handful of enclosure and Pi mechanical items are
then placed explicitly.  Every fitted component is on the front side so the
prototype can be assembled from one side.
"""

from pathlib import Path
from itertools import combinations
import pcbnew


ROOT = Path(__file__).resolve().parents[1]
BOARD_PATH = ROOT / "boards" / "INTEGRATED_2L" / "layout" / "layout.kicad_pcb"
HAT_PATH = ROOT / "boards" / "HAT_4L" / "layout" / "layout.kicad_pcb"
AFE_PATH = ROOT / "boards" / "AFE_2L" / "layout" / "layout.kicad_pcb"

board = pcbnew.LoadBoard(str(BOARD_PATH))
hat = pcbnew.LoadBoard(str(HAT_PATH))
afe = pcbnew.LoadBoard(str(AFE_PATH))
if None in (board, hat, afe):
    raise RuntimeError("failed to load one or more source boards")

board.SetCopperLayerCount(2)


def mm(x, y):
    return pcbnew.VECTOR2I_MM(x, y)


def fields(fp):
    return {str(field.GetName()): str(field.GetText()) for field in fp.GetFields()}


def path_map(source):
    return {fields(fp).get("Path", fp.GetReference()): fp
            for fp in source.GetFootprints()}


integrated_paths = path_map(board)
hat_paths = path_map(hat)
afe_paths = path_map(afe)
placed = set()


def put_front(fp, x, y, rotation):
    """Move a footprint and ensure all assembly is on F.Cu."""
    fp.SetPosition(mm(x, y))
    if fp.IsFlipped():
        fp.Flip(fp.GetPosition(), False)
    fp.SetOrientationDegrees(rotation % 360)
    fp.Reference().SetLayer(pcbnew.F_Fab)
    fp.Reference().SetVisible(True)


def place_path(path, x, y, rotation=0):
    fp = integrated_paths.get(path)
    if fp is None:
        raise RuntimeError(f"missing integrated footprint path {path}")
    put_front(fp, x, y, rotation)
    placed.add(path)
    return fp


def source_pose(fp):
    p = fp.GetPosition()
    return p.x / 1e6, p.y / 1e6, fp.GetOrientationDegrees()


def hat_transform(x, y, rotation):
    # Original HAT x=100..165, y=44..100 -> enclosure north-east island.
    return x + 60.0, y + 59.5, rotation


def afe_transform(x, y, rotation):
    # Screen-coordinate clockwise 90-degree rotation about (100, 44).
    # Original AFE x=100..185, y=44..100 -> west island x=100..156,
    # y=111..196.  The former stack edge faces the HAT.
    return 156.0 - (y - 44.0), 111.0 + (x - 100.0), rotation - 90.0


# Generated layouts can carry auto-placement coordinates, but must not carry
# routing or board-local artwork into this deterministic placement stage.
if board.Tracks():
    raise RuntimeError("place_integrated_2l.py requires a fresh unrouted layout")
for zone in list(board.Zones()):
    board.Delete(zone)
for drawing in list(board.GetDrawings()):
    if drawing.GetLayer() in (
        pcbnew.Edge_Cuts, pcbnew.F_SilkS, pcbnew.B_SilkS,
        pcbnew.Dwgs_User, pcbnew.Cmts_User,
    ):
        board.Delete(drawing)


# Reuse every surviving HAT position by source Path.
for path, fp in hat_paths.items():
    if path == "J_AFE" or path not in integrated_paths:
        continue
    place_path(path, *hat_transform(*source_pose(fp)))

# Reuse every surviving AFE position; integrated AFE paths have an AFE_
# prefix so duplicate local instance names remain unambiguous.
for path, fp in afe_paths.items():
    integrated_path = f"AFE_{path}"
    if integrated_path not in integrated_paths:
        continue
    place_path(integrated_path, *afe_transform(*source_pose(fp)))


# Raspberry Pi 5 official mounting pattern.  The Pi board spans x=139..224,
# y=149.5..205.5.  Its USB-C connector reaches the south enclosure wall and
# the USB/Ethernet bank faces east, clear of the south-east screw boss.
place_path("J_PI", 147.37, 154.27, 90)
for path, x, y in (
    ("H1.MH", 142.5, 153.0),
    ("H2.MH", 200.5, 153.0),
    ("H3.MH", 142.5, 202.0),
    ("H4.MH", 200.5, 202.0),
):
    place_path(path, x, y)


# South-wall microphone hardware.  The sockets have 16 mm centre spacing and
# each MIC/PIP/GND header is directly behind it on the same x axis.  Both are
# west of the Pi outline and therefore remain accessible with the Pi fitted.
place_path("AFE_J_MIC1_SOCKET", 116.0, 196.0, 90)
place_path("AFE_J_MIC2_SOCKET", 132.0, 196.0, 90)
place_path("AFE_J_MIC1", 116.0, 171.5, 0)
place_path("AFE_J_MIC2", 132.0, 171.5, 0)

# Keep both tall line-input headers out of the Pi volume.  The pickup header
# remains beside the quiet AFE input bank and the alternate header sits below
# it, still close to the HAT's alternate-input capacitor bank.
place_path("AFE_J_PICKUPS", 104.0, 132.0, 0)
place_path("AFE_J_ALT_LINE", 130.0, 166.0, 180)
place_path("AFE_J_RJ45_BREAKOUT", 104.0, 160.5, 0)


# Put the two HAT audio jacks on the north wall.  Their breakout headers sit
# immediately behind them, and no tall connector is trapped beneath the Pi.
place_path("J_HEADPHONES", 177.0, 104.0, -90)
place_path("J_HEADPHONES_BREAKOUT", 165.0, 111.0, 90)
place_path("J_LINE_OUT", 195.0, 104.0, -90)
place_path("J_LINE_OUT_BREAKOUT", 205.0, 111.0, 90)

# Move the footswitch socket and its series resistors out of the Pi overlap.
# The controls header remains at the translated east edge.
place_path("J_FOOTSWITCH_BREAKOUT", 159.0, 106.0, -90)
for index, suffix in enumerate((
    "GPIO5", "GPIO6", "GPIO12", "GPIO13", "GPIO16", "GPIO17",
)):
    place_path(f"R_FOOTSW_{suffix}.R", 154.0 + (index % 3) * 3.2,
               112.0 + (index // 3) * 2.6)

# Preserve four source-side placements that otherwise become unnecessarily
# remote when the former underside passives are packed onto F.Cu.  These short
# local links are more important than retaining the original reverse-side
# visual pattern.
critical_fixed = {
    "AFE_CH2.R2_BIAS.R": (143.8, 148.0, 0),
    "CODEC2.C2_RIN2_RF.C": (192.5, 123.0, 90),
    "R_ADC2.R": (187.0, 143.35, 0),
    "R_I2C0_SCL.R": (192.0, 118.5, 0),
}
for path, pose in critical_fixed.items():
    place_path(path, *pose)


def courtyard_box(fp):
    """Return the copper/body AABB used by the deterministic packer.

    Some imported footprints have courtyards whose cached rotation does not
    include their outer pad row after a back-to-front flip.  The physical
    bounding box is conservative and, importantly, contains every pad.
    """
    box = fp.GetBoundingBox(False, False)
    return (
        box.GetX() / 1e6,
        box.GetY() / 1e6,
        box.GetRight() / 1e6,
        box.GetBottom() / 1e6,
    )


def boxes_overlap(a, b, gap=0.20):
    return (
        a[0] < b[2] + gap and a[2] + gap > b[0]
        and a[1] < b[3] + gap and a[3] + gap > b[1]
    )


def point_in_outline(x, y):
    inside = False
    j = len(outline) - 1
    for i, (xi, yi) in enumerate(outline):
        xj, yj = outline[j]
        if ((yi > y) != (yj > y)
                and x < (xj - xi) * (y - yi) / (yj - yi) + xi):
            inside = not inside
        j = i
    return inside


def box_inside_outline(box, margin=0.35):
    return all(point_in_outline(x, y) for x, y in (
        (box[0] - margin, box[1] - margin),
        (box[2] + margin, box[1] - margin),
        (box[2] + margin, box[3] + margin),
        (box[0] - margin, box[3] + margin),
    ))


# Hammond's drawing allows a 126 x 102 mm PCB.  The 10 mm clipped corners
# provide conservative clearance around the four cast lid-screw bosses.
outline = (
    (110.0, 103.5), (216.0, 103.5),
    (226.0, 113.5), (226.0, 195.5),
    (216.0, 205.5), (110.0, 205.5),
    (100.0, 195.5), (100.0, 113.5),
)


def is_hard_fixed(fp):
    """Keep ICs, oscillators, fuses, connectors and mechanics anchored."""
    ref = fp.GetReference()
    path = fields(fp).get("Path", ref)
    if path in critical_fixed:
        return True
    if path in {
        "U_CONTROL_ADC1", "U_CONTROL_ADC2",
        "U_HAT_EEPROM.CAT24C32WI-GT3",
    }:
        return False
    return ref.startswith(("U", "J", "JP", "H"))


def repack_front_passives():
    """Resolve former two-sided overlaps while retaining local placement.

    Original front-side passives are considered first, so their noise-critical
    positions normally win.  Former back-side parts then take the nearest free
    0.5 mm grid point.  This keeps the functional islands recognisable without
    relying on underside assembly.
    """
    hard = [(path, fp, courtyard_box(fp))
            for path, fp in integrated_paths.items() if is_hard_fixed(fp)]
    collisions = []
    for (path_a, fp_a, box_a), (path_b, fp_b, box_b) in combinations(hard, 2):
        if boxes_overlap(box_a, box_b):
            collisions.append(
                f"{path_a} ({fp_a.GetReference()}) / "
                f"{path_b} ({fp_b.GetReference()}) {box_a} / {box_b}"
            )
    if collisions:
        raise RuntimeError("hard-fixed footprint overlap: " + "; ".join(collisions))

    original_back = set()
    for path, fp in hat_paths.items():
        if fp.IsFlipped() and path in integrated_paths:
            original_back.add(path)
    for path, fp in afe_paths.items():
        integrated_path = f"AFE_{path}"
        if fp.IsFlipped() and integrated_path in integrated_paths:
            original_back.add(integrated_path)

    movable = [(path, fp) for path, fp in integrated_paths.items()
               if not is_hard_fixed(fp)]
    # Front-side and larger components retain first choice of their source
    # position.  Former back-side parts fill the nearby remaining space.
    movable.sort(key=lambda item: (
        item[0] in original_back,
        -(courtyard_box(item[1])[2] - courtyard_box(item[1])[0])
        * (courtyard_box(item[1])[3] - courtyard_box(item[1])[1]),
        item[0],
    ))

    occupied = [box for _, _, box in hard]
    moved = 0
    for path, fp in movable:
        origin = fp.GetPosition()
        ox, oy = origin.x / 1e6, origin.y / 1e6
        original_rotation = fp.GetOrientationDegrees()

        # Search in increasing distance.  AFE and HAT parts remain on their
        # own side of the board except for the narrow direct-interface band.
        offsets = [(0.0, 0.0)]
        step = 0.5
        for ring in range(1, 49):
            for dx_i in range(-ring, ring + 1):
                offsets.append((dx_i * step, -ring * step))
                offsets.append((dx_i * step, ring * step))
            for dy_i in range(-ring + 1, ring):
                offsets.append((-ring * step, dy_i * step))
                offsets.append((ring * step, dy_i * step))

        found = None
        for dx, dy in offsets:
            candidate_x, candidate_y = ox + dx, oy + dy
            if path.startswith("AFE_") and candidate_x > 158.5:
                continue
            if not path.startswith("AFE_") and candidate_x < 157.5:
                continue
            for rotation in (original_rotation, original_rotation + 90.0):
                fp.SetPosition(mm(candidate_x, candidate_y))
                fp.SetOrientationDegrees(rotation % 360)
                candidate = courtyard_box(fp)
                if not box_inside_outline(candidate):
                    continue
                if any(boxes_overlap(candidate, other) for other in occupied):
                    continue
                found = (candidate_x, candidate_y, rotation % 360, candidate)
                break
            if found:
                break

        if found is None:
            raise RuntimeError(f"could not pack front-side footprint {path}")
        x, y, rotation, packed_box = found
        fp.SetPosition(mm(x, y))
        fp.SetOrientationDegrees(rotation)
        occupied.append(packed_box)
        if abs(x - ox) > 0.01 or abs(y - oy) > 0.01:
            moved += 1
    return moved


moved_passives = repack_front_passives()


missing = sorted(set(integrated_paths) - placed)
if missing:
    raise RuntimeError("unplaced integrated footprints: " + ", ".join(missing))


def add_line(start, end, layer=pcbnew.Edge_Cuts, width=0.10):
    item = pcbnew.PCB_SHAPE(board)
    item.SetShape(pcbnew.SHAPE_T_SEGMENT)
    item.SetStart(mm(*start))
    item.SetEnd(mm(*end))
    item.SetLayer(layer)
    item.SetWidth(pcbnew.FromMM(width))
    board.Add(item)


def add_rect(x0, y0, x1, y1, layer, width=0.20):
    add_line((x0, y0), (x1, y0), layer, width)
    add_line((x1, y0), (x1, y1), layer, width)
    add_line((x1, y1), (x0, y1), layer, width)
    add_line((x0, y1), (x0, y0), layer, width)


def add_text(text, x, y, size=0.9, rotation=0, justify=None,
             layer=pcbnew.F_SilkS):
    item = pcbnew.PCB_TEXT(board)
    item.SetText(text)
    item.SetPosition(mm(x, y))
    item.SetLayer(layer)
    item.SetTextSize(mm(size, size))
    item.SetTextThickness(pcbnew.FromMM(max(0.15, size * 0.15)))
    item.SetTextAngleDegrees(rotation)
    if justify == "left":
        item.SetHorizJustify(pcbnew.GR_TEXT_H_ALIGN_LEFT)
    board.Add(item)


for start, end in zip(outline, outline[1:] + outline[:1]):
    add_line(start, end)

# Fabrication/mechanical references: Pi plan outline, connector faces, and the
# enclosure's nominal 139 x 115 mm internal wall.  These do not create slots.
add_rect(139.0, 149.5, 224.0, 205.5, pcbnew.Dwgs_User, 0.25)
add_rect(93.5, 93.5, 232.5, 208.5, pcbnew.Cmts_User, 0.20)
add_text("RASPBERRY PI 5 ABOVE", 181.5, 177.5, 1.0,
         layer=pcbnew.Dwgs_User)
add_text("USB-C -> SOUTH WALL", 160.0, 204.0, 0.8,
         layer=pcbnew.Dwgs_User)
add_text("USB / ETHERNET -> EAST WALL", 222.5, 171.0, 0.8, 90,
         layer=pcbnew.Dwgs_User)

add_text("AFE + PI HAT R4 2L PROTOTYPE", 112.0, 106.0, 0.9,
         justify="left")
add_text("1590XX / COMPONENTS THIS SIDE", 112.0, 108.0, 0.8,
         justify="left")
add_text("MIC 1", 116.0, 200.0, 0.8)
add_text("MIC 2", 132.0, 200.0, 0.8)

title = board.GetTitleBlock()
title.SetTitle("Integrated eight-channel AFE + Raspberry Pi 5 HAT prototype")
title.SetRevision("R4-INTEGRATED-2L")
title.SetDate("2026-08-07")
title.SetCompany("Open hardware")
board.GetDesignSettings().SetAuxOrigin(mm(100.0, 103.5))
board.GetDesignSettings().SetGridOrigin(mm(100.0, 103.5))

pcbnew.SaveBoard(str(BOARD_PATH), board)
print(
    f"Placed {len(placed)} front-side footprints in a 1590XX envelope; "
    f"repacked {moved_passives} passives"
)
