"""
device_manager.py — Enumerate output/input devices and switch default output.

Key fixes vs previous:
- pycaw state is AudioDeviceState enum, NOT int 1. We check `.Active` or
  compare the string representation.
- get_output_devices() now only returns render (output) devices by checking
  that the device ID starts with '{0.0.0.' (render) vs '{0.0.1.' (capture).
- get_input_devices() uses sounddevice for simple, reliable enumeration.
- Test-audio device lookup uses WASAPI host API (hostapi index 2 on most
  Windows systems) for guaranteed playback with sounddevice.
"""
from __future__ import annotations

import ctypes
from dataclasses import dataclass
from typing import List, Optional

import comtypes
import comtypes.client
from comtypes import CLSCTX_INPROC_SERVER, GUID, IUnknown, HRESULT


# ─── IPolicyConfig ─────────────────────────────────────────────────────────────

CLSID_PolicyConfigClient = GUID("{870AF99C-171D-4F9E-AF0D-E63DF40C2BC9}")


class IPolicyConfig(IUnknown):
    """Undocumented COM interface Windows uses to switch default audio devices."""
    _iid_ = GUID("{F8679F50-850A-41CF-9C72-430F290290C8}")
    _methods_ = [
        comtypes.COMMETHOD([], HRESULT, "GetMixFormat",
            (["in"],  ctypes.c_wchar_p,                "pwstrDeviceId"),
            (["out"], ctypes.POINTER(ctypes.c_void_p), "ppFormat")),
        comtypes.COMMETHOD([], HRESULT, "GetDeviceFormat",
            (["in"],  ctypes.c_wchar_p,                "pwstrDeviceId"),
            (["in"],  ctypes.c_int,                    "bDefault"),
            (["out"], ctypes.POINTER(ctypes.c_void_p), "ppFormat")),
        comtypes.COMMETHOD([], HRESULT, "ResetDeviceFormat",
            (["in"],  ctypes.c_wchar_p,                "pwstrDeviceId")),
        comtypes.COMMETHOD([], HRESULT, "SetDeviceFormat",
            (["in"],  ctypes.c_wchar_p,                "pwstrDeviceId"),
            (["in"],  ctypes.c_void_p,                 "pEndpointFormat"),
            (["in"],  ctypes.c_void_p,                 "pMixFormat")),
        comtypes.COMMETHOD([], HRESULT, "GetProcessingPeriod",
            (["in"],  ctypes.c_wchar_p,                  "pwstrDeviceId"),
            (["in"],  ctypes.c_int,                      "bDefault"),
            (["out"], ctypes.POINTER(ctypes.c_longlong),  "pmftDefaultPeriod"),
            (["out"], ctypes.POINTER(ctypes.c_longlong),  "pmftMinimumPeriod")),
        comtypes.COMMETHOD([], HRESULT, "SetProcessingPeriod",
            (["in"],  ctypes.c_wchar_p,                    "pwstrDeviceId"),
            (["in"],  ctypes.POINTER(ctypes.c_longlong),   "pmftPeriod")),
        comtypes.COMMETHOD([], HRESULT, "GetShareMode",
            (["in"],  ctypes.c_wchar_p,              "pwstrDeviceId"),
            (["out"], ctypes.POINTER(ctypes.c_int),  "pMode")),
        comtypes.COMMETHOD([], HRESULT, "SetShareMode",
            (["in"],  ctypes.c_wchar_p,              "pwstrDeviceId"),
            (["in"],  ctypes.c_int,                  "mode")),
        comtypes.COMMETHOD([], HRESULT, "GetPropertyValue",
            (["in"],  ctypes.c_wchar_p,                "pwstrDeviceId"),
            (["in"],  ctypes.c_int,                    "bFxStore"),
            (["in"],  ctypes.c_void_p,                 "pKey"),
            (["out"], ctypes.POINTER(ctypes.c_void_p), "pValue")),
        comtypes.COMMETHOD([], HRESULT, "SetPropertyValue",
            (["in"],  ctypes.c_wchar_p,                "pwstrDeviceId"),
            (["in"],  ctypes.c_int,                    "bFxStore"),
            (["in"],  ctypes.c_void_p,                 "pKey"),
            (["in"],  ctypes.c_void_p,                 "pValue")),
        comtypes.COMMETHOD([], HRESULT, "SetDefaultEndpoint",
            (["in"],  ctypes.c_wchar_p,                "pwstrDeviceId"),
            (["in"],  ctypes.c_uint,                   "role")),
        comtypes.COMMETHOD([], HRESULT, "SetEndpointVisibility",
            (["in"],  ctypes.c_wchar_p,                "pwstrDeviceId"),
            (["in"],  ctypes.c_int,                    "bVisible")),
    ]


