"""FROG UART/debug fixed-packet protocol helpers.

This module intentionally has no serial or third-party dependency.  Hosted
tests and dry-run callers can therefore validate the complete wire contract
without importing or opening a hardware transport.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import IntEnum
from typing import Optional


REQUEST_SOF = 0xA5
RESPONSE_SOF = 0x5A
PROTOCOL_VERSION = 0x01
PACKET_BYTES = 16
CRC_BYTES = 14
CRC16_INITIAL = 0xFFFF
CRC16_POLYNOMIAL = 0x1021
MAX_BURST_WORDS = 16
MEMORY_BYTE_ENABLES = frozenset({0x1, 0x2, 0x4, 0x8, 0x3, 0xC, 0xF})
APPLICATION_INPUT_BYTE_ENABLES = frozenset({0x1, 0x3, 0x7, 0xF})
RESPONSE_BYTE_ENABLES = MEMORY_BYTE_ENABLES | APPLICATION_INPUT_BYTE_ENABLES


class Opcode(IntEnum):
    READ = 0x00
    WRITE = 0x01
    BURST_READ = 0x02
    BURST_WRITE = 0x03
    HALT = 0x10
    RESET_PC = 0x11
    RESUME = 0x12
    LOAD_IMAGE = 0x13
    APPLICATION_INPUT = 0x20
    PS2_INPUT = 0x21
    PING = 0x7F


class Status(IntEnum):
    OK = 0x00
    MALFORMED = 0x01
    UNSUPPORTED_VERSION = 0x02
    UNKNOWN_OPCODE = 0x03
    MISALIGNED_ADDRESS = 0x04
    DECODE_MISS = 0x05
    READ_ONLY_WRITE = 0x06
    ILLEGAL_BYTE_ENABLE = 0x07
    CRC_ERROR = 0x08
    BUSY = 0x09
    HALT_REQUIRED = 0x0A
    MEMORY_ERROR = 0x0B


OPCODE_NAMES = {
    Opcode.READ: "read",
    Opcode.WRITE: "write",
    Opcode.BURST_READ: "burst-read",
    Opcode.BURST_WRITE: "burst-write",
    Opcode.HALT: "halt",
    Opcode.RESET_PC: "reset-pc",
    Opcode.RESUME: "resume",
    Opcode.LOAD_IMAGE: "load-image",
    Opcode.APPLICATION_INPUT: "application-input",
    Opcode.PS2_INPUT: "ps2-input",
    Opcode.PING: "ping",
}

MEMORY_OPCODES = frozenset({
    Opcode.READ,
    Opcode.WRITE,
    Opcode.BURST_READ,
    Opcode.BURST_WRITE,
    Opcode.LOAD_IMAGE,
})

STATUS_NAMES = {
    Status.OK: "ok",
    Status.MALFORMED: "malformed",
    Status.UNSUPPORTED_VERSION: "unsupported-version",
    Status.UNKNOWN_OPCODE: "unknown-opcode",
    Status.MISALIGNED_ADDRESS: "misaligned-address",
    Status.DECODE_MISS: "decode-miss",
    Status.READ_ONLY_WRITE: "read-only-write",
    Status.ILLEGAL_BYTE_ENABLE: "illegal-byte-enable",
    Status.CRC_ERROR: "crc-error",
    Status.BUSY: "busy",
    Status.HALT_REQUIRED: "halt-required",
    Status.MEMORY_ERROR: "memory-error",
}


class ProtocolError(Exception):
    """A deterministic wire-contract failure."""

    kind = "protocol-error"
    remediation = "Check the target protocol version and capture the raw UART packet."


class PacketCRCError(ProtocolError):
    kind = "crc-error"
    remediation = "Check baud/clock settings and UART signal integrity, then retry explicitly."


class PacketSequenceError(ProtocolError):
    kind = "sequence-error"
    remediation = "Flush stale UART input and retry the command explicitly."


class TargetStatusError(ProtocolError):
    kind = "target-status-error"

    def __init__(self, response: "Response") -> None:
        self.response = response
        status_name = STATUS_NAMES[response.status]
        self.remediation = _status_remediation(response.status)
        super().__init__(
            f"target returned {status_name} (0x{int(response.status):02x}) "
            f"for sequence 0x{response.sequence:02x}"
        )


def _status_remediation(status: Status) -> str:
    return {
        Status.MALFORMED: "Check address alignment, byte enable, and burst length.",
        Status.UNSUPPORTED_VERSION: "Use a CLI and target that both implement protocol version 1.",
        Status.UNKNOWN_OPCODE: "Use one of the documented UART CLI commands.",
        Status.MISALIGNED_ADDRESS: "Use a 32-bit word-aligned address.",
        Status.DECODE_MISS: "Use an address declared in cfg/memory_map.yaml.",
        Status.READ_ONLY_WRITE: "Read this address or select a writable target register.",
        Status.ILLEGAL_BYTE_ENABLE: "Use one byte lane, an aligned halfword, or 0xf.",
        Status.CRC_ERROR: "Check the generated packet CRC and UART link integrity.",
        Status.BUSY: "Wait for the active target command to finish, then retry explicitly.",
        Status.HALT_REQUIRED: "Run halt before memory, reset-PC, or image operations.",
        Status.MEMORY_ERROR: "Check the addressed memory region and target memory response.",
        Status.OK: "No remediation is required.",
    }[status]


def crc16_ccitt(data: bytes) -> int:
    """Return the non-reflected CRC-16/CCITT used by the RTL package."""

    crc = CRC16_INITIAL
    for byte in data:
        crc ^= byte << 8
        for _ in range(8):
            crc = ((crc << 1) ^ CRC16_POLYNOMIAL) & 0xFFFF if crc & 0x8000 else (crc << 1) & 0xFFFF
    return crc


def _check_unsigned(name: str, value: int, bits: int) -> None:
    if not 0 <= value < (1 << bits):
        raise ValueError(f"{name} must fit in {bits} unsigned bits")


def _check_common(address: int, data: int, byte_enable: int, burst_length: int) -> None:
    _check_unsigned("address", address, 32)
    _check_unsigned("data", data, 32)
    _check_unsigned("byte enable", byte_enable, 4)
    if byte_enable not in RESPONSE_BYTE_ENABLES:
        raise ValueError("byte enable is not a supported protocol value")
    if not 1 <= burst_length <= MAX_BURST_WORDS:
        raise ValueError(f"burst length must be between 1 and {MAX_BURST_WORDS} words")


def _check_request_byte_enable(opcode: Opcode, byte_enable: int) -> None:
    if opcode in (Opcode.APPLICATION_INPUT, Opcode.PS2_INPUT):
        legal_values = APPLICATION_INPUT_BYTE_ENABLES
    elif opcode in MEMORY_OPCODES:
        legal_values = MEMORY_BYTE_ENABLES
    else:
        legal_values = RESPONSE_BYTE_ENABLES
    if byte_enable not in legal_values:
        raise ValueError(
            f"byte enable 0x{byte_enable:x} is not legal for {OPCODE_NAMES[opcode]}"
        )


@dataclass(frozen=True)
class Request:
    opcode: Opcode
    sequence: int
    address: int = 0
    data: int = 0
    byte_enable: int = 0xF
    burst_length: int = 1

    def encode(self) -> bytes:
        _check_unsigned("sequence", self.sequence, 8)
        _check_common(self.address, self.data, self.byte_enable, self.burst_length)
        _check_request_byte_enable(self.opcode, self.byte_enable)
        packet = bytearray(PACKET_BYTES)
        packet[0] = REQUEST_SOF
        packet[1] = PROTOCOL_VERSION
        packet[2] = int(self.opcode)
        packet[3] = self.sequence
        packet[4:8] = self.address.to_bytes(4, "little")
        packet[8:12] = self.data.to_bytes(4, "little")
        packet[12] = self.byte_enable
        packet[13] = self.burst_length
        packet[14:16] = crc16_ccitt(packet[:CRC_BYTES]).to_bytes(2, "little")
        return bytes(packet)

    def to_dict(self) -> dict:
        packet = self.encode()
        return {
            "sequence": self.sequence,
            "opcode": {"name": OPCODE_NAMES[self.opcode], "value": int(self.opcode)},
            "address": self.address,
            "data": self.data,
            "byte_enable": self.byte_enable,
            "burst_length": self.burst_length,
            "crc": int.from_bytes(packet[14:16], "little"),
            "packet_hex": packet.hex(),
        }


@dataclass(frozen=True)
class Response:
    status: Status
    sequence: int
    address: int
    data: int
    byte_enable: int
    burst_length: int
    crc: int
    packet_hex: str

    @classmethod
    def decode(cls, packet: bytes, expected_sequence: Optional[int] = None) -> "Response":
        if len(packet) != PACKET_BYTES:
            raise ProtocolError(f"response must contain exactly {PACKET_BYTES} bytes; received {len(packet)}")
        if packet[0] != RESPONSE_SOF:
            raise ProtocolError(f"response SOF is 0x{packet[0]:02x}; expected 0x{RESPONSE_SOF:02x}")
        if packet[1] != PROTOCOL_VERSION:
            raise ProtocolError(
                f"response protocol version is {packet[1]}; expected {PROTOCOL_VERSION}"
            )
        if packet[12] & 0xF0:
            raise ProtocolError("response byte-enable reserved bits are nonzero")
        received_crc = int.from_bytes(packet[14:16], "little")
        expected_crc = crc16_ccitt(packet[:CRC_BYTES])
        if received_crc != expected_crc:
            raise PacketCRCError(
                f"response CRC is 0x{received_crc:04x}; expected 0x{expected_crc:04x}"
            )
        if expected_sequence is not None and packet[3] != expected_sequence:
            raise PacketSequenceError(
                f"response sequence is 0x{packet[3]:02x}; expected 0x{expected_sequence:02x}"
            )
        try:
            status = Status(packet[2])
        except ValueError as exc:
            raise ProtocolError(f"response contains unknown status 0x{packet[2]:02x}") from exc
        response = cls(
            status=status,
            sequence=packet[3],
            address=int.from_bytes(packet[4:8], "little"),
            data=int.from_bytes(packet[8:12], "little"),
            byte_enable=packet[12],
            burst_length=packet[13],
            crc=received_crc,
            packet_hex=packet.hex(),
        )
        if response.status == Status.OK:
            try:
                _check_common(
                    response.address,
                    response.data,
                    response.byte_enable,
                    response.burst_length,
                )
            except ValueError as exc:
                raise ProtocolError(f"OK response contains invalid fields: {exc}") from exc
        return response

    def ensure_ok(self) -> None:
        if self.status != Status.OK:
            raise TargetStatusError(self)

    def to_dict(self) -> dict:
        return {
            "sequence": self.sequence,
            "status": {"name": STATUS_NAMES[self.status], "value": int(self.status)},
            "address": self.address,
            "data": self.data,
            "byte_enable": self.byte_enable,
            "burst_length": self.burst_length,
            "crc": self.crc,
            "packet_hex": self.packet_hex,
        }
