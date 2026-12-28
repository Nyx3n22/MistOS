"""Dane o programach z API Flathub, z pamiecia podreczna na dysku. Bez okien."""
import functools, hashlib, json, os, time, urllib.parse
from gi.repository import GLib
import ikony_flathub

API = ikony_flathub.API.rsplit('appstream/', 1)[0]
PAMIEC = os.path.join(GLib.get_user_cache_dir(), 'mistos', 'sklep')
JEZYK = next((n.split('_')[0] for n in GLib.get_language_names() if n != 'C'), 'en')

def _zapytaj(adres, dane=None, swieze=6 * 3600):
    """JSON z API; swieza odpowiedz z dysku wraca natychmiast, a bez internetu wraca takze stara."""
    p = os.path.join(PAMIEC, hashlib.sha1((adres + json.dumps(dane)).encode()).hexdigest() + '.json')
    try: wiek = time.time() - os.path.getmtime(p)
    except OSError: wiek = None
    if wiek is not None and wiek < swieze: return json.load(open(p, encoding='utf-8'))
    try:
        with ikony_flathub.otworz(API + adres, json.dumps(dane).encode() if dane is not None else None, 12, **{'Content-Type': 'application/json', 'Accept': 'application/json'}) as o: d = json.loads(o.read(8_000_000))
    except (OSError, ValueError):
        if wiek is not None: return json.load(open(p, encoding='utf-8'))
        raise
    os.makedirs(PAMIEC, exist_ok=True)
    with open(p + '.nowa', 'w', encoding='utf-8') as f: json.dump(d, f)
    os.replace(p + '.nowa', p); return d
def _liczba(x):
    try: return int(x or 0)
    except (TypeError, ValueError): return 0
def _pozycje(d):
    w = []
    for h in d.get('hits') or []:
        if h.get('app_id') and h.get('type', 'desktop-application') in ('desktop-application', 'desktop', 'console-application'):
            w.append({'id': h['app_id'], 'nazwa': h.get('name') or h['app_id'], 'opis': h.get('summary') or '', 'ikona': h.get('icon'), 'autor': h.get('developer_name') or '', 'pewny': bool(h.get('verification_verified')), 'wolny': bool(h.get('is_free_license')),
                      'pobran': _liczba(h.get('installs_last_month')), 'dodany': _liczba(h.get('added_at')), 'zmieniony': _liczba(h.get('updated_at')), 'dzial': h.get('main_categories') if isinstance(h.get('main_categories'), str) else None})
    return w
def zapas(f):
    """Gdy strona Flathub nie odpowiada, to samo pytanie idzie do spisu pobranego przez Flatpaka."""
    @functools.wraps(f)
    def g(*a, **k):
        try: return f(*a, **k)
        except (OSError, ValueError) as e:
            import sklep_spis
            if not sklep_spis.odswiez(): raise e
            return getattr(sklep_spis, f.__name__)(*a, **k)
    return g
@zapas
def szukaj(q): return _pozycje(_zapytaj('search?locale=' + JEZYK, {'query': q, 'hits_per_page': 42, 'page': 1}))
@zapas
def kategoria(k, strona=1): return _pozycje(_zapytaj(f'collection/category/{k}?page={strona}&per_page=60&locale={JEZYK}'))
KOLEKCJE = {'popularne': 'popular', 'nafali': 'trending', 'nowe': 'recently-added', 'odswiezone': 'recently-updated'}
@zapas
def kolekcja(k, strona=1, ile=36): return _pozycje(_zapytaj(f'collection/{KOLEKCJE[k]}?page={strona}&per_page={ile}&locale={JEZYK}'))
@zapas
def szczegoly(i): return _zapytaj(f'appstream/{urllib.parse.quote(i)}?locale={JEZYK}')
def wielkosc(i): return _zapytaj(f'summary/{urllib.parse.quote(i)}')
def istniejace():
    """Spis wszystkich programow Flathub: z katalogu wbudowanego znikaja te, ktorych juz tam nie ma."""
    w = _zapytaj('appstream', swieze=24 * 3600); return set(w) if isinstance(w, list) and len(w) > 500 else None