# ─── AudioDevice dataclass ─────────────────────────────────────────────────────

@dataclass
class AudioDevice:
    id: str           # Windows device ID (for IPolicyConfig)
    name: str         # friendly display name
    is_default: bool
    flow: str         # "output" or "input"
    sd_index: int = -1  # sounddevice device index (-1 if unknown)


# ─── Helpers ───────────────────────────────────────────────────────────────────

def _is_active(device) -> bool:
    """
    pycaw returns state as AudioDeviceState enum, not int.
    Handle both enum and raw int (future-proof).
    """
    state = device.state
    state_str = str(state).lower()
    # Matches "AudioDeviceState.Active" or integer 1
    return "active" in state_str or state == 1


def _is_render_device(device) -> bool:
    """
    Render (output) devices have IDs starting with '{0.0.0.'
    Capture (input) devices have IDs starting with '{0.0.1.'
    """
    dev_id = str(device.id or "")
    return dev_id.startswith("{0.0.0.")


def _get_default_output_name() -> str:
    """Get the friendly name of the current default output device."""
    try:
        from pycaw.pycaw import AudioUtilities
        # GetSpeakers returns the default render endpoint
        speakers = AudioUtilities.GetSpeakers()
        # Try OpenPropertyStore to get FriendlyName
        try:
            class PK(ctypes.Structure):
                _fields_ = [("fmtid", GUID), ("pid", ctypes.c_ulong)]
            class PV(ctypes.Structure):
                _fields_ = [
                    ("vt",   ctypes.c_ushort), ("p1", ctypes.c_ushort),
                    ("p2",   ctypes.c_ushort), ("p3", ctypes.c_ushort),
                    ("data", ctypes.c_wchar_p), ("_x", ctypes.c_void_p),
                ]
            props = speakers.OpenPropertyStore(0)
            key = PK(fmtid=GUID("{A45C254E-DF1C-4EFD-8020-67D146A850E0}"), pid=14)
            pv = PV()
            props.GetValue(ctypes.byref(key), ctypes.byref(pv))
            name = pv.data or ""
            try:
                ctypes.windll.ole32.PropVariantClear(ctypes.byref(pv))
            except Exception:
                pass
            return name
        except Exception:
            pass
    except Exception:
        pass
    return ""


def _get_sd_wasapi_hostapi() -> int:
    """Return the sounddevice host API index for WASAPI (preferred for clean playback)."""
    try:
        import sounddevice as sd
        for i, ha in enumerate(sd.query_hostapis()):
            if "wasapi" in ha["name"].lower():
                return i
    except Exception:
        pass
    return -1   # -1 means let sounddevice choose


def _build_sd_name_to_index(output: bool = True) -> dict[str, int]:
    """
    Build a mapping of sounddevice device name → index, preferring WASAPI.
    This is used by test_audio.py to find the right device for playback/capture.
    """
    try:
        import sounddevice as sd
        wasapi_idx = _get_sd_wasapi_hostapi()
        ch_key = "max_output_channels" if output else "max_input_channels"
        # First pass: WASAPI devices
        result: dict[str, int] = {}
        for i, dev in enumerate(sd.query_devices()):
            if dev[ch_key] > 0:
                name = dev["name"]
                # Prefer WASAPI; only add non-WASAPI if name not yet seen
                if dev["hostapi"] == wasapi_idx:
                    result[name] = i
                elif name not in result:
                    result[name] = i
        return result
    except Exception:
        return {}


