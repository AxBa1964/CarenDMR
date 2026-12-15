# -*- mode: python ; coding: utf-8 -*-
# PyInstaller-Bauplan für den Box-Simulator als eigenes Windows-ZIP (ohne Python).
#
# Aufruf über packaging\build_box_sim.ps1, nicht direkt.
# Ergebnis: release\dist\CarenDMR-Box-Simulator\CarenDMR-Box-Simulator.exe plus _internal.
# Enthält KEINE Firmware und KEINE Zugangsdaten (*.local.json): nur Vorlagen.

from pathlib import Path

ROOT = Path(SPECPATH).resolve().parent
CONFIG = ROOT / "config"
NATIVE = ROOT / "native"

datas = [
    (str(CONFIG / "config.json"), "config"),
    (str(CONFIG / "talkgroups.json"), "config"),
    (str(CONFIG / "favorites.default.json"), "config"),
    (str(ROOT / "LICENSE"), "."),
    (str(ROOT / "docs" / "kern" / "UPSTREAM_PROVENANCE.md"), "docs"),
]
datas += [(str(path), "config") for path in sorted(CONFIG.glob("*.example.json"))]
if any(".local." in Path(source).name for source, _ in datas):
    raise SystemExit("Zugangsdaten (*.local.json) gehören nicht in den Simulator-Build.")

# Native Bibliotheken: MD380-Bridge (ohne Firmware) und MSYS2-Laufzeit wie im
# Setup, dazu Opus für das FM-Funknetz (SvxReflector-Ton).
binaries = [(str(path), "native") for path in sorted(NATIVE.glob("*.dll"))]
if not any(Path(path).name.lower() == "libopus-0.dll" for path, _ in binaries):
    opus = Path(r"C:\msys64\ucrt64\bin\libopus-0.dll")
    if not opus.is_file():
        raise SystemExit("libopus-0.dll fehlt (MSYS2: pacman -S mingw-w64-ucrt-x86_64-opus).")
    binaries.append((str(opus), "native"))

a = Analysis(
    [str(ROOT / "packaging" / "box_sim_entry.py")],
    pathex=[str(ROOT)],
    binaries=binaries,
    datas=datas,
    hiddenimports=[],
    hookspath=[],
    runtime_hooks=[],
    # Der Simulator braucht weder Hauptfenster, DigiFunk noch TG-Monitor –
    # und damit auch kein QtWebEngine (größter Teil des Setups).
    excludes=["tkinter", "librosa", "pytest", "tests", "tools",
              "carendmr.ui_qt", "carendmr.digifunk", "carendmr.tg_monitor",
              "PySide6.QtWebEngineCore", "PySide6.QtWebEngineWidgets",
              "PySide6.QtWebChannel", "PySide6.QtQml", "PySide6.QtQuick"],
    noarchive=False,
)
# --- Nicht benötigte Qt-Bestandteile weglassen (0.2.1.91) -----------------
# CarenDMR nutzt QtCore/Gui/Widgets/Network und QtWebEngine (QRZ-Karte), aber
# kein QML, Qt Quick 3D, Charts, Multimedia usw. Die PySide6-Hooks sammeln
# diese trotzdem ein (über den QML-Ordner). Ob nach dem Filtern alle
# Abhängigkeiten vorhanden sind, prüft packaging/check_dependencies.py.
_QT_UNUSED_PREFIXES = (
    "qt63d", "qt6charts", "qt6datavisualization", "qt6graphs", "qt6labs",
    "qt6location", "qt6multimedia", "qt6quick3d", "qt6quickcontrols2",
    "qt6quickdialogs2", "qt6quickeffects", "qt6quickparticles", "qt6quickshapes",
    "qt6quicktest", "qt6quicktimeline", "qt6quickvectorimage", "qt6quicklayouts",
    "qt6remoteobjects", "qt6scxml", "qt6sensors", "qt6spatialaudio",
    "qt6statemachine", "qt6test", "qt6virtualkeyboard", "qt6shadertools",
    "qt6texttospeech", "qt6serialport", "qt6sql", "qt6webview", "qt6pdfquick",
    "qt6webenginequick", "qt6webchannelquick", "qt6qmllocalstorage",
    "qt6qmlxmllistmodel", "qt6positioningquick", "qt6sensorsquick",
    "qt6chartsqml", "qt6datavisualizationqml",
    # Simulator zusätzlich ohne Web-Engine, QML und PDF.
    "qt6webengine", "qt6webchannel", "qt6qml", "qt6quick", "qt6pdf",
    "qtwebengineprocess",
)


# Qt-Plugins, die nur die weggelassenen Module brauchen (gemeldet von
# check_dependencies.py beim ersten Bau von 0.2.1.91).
_QT_UNUSED_PLUGIN_DIRS = ("pyside6/plugins/qmltooling/",)
# qpdf (Bildformat-Plugin) braucht Qt6Pdf, das der Simulator weglässt.
_QT_UNUSED_PLUGINS = ("qtvirtualkeyboardplugin", "qtposition_nmea", "qpdf")


def _keep(entry) -> bool:
    dest = str(entry[0]).replace("\\", "/").lower()
    if "pyside6/qml/" in dest or "pyside6/resources/qtwebengine" in dest \
            or "/qtwebengine_locales/" in dest or any(part in dest for part in _QT_UNUSED_PLUGIN_DIRS):
        return False
    name = dest.rsplit("/", 1)[-1]
    if name.startswith(_QT_UNUSED_PLUGINS):
        return False
    return not name.startswith(_QT_UNUSED_PREFIXES)


a.binaries = [entry for entry in a.binaries if _keep(entry)]
a.datas = [entry for entry in a.datas if _keep(entry)]

pyz = PYZ(a.pure)

icon = ROOT / "packaging" / "CarenDMR.ico"

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="CarenDMR-Box-Simulator",
    console=False,
    icon=str(icon) if icon.is_file() else None,
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    name="CarenDMR-Box-Simulator",
)
