"""Oficjalne ikony programow z Flathub (te same, ktore pokazuja sklepy z aplikacjami), z pamiecia podreczna."""
import json, os, re, shutil, subprocess, threading, time, urllib.request
from gi.repository import GLib

KATALOG = os.path.join(GLib.get_user_cache_dir(), 'mistos', 'ikony')
API = os.environ.get('MISTOS_FLATHUB_API', 'https://flathub.org/api/v2/appstream/')
SKAD = os.environ.get('MISTOS_FLATHUB_MEDIA', 'https://dl.flathub.org/')   # tylko stad przyjmujemy obrazy
STEAM = 'com.valvesoftware.Steam'
PODPIS = 'MistStore/0.4 (MistOS)'   # serwery czesto odrzucaja domyslny podpis Pythona

def otworz(url, dane=None, czas=20, **naglowki):
    """urlopen z naszym podpisem."""
    return urllib.request.urlopen(urllib.request.Request(url, dane, {'User-Agent': PODPIS, **naglowki}), timeout=czas)

def sciezka(ident):
    p = os.path.join(KATALOG, ident + '.png'); return p if os.path.exists(p) else None
def _pobierz(ident, url=None):
    p = os.path.join(KATALOG, ident + '.png')
    if os.path.exists(p) and time.time() - os.path.getmtime(p) < 60 * 86400: return p
    if not url:
        with otworz(API + ident, czas=15) as o: d = json.loads(o.read(4_000_000))
        url = next((i['url'] for i in d.get('icons') or [] if i.get('scale') == 2 and i.get('url')), None) or d.get('icon') or ''
    if not url.startswith(SKAD): return None
    with otworz(url) as o: b = o.read(3_000_000)
    return _zapisz(p, b)
def _zapisz(p, b):
    if not b.startswith(b'\x89PNG'): return None
    os.makedirs(KATALOG, exist_ok=True)
    with open(p + '.nowa', 'wb') as f: f.write(b)
    os.replace(p + '.nowa', p); return p
def _ze_spisu(ident):
    """Ikona ze spisu, ktory pobiera sam Flatpak (dziala takze wtedy, gdy strona Flathub odrzuca zapytania)."""
    import sklep_spis
    z = sklep_spis.ikona(ident)
    return _zapisz(os.path.join(KATALOG, ident + '.png'), open(z, 'rb').read()) if z else None
def pobierz(identy, gotowa, adresy=None):
    """W tle; gotowa(ident, plik) jest wolane z watku roboczego. Bez internetu nic sie nie dzieje - zostaja ikony zastepcze."""
    identy = list(identy); brak = []
    def jedna(i):
        p = None
        for u in ([(adresy or {})[i]] if (adresy or {}).get(i) else []) + [None]:
            try: p = _pobierz(i, u)
            except (OSError, ValueError, KeyError): p = sciezka(i)
            if p: break
        if p: gotowa(i, p)
        else: brak.append(i)
    def druga(i):
        try: p = _ze_spisu(i)
        except (OSError, ValueError, ImportError): p = None
        if p: gotowa(i, p)
        return bool(p)
    def praca():
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(5) as e: list(e.map(jedna, identy))
        zostalo = [i for i in brak if not druga(i)]
        if zostalo:
            import sklep_spis
            if sklep_spis.odswiez(): [druga(i) for i in zostalo]
    threading.Thread(target=praca, daemon=True).start()

def ikona_steam():
    """Steam w doku i menu dostaje oficjalna ikone zamiast zastepczej (wlasna kopia skrotu na koncie uzytkownika)."""
    cel = os.path.join(GLib.get_user_data_dir(), 'applications', 'steam.desktop')
    def gotowa(_i, p):
        try:
            if os.path.exists(cel): return
            zr = '/usr/local/share/applications/steam.desktop'; t = open(zr if os.path.exists(zr) else '/usr/share/applications/steam.desktop', encoding='utf-8').read(); os.makedirs(os.path.dirname(cel), exist_ok=True)
            with open(cel, 'w', encoding='utf-8') as f: f.write(re.sub(r'^Icon=.*$', 'Icon=' + p, t, flags=re.M))
        except OSError: pass
    if not os.path.exists(cel): pobierz([STEAM], gotowa)

def skrot_na_pulpicie(ident):
    """Skrot zainstalowanego programu na pulpicie, z jego wlasna ikona."""
    zr = os.path.join(GLib.get_user_data_dir(), 'flatpak', 'exports', 'share', 'applications', ident + '.desktop'); pulpit = GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_DESKTOP)
    if not pulpit or not os.path.isdir(pulpit) or not os.path.exists(zr): return
    try: cel = shutil.copy(os.path.realpath(zr), os.path.join(pulpit, ident + '.desktop')); os.chmod(cel, 0o755); subprocess.run(['gio', 'set', cel, 'metadata::trusted', 'true'], capture_output=True)
    except OSError: pass
