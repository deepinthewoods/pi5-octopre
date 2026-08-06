# HAT board

Four-layer Raspberry Pi 5 HAT with four ES8388 codecs, four-lane capture, stereo playback, clock generation, I2C mux, HAT EEPROM, headphone output, fixed line output, 16 analog controller inputs, and a six-GPIO passive footswitch breakout.
`HAT.zen` is the electrical source of truth; the reviewed and fully routed
KiCad board is `layout/layout.kicad_pcb` on the official 65 mm × 56 mm
through-hole-header HAT outline.

R3 puts the headphone and line jacks on the short edge opposite the Pi
USB/Ethernet connectors. J1 is the top-side Ckmtw B-2100S20P-B110 6 mm
2×10 male header for the direct AFE stack. J2 uses the same stocked 2×10
header for the controls: pins 1–2 are filtered 3V3, pins 3–18
are controls 1–16, and pins 19–20 are GND. J3 is an underside 1×8 footprint-only
landing at the lower edge and is DNP in every assembly variant: pin 1 is 3V3,
pins 2–7 are GPIO5, GPIO6, GPIO12, GPIO13, GPIO16, and GPIO17 through 1 kOhm,
and pin 8 is GND. U6/U7 are ADS7830 ADCs at 0x48
and 0x49; four capacitor arrays provide an independent 100 nF filter per input.
J6 is the bottom-side ZHOURI 2.54-2*20 8.5 mm Raspberry Pi socket.

```sh
pcb build --locked boards/HAT
python3 tools/place_hat.py
python3 tools/add_hat_thermal_vias.py
python3 tools/prepare_hat_route.py
# The R2 maintenance helpers under
# tools/open_hat_*, tools/route_hat_remaining.py, tools/finish_hat_*, and
# tools/stitch_hat_* document the reviewed dense-route corrections.
kicad-cli pcb drc --exit-code-violations boards/HAT/layout/layout.kicad_pcb
```

For an orderable release, run `python3 tools/export_manufacturing.py` at the
repository root. The checked Gerber/drill ZIP, JLCPCB BOM/CPL, master BOM,
drawings, DRC report, IPC data, STEP model, and matching EEPROM bundle are
under `manufacturing/release/R3/HAT/` and `manufacturing/release/R3/eeprom/`.
