#!/usr/bin/env python3
"""Derive the long side-mounted R4 circuit from the integrated source."""

from pathlib import Path
import re


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "boards" / "INTEGRATED_2L" / "INTEGRATED_2L.zen"
OUTPUT = ROOT / "boards" / "LONG_2L" / "LONG_2L.zen"
CODEC_SOURCE = ROOT / "modules" / "CodecChannel.zen"
CODEC_OUTPUT = ROOT / "modules" / "CodecChannelLong.zen"

PIN_MAP = (
    # ALT1-6 now enter directly on the main/HAT section.  Reuse their former
    # break pins as additional ground returns while retaining ALT7/8 for the
    # two microphone sockets on the detachable AFE.
    (1, "sig_1"), (2, "gnd"), (3, "sig_2"), (4, "gnd"),
    (5, "sig_3"), (6, "gnd"), (7, "sig_4"), (8, "gnd"),
    (9, "sig_5"), (10, "gnd"), (11, "sig_6"), (12, "gnd"),
    (13, "sig_7"), (14, "alt_7"), (15, "sig_8"), (16, "alt_8"),
    (17, "gnd"), (18, "gnd"), (19, "gnd"), (20, "pi_afe_power_enable"),
)


def connector(name: str, value: str, mpn: str, manufacturer: str) -> str:
    pins = "\n".join(f'        "Pin_{number}": {net},' for number, net in PIN_MAP)
    return f'''Component(
    name="{name}",
    prefix="J",
    symbol=Symbol(library="@kicad-symbols/Connector_Generic.kicad_sym", name="Conn_01x20"),
    footprint=File("@kicad-footprints/Connector_PinHeader_2.54mm.pretty/PinHeader_1x20_P2.54mm_Vertical.kicad_mod"),
    pins={{
{pins}
    }},
    part=Part(mpn="{mpn}", manufacturer="{manufacturer}"),
    properties={{"Value": "{value}", "Assembly": "DNP / HAND SOLDER"}},
)
'''


def control_adc_mcu(name: str, controls: tuple[str, ...], address_net: str,
                    address: str, swio: str, reset: str,
                    nc_prefix: str) -> str:
    """Return one cheap, firmware-compatible eight-channel control ADC."""
    if len(controls) != 8:
        raise ValueError("a control ADC MCU must have exactly eight inputs")
    # CH32V003F4P6 TSSOP-20 ADC channel order is intentionally made logical
    # here even though its physical pins are not sequential: A0..A7 are pins
    # 6, 5, 14, 19, 20, 2, 3 and 1.  Firmware therefore exposes channels
    # 0..7 without any board-specific remapping in the Pi application.
    return f'''Component(
    name="{name}",
    prefix="U",
    symbol=Symbol(library="@kicad-symbols/Connector_Generic.kicad_sym", name="Conn_01x20"),
    footprint=File("@kicad-footprints/Package_SO.pretty/TSSOP-20_4.4x6.5mm_P0.65mm.kicad_mod"),
    pins={{
        "Pin_1": {controls[7]},
        "Pin_2": {controls[5]},
        "Pin_3": {controls[6]},
        "Pin_4": {reset},
        "Pin_5": {controls[1]},
        "Pin_6": {controls[0]},
        "Pin_7": gnd,
        "Pin_8": {nc_prefix}_pd0_nc,
        "Pin_9": ctrl3v3,
        "Pin_10": {address_net},
        "Pin_11": i2c_sda,
        "Pin_12": i2c_scl,
        "Pin_13": {nc_prefix}_pc3_nc,
        "Pin_14": {controls[2]},
        "Pin_15": {nc_prefix}_pc5_nc,
        "Pin_16": {nc_prefix}_pc6_nc,
        "Pin_17": {nc_prefix}_pc7_nc,
        "Pin_18": {swio},
        "Pin_19": {controls[3]},
        "Pin_20": {controls[4]},
    }},
    part=Part(mpn="CH32V003F4P6", manufacturer="WCH(Jiangsu Qin Heng)"),
    properties={{
        "Value": "CH32V003 8-CHANNEL CONTROL ADC",
        "LCSC Part": "C5187096",
        "I2C address": "{address}",
        "Firmware": "control-adc-ch32v003; ADS7830-compatible 8-bit response",
    }},
)
Resistor(
    name="R_{{}}_RESET".format("{name}"),
    value="10k",
    package="0603",
    P1={reset},
    P2=ctrl3v3,
    mpn="0603WAF1002T5E",
    manufacturer="UNI-ROYAL (Uniroyal Elec)",
    properties={{"LCSC Part": "C25804", "Function": "control ADC reset pull-up"}},
)
'''


