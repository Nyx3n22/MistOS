"""Profil MistOS na tym komputerze: logowanie, poziom, czas w programach i osiagniecia. Liczy je powloka (osiagniecia.js), tu sa odczyt i konta."""
import hashlib, json, os, re, secrets, shutil, time, zipfile
from gi.repository import Gio, GLib
from tlumaczenia import EN

KAT = os.path.join(GLib.get_user_data_dir(), 'mistos', 'profile')
AKTYWNY = os.path.join(KAT, 'aktywny.json')
KOLORY = ('niebieski', 'fiolet', 'roz', 'czerwony', 'pomarancz', 'zolty', 'zielony', 'morski', 'szary')

def _czytaj(p, brak=None):
    try: return json.load(open(p, encoding='utf-8'))
    except (OSError, ValueError): return {} if brak is None else brak
def _pisz(p, d):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p + '.nowe', 'w', encoding='utf-8') as f: json.dump(d, f, ensure_ascii=False)
    os.replace(p + '.nowe', p)
_szyna = [None]   # trzymane polaczenie: bez niego wiadomosc wyslana tuz przed koncem programu ginie
def _powloka(metoda, arg=None, czekaj=False):
    """Powloka trzyma liczniki w pamieci; bez niej (inny pulpit) nic sie nie dzieje."""
    try:
        b = _szyna[0] = _szyna[0] or Gio.bus_get_sync(Gio.BusType.SESSION, None); a = ('org.gnome.Shell', '/pl/mistos/Osiagniecia', 'pl.mistos.Osiagniecia', metoda, arg, None, Gio.DBusCallFlags.NO_AUTO_START, 2000, None)
        b.call_sync(*a) if czekaj else b.call(*a, None)
    except GLib.Error: pass
def dodaj(licznik, ile=1):
    """Zdarzenie z aplikacji (instalacja, ocena, pytanie do MistAI...)."""
    _powloka('Dodaj', GLib.Variant('(si)', (licznik, ile)))

# ---------------------------------------------------------------- konta
def lista():
    w = []
    for i in sorted(os.listdir(KAT)) if os.path.isdir(KAT) else []:
        d = _czytaj(os.path.join(KAT, i, 'profil.json'))
        if d.get('nick'): w.append({**d, 'id': i})
    return w
def aktywny():
    i = _czytaj(AKTYWNY).get('id'); d = _czytaj(os.path.join(KAT, i, 'profil.json')) if i else {}; return {**d, 'id': i} if d.get('nick') else None
def _skrot(pin, sol): return hashlib.scrypt(pin.encode(), salt=bytes.fromhex(sol), n=16384, r=8, p=1).hex()
def pasuje(p, pin): return not p.get('pin') or secrets.compare_digest(_skrot(pin, p['pin'][0]), p['pin'][1])
def zaloz(nick, kolor='niebieski', pin='', zdjecie=None):
    i = secrets.token_hex(6); d = {'nick': nick.strip()[:32], 'kolor': kolor, 'zalozony': int(time.time())}; os.makedirs(os.path.join(KAT, i), mode=0o700)
    _pisz(os.path.join(KAT, i, 'profil.json'), d); pin and ustaw_pin(i, pin); zaloguj(i); dodaj('profil')
    if zdjecie: ustaw_zdjecie(i, zdjecie)
    return i
def zmien(i, **z):
    p = os.path.join(KAT, i, 'profil.json'); d = _czytaj(p); d.update(z); _pisz(p, {k: v for k, v in d.items() if v is not None})
def ustaw_pin(i, pin):
    sol = secrets.token_hex(16); zmien(i, pin=[sol, _skrot(pin, sol)] if pin else None)
def zaloguj(i): _powloka('Zapisz', czekaj=True); _pisz(AKTYWNY, {'id': i}); _powloka('Przeladuj', czekaj=True)
def wyloguj(): zaloguj(None)
def usun(i):
    if (aktywny() or {}).get('id') == i: wyloguj()
    shutil.rmtree(os.path.join(KAT, i), ignore_errors=True)
def zdjecie(i):
    p = os.path.join(KAT, i, 'zdjecie.png'); return p if os.path.exists(p) else None
