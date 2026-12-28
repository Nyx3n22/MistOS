"""Drugie zrodlo danych sklepu: spis programow Flathub pobierany przez samego Flatpaka (ta sama droga co instalacja).
Uzywany, gdy strona flathub.org nie odpowiada albo odrzuca zapytania: daje nazwy, opisy, kategorie, zdjecia i oficjalne ikony."""
import gzip, json, os, sqlite3, threading, time, unicodedata
import xml.etree.ElementTree as ET
import gi
gi.require_version('Flatpak', '1.0')
from gi.repository import Flatpak, GLib

BAZA = os.path.join(GLib.get_user_cache_dir(), 'mistos', 'spis.db')
JEZYKI = [j.replace('_', '-') for j in GLib.get_language_names() if '.' not in j and '@' not in j]
KAT = {'Game': 'game', 'Network': 'network', 'AudioVideo': 'audiovideo', 'Graphics': 'graphics', 'Office': 'office', 'Education': 'education', 'Development': 'development', 'Utility': 'utility', 'System': 'system', 'Science': 'science'}
LANG = '{http://www.w3.org/XML/1998/namespace}lang'
_blokada = threading.Lock(); _odswiezony = [0.0]

def uprosc(t): return ''.join(c for c in unicodedata.normalize('NFD', t.casefold()) if not unicodedata.combining(c)).replace('ł', 'l')
def _katalogi():
    for nowa in (Flatpak.Installation.new_user, Flatpak.Installation.new_system):
        try:
            p = nowa(None).get_remote_by_name('flathub', None).get_appstream_dir(None)
            if p and os.path.isdir(p.get_path()): yield p.get_path()
        except GLib.Error: pass   # brak zrodla albo spisu
def ikona(ident):
    for k in _katalogi():
        for r in ('128x128', '64x64'):
            p = os.path.join(k, 'icons', r, ident + '.png')
            if os.path.exists(p): return p
    return None
def odswiez():
    """Pobiera spis (kilkadziesiat MB za pierwszym razem, potem tylko zmiany). Najwyzej raz na godzine; True, gdy spis jest na dysku."""
    with _blokada:
        if time.time() - _odswiezony[0] > 3600:
            _odswiezony[0] = time.time()
            try:
                import flatpaki
                inst = Flatpak.Installation.new_user(None); flatpaki._repozytorium(inst); inst.update_appstream_sync('flathub', None, None)
            except (GLib.Error, RuntimeError, OSError): pass
        return any(True for _k in _katalogi())

def _wybierz(e, tag):
    """Tekst elementu w jezyku uzytkownika, inaczej wersja bez jezyka."""
    w = {x.get(LANG): x for x in e.findall(tag)}; return next((w[j] for j in JEZYKI if j in w), w.get(None))
def _html(e):
    if e is None: return ''
    return ''.join(ET.tostring(x, encoding='unicode') for x in e if x.get(LANG) in (None, *JEZYKI))
def _program(e):
    i = (e.findtext('id') or '').removesuffix('.desktop'); t = lambda k: (lambda x: (x.text or '').strip() if x is not None else '')(_wybierz(e, k))
    if e.get('type') not in ('desktop', 'desktop-application', 'console-application') or not i or not t('name'): return None
    kat = [k.text for k in e.findall('categories/category')]; zdj = []
    for z in e.findall('screenshots/screenshot'):
        s = [{'src': o.text, 'width': o.get('width') or '0'} for o in z.findall('image') if o.get('type') == 'thumbnail' and o.text and o.get(LANG) in (None, *JEZYKI)]
        if s: zdj.append({'sizes': s})
    aut = _wybierz(e.find('developer'), 'name') if e.find('developer') is not None else _wybierz(e, 'developer_name'); r = e.find('releases/release'); lic = e.findtext('project_license') or ''
    d = {'id': i, 'name': t('name'), 'summary': t('summary'), 'description': _html(_wybierz(e, 'description')), 'developer_name': (aut.text or '') if aut is not None else '', 'screenshots': zdj, 'project_license': lic, 'is_free_license': bool(lic) and 'LicenseRef-proprietary' not in lic,
         'urls': {u.get('type'): u.text for u in e.findall('url')}, 'releases': [{'version': r.get('version'), 'timestamp': r.get('timestamp'), 'description': _html(r.find('description'))}] if r is not None else [], 'metadata': {x.get('key'): x.text == 'true' for x in e.findall('custom/value') if x.get('key') == 'flathub::verification::verified'}, 'bundle': {'value': e.findtext('bundle')}}
    return d, next((KAT[k] for k in kat if k in KAT), None), ' '.join([t('name'), t('summary'), i] + [k.text or '' for k in e.findall('keywords/keyword')])
def _baza():
    """Otwarta baza; budowana od nowa, gdy Flatpak pobral nowszy spis."""
    zr = next((p for k in _katalogi() for n in ('appstream.xml.gz', 'appstream.xml') for p in [os.path.join(k, n)] if os.path.exists(p)), None)
    if not zr: raise OSError('brak spisu programow')
    znak = f'{os.path.realpath(zr)}|{os.path.getsize(zr)}|{JEZYKI[0]}'
    with _blokada:
        os.makedirs(os.path.dirname(BAZA), exist_ok=True); b = sqlite3.connect(BAZA)
        try:
            if b.execute('select znak from o').fetchone() == (znak,): return b
        except sqlite3.Error: pass
        b.executescript('drop table if exists o; drop table if exists p; create table o(znak); create table p(id primary key, kat, szukaj, dane)')
        with (gzip.open if zr.endswith('.gz') else open)(zr, 'rb') as f:
            for _z, e in ET.iterparse(f):
                if e.tag != 'component': continue
                w = _program(e); e.clear()
                if w: b.execute('insert or replace into p values(?,?,?,?)', (w[0]['id'], w[1], uprosc(w[2]), json.dumps(w[0])))
        b.execute('insert into o values(?)', (znak,)); b.commit(); return b
def _pozycja(w):
    d = json.loads(w[3]); return {'id': d['id'], 'nazwa': d['name'], 'opis': d['summary'], 'ikona': None, 'autor': d['developer_name'], 'pewny': bool(d['metadata']), 'wolny': d['is_free_license'], 'pobran': 0, 'dodany': 0, 'zmieniony': int((d['releases'] or [{}])[0].get('timestamp') or 0), 'dzial': w[1]}
def _lista(sql, *a):
    b = _baza()
    try: return [_pozycja(w) for w in b.execute(sql, a)]
    finally: b.close()
def szukaj(q):
    s = uprosc(q).split(); w = _lista('select * from p where ' + ' and '.join(['szukaj like ?'] * len(s)) + ' limit 200', *[f'%{x}%' for x in s]); return sorted(w, key=lambda p: (not uprosc(p['nazwa']).startswith(s[0]), s[0] not in uprosc(p['nazwa']), p['nazwa']))[:42]
def kategoria(k, strona=1): return _lista('select * from p where kat=? order by id limit 60 offset ?', k, (strona - 1) * 60)
def kolekcja(k, strona=1, ile=36):
    if k in ('popularne', 'nafali'): raise OSError('spis nie zna liczby instalacji')
    w = sorted(_lista('select * from p'), key=lambda p: -p['zmieniony']); return w[(strona - 1) * ile:strona * ile]
def szczegoly(i):
    b = _baza()
    try: w = b.execute('select dane from p where id=?', (i,)).fetchone()
    finally: b.close()
    if not w: raise KeyError(i)
    return json.loads(w[0])
