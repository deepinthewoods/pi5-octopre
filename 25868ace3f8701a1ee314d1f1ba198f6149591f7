# Pi HAT 8x2 Audio R2 - JLCPCB release

This directory is a complete hardware manufacturing handoff. Upload each board's
`fabrication/*_GERBER_DRILL_JLCPCB.zip` separately, then its matching
`assembly/*_BOM_JLCPCB.csv` and `assembly/*_CPL_JLCPCB.csv`.

Do not combine the AFE and HAT into one PCB order. Read both FAB/STACKUP and
ASSEMBLY notes first. Never approve JLC automatic substitutions without electrical review.

## Verified release state

- AFE: DRC 0 violations / 0 unconnected; 95 procured components; 60 JLC SMT placements; BOM/CPL exact match (60 refs).
- HAT: DRC 0 violations / 0 unconnected; 150 procured components; 134 JLC SMT placements; BOM/CPL exact match (134 refs).

## HAT order-critical options

- 4 layers, 1.6 mm, JLC04161H-7628, ENIG, green mask.
- Standard PCBA, two-sided assembly.
- Epoxy-filled and copper-capped via-in-pad; 0.15 mm minimum finished via hole.
- Ask JLC to add assembly rails/panelisation if required by the Standard PCBA process.

## Mechanical and hand-wired connectors

- HAT J1 and AFE J1 form the direct 2x10 stack; their pin-1 pads are coincident.
- Headphone and line jacks point away from the Pi USB/Ethernet end.
- AFE J11: pin 1 GND, pins 2-7 pickup channels 1-6, pin 8 GND; breakout shield unused.
- HAT J2: pin 1 3V3, pins 2-7 GPIO5/6/12/13/16/17, pin 8 GND.

## EEPROM

Program `eeprom/pi-hat-8x2-R2-serial-0001.eep` only into prototype serial 0001.
Generate a unique UUID/image for every later HAT. Install `pi-hat-8x2.dtbo` as
`/boot/firmware/overlays/pi-hat-8x2.dtbo` before relying on EEPROM autoload.
