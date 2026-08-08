#!/usr/bin/env python3
"""Host-side check of the ADS7830 command mapping implemented in firmware."""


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

print("ADS7830 single-ended command mapping: channels 0-7 pass")
