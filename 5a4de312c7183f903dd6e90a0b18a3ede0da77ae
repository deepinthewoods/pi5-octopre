# HAT EEPROM programming

`pi-hat-8x2-R2-serial-0001.eep` is the complete 24C32 image for the first R2
prototype. It identifies product version `0x0002` (PCB R2) and requests the
installed `pi-hat-8x2.dtbo` overlay by name.

Every additional physical HAT must use a unique RFC 4122 `product_uuid` and a
new serial in `custom_data`; rebuild it with the Raspberry Pi `utils/eeptools`
`eepmake -v1` utility. Do not clone serial-0001 into production units.

To program on a Pi, hold the HAT `TP_EEPROM_WP` service pad at GND, expose the
ID bus using the official `eepflash.sh` procedure, and write the image to a
24C32 at address `0x50`.  Remove the ground connection afterwards; R23 then
pulls WP high and protects the image.
