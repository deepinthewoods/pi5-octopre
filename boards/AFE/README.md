# AFE board

Two-layer, externally powered eight-channel unity-gain FET-input buffer board.
The R3 outline matches the Raspberry Pi plan size at 85 mm × 56 mm. `AFE.zen` is the electrical source
of truth; the reviewed and fully routed KiCad board is
`layout/layout.kicad_pcb`.

J1 is the underside JXTCONN B254M02-0B20P51-H85C32 8.5 mm 2×10 socket that
mates directly with HAT J1. J13 is an unpopulated 1×8 landing for optional
customer wiring to a separate RJ45 breakout: pin 1 GND, pins 2–7 pickup
channels 1–6, and pin 8 GND. If used, the breakout sits over the AFE and its
RJ45 mouth is flush with the board edge; its ninth shield terminal is unused.

J2 exposes the eight AC-coupled clean channel outputs plus two ground pins. J11
provides the active, polarity-correct mono sum and ground. J3–J10 are the eight
adjacent individual pickup headers.

```sh
pcb build --locked boards/AFE
python3 tools/place_afe.py
python3 tools/prepare_afe_route.py
# Route the exported DSN with Freerouting and import the session.
python3 tools/finish_afe.py
kicad-cli pcb drc --exit-code-violations boards/AFE/layout/layout.kicad_pcb
```

For an orderable release, run `python3 tools/export_manufacturing.py` at the
repository root. The checked Gerber/drill ZIP, JLCPCB BOM/CPL, master BOM,
drawings, DRC report, IPC data, and STEP model are under
`manufacturing/release/R3/AFE/`.
