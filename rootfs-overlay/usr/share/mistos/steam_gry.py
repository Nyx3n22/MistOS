"""Gry i osiagniecia ze Steam, czytane z plikow, ktore Steam trzyma na tym komputerze. Bez logowania, bez internetu i tylko do odczytu."""
import glob, json, os, re, time
from gi.repository import GLib

def _czytaj(p):
    try:
        with open(p, encoding='utf-8', errors='replace') as f: return f.read()
    except OSError: return ''
def _json(p):
    try: return json.loads(_czytaj(p) or 'null')
    except ValueError: return None
def katalogi():
    """Glowne foldery Steam: paczka zwykla i Flatpak; dowiazania prowadzace w to samo miejsce licza sie raz."""
    d, w = GLib.get_home_dir(), {}
    for k in ('.local/share/Steam', '.steam/steam', '.steam/debian-installation', '.var/app/com.valvesoftware.Steam/.local/share/Steam', '.var/app/com.valvesoftware.Steam/data/Steam'):
        p = os.path.realpath(os.path.join(d, k)); os.path.isdir(p) and w.setdefault(p, None)
    return list(w)
def jest(): return bool(katalogi())
def _biblioteki(k): return list(dict.fromkeys([k] + [p.replace('\\\\', '\\') for p in re.findall(r'"path"\s+"([^"]+)"', _czytaj(os.path.join(k, 'steamapps', 'libraryfolders.vdf')))]))
def _aplikacje(t):
    """Czas gry z localconfig.vdf: {appid: (minuty, ostatnio)}."""
    w = {}
    for m in re.finditer(r'"(\d{2,8})"\s*\{([^{}]*)', t):
        c = re.search(r'"Playtime"\s+"(\d+)"', m[2]); o = re.search(r'"LastPlayed"\s+"(\d+)"', m[2])
        if c or o: a = w.get(m[1], (0, 0)); w[m[1]] = (max(a[0], int(c[1]) if c else 0), max(a[1], int(o[1]) if o else 0))
    return w
def _osiagniecia(d):
    """Plik librarycache/<appid>.json to lista par [nazwa, {data}]; budowa zmieniala sie, wiec bierzemy tylko to, co rozpoznajemy."""
    d = dict(x for x in d if isinstance(x, list) and len(x) == 2 and isinstance(x[0], str)) if isinstance(d, list) else d if isinstance(d, dict) else {}
    a = d.get('achievements') or {}; a = a.get('data', a) if isinstance(a, dict) else {}; w = {}
    for grupa in ('vecHighlight', 'vecAchievedHidden', 'vecUnachieved', 'vecAchievements'):
        for o in a.get(grupa) or [] if isinstance(a, dict) else []:
            if not isinstance(o, dict) or not (o.get('strName') or o.get('strID')): continue
            ma = bool(o.get('bAchieved') or grupa == 'vecAchievedHidden'); mx = o.get('flMaxProgress') or 0
            w[o.get('strID') or o['strName']] = {'nazwa': o.get('strName') or o['strID'], 'opis': o.get('strDescription') or '', 'ma': ma, 'kiedy': int(o.get('rtUnlocked') or 0) if ma else 0, 'ukryte': bool(o.get('bHidden')) and not ma, 'procent': float(o.get('flAchieved') or 0), 'postep': (float(o.get('flCurrentProgress') or 0), float(mx)) if mx else None}
    return (int(a.get('nAchieved') or sum(o['ma'] for o in w.values())), int(a.get('nTotal') or len(w)), list(w.values())) if isinstance(a, dict) else (0, 0, [])
def okladka(k, i):
    for wz in (f'appcache/librarycache/{i}/library_600x900*.jpg', f'appcache/librarycache/{i}_library_600x900*.jpg', f'appcache/librarycache/{i}/*/library_600x900*.jpg', f'appcache/librarycache/{i}/library_capsule*.jpg', f'appcache/librarycache/{i}/header*.jpg', f'appcache/librarycache/{i}_header*.jpg'):
        if (p := next(iter(sorted(glob.glob(os.path.join(k, wz)))), None)): return p
def gry():
    """[{id, nazwa, okladka, minuty, ostatnio, zdobyte, wszystkie, lista}] od ostatnio uzywanej."""
    w = {}
    for k in katalogi():
        nazwy = {}
        for b in _biblioteki(k):
            for m in glob.glob(os.path.join(b, 'steamapps', 'appmanifest_*.acf')):
                t = _czytaj(m); i, n = re.search(r'"appid"\s+"(\d+)"', t), re.search(r'"name"\s+"([^"]*)"', t)
                if i and n: nazwy[i[1]] = n[1]
        for u in glob.glob(os.path.join(k, 'userdata', '[0-9]*')):
            czas = _aplikacje(_czytaj(os.path.join(u, 'config', 'localconfig.vdf'))); kes = os.path.join(u, 'config', 'librarycache'); post = {}
            pr = _json(os.path.join(kes, 'achievement_progress.json')) or {}
            for x in pr.get('mapCache') or [] if isinstance(pr, dict) else []:
                if isinstance(x, list) and len(x) == 2 and isinstance(x[1], dict): post[str(x[0])] = (int(x[1].get('unlocked') or 0), int(x[1].get('total') or 0))
            pliki = {os.path.basename(p)[:-5]: p for p in glob.glob(os.path.join(kes, '[0-9]*.json'))}
            for i in set(nazwy) | set(pliki) | set(post):
                n = nazwy.get(i) or ''
                if not n or re.match(r'(Steam Linux Runtime|Proton |Steamworks Common)', n): continue   # to nie gry; gier niezainstalowanych nie umiemy nazwac
                z, ws, l = _osiagniecia(_json(pliki[i])) if i in pliki else (0, 0, []); pz, pw = post.get(i, (0, 0)); m, o = czas.get(i, (0, 0)); s = w.get(i)
                g = {'id': i, 'nazwa': n, 'okladka': okladka(k, i), 'minuty': m, 'ostatnio': o, 'zdobyte': max(z, pz), 'wszystkie': max(ws, pw), 'lista': sorted(l, key=lambda x: (not x['ma'], -x['kiedy'], -x['procent']))}
                if not s or (g['zdobyte'], g['minuty']) > (s['zdobyte'], s['minuty']): w[i] = g
    return sorted(w.values(), key=lambda g: (-g['ostatnio'], g['nazwa'].casefold()))
