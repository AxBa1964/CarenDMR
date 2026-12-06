"""Bildschirmfotos aller DigiFunk-Seiten im Display-Format 1024×600 (ohne Pi, ohne Funk).

Für den Vergleich vorher/nachher bei Änderungen an der Oberfläche (0.2.1.255).
Läuft mit Testdaten aus ``tests/`` (DL1ABC, DO4ADK) und Qt „offscreen“:

    python tools/digifunk_bildschirmfotos.py ZIELORDNER [de|en]

Braucht PySide6 und die Box-Pakete; unter Linux ohne Bildschirm außerdem libegl1.
"""
import os
import sys
import tempfile
from pathlib import Path

os.environ["QT_QPA_PLATFORM"]="offscreen"
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from PySide6.QtWidgets import QApplication
app=QApplication([])
from carendmr.box.favorites import BoxFavoritesService
from carendmr.digifunk.radio import DigiFunkRadio, Channel
from carendmr.digifunk.settings import SettingsStore
from carendmr.digifunk.window import DigiFunkWindow, remember_channel, MenuDialog
from carendmr.digifunk.bindings import KeyBindings
from carendmr.digifunk.menu_services import SystemPanel
from carendmr.digifunk.actions import Action
from carendmr.digifunk.logbook import DigiLogbook
from carendmr.application.qso_history_service import QsoHistoryService
from tests.test_digifunk_core import FakeBackend
from tests.test_digifunk_menu_021221 import FakeUpdater, FakeSystem, make_audio
from tests.test_digifunk_logbuch_021240 import heard
out=Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True); lang=sys.argv[2] if len(sys.argv)>2 else "de"
tmp=Path(tempfile.mkdtemp())
settings=SettingsStore(tmp); backend=FakeBackend(); backend.audio=make_audio()[0]
history=QsoHistoryService(tmp)
backend.logbook=DigiLogbook(tmp,history,station_callsign=lambda:"DK7EE",run_async=lambda j:j())
heard(history); heard(history,2622222,"DL1ABC",91)
radio=DigiFunkRadio({"dmr":backend},favorites=BoxFavoritesService(tmp),run_async=lambda j:j(),on_channel_changed=remember_channel(settings))
panel=SystemPanel(tmp,updater=FakeUpdater(),system=FakeSystem(),run_async=lambda w:w())
w=DigiFunkWindow(radio,settings,bindings=KeyBindings(tmp),system=panel,restart=lambda:None)
if lang!="de": settings.update(language=lang); w.language=lang
w.resize(1024,600); w.show(); app.processEvents()
w.trigger(Action.HOTLIST_3); app.processEvents()
def shot(widget,name):
    widget.resize(1024,600); widget.show()
    for _ in range(5): app.processEvents()
    widget.grab().save(str(out/f"{name}.png")); print("ok",name)
shot(w,"01_hauptansicht")
shot(MenuDialog(w,w.language,status=None),"02_menu")
n=3
for key in ["favorites","audio","logbook","keys","system","settings","rounds","packages"]:
    try:
        p=w.build_page(key)
        if p is None: print("none",key); continue
        shot(p,f"{n:02d}_{key}"); n+=1
        if key=="system":
            shot(p.build_info_page(),f"{n:02d}_system_info"); n+=1
        if key=="logbook":
            from carendmr.digifunk.pages import LogbookSettingsPage
            shot(LogbookSettingsPage(w,w.language,backend.logbook),f"{n:02d}_logbook_settings"); n+=1
    except Exception as e:
        import traceback; traceback.print_exc()
from carendmr.digifunk.dialogs import NumberPad, ConfirmDialog
for name,f in [("numberpad",lambda:NumberPad(w,w.language) ),
               ("confirm",lambda:ConfirmDialog(w,w.language,"Wirklich herunterfahren?"))]:
    try: shot(f(),f"{n:02d}_{name}"); n+=1
    except Exception as e: print("fail",name,e)
try:
    from carendmr.digifunk.rounds import Round
    from carendmr.digifunk.pages import RoundEditPage
    shot(RoundEditPage(w,w.language,w.rounds.store,Round()),f"{n:02d}_round_edit"); n+=1
    from carendmr.digifunk.dialogs import ChoiceDialog
    shot(ChoiceDialog(w,w.language,"Lautsprecher wählen",[("a","USB Audio Device"),("b","vc4-hdmi-0")],"a"),f"{n:02d}_auswahl"); n+=1
except Exception as e:
    import traceback; traceback.print_exc()
try:
    from carendmr.digifunk.keyboard import TextEntryDialog
    shot(TextEntryDialog(w,w.language,"Rufzeichen",""),f"{n:02d}_tastatur"); n+=1
except Exception as e: print("fail kb",e)