def substitute_part(text: str, old_mpn: str, new_mpn: str,
                    old_manufacturer: str, new_manufacturer: str,
                    old_lcsc: str, new_lcsc: str) -> str:
    """Mechanically substitute a verified like-for-like catalogue part."""
    if f'mpn="{old_mpn}"' not in text:
        raise RuntimeError(f"part substitution source not found: {old_mpn}")
    pattern = re.compile(
        rf'(mpn="{re.escape(old_mpn)}",\s*manufacturer=)'
        rf'"{re.escape(old_manufacturer)}"'
    )
    text, manufacturer_count = pattern.subn(
        rf'\1"{new_manufacturer}"', text
    )
    if manufacturer_count == 0:
        raise RuntimeError(f"manufacturer pairing changed for {old_mpn}")
    text = text.replace(f'mpn="{old_mpn}"', f'mpn="{new_mpn}"')
    if old_lcsc and old_lcsc != new_lcsc:
        old_code = f'"LCSC Part": "{old_lcsc}"'
        if old_code not in text:
            raise RuntimeError(f"LCSC pairing changed for {old_mpn}")
        text = text.replace(old_code, f'"LCSC Part": "{new_lcsc}"')
    return text


def main():
    text = SOURCE.read_text(encoding="utf-8")
    old_afe_module = 'AFEChannel = Module("../../modules/AFEChannel.zen")'
    new_afe_module = 'AFEChannel = Module("../../modules/AFEChannelLong.zen")'
    if text.count(old_afe_module) != 1:
        raise RuntimeError("integrated AFE channel module declaration changed")
    text = text.replace(old_afe_module, new_afe_module, 1)
    old_codec_module = 'CodecChannel = Module("../../modules/CodecChannel.zen")'
    new_codec_module = 'CodecChannel = Module("../../modules/CodecChannelLong.zen")'
    if text.count(old_codec_module) != 1:
        raise RuntimeError("integrated codec channel module declaration changed")
    text = text.replace(old_codec_module, new_codec_module, 1)
    gpio_anchor = 'pi_gpio17 = Net("PI_GPIO17")\n'
    if text.count(gpio_anchor) != 1:
        raise RuntimeError("integrated GPIO declaration block changed")
    text = text.replace(
        gpio_anchor,
        gpio_anchor + 'pi_afe_power_enable = Net("PI_GPIO4_AFE_POWER_ENABLE")\n',
        1,
    )

    control_net_anchor = 'ctrl_wiper_16 = Net("CTRL_WIPER_16")\n'
    if text.count(control_net_anchor) != 1:
        raise RuntimeError("integrated control net declaration block changed")
    control_nets = '''
ctrl_adc1_swio = Net("CTRL_ADC1_SWIO")
ctrl_adc2_swio = Net("CTRL_ADC2_SWIO")
ctrl_adc1_reset = Net("CTRL_ADC1_RESET")
ctrl_adc2_reset = Net("CTRL_ADC2_RESET")
ctrl_adc1_pd0_nc = Net("CTRL_ADC1_PD0_NC")
ctrl_adc1_pc3_nc = Net("CTRL_ADC1_PC3_NC")
ctrl_adc1_pc5_nc = Net("CTRL_ADC1_PC5_NC")
ctrl_adc1_pc6_nc = Net("CTRL_ADC1_PC6_NC")
ctrl_adc1_pc7_nc = Net("CTRL_ADC1_PC7_NC")
ctrl_adc2_pd0_nc = Net("CTRL_ADC2_PD0_NC")
ctrl_adc2_pc3_nc = Net("CTRL_ADC2_PC3_NC")
ctrl_adc2_pc5_nc = Net("CTRL_ADC2_PC5_NC")
ctrl_adc2_pc6_nc = Net("CTRL_ADC2_PC6_NC")
ctrl_adc2_pc7_nc = Net("CTRL_ADC2_PC7_NC")
'''
    text = text.replace(control_net_anchor, control_net_anchor + control_nets, 1)
    gpio4_pin = '        "Pin_7": Net("NC_GPIO4"),\n'
    if text.count(gpio4_pin) != 1:
        raise RuntimeError("integrated Pi GPIO4 pin mapping changed")
    text = text.replace(
        gpio4_pin,
        '        "Pin_7": pi_afe_power_enable,\n',
        1,
    )

    # The precision ADS7830s are unnecessary for panel pots that ultimately
    # need only MIDI-like resolution.  Two $0.29 CH32V003s retain ten-bit
    # conversion headroom, but emulate the old 0x48/0x49 ADS7830 read protocol
    # and return eight-bit values.  PC0 is a board strap read at boot, while
    # separate SWIO pads allow both fitted MCUs to be programmed in circuit.
    adc_start = text.find('Component(\n    name="U_CONTROL_ADC1",')
    adc_end = text.find('Component(\n    name="J_CONTROLS",', adc_start)
    if adc_start < 0 or adc_end < 0:
        raise RuntimeError("integrated control ADC block changed")
    adc_block = (
        control_adc_mcu(
            "U_CONTROL_ADC1",
            tuple(f"ctrl_wiper_{index}" for index in range(1, 9)),
            "gnd", "0x48", "ctrl_adc1_swio", "ctrl_adc1_reset",
            "ctrl_adc1",
        )
        + control_adc_mcu(
            "U_CONTROL_ADC2",
            tuple(f"ctrl_wiper_{index}" for index in range(9, 17)),
            "ctrl3v3", "0x49", "ctrl_adc2_swio", "ctrl_adc2_reset",
            "ctrl_adc2",
        )
        + '''# Bed-of-nails / pogo programming access.  These are copper pads,
# not assembled parts; the shared power pads and separate SWIO pads allow
# either controller to be flashed after one-sided PCBA.
TestPoint(name="TP_CTRL_ADC_3V3", variant="Pad_1.5x1.5mm", P1=ctrl3v3)
TestPoint(name="TP_CTRL_ADC_GND", variant="Pad_1.5x1.5mm", P1=gnd)
TestPoint(name="TP_CTRL_ADC1_SWIO", variant="Pad_1.5x1.5mm", P1=ctrl_adc1_swio)
TestPoint(name="TP_CTRL_ADC2_SWIO", variant="Pad_1.5x1.5mm", P1=ctrl_adc2_swio)

'''
    )
    text = text[:adc_start] + adc_block + text[adc_end:]
    text = text.replace(
        "# Sixteen analog controls.  The two ADS7830s share the Pi's root I2C bus and\n"
        "# use external-reference mode in firmware.  Their reference, supply and panel\n"
        "# pot rail are the same filtered 3.3 V, making the readings ratiometric.\n"
        "# A0/A1 select 0x48 and 0x49 respectively.\n",
        "# Sixteen analog controls.  Two CH32V003s sample eight ratiometric channels\n"
        "# each at 10 bits and expose ADS7830-compatible 8-bit reads on the Pi root\n"
        "# I2C bus.  Their PC0 straps select 0x48 and 0x49 respectively.\n",
        1,
    )
    old_footprint = (
        'footprint=File("../../components/Samtec/SSM-120-L-DV-LC-M-TR/'
        'SSM-120-L-DV-LC-M-TR_Bottom.kicad_mod"),'
    )
    new_footprint = (
        'footprint=File("../../components/Liansheng/FH-00148/'
        'FH-00148_Bottom.kicad_mod"),'
    )
    if text.count(old_footprint) != 1:
        raise RuntimeError("integrated Pi footprint declaration changed")
    text = text.replace(old_footprint, new_footprint, 1)
    old_part = 'part=Part(mpn="SSM-120-L-DV-LC-M-TR", manufacturer="Samtec"),'
    new_part = 'part=Part(mpn="FH-00148", manufacturer="Liansheng"),'
    if text.count(old_part) != 1:
        raise RuntimeError("integrated Pi part declaration changed")
    text = text.replace(old_part, new_part, 1)
    text = text.replace(
        '"Value": "RASPBERRY PI 40-PIN SMD SOCKET 7.37mm",\n'
        '        "Assembly": "JLCPCB GLOBAL SOURCING / CUSTOMER SUPPLIED",\n'
        '        "LCSC Part": "C5820990",',
        '"Value": "RASPBERRY PI 40-PIN SMD SOCKET 7.1mm",\n'
        '        "Assembly": "JLCPCB SMT",\n'
        '        "LCSC Part": "C2685092",',
        1,
    )

    # The dense two-layer codec bank needs one deliberate bottom-side
    # crossover at codec 2's LRCK pin.  Keep it in the electrical source so
    # the schematic, PCB netlist, BOM, and CPL cannot drift from the routed
    # implementation.  Codecs 3 and 4 remain on the shared LRCK trunk.
    lrck_net_anchor = 'lrck = Net("LRCK")\n'
    if text.count(lrck_net_anchor) != 1:
        raise RuntimeError("integrated LRCK net declaration changed")
    text = text.replace(
        lrck_net_anchor,
        lrck_net_anchor + 'lrck_u6 = Net("LRCK_U6")\n',
        1,
    )
    lrck_resistor_anchor = '''Resistor(
    name="R_LRCK_SRC",
    value="33ohms",
    package="0603",
    P1=lrck_src,
    P2=lrck,
    mpn="0603WAF330JT5E",
    manufacturer="UNI-ROYAL (Uniroyal Elec)",
    properties={"LCSC Part": "C23140"},
)
'''
    if text.count(lrck_resistor_anchor) != 1:
        raise RuntimeError("integrated LRCK source resistor changed")
    text = text.replace(
        lrck_resistor_anchor,
        lrck_resistor_anchor + '''Resistor(
    name="R_LRCK_U6_JUMPER",
    value="0ohms",
    package="0603",
    P1=lrck,
    P2=lrck_u6,
    mpn="0603WAF0000T5E",
    manufacturer="UNI-ROYAL (Uniroyal Elec)",
    properties={"LCSC Part": "C21189", "Function": "two-layer LRCK crossover"},
)
''',
        1,
    )
    codec2_anchor = '''CodecChannel(
    name="CODEC2",
    channel=2,
    VDDA=vdda,
    VDDH=vdda,
    VDDD=vddd,
    GND=gnd,
    MCLK=mclk_2,
    BCLK=bclk,
    LRCK=lrck,
'''
    if text.count(codec2_anchor) != 1:
        raise RuntimeError("integrated codec 2 LRCK connection changed")
    text = text.replace(
        codec2_anchor,
        codec2_anchor.replace("    LRCK=lrck,\n", "    LRCK=lrck_u6,\n"),
        1,
    )

    # Put the six alternate line inputs on the main/HAT section beside the
    # codecs they feed.  ALT7/8 stay on the AFE for the two PIP microphone
    # sockets, with a separate identical ESD array so no line-input trace has
    # to make an unnecessary round trip across the detachable boundary.
    alt_net_anchor = 'alt_8 = Net("ALT_CH8_MIC")\n'
    if text.count(alt_net_anchor) != 1:
        raise RuntimeError("integrated alternate-input net declarations changed")
    text = text.replace(
        alt_net_anchor,
        alt_net_anchor
        + 'alt_esd_nc_1 = Net("ALT_ESD_NC_1")\n'
        + 'alt_esd_nc_2 = Net("ALT_ESD_NC_2")\n'
        + 'mic_esd_nc_1 = Net("MIC_ESD_NC_1")\n'
        + 'mic_esd_nc_2 = Net("MIC_ESD_NC_2")\n'
        + 'alt_esd_pkg_nc_1 = Net("ALT_ESD_PKG_NC_1")\n'
        + 'alt_esd_pkg_nc_2 = Net("ALT_ESD_PKG_NC_2")\n'
        + 'mic_esd_pkg_nc = Net("MIC_ESD_PKG_NC")\n',
        1,
    )
    old_alt_block = '''# Two low-capacitance, bidirectional arrays protect all eight alternate input
# nodes. Pin 2 is the array's common connection and is returned directly to
# the local AFE ground plane.
Component(
    name="AFE_D_ALT_ESD_1",
    prefix="D",
    symbol=Symbol(library="@kicad-symbols/Connector_Generic.kicad_sym", name="Conn_01x05"),
    footprint=File("@kicad-footprints/Package_TO_SOT_SMD.pretty/SOT-665.kicad_mod"),
    pins={"Pin_1": alt_1, "Pin_2": gnd, "Pin_3": alt_2, "Pin_4": alt_3, "Pin_5": alt_4},
    part=Part(mpn="PESD5V0U4BW,115", manufacturer="Nexperia"),
    properties={"Value": "PESD5V0U4BW", "LCSC Part": "C552581", "Function": "four-channel low-capacitance alternate-input ESD"},
)
Component(
    name="AFE_D_ALT_ESD_2",
    prefix="D",
    symbol=Symbol(library="@kicad-symbols/Connector_Generic.kicad_sym", name="Conn_01x05"),
    footprint=File("@kicad-footprints/Package_TO_SOT_SMD.pretty/SOT-665.kicad_mod"),
    pins={"Pin_1": alt_5, "Pin_2": gnd, "Pin_3": alt_6, "Pin_4": alt_7, "Pin_5": alt_8},
    part=Part(mpn="PESD5V0U4BW,115", manufacturer="Nexperia"),
    properties={"Value": "PESD5V0U4BW", "LCSC Part": "C552581", "Function": "four-channel low-capacitance alternate-input ESD"},
)

Component(
    name="AFE_J_ALT_LINE",
    prefix="J",
    symbol=Symbol(library="@kicad-symbols/Connector_Generic.kicad_sym", name="Conn_02x06_Odd_Even"),
    footprint=File("@kicad-footprints/Connector_PinHeader_2.54mm.pretty/PinHeader_2x06_P2.54mm_Vertical.kicad_mod"),
    pins={
        "Pin_1": alt_1,
        "Pin_2": gnd,
        "Pin_3": alt_2,
        "Pin_4": gnd,
        "Pin_5": alt_3,
        "Pin_6": gnd,
        "Pin_7": alt_4,
        "Pin_8": gnd,
        "Pin_9": alt_5,
        "Pin_10": gnd,
        "Pin_11": alt_6,
        "Pin_12": gnd,
    },
    properties={"Value": "ALT LINE 1-6 / GND", "Assembly": "DNP - FOOTPRINT ONLY"},
    dnp=True,
)
'''
    new_alt_block = '''# Connector-local low-capacitance ESD for six main-board line inputs,
# plus a separate AFE array for the two plug-in-power microphone inputs.
Component(
    name="D_ALT_ESD_1",
    prefix="D",
    symbol=Symbol(library="@kicad-symbols/Connector_Generic.kicad_sym", name="Conn_01x06"),
    footprint=File("@kicad-footprints/Package_TO_SOT_SMD.pretty/SOT-363_SC-70-6.kicad_mod"),
    pins={"Pin_1": alt_1, "Pin_2": alt_2, "Pin_3": gnd, "Pin_4": alt_3, "Pin_5": alt_4, "Pin_6": alt_esd_pkg_nc_1},
    part=Part(mpn="TPD4E1B06DCKR", manufacturer="Texas Instruments"),
    properties={"Value": "TPD4E1B06", "LCSC Part": "C840093", "Function": "ALT1-4 connector ESD"},
)
Component(
    name="D_ALT_ESD_2",
    prefix="D",
    symbol=Symbol(library="@kicad-symbols/Connector_Generic.kicad_sym", name="Conn_01x06"),
    footprint=File("@kicad-footprints/Package_TO_SOT_SMD.pretty/SOT-363_SC-70-6.kicad_mod"),
    pins={"Pin_1": alt_5, "Pin_2": alt_6, "Pin_3": gnd, "Pin_4": alt_esd_nc_1, "Pin_5": alt_esd_nc_2, "Pin_6": alt_esd_pkg_nc_2},
    part=Part(mpn="TPD4E1B06DCKR", manufacturer="Texas Instruments"),
    properties={"Value": "TPD4E1B06", "LCSC Part": "C840093", "Function": "ALT5-6 connector ESD"},
)
Component(
    name="AFE_D_ALT_ESD_MIC",
    prefix="D",
    symbol=Symbol(library="@kicad-symbols/Connector_Generic.kicad_sym", name="Conn_01x06"),
    footprint=File("@kicad-footprints/Package_TO_SOT_SMD.pretty/SOT-363_SC-70-6.kicad_mod"),
    pins={"Pin_1": alt_7, "Pin_2": alt_8, "Pin_3": gnd, "Pin_4": mic_esd_nc_1, "Pin_5": mic_esd_nc_2, "Pin_6": mic_esd_pkg_nc},
    part=Part(mpn="TPD4E1B06DCKR", manufacturer="Texas Instruments"),
    properties={"Value": "TPD4E1B06", "LCSC Part": "C840093", "Function": "microphone connector ESD"},
)

Component(
    name="J_ALT_LINE",
    prefix="J",
    symbol=Symbol(library="@kicad-symbols/Connector_Generic.kicad_sym", name="Conn_02x06_Odd_Even"),
    footprint=File("@kicad-footprints/Connector_PinHeader_2.54mm.pretty/PinHeader_2x06_P2.54mm_Vertical.kicad_mod"),
    pins={
        "Pin_1": alt_1,
        "Pin_2": gnd,
        "Pin_3": alt_2,
        "Pin_4": gnd,
        "Pin_5": alt_3,
        "Pin_6": gnd,
        "Pin_7": alt_4,
        "Pin_8": gnd,
        "Pin_9": alt_5,
        "Pin_10": gnd,
        "Pin_11": alt_6,
        "Pin_12": gnd,
    },
    properties={"Value": "ALT LINE INPUTS 1-6 / GND", "Assembly": "DNP / HAND SOLDER"},
    dnp=True,
)
'''
    if text.count(old_alt_block) != 1:
        raise RuntimeError("integrated alternate-input protection/connector block changed")
    text = text.replace(old_alt_block, new_alt_block, 1)

    # Expose the LOUT2/ROUT2 pair from codecs 2-4 as six additional,
    # AC-coupled high-impedance line outputs.  These may be driven by the
    # ES8388 analog mixer; their DAC data inputs remain intentionally grounded
    # in the present two-playback-channel Pi architecture.
    for old, new in (
        ('CODEC2_LOUT2_UNUSED', 'CODEC2_LOUT2'),
        ('CODEC2_ROUT2_UNUSED', 'CODEC2_ROUT2'),
        ('CODEC3_LOUT2_UNUSED', 'CODEC3_LOUT2'),
        ('CODEC3_ROUT2_UNUSED', 'CODEC3_ROUT2'),
        ('CODEC4_LOUT2_UNUSED', 'CODEC4_LOUT2'),
        ('CODEC4_ROUT2_UNUSED', 'CODEC4_ROUT2'),
    ):
        if text.count(old) != 1:
            raise RuntimeError(f"integrated codec output net changed: {old}")
        text = text.replace(old, new, 1)
    output_net_anchor = 'ro2_4 = Net("CODEC4_ROUT2")\n'
    if text.count(output_net_anchor) != 1:
        raise RuntimeError("codec output net anchor changed")
    output_nets = ''.join(
        f'codec_line_{index}_ac = Net("CODEC_LINE_OUT_{index}_AC")\n'
        f'codec_line_{index} = Net("CODEC_LINE_OUT_{index}")\n'
        for index in range(3, 9)
    )
    text = text.replace(output_net_anchor, output_net_anchor + output_nets, 1)

    probe_anchor = '# Labeled board-accessible signal probes.\n'
    if text.count(probe_anchor) != 1:
        raise RuntimeError("integrated signal-probe anchor changed")
    output_block = '''# Six optional high-impedance line outputs from codecs 2-4.  A compact 0805
# 10uF coupling capacitor is appropriate for the >=10k line-level loads this
# pin header is intended to drive; the header side is ground referenced
# through 100k and isolated by 100 ohms.
for index, raw, coupled, output in (
    (3, lo2_2, codec_line_3_ac, codec_line_3),
    (4, ro2_2, codec_line_4_ac, codec_line_4),
    (5, lo2_3, codec_line_5_ac, codec_line_5),
    (6, ro2_3, codec_line_6_ac, codec_line_6),
    (7, lo2_4, codec_line_7_ac, codec_line_7),
    (8, ro2_4, codec_line_8_ac, codec_line_8),
):
    Capacitor(
        name="C_CODEC_LINE_OUT{}".format(index),
        value="10uF",
        voltage="16V",
        dielectric="X5R",
        package="0805",
        P1=raw,
        P2=coupled,
        mpn="0805X106M160NT",
        manufacturer="FH (Guangdong Fenghua Advanced Tech)",
        properties={"LCSC Part": "C181790", "Function": "high-impedance line-output AC coupling"},
    )
    Resistor(
        name="R_CODEC_LINE_OUT{}_ISO".format(index),
        value="100ohms",
        package="0603",
        P1=coupled,
        P2=output,
        mpn="0603WAF1000T5E",
        manufacturer="UNI-ROYAL (Uniroyal Elec)",
        properties={"LCSC Part": "C22775", "Function": "line-output isolation"},
    )
    Resistor(
        name="R_CODEC_LINE_OUT{}_DIS".format(index),
        value="100k",
        package="0603",
        P1=output,
        P2=gnd,
        mpn="0603WAF1003T5E",
        manufacturer="UNI-ROYAL (Uniroyal Elec)",
        properties={"LCSC Part": "C25803", "Function": "line-output discharge"},
    )

Component(
    name="J_CODEC_LINE_OUTS",
    prefix="J",
    symbol=Symbol(library="@kicad-symbols/Connector_Generic.kicad_sym", name="Conn_02x06_Odd_Even"),
    footprint=File("@kicad-footprints/Connector_PinHeader_2.54mm.pretty/PinHeader_2x06_P2.54mm_Vertical.kicad_mod"),
    pins={
        "Pin_1": codec_line_3, "Pin_2": gnd,
        "Pin_3": codec_line_4, "Pin_4": gnd,
        "Pin_5": codec_line_5, "Pin_6": gnd,
        "Pin_7": codec_line_6, "Pin_8": gnd,
        "Pin_9": codec_line_7, "Pin_10": gnd,
        "Pin_11": codec_line_8, "Pin_12": gnd,
    },
    properties={"Value": "CODEC LINE OUT 3-8 / GND", "Assembly": "DNP / HAND SOLDER"},
    dnp=True,
)

'''
    text = text.replace(probe_anchor, output_block + probe_anchor, 1)

    # Use the second former RJ45 ground conductor as a fail-off battery-enable
    # loop.  A remote pickup unit bridges pins 1 and 8; unplugging either end
    # lets the pull-up turn the existing reverse-protection PFET off.
    power_anchor = (
        'afe_v9_fused = Power("AFE_9V_FUSED", voltage=Voltage("6-10V (9V nom.)"))\n'
    )
    power_nets = (
        'afe_power_enable_contact = Net("AFE_POWER_ENABLE_CONTACT")\n'
        'afe_power_gate = Net("AFE_POWER_GATE")\n'
        'afe_power_gpio_base = Net("AFE_POWER_GPIO_BASE")\n'
    )
    if text.count(power_anchor) != 1:
        raise RuntimeError("integrated AFE power-net anchor changed")
    text = text.replace(power_anchor, power_anchor + power_nets, 1)
    old_mosfet = '''Mosfet(
    name="AFE_Q1_REVERSE_PROTECT",
    package="SOT-23-3",
    channel="P",
    D=afe_v9_fused,
    S=afe_v9,
    G=gnd,
    mpn="AO3401A",
    manufacturer="Alpha & Omega Semiconductor",
    properties={"LCSC Part": "C15127", "Function": "reverse-polarity high-side protection"},
)'''
    new_mosfet = '''Component(
    name="AFE_Q1_REVERSE_PROTECT",
    prefix="M",
    symbol=Symbol(library="@kicad-symbols/Connector_Generic.kicad_sym", name="Conn_01x03"),
    footprint=File("@kicad-footprints/Package_TO_SOT_SMD.pretty/SOT-23.kicad_mod"),
    # AO3401A SOT-23: pin 1 gate, pin 2 source, pin 3 drain.
    pins={"Pin_1": afe_power_gate, "Pin_2": afe_v9, "Pin_3": afe_v9_fused},
    part=Part(mpn="AO3401A", manufacturer="Alpha & Omega Semiconductor"),
    properties={"Value": "AO3401A", "LCSC Part": "C15127", "Function": "reverse-polarity high-side battery switch"},
)'''
    if text.count(old_mosfet) != 1:
        raise RuntimeError("integrated AFE reverse-protection block changed")
    text = text.replace(old_mosfet, new_mosfet, 1)
    rj45_anchor = 'Component(\n    name="AFE_J_RJ45_BREAKOUT",'
    enable_parts = '''Resistor(
    name="AFE_R_POWER_ENABLE_SERIES",
    value="10k",
    package="0603",
    P1=afe_power_enable_contact,
    P2=afe_power_gate,
    mpn="0603WAF1002T5E",
    manufacturer="UNI-ROYAL (Uniroyal Elec)",
    properties={"LCSC Part": "C25804", "Function": "RJ45 battery-enable gate protection"},
)
Resistor(
    name="AFE_R_POWER_ENABLE_PULLUP",
    value="100k",
    package="0603",
    P1=afe_power_gate,
    P2=afe_v9_fused,
    mpn="0603WAF1003T5E",
    manufacturer="UNI-ROYAL (Uniroyal Elec)",
    properties={"LCSC Part": "C25803", "Function": "battery switch default OFF"},
)
Resistor(
    name="AFE_R_POWER_GPIO_BASE",
    value="10k",
    package="0603",
    P1=pi_afe_power_enable,
    P2=afe_power_gpio_base,
    mpn="0603WAF1002T5E",
    manufacturer="UNI-ROYAL (Uniroyal Elec)",
    properties={"LCSC Part": "C25804", "Function": "Pi GPIO4 preamp-enable base current limit"},
)
Resistor(
    name="AFE_R_POWER_GPIO_PULLDOWN",
    value="100k",
    package="0603",
    P1=afe_power_gpio_base,
    P2=gnd,
    mpn="0603WAF1003T5E",
    manufacturer="UNI-ROYAL (Uniroyal Elec)",
    properties={"LCSC Part": "C25803", "Function": "software-enable default OFF during Pi reset"},
)
Component(
    name="AFE_Q2_SOFTWARE_ENABLE",
    prefix="Q",
    symbol=Symbol(library="@kicad-symbols/Connector_Generic.kicad_sym", name="Conn_01x03"),
    footprint=File("@kicad-footprints/Package_TO_SOT_SMD.pretty/SOT-23.kicad_mod"),
    # MMBT3904 SOT-23: pin 1 base, pin 2 emitter, pin 3 collector.
    pins={"Pin_1": afe_power_gpio_base, "Pin_2": gnd, "Pin_3": afe_power_gate},
    part=Part(mpn="MMBT3904(RANGE:100-300)", manufacturer="JSCJ"),
    properties={"Value": "MMBT3904", "LCSC Part": "C20526", "Function": "GPIO-isolated preamp power enable"},
)

'''
    if text.count(rj45_anchor) != 1:
        raise RuntimeError("integrated AFE RJ45 anchor changed")
    text = text.replace(rj45_anchor, enable_parts + rj45_anchor, 1)
    pin8 = '        "Pin_8": gnd,\n'
    rj45_start = text.index(rj45_anchor)
    rj45_end = text.index('\n)\n', rj45_start)
    block = text[rj45_start:rj45_end]
    if block.count(pin8) != 1:
        raise RuntimeError("integrated AFE RJ45 pin 8 changed")
    text = text[:rj45_start] + block.replace(
        pin8, '        "Pin_8": afe_power_enable_contact,\n', 1
    ) + text[rj45_end:]

    marker = '\nBoard(\n    name="PI_HAT_8X2_INTEGRATED_R4_2L_1590XX",'
    if text.count(marker) != 1:
        raise RuntimeError("integrated Board declaration changed")
    additions = (
        '\n# Parallel detachable-AFE links.  Both are deliberately DNP.\n'
        + connector("J_AFE_LINK_AFE", "AFE LINK 1x20 - AFE SIDE - DNP",
                    "B254M02-0B20P51-H85C32", "JXTCONN")
        + connector("J_AFE_LINK_MAIN", "AFE LINK 1x20 - MAIN SIDE - DNP",
                    "B-2100S20P-B110", "Ckmtw(Shenzhen Cankemeng)")
        + 'MountingHole(name="H_STACK_MAIN", diameter="M2.5", plating="Mechanical", P1=gnd)\n'
        + 'MountingHole(name="H_STACK_MAIN_2", diameter="M2.5", plating="Mechanical", P1=gnd)\n'
        + 'MountingHole(name="H_AFE_FAR_1", diameter="M2.5", plating="Mechanical", P1=gnd)\n'
        + 'MountingHole(name="H_AFE_FAR_2", diameter="M2.5", plating="Mechanical", P1=gnd)\n'
        + 'MountingHole(name="H_MAIN_FAR_1", diameter="M2.5", plating="Mechanical", P1=gnd)\n'
        + 'MountingHole(name="H_MAIN_FAR_2", diameter="M2.5", plating="Mechanical", P1=gnd)\n'
    )
    text = text.replace(marker, additions + marker, 1)
    text = text.replace(
        'name="PI_HAT_8X2_INTEGRATED_R4_2L_1590XX",',
        'name="PI_HAT_8X2_LONG_SIDE_R4_2L",',
        1,
    )

    # Same-package, equal-or-better catalogue reductions for the long variant.
    # Basic capacitors remove feeder charges from Economic PCBA even where
    # their piece price is slightly higher.  Critical audio/clock/ESD silicon
    # is intentionally excluded from this mechanical substitution pass.
    for substitution in (
        ("CL10B104KA8NNNC", "CC0603KRX7R9BB104",
         "Samsung Electro-Mechanics", "YAGEO", "C1590", "C14663"),
        ("0805X106M160NT", "CL21A106KAYNNNE",
         "FH (Guangdong Fenghua Advanced Tech)", "Samsung Electro-Mechanics",
         "C181790", "C15850"),
        ("0603B105K160CT", "CL10A105KB8NNNC", "Walsin",
         "Samsung Electro-Mechanics", "C108463", "C15849"),
        ("CL10B103KB8NNNC", "0603B103K500NT",
         "Samsung Electro-Mechanics", "FH (Guangdong Fenghua Advanced Tech)",
         "", "C57112"),
        ("CL21B225KAFNNNE", "CL21A225KBQNNNE",
         "Samsung Electro-Mechanics", "Samsung Electro-Mechanics",
         "", "C377773"),
        ("FSMD010-1206-R", "nSMD010", "Fuzetec Technology", "TECHFUSE",
         "C220143", "C70065"),
        ("0ZCJ0050AF2E", "nSMD050", "Bel Fuse", "TECHFUSE",
         "", "C69688"),
    ):
        text = substitute_part(text, *substitution)

    # Correct the catalogue dielectric/voltage descriptions for the two new
    # Basic regulator capacitors; these fields describe the fitted part.
    text = text.replace(
        'value="2.2uF",\n    voltage="25V",\n    dielectric="X7R",',
        'value="2.2uF",\n    voltage="50V",\n    dielectric="X5R",',
    )

    codec_text = CODEC_SOURCE.read_text(encoding="utf-8")
    codec_text = substitute_part(
        codec_text, "CL10B104KA8NNNC", "CC0603KRX7R9BB104",
        "Samsung Electro-Mechanics", "YAGEO", "C1590", "C14663",
    )
    codec_text = substitute_part(
        codec_text, "0805X106M160NT", "CL21A106KAYNNNE",
        "FH (Guangdong Fenghua Advanced Tech)", "Samsung Electro-Mechanics",
        "C181790", "C15850",
    )
    codec_text = substitute_part(
        codec_text, "CL21B105KAFNNNE", "CL21B105KBFNNNE",
        "Samsung Electro-Mechanics", "Samsung Electro-Mechanics",
        "C28323", "C28323",
    )
    CODEC_OUTPUT.write_text(codec_text, encoding="utf-8")
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(text, encoding="utf-8")


if __name__ == "__main__":
    main()