def ustaw_zdjecie(i, zrodlo):
    """Kwadrat 256 px ze srodka zdjecia; None przywraca litere."""
    p = os.path.join(KAT, i, 'zdjecie.png')
    if zrodlo is None:
        if os.path.exists(p): os.remove(p)
        return
    import gi; gi.require_version('GdkPixbuf', '2.0'); from gi.repository import GdkPixbuf
    b = GdkPixbuf.Pixbuf.new_from_file(zrodlo).apply_embedded_orientation(); s = min(b.get_width(), b.get_height()); b = b.new_subpixbuf((b.get_width() - s) // 2, (b.get_height() - s) // 2, s, s); b.scale_simple(256, 256, GdkPixbuf.InterpType.HYPER).savev(p, 'png', [], []); dodaj('avatar')

# ---------------------------------------------------------------- kopia: przeniesienie profilu na inny komputer
PLIKI = ('profil.json', 'liczniki.json', 'zdobyte.json', 'czas.json', 'zdjecie.png')
def eksportuj(i, cel):
    _powloka('Zapisz', czekaj=True)
    with zipfile.ZipFile(cel, 'w', zipfile.ZIP_DEFLATED) as z:
        for n in PLIKI:
            p = os.path.join(KAT, i, n)
            if os.path.exists(p): z.write(p, n)
def importuj(zrodlo):
    """Przyjmuje tylko znane pliki o rozsadnej wielkosci i poprawnej tresci; sciezki z archiwum sie nie licza."""
    with zipfile.ZipFile(zrodlo) as z:
        d = {n: z.read(n) for n in PLIKI if n in z.namelist() and z.getinfo(n).file_size < 5_000_000}
    for n in d:
        if n.endswith('.json') and not isinstance(json.loads(d[n]), dict): raise ValueError(n)
    if not str(json.loads(d.get('profil.json', b'{}')).get('nick') or '').strip(): raise ValueError('profil.json')
    if 'zdjecie.png' in d and not d['zdjecie.png'].startswith(b'\x89PNG'): del d['zdjecie.png']
    i = secrets.token_hex(6); os.makedirs(os.path.join(KAT, i), mode=0o700)
    for n, b in d.items():
        with open(os.path.join(KAT, i, n), 'wb') as f: f.write(b)
    return i

# ---------------------------------------------------------------- wyniki
_spis = None
def spis():
    global _spis
    if _spis is None:
        d = _czytaj('/usr/share/mistos/osiagniecia.json', {'lista': [], 'grupy': []}); en = EN is not None
        _spis = [{**o, 'nazwa': o['en' if en else 'pl'], 'opis': o['eno' if en else 'plo']} for o in d['lista']], [(g['id'], g['en' if en else 'pl']) for g in d['grupy']]
    return _spis
def stan(i, swieze=True):
    """Wszystko o profilu: osiagniecia z postepem, czas w programach, poziom."""
    if swieze: _powloka('Zapisz', czekaj=True)
    w = lambda n: _czytaj(os.path.join(KAT, i, n)); li, zd, cz = w('liczniki.json'), w('zdobyte.json'), w('czas.json'); o = []
    for x in spis()[0]: ile = len(zd) if x['licznik'] == 'zdobyte' else li.get(x['licznik'], 0); o.append({**x, 'kiedy': zd.get(x['id']), 'ile': min(ile, x['cel'])})
    sek = sum(x.get('s', 0) for x in cz.values()); pkt = sum(x['punkty'] for x in o if x['kiedy']) + int(sek // 600)
    return {'osiagniecia': o, 'czas': cz, 'liczniki': li, 'sekundy': sek, 'punkty': pkt, **poziom(pkt)}
def poziom(p):
    """Kolejny poziom kosztuje coraz wiecej: 25, 100, 225, 400... punktow."""
    n = int((p / 25) ** .5) + 1; a, b = 25 * (n - 1) ** 2, 25 * n ** 2; return {'poziom': n, 'od': a, 'do': b, 'ulamek': (p - a) / (b - a)}
def godziny(s):
    m = int(s // 60); en = EN is not None
    return f'{m} min' if m < 60 else (f'{s / 3600:.1f} h' if en else f'{s / 3600:.1f} godz.'.replace('.', ',', 1))
