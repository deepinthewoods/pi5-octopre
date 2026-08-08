# LONG_2L JLCPCB catalogue substitution audit

Checked 2026-08-07 against the live JLCPCB catalogue. Prices are low-quantity
catalogue snapshots in USD and may change at BOM-import time. The JLCPCB BOM
matcher remains the final stock, price, and footprint gate.

## Adopted

| Qty | Function | Previous part / price | Selected part / price | Reason |
|---:|---|---|---|---|
| 2 | Eight-channel control ADC | ADS7830IPWR, C161747, $1.8137 | CH32V003F4P6, C5187096, $0.2865 | Ten-bit ADC is downshifted to an ADS7830-compatible eight-bit result; same I2C addresses; post-assembly SWIO programming required. |
| 38 | 100 nF 0603 bypass | CL10B104KA8NNNC, C1590, $0.0134, Extended | CC0603KRX7R9BB104, C14663, $0.0190, Basic | Same 0603, X7R, 50 V; slightly higher unit cost removes an Extended feeder line. |
| 38 | 10 uF 0805 bulk | 0805X106M160NT, C181790, $0.0844, Extended | CL21A106KAYNNNE, C15850, $0.1046, Basic | Same 0805/X5R, voltage improved to 25 V; feeder saving outweighs unit delta at prototype quantity. |
| 2 | 1 uF 0603 LDO bypass | 0603B105K160CT, C108463, $0.0230, Extended | CL10A105KB8NNNC, C15849, $0.0755, Basic | Same 0603, 50 V X5R; adequate effective capacitance for LP5907. |
| 1 | 10 nF 0603 LDO noise bypass | CL10B103KB8NNNC, C1589, $0.0100, Extended | 0603B103K500NT, C57112, $0.0118, Basic | Same 0603, 50 V X7R and capacitance. |
| 8 | 1 uF 0805 alternate-input coupling | CL21B105KAFNNNE, C116352, $0.0548, Extended | CL21B105KBFNNNE, C28323, $0.0607, Basic | Same 0805/X7R; voltage improved to 50 V and the prior source MPN/LCSC mismatch is corrected. |
| 2 | 2.2 uF 0805 LP2985 capacitors | CL21B225KAFNNNE, C19110, $0.0550, Extended | CL21A225KBQNNNE, C377773, $0.0899, Basic | Same 0805; 50 V X5R has ample effective capacitance on 3.3 V and 9 V rails. |
| 1 | 100 mA 1206 PTC | FSMD010-1206-R, C220143, $0.0919 | nSMD010, C70065, $0.0303 | Same 1206, 100 mA hold / 250 mA trip, 60 V. |
| 1 | 500 mA 1206 PTC | 0ZCJ0050AF2E, C5118830, $0.3972 | nSMD050, C69688, $0.0409 | Same 1206, 500 mA hold / 1 A trip; 6 V rating is valid on the regulated 5 V Pi rail. |

The adopted lines reduce silicon/component piece cost by approximately $2.27
per board at the captured prices. Six capacitor lines move from Extended to
Basic, removing approximately six Economic-PCBA feeder-loading charges per
order. The quote package contains 312 fitted bottom-side SMD placements.

## Evaluated but retained

| Part(s) | Decision |
|---|---|
| ES8388 C365736; TL074HIDR C2878713; TL072HIDR C4370389 | Critical audio path and already good price/availability; no like-for-like downgrade accepted. |
| TPD4E1B06DCKR C840093 | Retained. Cheaper SC70-6 arrays had microamp leakage versus nanoamp-class leakage, unacceptable at high-impedance pickup/microphone nodes. |
| 7N12288G33YC C252357 | Retained. Cheaper 12.288 MHz 5032 oscillators were not fully verified for enable polarity, phase jitter, and stock depth. |
| LP5907MFX-3.3 C80670; LP2985-33DBVR C95414 | Retained for low noise, PSRR, and regulator stability; commodity LDOs are not audio-equivalent. |
| TCA9548APWR C130026 | Retained; no lower-cost, well-stocked pin/protocol-equivalent part was found. |
| CAT24C32WI-GT3 C81193 | Retained. A cheaper M24C64 was electrically compatible but changes density; the HAT identity EEPROM stays conservative. |
| MPZ1608S221ATA00 C76815 | Retained at $0.0156; cheaper beads lost current rating or increased DCR. |
| CA0612KRX7R9BB104 C541605 | Retained; alternatives did not improve live JLC quote cost. |
| 16TZV10M4X6.1 C473154; UWD1C470MCL1GS C2163564 | Retained for audio coupling/lifetime/ripple performance; cheaper cans were not verified equivalents. |
| 22 nF C0G C77069; 3.3 nF C0G C190576; 1 nF C0G C106246 | Retained dielectric and tolerance. C106246 positions are DNP and excluded from assembly. |
| 47 uF 1206 C172351 | Retained for stock reliability. C48543596 is a conditional same-footprint quote candidate only if stock and BOM matching remain healthy. |
| AO3401A C15127; MMBT3904 C20526 | Already Basic and inexpensive. |
| All UNI-ROYAL 0603 resistors | Already Basic and inexpensive; values and footprints remain unchanged. |
| FH-00148 C2685092 and all audio jacks | Mechanical interfaces; no substitution without physical sample validation. |

## Production gates

- Upload `LONG_2L_BOM_JLCPCB.csv` and `LONG_2L_CPL_JLCPCB.csv` together and
  confirm every selected code before paying.
- Confirm all 312 CPL rows are Bottom and all THT connectors remain DNP.
- Blank CH32V003 devices must be flashed and function-tested after PCBA unless
  a separate programming service is arranged.
- Verify the 0x48 and 0x49 devices with all eight endpoint positions each;
  seven-bit usable control accuracy is the acceptance threshold.
