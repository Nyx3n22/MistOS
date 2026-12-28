"""Motywy kolorow i ustawienia Terminala. Zapis: ~/.config/mistos/terminal.json."""
import json, os
from gi.repository import GLib
from tlumaczenia import _

# nazwa, tlo, tekst, kursor, 8 kolorow zwyklych i 8 jasnych (czarny, czerwony, zielony, zolty, niebieski, fioletowy, morski, bialy)
MOTYWY = {
    'mist': ('MistOS', '#17171a', '#e8e8ed', '#f5f5f7', '#2b2b30 #ff7b82 #7fe0a0 #ffd27a #7ab8ff #c39bff #5fe0d4 #d5d7dc', '#80808a #ff9aa0 #a4f0bd #ffe3a6 #a6d0ff #d9bfff #92f0e7 #ffffff'),
    'noc': (_('Noc'), '#0d1320', '#d6deeb', '#7ab8ff', '#1d2740 #f2788f #8bd5a2 #f0c674 #6ea8fe #b197fc #63d3e6 #c9d3e6', '#7485a8 #ff9db0 #b3ecc3 #ffdf9e #9cc4ff #cfbdff #9beaf5 #f4f8ff'),
    'las': (_('Las'), '#101a14', '#dce8dd', '#8fdc9f', '#1f2e25 #ee8078 #86d497 #e3cf7d #7fb7d6 #c7a4e0 #6fd1b5 #cddccf', '#71907c #ffa79f #aeebba #f3e5a3 #a8d3ec #dfc4f2 #9be8d2 #f2faf3'),
    'zachod': (_('Zachód słońca'), '#1f1418', '#f3e2dc', '#ffb07a', '#35232a #ff7a70 #a9d18e #ffc46b #8fb2f0 #e594c4 #7fcfc7 #e6d3cc', '#8a6a70 #ffa299 #c9e8b3 #ffdca0 #b6cefa #f6b9dc #a9e6df #fff5f0'),
    'neon': ('Neon', '#130f1f', '#ece6ff', '#ff5fd2', '#261f3b #ff5c8a #5cf2a5 #ffe066 #5cb8ff #c77dff #4df0e6 #d9d0f5', '#8a7bbd #ff8fb0 #92ffc6 #fff0a3 #94d2ff #dda8ff #8ffaf3 #ffffff'),
    'grafit': (_('Grafit'), '#26272b', '#dcdde1', '#ffffff', '#3a3b41 #e88388 #a8cc8c #dbab79 #71aef2 #c98fd9 #66c2cd #c8cad0', '#83868f #f5a6aa #c3e3ab #eec89c #9ac7f8 #dfb2ea #94dbe3 #f7f8fa'),
    'papier': (_('Papier'), '#fbfaf7', '#2b2b2f', '#2563eb', '#3b3b41 #c4283a #23803f #9a6400 #1d5fd0 #8436b8 #0c7c86 #77777f', '#5e5e67 #d9485a #35965a #b57a10 #3b78e0 #9c55cc #23949e #1a1a1d'),
    'retro': ('Retro', '#0a100a', '#7dff8a', '#7dff8a', '#132213 #c8ff6b #7dff8a #d3ff7d #5ee6a0 #a6ffb0 #6bffc4 #b6ffbd', '#3f8a49 #e0ffa0 #a8ffb1 #e8ffb0 #8ff5c0 #c8ffcf #9bffdb #e3ffe6'),
}
ADMIN = ('Administrator', '#1c0f12', '#f6e7e8', '#ff9aa0', '#331d22 #ff7b82 #9fdcab #ffcf80 #8fbaf5 #d3a4f0 #84d8d0 #e8d3d5', '#8d6469 #ffa6ab #c2f0ca #ffe2ab #b9d5ff #e6c8fb #aeebe5 #ffffff')
DOMYSLNE = {'motyw': 'mist', 'czcionka': '', 'rozmiar': 0, 'krycie': 100, 'kursor': 'kreska', 'powitanie': True, 'znak': 'pelny', 'powiadomienia': True, 'odstep': 1.08}
PLIK = os.path.join(GLib.get_user_config_dir(), 'mistos', 'terminal.json')
def wczytaj():
    try: w = json.load(open(PLIK, encoding='utf-8'))
    except (OSError, ValueError): w = {}
    return {**DOMYSLNE, **{k: v for k, v in w.items() if k in DOMYSLNE and isinstance(v, type(DOMYSLNE[k]) if not isinstance(DOMYSLNE[k], (int, float)) or isinstance(DOMYSLNE[k], bool) else (int, float))}} if isinstance(w, dict) else dict(DOMYSLNE)
def zapisz(u):
    os.makedirs(os.path.dirname(PLIK), exist_ok=True); t = PLIK + '.nowy'
    with open(t, 'w', encoding='utf-8') as f: json.dump({k: v for k, v in u.items() if v != DOMYSLNE[k]}, f, ensure_ascii=False, indent=1)
    os.replace(t, PLIK)
def rgb(h): return tuple(int(h[i:i + 2], 16) for i in (1, 3, 5))
def mieszaj(a, b, ile):
    """Kolor miedzy a i b; ile = 0 daje a."""
    x, y = rgb(a), rgb(b); return '#' + ''.join(f'{round(p + (q - p) * ile):02x}' for p, q in zip(x, y))
def jasny(h): r, g, b = rgb(h); return (r * 299 + g * 587 + b * 114) / 1000 > 140
