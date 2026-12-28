"""Oceny i opinie o programach z publicznej bazy GNOME (ODRS): tej samej, z ktorej korzysta sklep Ubuntu. Bez okien."""
import hashlib, json, os, time
from gi.repository import GLib
import ikony_flathub

ADRES = os.environ.get('MISTOS_ODRS', 'https://odrs.gnome.org/1.0/reviews/api/')
PAMIEC = os.path.join(GLib.get_user_cache_dir(), 'mistos', 'sklep', 'oceny.json')
MOJE = os.path.join(GLib.get_user_data_dir(), 'mistos', 'oceny.json')
SYSTEM = 'MistOS'
oceny = {}   # id -> [srednia, ile, [ile jedynek .. ile piatek]]

def _wyslij(co, dane):
    with ikony_flathub.otworz(ADRES + co, json.dumps(dane).encode(), 15, **{'Content-Type': 'application/json; charset=utf-8', 'Accept': 'application/json'}) as o: return json.loads(o.read(4_000_000))
def _policz(d):
    """Ta sama aplikacja bywa zapisana z koncowka .desktop i bez niej: glosy sie sumuja."""
    w = {}
    for i, g in d.items():
        if isinstance(g, dict):
            p = w.setdefault(i.removesuffix('.desktop'), [0] * 5)
            for n in range(5): p[n] += int(g.get(f'star{n + 1}') or 0)
    return {i: [round(sum((n + 1) * x for n, x in enumerate(p)) / sum(p), 2), sum(p), p] for i, p in w.items() if sum(p)}
def wczytaj():
    """Wszystkie oceny naraz (ok. 2 MB, raz na trzy dni); bez internetu zostaja poprzednie."""
    try: wiek = time.time() - os.path.getmtime(PAMIEC)
    except OSError: wiek = None
    if wiek is None or wiek > 3 * 86400:
        try:
            with ikony_flathub.otworz(ADRES + 'ratings', None, 30, Accept='application/json') as o: w = _policz(json.loads(o.read(20_000_000)))
            os.makedirs(os.path.dirname(PAMIEC), exist_ok=True)
            with open(PAMIEC + '.nowe', 'w') as f: json.dump(w, f)
            os.replace(PAMIEC + '.nowe', PAMIEC)
        except (OSError, ValueError, AttributeError):
            if wiek is None: raise
    with open(PAMIEC) as f: oceny.update(json.load(f))
    return True
def waga(i):
    """Do ukladania: kilka piatek nie moze wyprzedzic programu z setkami dobrych ocen."""
    s, n, _p = oceny.get(i, (0, 0, None)); return (s * n + 3.4 * 60) / (n + 60) if n else 0

def _ja():
    """Anonimowy, staly znak uzytkownika: skrot, z ktorego nie da sie odczytac nazwy ani komputera."""
    try: m = open('/etc/machine-id').read().strip()
    except OSError: m = ''
    return hashlib.sha1(f'mistos[{GLib.get_user_name()}:{m}]'.encode()).hexdigest()
_klucze = {}
def _jezyk(): return next((n.split('.')[0] for n in GLib.get_language_names() if n != 'C'), 'en')
def opinie(i, wersja='', ile=24):
    """Opinie o programie; najpierw w jezyku uzytkownika."""
    w = _wyslij('fetch', {'user_hash': _ja(), 'app_id': i, 'locale': _jezyk(), 'distro': SYSTEM, 'version': wersja or 'unknown', 'limit': ile, 'compat_ids': [i + '.desktop']})
    if w and isinstance(w, list): _klucze[i] = w[0].get('user_skey')
    w = [x for x in w if isinstance(x, dict) and x.get('summary') and x.get('rating')]; j = _jezyk()[:2]
    return sorted(w, key=lambda x: (str(x.get('locale', ''))[:2] != j, -(x.get('score') or 0), -(x.get('date_created') or 0)))
def opublikuj(i, wersja, gwiazdki, tytul, tresc, podpis):
    """Wysyla opinie do publicznej bazy. Zwraca None albo powod odmowy."""
    if not _klucze.get(i): opinie(i, wersja, 1)
    r = _wyslij('submit', {'user_hash': _ja(), 'user_skey': _klucze.get(i) or '', 'app_id': i, 'locale': _jezyk(), 'distro': SYSTEM, 'version': wersja or 'unknown', 'user_display': podpis[:50], 'summary': tytul[:70], 'description': tresc[:3000], 'rating': gwiazdki * 20})
    return None if r.get('success') else r.get('msg') or 'ODRS'
def moje():
    try: return json.load(open(MOJE, encoding='utf-8'))
    except (OSError, ValueError): return {}
def zapisz_moja(i, gwiazdki):
    d = moje(); d[i] = [gwiazdki, int(time.time())]; os.makedirs(os.path.dirname(MOJE), exist_ok=True)
    with open(MOJE + '.nowe', 'w', encoding='utf-8') as f: json.dump(d, f)
    os.replace(MOJE + '.nowe', MOJE)
