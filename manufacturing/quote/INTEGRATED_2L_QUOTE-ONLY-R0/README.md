# Integrated two-layer board — JLCPCB quote package

QUOTE ONLY — DO NOT FABRICATE OR ASSEMBLE THIS REVISION.

This snapshot intentionally retains four unconnected signals: CODEC_3V3_D,
LRCK, CODEC4.CODEC4_RIN2_FILTERED, and CODEC4_I2C_SDA. KiCad DRC otherwise
reports zero violations and zero footprint errors.

PCB quote settings:

- Board: 126 x 102 mm, clipped 10 mm corners
- Layers: 2
- Material/thickness: FR-4, 1.60 mm
- Copper: 1 oz
- Recommended finish for the intended audio prototype: ENIG
- Solder mask / legend: green / white
- Remove order number: optional; affects price only
- Impedance control: no
- Castellations, edge plating, blind/buried vias: no

PCBA upload choices:

1. `assembly/double-sided-smt/` is the representative assembled-board quote.
   It has 285 placements: all regular SMT parts plus
   bottom-side J17, the Raspberry Pi socket.
2. `assembly/top-smt-without-pi-socket/` has
   284 top-side placements and omits J17. Use
   this to see the saving from one-sided assembly, with the socket fitted later.
3. `assembly/full-special-process/` has 290
   placements and additionally asks JLCPCB to quote the populated THT headers.

Important connector caveat: J17 is Samtec SSM-120-L-DV-LC-M-TR, LCSC
C5820990. It is not a verified standard JLCPCB assembly-library item. The
double-sided and full BOMs include it so the importer can attempt a price, but
it may require global sourcing, customer-supplied material, or manual review.

For a bare-PCB quote, upload only
`fabrication/INTEGRATED_2L_QUOTE-ONLY-R0_GERBER_DRILL_JLCPCB.zip`.
