# HAT board

Six-layer Raspberry Pi 5 HAT with four ES8388 codecs, four-lane capture, stereo playback, clock generation, I2C mux, HAT EEPROM, headphone output, fixed line output, 16 analog controller inputs, and a six-GPIO passive footswitch breakout. In1 and In4 are uninterrupted ground planes; In2 and In3 carry secondary routing between them.
`HAT.zen` is the electrical source of truth; the reviewed and fully routed
KiCad board is `layout/layout.kicad_pcb` on the official 65 mm × 56 mm
through-hole-header HAT outline.

R4 puts the right-angle headphone (J4) and line-out (J6) PJ-313D-6A jacks
(LCSC C95463) on the short edge opposite the Pi USB/Ethernet connectors. Both
use the standard TRS assignment: tip left, ring right, sleeve ground. Adjacent
DNP 1×3 solder-hole breakouts J5 and J7 expose `L/R/GND` for custom-wired
sockets. J1 is the top-side Ckmtw B-2100S20P-B110 6 mm
2×10 male header for the direct AFE stack. J2 uses the same stocked 2×10
header for the controls: pins 1–2 are filtered 3V3, pins 3–18
are controls 1–16, and pins 19–20 are GND. J3 is an underside 1×8 footprint-only
landing at the lower edge and is DNP in every assembly variant: pin 1 is 3V3,
pins 2–7 are GPIO5, GPIO6, GPIO12, GPIO13, GPIO16, and GPIO17 through 1 kOhm,
and pin 8 is GND. U6/U7 are ADS7830 ADCs at 0x48
and 0x49; four capacitor arrays provide an independent 100 nF filter per input.
J8 is the bottom-side ZHOURI 2.54-2*20 8.5 mm Raspberry Pi socket.

R4 reassigns even pins 2–16 of J1 to `ALT_CH1`–`ALT_CH8`. Each alternate signal
is AC-coupled and filtered into the corresponding ES8388 `LIN2` or `RIN2` pin;
software selects it in place of the normal buffered pickup on `LIN1`/`RIN1`.
An R4 HAT must be used only with an R4 AFE.

```sh
pcb build --locked boards/HAT
python3 tools/place_hat.py
python3 tools/prepare_hat_route.py
# Route the exported DSN with Freerouting and import the session.
python3 tools/import_freerouting_session.py \
  boards/HAT/layout/layout.kicad_pcb boards/HAT/layout/hat_noise_routed.ses
python3 tools/finish_hat.py
python3 tools/complete_hat_noise_route.py
kicad-cli pcb drc --exit-code-violations boards/HAT/layout/layout.kicad_pcb
```

For an orderable release, run `python3 tools/export_manufacturing.py` at the
repository root. The checked Gerber/drill ZIP, JLCPCB BOM/CPL, master BOM,
drawings, DRC report, IPC data, STEP model, and matching EEPROM bundle are
under `manufacturing/release/R4/HAT/` and `manufacturing/release/R4/eeprom/`.
