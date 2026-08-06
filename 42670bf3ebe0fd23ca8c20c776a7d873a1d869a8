# R3 implementation and assembly variants

R3 implements the stackable AFE/HAT arrangement, removes the HAT camera slot and
physical volume potentiometer, and retains digital ES8388 headphone-volume control.

## External connectors

- AFE pickup breakout landing (DNP in both variants): 1=GND, 2–7=channels 1–6, 8=GND. The duplicated ground
  makes a reversed passive breakout usable; the pickup unit should connect only
  the ground end appropriate to its orientation. RJ45 shield is not connected.
- AFE clean-output header: eight individually buffered pickup outputs plus ground.
- AFE mono-output header: active, phase-correct sum of all eight clean outputs plus
  ground.
- HAT footswitch breakout landing (DNP in both variants): 3.3 V, ground, and
  six Raspberry Pi GPIO signals.
- HAT controller header (2x10): pins 1–2=filtered 3.3 V, pins 3–18=control inputs
  1–16, pins 19–20=ground.

## Controller inputs

Two ADS7830 8-bit, eight-channel ADCs provide 16 potentiometer/controller inputs
over I2C at addresses 0x48 and 0x49. Four CA0612KRX7R9BB104 arrays provide one
independent 100 nF X7R shunt capacitor per input in a compact 0612 package.

## Assembly variants

- `standard-smt`: JLCPCB standard SMT placement only. Fit required stack/control
  headers, audio jacks, and other through-hole parts by hand after delivery.
- `full-tht`: same PCB and SMT population, with through-hole headers/audio jacks
  submitted for JLCPCB's supported THT/manual/special-process assembly. Confirm
  stock, orientation, and quotation before ordering; unavailable parts remain
  customer-fitted.

The AFE J13 pickup-breakout landing and HAT J3 footswitch-breakout landing are
always unpopulated and are omitted from both assembly variants. The direct stack
uses stocked 2×10 parts: AFE J1 is JXTCONN B254M02-0B20P51-H85C32 (C41426889,
8.5 mm socket), while HAT J1 and J2 use Ckmtw B-2100S20P-B110 (C124359,
6 mm male). HAT J6 uses the ZHOURI 2.54-2*20 socket (C2977589, 8.5 mm).

The variants use identical copper and firmware. Generate separate BOM/CPL order
copies from the master BOM; only the assembly inclusion status differs.

## Release status

The R3 schematics, netlists, placement, routing, assembly metadata, and release
exporter are implemented. Both boards have zero real unconnected nets, shorts,
track crossings, copper-clearance errors, and drill-clearance errors. The release
exporter records and bounds the reviewed KiCad warnings and split-zone GND
connectivity artifacts in each board's `DRC_WAIVERS.txt`; any new electrical or
unapproved DRC item aborts export.
