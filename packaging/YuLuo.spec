# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller onedir build for YuLuo (语落).

The build deliberately produces a onedir bundle (no one-file self-extraction),
so nothing is unpacked into the C: user profile at launch. Model weights are
copied beside the executable by scripts/build.ps1 and loaded from ./models.
"""

from pathlib import Path

ROOT = Path(SPECPATH).resolve().parent

datas = [
    (str(ROOT / "assets" / "app_icon.svg"), "assets"),
]

hiddenimports = [
    "pynput.keyboard._win32",
    "pynput.mouse._win32",
    "yuluo.inference.engine",
    "yuluo.hotword.hot_phoneme",
    "yuluo.hotword.hot_rule",
]

excludes = [
    "tkinter",
    "pytest",
    "PIL",
    "sherpa_onnx",
    "keyboard",
    "pyclip",
    "matplotlib",
    "scipy",
    "pandas",
]

a = Analysis(
    [str(ROOT / "packaging" / "entry.py")],
    pathex=[str(ROOT / "src")],
    binaries=[],
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=excludes,
    noarchive=False,
    optimize=0,
)

# sounddevice ships every platform and ASIO variant in one wheel. Windows x64
# uses the default host-API DLL unless SD_ENABLE_ASIO is set; YuLuo never sets
# it, so keep only that DLL and avoid redistributing unused ASIO binaries.
excluded_portaudio = {
    "libportaudio.dylib",
    "libportaudio32bit.dll",
    "libportaudio32bit-asio.dll",
    "libportaudio64bit-asio.dll",
    "libportaudioarm64.dll",
    "libportaudioarm64-asio.dll",
}


def keep_portaudio(entry):
    parts = entry[0].replace("\\", "/").split("/")
    return not (
        "_sounddevice_data" in parts
        and "portaudio-binaries" in parts
        and parts[-1] in excluded_portaudio
    )


a.binaries = [entry for entry in a.binaries if keep_portaudio(entry)]
a.datas = [entry for entry in a.datas if keep_portaudio(entry)]

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="YuLuo",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    icon=str(ROOT / "assets" / "app_icon.ico"),
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name="YuLuo",
)
