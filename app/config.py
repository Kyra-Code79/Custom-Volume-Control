"""
config.py — Load and save user settings to config.json.
"""
from __future__ import annotations

import json
import os
import sys
from dataclasses import dataclass, field, asdict
from typing import Dict, Optional

def get_base_path() -> str:
    """Get the absolute path to the resource, works for dev and for PyInstaller"""
    try:
        # PyInstaller creates a temp folder and stores path in _MEIPASS
        base_path = sys._MEIPASS
    except Exception:
        base_path = os.path.dirname(os.path.dirname(__file__))
    return base_path

CONFIG_PATH = os.path.join(get_base_path(), "config.json")


@dataclass
class HotkeyConfig:
    mute_all:    str = "ctrl+alt+m"
    volume_up:   str = "ctrl+alt+up"
    volume_down: str = "ctrl+alt+down"


@dataclass
class Config:
    start_minimized:   bool = True
    launch_on_startup: bool = False
    output_device_id:  Optional[str] = None
    ui_scale:          str = "default"
    hotkeys: HotkeyConfig = field(default_factory=HotkeyConfig)
    # Per-app hotkeys: process_name → hotkey combo
    app_hotkeys: Dict[str, str]   = field(default_factory=dict)
    # Manually pinned apps: process_name → desired volume (0.0–1.0)
    pinned_apps: Dict[str, float] = field(default_factory=dict)

    # ---------- persistence ----------

    def save(self) -> None:
        data = asdict(self)
        with open(CONFIG_PATH, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)

    @classmethod
    def load(cls) -> "Config":
        if not os.path.exists(CONFIG_PATH):
            return cls()
        try:
            with open(CONFIG_PATH, "r", encoding="utf-8") as f:
                data = json.load(f)
            hk_data    = data.pop("hotkeys", {})
            app_hk     = data.pop("app_hotkeys", {})
            pinned     = data.pop("pinned_apps", {})
            cfg            = cls(**data)
            cfg.hotkeys    = HotkeyConfig(**hk_data)
            cfg.app_hotkeys = app_hk
            cfg.pinned_apps = {k: float(v) for k, v in pinned.items()}
            return cfg
        except Exception:
            return cls()

    # ---------- Windows startup ----------

    def set_launch_on_startup(self, enabled: bool) -> None:
        import winreg, sys
        app_name   = "VolumeControl"
        script     = os.path.abspath(
            os.path.join(os.path.dirname(__file__), "..", "main.py")
        )
        python_exe = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
        key_path   = r"Software\Microsoft\Windows\CurrentVersion\Run"
        try:
            key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, key_path,
                                 0, winreg.KEY_SET_VALUE)
            if enabled:
                winreg.SetValueEx(key, app_name, 0, winreg.REG_SZ,
                                  f'"{python_exe}" "{script}"')
            else:
                try:
                    winreg.DeleteValue(key, app_name)
                except FileNotFoundError:
                    pass
            winreg.CloseKey(key)
            self.launch_on_startup = enabled
        except Exception as e:
            print(f"[Config] Could not set startup registry: {e}")
