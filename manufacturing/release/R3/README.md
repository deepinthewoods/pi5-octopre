# Pi HAT 8x2 Audio R3 - JLCPCB release

This directory is a complete hardware manufacturing handoff. Upload each board's
`fabrication/*_GERBER_DRILL_JLCPCB.zip` separately, then choose exactly one assembly
path from `R3_VARIANTS.csv`: `standard-smt` or the `full-tht` quotation set.

Do not combine the AFE and HAT into one PCB order. Read both FAB/STACKUP and
ASSEMBLY notes first. Never approve JLC automatic substitutions without electrical review.

## Verified release state

- AFE: electrical DRC 0 violations / 0 real unconnected (reviewed exceptions listed in `AFE/documentation/AFE_DRC_WAIVERS.txt`); 113 procured components; 84 JLC SMT placements; BOM/CPL exact match (84 refs).
- HAT: electrical DRC 0 violations / 0 real unconnected (reviewed exceptions listed in `HAT/documentation/HAT_DRC_WAIVERS.txt`); 160 procured components; 144 JLC SMT placements; BOM/CPL exact match (144 refs).

## AFE order-critical options

- 2 layers, 1.6 mm, ENIG, green mask.
- Top-side SMT assembly only; the SMT CPL must contain zero bottom placements.
- Hand-solder the underside J1 stack socket after reflow.

## HAT order-critical options

- 4 layers, 1.6 mm, JLC04161H-7628, ENIG, green mask.
- Standard PCBA, two-sided assembly.
- Epoxy-filled and copper-capped via-in-pad; 0.15 mm minimum finished via hole.
- Ask JLC to add assembly rails/panelisation if required by the Standard PCBA process.

## Mechanical and hand-wired connectors

- HAT J1 (B-2100S20P-B110, C124359) and AFE J1 (B254M02-0B20P51-H85C32, C41426889) form the direct 2x10 stack; their pin-1 pads are coincident.
- Headphone and line jacks point away from the Pi USB/Ethernet end.
- AFE J13 is DNP in both variants: pin 1 GND, pins 2-7 pickup channels 1-6, pin 8 GND; breakout shield unused.
- HAT J3 is DNP in both variants: pin 1 3V3, pins 2-7 GPIO5/6/12/13/16/17, pin 8 GND.
- HAT J2 uses B-2100S20P-B110 (C124359): pins 1-2 control 3V3, 3-18 analog controls 1-16, 19-20 GND.
- HAT J6 uses ZHOURI 2.54-2*20 (C2977589), an 8.5 mm 2x20 Raspberry Pi socket.

## EEPROM

Program `eeprom/pi-hat-8x2-R3-serial-0001.eep` only into prototype serial 0001.
Generate a unique UUID/image for every later HAT. Install `pi-hat-8x2.dtbo` as
`/boot/firmware/overlays/pi-hat-8x2.dtbo` before relying on EEPROM autoload.
