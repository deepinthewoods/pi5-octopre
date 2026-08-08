#!/usr/bin/env python3
"""Host-side checks for the dual-address ADS7830-compatible firmware."""


def command_to_channel(command: int) -> int:
    selection = (command >> 4) & 7
    return ((selection << 1) & 6) | (selection >> 2)


def command_for_channel(channel: int) -> int:
    # Single ended, internal reference off / converter on (PD0=1).
    selection = ((channel >> 1) | ((channel & 1) << 2)) & 7
    return 0x84 | (selection << 4)


for expected in range(8):
    command = command_for_channel(expected)
    actual = command_to_channel(command)
    assert actual == expected, (expected, hex(command), actual)

address_to_bank = {0x48: 0, 0x49: 1}
samples = [[bank * 8 + channel for channel in range(8)] for bank in range(2)]
for address, bank in address_to_bank.items():
    for channel in range(8):
        command = command_for_channel(channel)
        result = samples[bank][command_to_channel(command)]
        assert result == bank * 8 + channel

print("ADS7830 command mapping and dual-address banks 0x48/0x49: pass")