# ─── Public API ────────────────────────────────────────────────────────────────

def get_output_devices() -> List[AudioDevice]:
    """
    Return all ACTIVE audio render (output/playback) endpoints.
    Filters by state == Active and render ID prefix {0.0.0.
    """
    devices: List[AudioDevice] = []
    try:
        from pycaw.pycaw import AudioUtilities
        default_name = _get_default_output_name()
        sd_map = _build_sd_name_to_index(output=True)

        for d in AudioUtilities.GetAllDevices():
            try:
                if not _is_active(d):
                    continue
                if not _is_render_device(d):
                    continue
                name   = d.FriendlyName or ""
                dev_id = str(d.id or "")
                if not name:
                    continue
                # Find matching sounddevice index (for test audio)
                sd_idx = -1
                for sd_name, idx in sd_map.items():
                    # Partial match: pycaw name contains sounddevice name or vice versa
                    if (sd_name.lower() in name.lower() or
                            name.lower() in sd_name.lower()):
                        sd_idx = idx
                        break
                devices.append(AudioDevice(
                    id=dev_id,
                    name=name,
                    is_default=(name == default_name),
                    flow="output",
                    sd_index=sd_idx,
                ))
            except Exception:
                continue
    except Exception as e:
        print(f"[DeviceManager] get_output_devices error: {e}")

    # Mark first as default if none is marked
    if devices and not any(d.is_default for d in devices):
        devices[0].is_default = True

    if not devices:
        devices.append(AudioDevice(
            id="", name="Default Output", is_default=True, flow="output", sd_index=-1
        ))
    return devices


def get_input_devices() -> List[AudioDevice]:
    """
    Return all active audio capture (input/microphone) endpoints.
    Uses sounddevice for simple reliable enumeration.
    """
    devices: List[AudioDevice] = []
    try:
        import sounddevice as sd
        wasapi_idx = _get_sd_wasapi_hostapi()
        default_info = sd.query_devices(kind="input") or {}
        default_name = default_info.get("name", "") if isinstance(default_info, dict) else ""
        seen: set[str] = set()
        # Prefer WASAPI devices; skip duplicates
        for i, dev in enumerate(sd.query_devices()):
            if dev["max_input_channels"] > 0:
                name = dev["name"]
                api  = dev["hostapi"]
                # Skip non-WASAPI if we already have this name via WASAPI
                if name in seen and api != wasapi_idx:
                    continue
                seen.add(name)
                devices.append(AudioDevice(
                    id=name,
                    name=name,
                    is_default=(name == default_name),
                    flow="input",
                    sd_index=i,
                ))
    except Exception as e:
        print(f"[DeviceManager] get_input_devices error: {e}")

    if not devices:
        devices.append(AudioDevice(
            id="", name="Default Microphone", is_default=True, flow="input", sd_index=-1
        ))
    return devices


def get_default_output() -> Optional[AudioDevice]:
    devs = get_output_devices()
    for d in devs:
        if d.is_default:
            return d
    return devs[0] if devs else None


def get_default_input() -> Optional[AudioDevice]:
    devs = get_input_devices()
    for d in devs:
        if d.is_default:
            return d
    return devs[0] if devs else None


def set_default_device(device_id: str) -> bool:
    """
    Switch the Windows default audio output device via IPolicyConfig.
    Sets all three ERole values (Console, Multimedia, Communications).
    """
    if not device_id:
        return False
    try:
        comtypes.CoInitialize()
        policy = comtypes.client.CreateObject(
            CLSID_PolicyConfigClient,
            clsctx=CLSCTX_INPROC_SERVER,
            interface=IPolicyConfig,
        )
        for role in (0, 1, 2):  # eConsole, eMultimedia, eCommunications
            policy.SetDefaultEndpoint(device_id, role)
        return True
    except Exception as e:
        print(f"[DeviceManager] set_default_device error: {e}")
        return False
