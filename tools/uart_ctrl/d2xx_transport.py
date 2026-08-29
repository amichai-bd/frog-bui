"""Low-latency Windows FTDI D2XX transport for FROG UART packets."""

from __future__ import annotations

import ctypes
import sys
import time
from ctypes import byref, c_char, c_ulong, c_ubyte, c_ushort, c_void_p
from pathlib import Path
from typing import Optional, Type

try:
    from .protocol import PACKET_BYTES, ProtocolError, Response
except ImportError:  # pragma: no cover - direct script compatibility.
    from protocol import PACKET_BYTES, ProtocolError, Response  # type: ignore


FT_OK = 0
FT_OPEN_BY_SERIAL_NUMBER = 1
FT_PURGE_RX_TX = 3
FT_BITS_8 = 8
FT_STOP_BITS_1 = 0
FT_PARITY_NONE = 0
FT_FLOW_NONE = 0
D2XX_LATENCY_MS = 1
D2XX_USB_TRANSFER_BYTES = 65536


class D2XXTransport:
    """Exchange fixed packets through one FTDI UART at low USB latency."""

    backend = "d2xx"

    def __init__(
        self,
        port: str,
        baud: int,
        timeout: float,
        error_type: Type[Exception],
        timeout_type: Type[Exception],
        dll_path: Optional[Path] = None,
    ) -> None:
        if sys.platform != "win32":
            raise error_type("D2XX transport is supported only on Windows")
        self.port = port
        self.timeout = timeout
        self._error_type = error_type
        self._timeout_type = timeout_type
        self._handle = c_void_p()
        try:
            self._dll = ctypes.WinDLL(
                str(dll_path or Path(r"C:\Windows\System32\ftd2xx.dll"))
            )
        except OSError as exc:
            raise error_type(
                "FTDI D2XX driver was not found; use --transport serial or "
                "install the FTDI D2XX driver"
            ) from exc
        self._configure_signatures()
        serial_number = self._resolve_serial(port)
        self._check(
            "open",
            self._dll.FT_OpenEx(
                serial_number.encode("ascii"),
                FT_OPEN_BY_SERIAL_NUMBER,
                byref(self._handle),
            ),
        )
        try:
            self._check("reset", self._dll.FT_ResetDevice(self._handle))
            self._check("baud", self._dll.FT_SetBaudRate(self._handle, baud))
            self._check(
                "format",
                self._dll.FT_SetDataCharacteristics(
                    self._handle, FT_BITS_8, FT_STOP_BITS_1, FT_PARITY_NONE
                ),
            )
            self._check(
                "flow control",
                self._dll.FT_SetFlowControl(self._handle, FT_FLOW_NONE, 0, 0),
            )
            self._check(
                "USB transfer size",
                self._dll.FT_SetUSBParameters(
                    self._handle,
                    D2XX_USB_TRANSFER_BYTES,
                    D2XX_USB_TRANSFER_BYTES,
                ),
            )
            self._check(
                "latency",
                self._dll.FT_SetLatencyTimer(self._handle, D2XX_LATENCY_MS),
            )
            timeout_ms = max(1, int(timeout * 1000))
            self._check(
                "timeouts",
                self._dll.FT_SetTimeouts(self._handle, timeout_ms, timeout_ms),
            )
            self._check("purge", self._dll.FT_Purge(self._handle, FT_PURGE_RX_TX))
        except Exception:
            self.close()
            raise

    def _configure_signatures(self) -> None:
        self._dll.FT_OpenEx.argtypes = [
            ctypes.c_char_p,
            c_ulong,
            ctypes.POINTER(c_void_p),
        ]
        self._dll.FT_OpenEx.restype = c_ulong
        for name in ("FT_Close", "FT_ResetDevice"):
            function = getattr(self._dll, name)
            function.argtypes = [c_void_p]
            function.restype = c_ulong
        self._dll.FT_SetBaudRate.argtypes = [c_void_p, c_ulong]
        self._dll.FT_SetBaudRate.restype = c_ulong
        self._dll.FT_SetDataCharacteristics.argtypes = [
            c_void_p,
            c_ubyte,
            c_ubyte,
            c_ubyte,
        ]
        self._dll.FT_SetDataCharacteristics.restype = c_ulong
        self._dll.FT_SetFlowControl.argtypes = [
            c_void_p,
            c_ushort,
            c_ubyte,
            c_ubyte,
        ]
        self._dll.FT_SetFlowControl.restype = c_ulong
        self._dll.FT_SetUSBParameters.argtypes = [c_void_p, c_ulong, c_ulong]
        self._dll.FT_SetUSBParameters.restype = c_ulong
        self._dll.FT_SetLatencyTimer.argtypes = [c_void_p, c_ubyte]
        self._dll.FT_SetLatencyTimer.restype = c_ulong
        self._dll.FT_SetTimeouts.argtypes = [c_void_p, c_ulong, c_ulong]
        self._dll.FT_SetTimeouts.restype = c_ulong
        self._dll.FT_Purge.argtypes = [c_void_p, c_ulong]
        self._dll.FT_Purge.restype = c_ulong
        self._dll.FT_Write.argtypes = [
            c_void_p,
            c_void_p,
            c_ulong,
            ctypes.POINTER(c_ulong),
        ]
        self._dll.FT_Write.restype = c_ulong
        self._dll.FT_Read.argtypes = [
            c_void_p,
            c_void_p,
            c_ulong,
            ctypes.POINTER(c_ulong),
        ]
        self._dll.FT_Read.restype = c_ulong
        self._dll.FT_CreateDeviceInfoList.argtypes = [ctypes.POINTER(c_ulong)]
        self._dll.FT_CreateDeviceInfoList.restype = c_ulong
        self._dll.FT_GetDeviceInfoDetail.argtypes = [
            c_ulong,
            ctypes.POINTER(c_ulong),
            ctypes.POINTER(c_ulong),
            ctypes.POINTER(c_ulong),
            ctypes.POINTER(c_ulong),
            ctypes.POINTER(c_char),
            ctypes.POINTER(c_char),
            ctypes.POINTER(c_void_p),
        ]
        self._dll.FT_GetDeviceInfoDetail.restype = c_ulong

    def _check(self, operation: str, status: int) -> None:
        if status != FT_OK:
            raise self._error_type(f"D2XX {operation} failed with status {status}")

    def _devices(self) -> list[tuple[str, str]]:
        count = c_ulong()
        self._check(
            "device enumeration", self._dll.FT_CreateDeviceInfoList(byref(count))
        )
        devices: list[tuple[str, str]] = []
        for index in range(count.value):
            flags = c_ulong()
            device_type = c_ulong()
            device_id = c_ulong()
            location = c_ulong()
            serial = (c_char * 16)()
            description = (c_char * 64)()
            handle = c_void_p()
            self._check(
                "device detail",
                self._dll.FT_GetDeviceInfoDetail(
                    index,
                    byref(flags),
                    byref(device_type),
                    byref(device_id),
                    byref(location),
                    serial,
                    description,
                    byref(handle),
                ),
            )
            devices.append(
                (serial.value.decode("ascii"), description.value.decode("ascii"))
            )
        return devices

    def _resolve_serial(self, port: str) -> str:
        devices = self._devices()
        for serial, _ in devices:
            if port.casefold() == serial.casefold():
                return serial
        if port.upper().startswith("COM"):
            mapped = self._serial_for_com_port(port, devices)
            if mapped is not None:
                return mapped
        candidates = [
            serial
            for serial, description in devices
            if "usb-blaster" not in description.casefold()
        ]
        if len(candidates) == 1:
            return candidates[0]
        available = ", ".join(
            f"{serial} ({description})" for serial, description in devices
        )
        raise self._error_type(
            f"cannot map {port!r} to one FTDI UART device; available D2XX "
            f"devices: {available or 'none'}"
        )

    def _serial_for_com_port(
        self, port: str, devices: list[tuple[str, str]]
    ) -> Optional[str]:
        try:
            import winreg

            root = winreg.OpenKey(
                winreg.HKEY_LOCAL_MACHINE,
                r"SYSTEM\CurrentControlSet\Enum\FTDIBUS",
            )
            with root:
                index = 0
                while True:
                    try:
                        device_key_name = winreg.EnumKey(root, index)
                    except OSError:
                        break
                    index += 1
                    try:
                        params_path = device_key_name + r"\0000\Device Parameters"
                        with winreg.OpenKey(root, params_path) as params:
                            port_name, _ = winreg.QueryValueEx(params, "PortName")
                    except OSError:
                        continue
                    if str(port_name).casefold() != port.casefold():
                        continue
                    encoded_serial = device_key_name.rsplit("+", 1)[-1]
                    for serial, _ in devices:
                        if encoded_serial.casefold() in {
                            serial.casefold(),
                            (serial + "A").casefold(),
                        }:
                            return serial
        except OSError:
            return None
        return None

    def __enter__(self) -> "D2XXTransport":
        return self

    def __exit__(self, exc_type: object, exc: object, traceback: object) -> None:
        self.close()

    def close(self) -> None:
        if self._handle.value is not None:
            self._dll.FT_Close(self._handle)
            self._handle = c_void_p()

    def _read_exact(self, size: int) -> bytes:
        received = bytearray()
        deadline = time.monotonic() + self.timeout
        while len(received) < size:
            if time.monotonic() >= deadline:
                raise self._timeout_type(
                    f"timed out on D2XX {self.port} after receiving "
                    f"{len(received)}/{size} bytes"
                )
            buffer = ctypes.create_string_buffer(size - len(received))
            count = c_ulong()
            self._check(
                "read",
                self._dll.FT_Read(self._handle, buffer, len(buffer), byref(count)),
            )
            if count.value == 0:
                raise self._timeout_type(
                    f"timed out on D2XX {self.port} after receiving "
                    f"{len(received)}/{size} bytes"
                )
            received.extend(buffer.raw[: count.value])
        return bytes(received)

    def exchange(self, packet: bytes, response_count: int) -> list[bytes]:
        buffer = ctypes.create_string_buffer(packet)
        written = c_ulong()
        self._check(
            "write",
            self._dll.FT_Write(self._handle, buffer, len(packet), byref(written)),
        )
        if written.value != len(packet):
            raise self._error_type(
                f"D2XX write accepted {written.value}/{len(packet)} packet bytes"
            )
        responses: list[bytes] = []
        for _ in range(response_count):
            response_packet = self._read_exact(PACKET_BYTES)
            responses.append(response_packet)
            try:
                Response.decode(
                    response_packet, expected_sequence=packet[3]
                ).ensure_ok()
            except ProtocolError:
                break
        return responses
