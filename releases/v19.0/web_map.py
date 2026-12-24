# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright © 2026 Rafał Kotyła
"""18.1: wspólny początek stron z mapą — biblioteka Leaflet z plików programu (nie z internetu)
i komunikat, gdy nie da się pobrać podkładu. Moduł bez Qt."""
import sys
from functools import lru_cache
from pathlib import Path

FOLDER = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent)) / "web"
OFFLINE = "Nie można pobrać podkładu mapy — sprawdź internet albo zaporę. Punkty i trasy są widoczne."
# Komunikat pojawia się, gdy przez 4 s nie wczytał się żaden kafelek, a były błędy; znika po pierwszym wczytanym.
_WATCH = """L.GridLayer.addInitHook(function(){
let s=L.GridLayer._watch;if(!s){s=L.GridLayer._watch={bad:0,box:null};s.show=()=>{if(s.box||!s.bad)return;
s.box=document.createElement('div');s.box.id='offline';s.box.textContent='%s';
s.box.style.cssText='position:absolute;left:50%%;top:12px;transform:translateX(-50%%);z-index:2000;max-width:70%%;padding:7px 12px;'
+'background:#fff8e1;border:1px solid #e0b84c;border-radius:8px;font:12px "Segoe UI",sans-serif;color:#5c4400;text-align:center';
document.body.appendChild(s.box)}}
this.on('tileload',()=>{s.bad=0;if(s.box){s.box.remove();s.box=null}});
this.on('tileerror',()=>{if(!s.bad++)setTimeout(s.show,4000)})});""" % OFFLINE


@lru_cache(maxsize=1)
def leaflet_head():
    """Styl i skrypt Leaflet do wstawienia w <head>."""
    css = (FOLDER / "leaflet-1.9.4.css").read_text(encoding="utf-8")
    script = (FOLDER / "leaflet-1.9.4.js").read_text(encoding="utf-8")
    return f"<style>{css}</style>\n<script>{script}</script>\n<script>{_WATCH}</script>"
