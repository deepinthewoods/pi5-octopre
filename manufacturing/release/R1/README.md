# Pi HAT 8x2 Audio R1 - JLCPCB release

This directory is a complete hardware manufacturing handoff. Upload each board's
`fabrication/*_GERBER_DRILL_JLCPCB.zip` separately, then its matching
`assembly/*_BOM_JLCPCB.csv` and `assembly/*_CPL_JLCPCB.csv`.

Do not combine the AFE and HAT into one PCB order. Read both FAB/STACKUP and
ASSEMBLY notes first. Never approve JLC automatic substitutions without electrical review.

## Verified release state

- AFE: DRC 0 violations / 0 unconnected; 98 procured components; 62 JLC SMT placements; BOM/CPL exact match (62 refs).
- HAT: DRC 0 violations / 0 unconnected; 143 procured components; 128 JLC SMT placements; BOM/CPL exact match (128 refs).

## HAT order-critical options

- 4 layers, 1.6 mm, JLC04161H-7628, ENIG, green mask.
- Standard PCBA, two-sided assembly.
- Epoxy-filled and copper-capped via-in-pad; 0.15 mm minimum finished via hole.
- Ask JLC to add assembly rails/panelisation if required by the Standard PCBA process.

## EEPROM

Program `eeprom/pi-hat-8x2-R1-serial-0001.eep` only into prototype serial 0001.
Generate a unique UUID/image for every later HAT. Install `pi-hat-8x2.dtbo` as
`/boot/firmware/overlays/pi-hat-8x2.dtbo` before relying on EEPROM autoload.
