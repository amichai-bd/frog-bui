"""Translate host text into PS/2 Set-2 make and break bytes."""

from __future__ import annotations


LEFT_SHIFT = 0x12
BREAK = 0xF0

_LETTER_CODES = {
    "a": 0x1C, "b": 0x32, "c": 0x21, "d": 0x23, "e": 0x24,
    "f": 0x2B, "g": 0x34, "h": 0x33, "i": 0x43, "j": 0x3B,
    "k": 0x42, "l": 0x4B, "m": 0x3A, "n": 0x31, "o": 0x44,
    "p": 0x4D, "q": 0x15, "r": 0x2D, "s": 0x1B, "t": 0x2C,
    "u": 0x3C, "v": 0x2A, "w": 0x1D, "x": 0x22, "y": 0x35,
    "z": 0x1A,
}

_PLAIN_SHIFTED = {
    "1": (0x16, "!"), "2": (0x1E, "@"), "3": (0x26, "#"),
    "4": (0x25, "$"), "5": (0x2E, "%"), "6": (0x36, "^"),
    "7": (0x3D, "&"), "8": (0x3E, "*"), "9": (0x46, "("),
    "0": (0x45, ")"), "`": (0x0E, "~"), "-": (0x4E, "_"),
    "=": (0x55, "+"), "[": (0x54, "{"), "]": (0x5B, "}"),
    "\\": (0x5D, "|"), ";": (0x4C, ":"), "'": (0x52, '"'),
    ",": (0x41, "<"), ".": (0x49, ">"), "/": (0x4A, "?"),
}

_DIRECT_CODES = {" ": 0x29, "\t": 0x0D, "\r": 0x5A, "\n": 0x5A,
                 "\b": 0x66, "\x1b": 0x76}


def encode_character(character: str) -> list[int]:
    """Return a complete Set-2 make/break sequence for one character."""

    if len(character) != 1:
        raise ValueError("PS/2 character conversion requires exactly one character")
    shifted = False
    if character in _DIRECT_CODES:
        code = _DIRECT_CODES[character]
    elif character.lower() in _LETTER_CODES:
        code = _LETTER_CODES[character.lower()]
        shifted = character.isupper()
    else:
        code = -1
        for plain, (candidate, shifted_character) in _PLAIN_SHIFTED.items():
            if character == plain:
                code = candidate
                break
            if character == shifted_character:
                code = candidate
                shifted = True
                break
        if code < 0:
            raise ValueError(
                f"character U+{ord(character):04X} has no supported Set-2 mapping"
            )

    sequence = [code, BREAK, code]
    if shifted:
        sequence = [LEFT_SHIFT, *sequence, BREAK, LEFT_SHIFT]
    return sequence


def encode_text(text: str, append_enter: bool = False) -> list[int]:
    """Return ordered Set-2 bytes for text and an optional final Enter."""

    encoded: list[int] = []
    for character in text:
        encoded.extend(encode_character(character))
    if append_enter:
        encoded.extend(encode_character("\r"))
    return encoded


def packet_chunks(scan_codes: list[int]) -> list[list[int]]:
    """Split scan codes into the protocol's one-to-four-byte payloads."""

    return [scan_codes[index:index + 4] for index in range(0, len(scan_codes), 4)]
