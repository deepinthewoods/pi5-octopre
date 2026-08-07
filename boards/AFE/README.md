# AFE board

Four-layer, externally powered eight-channel unity-gain FET-input buffer board.
The R4 outline matches the Raspberry Pi plan size at 85 mm × 56 mm. `AFE.zen` is the electrical source
of truth; the reviewed and fully routed KiCad board is
`layout/layout.kicad_pcb`.

J1 is the underside JXTCONN B254M02-0B20P51-H85C32 8.5 mm 2×10 socket that
mates directly with the matched R4 HAT J1. J11 is an unpopulated 1×8 landing for optional
customer wiring to a separate RJ45 breakout: pin 1 GND, pins 2–7 pickup
channels 1–6, and pin 8 GND. If used, the breakout sits over the AFE and its
RJ45 mouth is flush with the board edge; its ninth shield terminal is unused.

J9 is the compact 2×8, 2.54 mm pickup block: odd pins are pickup channels 1–8
and every adjacent even pin is ground. J2 exposes alternate mono line inputs
1–6 as six signal/ground pairs. J5 and J7 are right-facing PJ-313E-8A CTIA
microphone sockets (LCSC C145815). CTIA sleeve carries microphone signal plus
plug-in power, ring 2 is ground, and the unused tip/ring-1 contacts are isolated.
J4 and J6 are DNP `MIC/PIP/GND` solder-hole breakouts for arbitrary
customer-wired sockets. The two sockets have 14 mm centre spacing, and each
breakout is directly behind and aligned with its corresponding socket axis.
The 3.3 V plug-in power is enabled by default through
normally closed JP1/JP2: cut a jumper to disable its bias and bridge it with
solder to restore it. Two low-capacitance four-channel ESD arrays protect all
eight alternate inputs.

J3 exposes the eight AC-coupled clean channel outputs plus two ground pins. J8
provides the active, polarity-correct mono sum and ground. Even-numbered pins
2–16 of J1 now carry `ALT_CH1`–`ALT_CH8`, so an R4 AFE must not be connected to
an R3 HAT.

The two CTIA sockets sit at the upper-right edge with their openings
projecting to the right. Six DNP zero-ohm links isolate the optional RJ45
landing from the pickup nets unless that breakout is deliberately fitted.
The two compact alternate-input ESD arrays, the optional channel-7 pickup ESD
landing, and four service test pads are on the underside. J1 is also underside
and is hand-soldered after reflow because its socket body must face the HAT below.

```sh
pcb build --locked boards/AFE
python3 tools/place_afe.py
python3 tools/prepare_afe_route.py
# Route the exported DSN with Freerouting and import the session.
python3 tools/import_freerouting_session.py \
  boards/AFE/layout/layout.kicad_pcb boards/AFE/layout/afe_noise_routed.ses
python3 tools/finish_afe.py
kicad-cli pcb drc --exit-code-violations boards/AFE/layout/layout.kicad_pcb
```

For an orderable release, run `python3 tools/export_manufacturing.py` at the
repository root. The checked Gerber/drill ZIP, JLCPCB BOM/CPL, master BOM,
drawings, DRC report, IPC data, and STEP model are under
`manufacturing/release/R4/AFE/`.
