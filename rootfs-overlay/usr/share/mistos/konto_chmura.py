"""MistAccount w chmurze: zaszyfrowana kopia ustawien i osiagniec w folderze Skyfold. Klucz powstaje z hasla konta, wiec bez hasla kopii nie da sie otworzyc.
Kazdy komputer zapisuje wlasny plik: <id konta>.<id komputera>.mist"""
import io, json, os, re, secrets, shutil, socket, subprocess, tempfile, time, zipfile, hashlib
from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from gi.repository import GLib
import profil
import skyfold

SCIEZKI = ('org/gnome/desktop/interface/', 'org/gnome/desktop/background/', 'org/gnome/desktop/screensaver/', 'org/gnome/desktop/wm/preferences/', 'org/gnome/desktop/peripherals/', 'org/gnome/desktop/sound/', 'org/gnome/desktop/input-sources/', 'org/gnome/settings-daemon/plugins/color/', 'org/gnome/settings-daemon/plugins/power/', 'org/gnome/shell/extensions/dash-to-dock/', 'pl/mistos/')
KLUCZE = os.path.join(skyfold.KONF, 'klucze.json'); KAT = '.mistaccount'; WERSJA = b'MISTACCOUNT1\n'; TAPETY = os.path.join(GLib.get_user_data_dir(), 'backgrounds')
class ZleHaslo(Exception): pass

def klucz(haslo, sol): return hashlib.scrypt(haslo.encode(), salt=bytes.fromhex(sol), n=2 ** 15, r=8, p=1, maxmem=80_000_000, dklen=32)
def _klucze():
    try: return json.load(open(KLUCZE, encoding='utf-8'))
    except (OSError, ValueError): return {}
def wlacz(ident, haslo, sol=None):
    """Klucz (nie haslo) zostaje na tym komputerze w pliku tylko dla wlasciciela, zeby kopie robily sie same."""
    sol = sol or secrets.token_hex(16); skyfold._pisz(KLUCZE, json.dumps({**_klucze(), ident: [sol, klucz(haslo, sol).hex()]}))
def wylacz(ident): k = _klucze(); k.pop(ident, None); skyfold._pisz(KLUCZE, json.dumps(k))
def wlaczone(ident): return ident in _klucze()
def komputer():
    try: return hashlib.sha256(b'mistos' + open('/etc/machine-id', 'rb').read()).hexdigest()[:12]
    except OSError: return 'komputer'

# ---------------------------------------------------------------- zawartosc
def spakuj(ident):
    """Wyglad i ustawienia z dozwolonej listy, tapeta z folderu domowego, lista programow i profil z osiagnieciami."""
    b = io.BytesIO(); u = subprocess.run(['dconf', 'dump', '/'], capture_output=True, text=True).stdout; w = []; bierz = False
    for l in u.splitlines():
        m = re.fullmatch(r'\[(.*)\]', l)
        if m: bierz = (m[1] + '/').startswith(SCIEZKI)
        if bierz and l: w.append(l)
    dom = GLib.get_home_dir()
    with zipfile.ZipFile(b, 'w', zipfile.ZIP_DEFLATED) as z:
        m = re.search(r"^picture-uri='(file://[^']+)'$", '\n'.join(w), re.M); p = m and GLib.filename_from_uri(m[1])[0]
        if p and p.startswith(dom) and os.path.isfile(p) and os.path.getsize(p) < 15_000_000: z.write(p, 'tapeta/' + os.path.basename(p))
        z.writestr('ustawienia.ini', '\n'.join(w)); z.writestr('programy.json', json.dumps(sorted(set(subprocess.run(['flatpak', 'list', '--app', '--columns=application'], capture_output=True, text=True).stdout.split()))))
        profil._powloka('Zapisz', czekaj=True)
        for n in profil.PLIKI:
            q = os.path.join(profil.KAT, ident, n)
            if os.path.exists(q): z.write(q, 'profil/' + n)
    return b.getvalue()
def szyfruj(ident, dane, k):
    sol, kl = k; p = next((x for x in profil.lista() if x['id'] == ident), {}); g = json.dumps({'id': ident, 'nick': p.get('nick', ''), 'kolor': p.get('kolor'), 'sol': sol, 'komputer': socket.gethostname(), 'kiedy': int(time.time())}, ensure_ascii=False).encode(); n = secrets.token_bytes(12); return WERSJA + g + b'\n' + n + AESGCM(bytes.fromhex(kl)).encrypt(n, dane, g)
def naglowek(d):
    if not d.startswith(WERSJA): raise ValueError('MISTACCOUNT')
    g, _x, r = d[len(WERSJA):].partition(b'\n'); h = json.loads(g)
    if not re.fullmatch(r'[0-9a-f]{12}', h['id']) or not re.fullmatch(r'[0-9a-f]{32}', h['sol']): raise ValueError('MISTACCOUNT')
    return h, g, r
def odszyfruj(d, kl):
    _h, g, r = naglowek(d)
    try: return AESGCM(kl).decrypt(r[:12], r[12:], g)
    except InvalidTag: raise ZleHaslo()

# ---------------------------------------------------------------- wysylanie i odbior
def _odcisk(d):
    """Odcisk tresci bez czasu: zip z tymi samymi plikami daje ten sam wynik."""
    z = zipfile.ZipFile(io.BytesIO(d)); h = hashlib.sha256()
    for n in sorted(z.namelist()): h.update(n.encode() + z.read(n))
    return h.hexdigest()
def wyslij(zawsze=False):
    """Kopia aktywnego konta, tylko gdy cos sie zmienilo. Zwraca czas ostatniej kopii."""
    p = profil.aktywny(); k = p and _klucze().get(p['id'])
    if not k or not skyfold.polaczony(): return None
    polacz_osiagniecia(p['id'], k); d = spakuj(p['id']); o = _odcisk(d); c = skyfold.konf().get('kopia', {})
    if c.get('odcisk') == o and c.get('id') == p['id'] and not zawsze: return c.get('kiedy')
    s = skyfold.silnik()
    with tempfile.NamedTemporaryFile(suffix='.mist') as f: f.write(szyfruj(p['id'], d, k)); f.flush(); s.rclone('copyto', '--ignore-times', f.name, s.zd(f"{KAT}/{p['id']}.{komputer()}.mist"))
    n = {'id': p['id'], 'odcisk': o, 'kiedy': int(time.time())}; skyfold._pisz(skyfold.PLIK, json.dumps({**skyfold.konf(), 'kopia': n}, ensure_ascii=False)); return n['kiedy']
def kopie():
    """Wszystkie konta zapisane w chmurze: [(naglowek, dane)], najnowsze pierwsze."""
    s = skyfold.silnik(); w = []
    with tempfile.TemporaryDirectory() as t:
        s.rclone('copy', s.zd(KAT), t, '--include', '*.mist', '--max-size', '40M')
        for n in os.listdir(t):
            try: d = open(os.path.join(t, n), 'rb').read(); w.append((naglowek(d)[0], d))
            except (OSError, ValueError, KeyError): pass
    return sorted(w, key=lambda x: -x[0].get('kiedy', 0))
def _scal(kat, z):
    """Osiagniecia z innego komputera: zdobyte sie sumuja, liczniki biora wieksza wartosc."""
    for n in ('liczniki.json', 'zdobyte.json', 'czas.json'):
        if 'profil/' + n not in z.namelist(): continue
        a, b = profil._czytaj(os.path.join(kat, n)), json.loads(z.read('profil/' + n))
        if not isinstance(b, dict): continue
        for k, v in b.items():
            if n == 'zdobyte.json': a[k] = min(a.get(k) or v, v) if isinstance(v, (int, float)) else a.get(k, v)
            elif n == 'liczniki.json': a[k] = max(a.get(k, 0), v) if isinstance(v, (int, float)) and isinstance(a.get(k, 0), (int, float)) else a.get(k, v)
            elif isinstance(v, dict) and v.get('s', 0) > (a.get(k) or {}).get('s', 0): a[k] = v
        profil._pisz(os.path.join(kat, n), a)
def polacz_osiagniecia(ident, k):
    """To samo konto na kilku komputerach."""
    for h, d in kopie():
        if h['id'] != ident or h['komputer'] == socket.gethostname(): continue
        try: z = zipfile.ZipFile(io.BytesIO(odszyfruj(d, bytes.fromhex(k[1]) if h['sol'] == k[0] else b'\0' * 32)))
        except (ZleHaslo, zipfile.BadZipFile): continue   # tamten komputer ma inne haslo
        profil._powloka('Zapisz', czekaj=True); _scal(os.path.join(profil.KAT, ident), z); profil._powloka('Przeladuj', czekaj=True)
def przywroc(d, haslo, ustawienia=True):
    """Loguje na konto z kopii. Zwraca liste programow, ktorych tu brakuje."""
    h, _g, _r = naglowek(d); dane = odszyfruj(d, klucz(haslo, h['sol'])); z = zipfile.ZipFile(io.BytesIO(dane)); i = h['id']; kat = os.path.join(profil.KAT, i)
    if not os.path.exists(os.path.join(kat, 'profil.json')):
        os.makedirs(kat, mode=0o700, exist_ok=True)
        for n in profil.PLIKI:
            if 'profil/' + n in z.namelist():
                b = z.read('profil/' + n)
                if n.endswith('.json') and not isinstance(json.loads(b), dict) or n.endswith('.png') and not b.startswith(b'\x89PNG'): continue
                with open(os.path.join(kat, n), 'wb') as f: f.write(b)
    else: _scal(kat, z)
    wlacz(i, haslo, h['sol']); profil.ustaw_pin(i, haslo); profil.zaloguj(i)
    if not skyfold.konf().get('konto'): skyfold.zmien(konto=i)   # chmura polaczona przy logowaniu nalezy do tego konta
    if ustawienia:
        t = z.read('ustawienia.ini').decode(); w = []; bierz = False
        for l in t.splitlines():
            m = re.fullmatch(r'\[(.*)\]', l)
            if m: bierz = (m[1] + '/').startswith(SCIEZKI)
            if bierz: w.append(l)
        for n in z.namelist():
            if n.startswith('tapeta/') and os.path.basename(n):
                os.makedirs(TAPETY, exist_ok=True); c = os.path.join(TAPETY, os.path.basename(n))
                with open(c, 'wb') as f: f.write(z.read(n))
                w = [re.sub(r"^(picture-uri(?:-dark)?)='file://[^']*" + re.escape(GLib.uri_escape_string(os.path.basename(n), "!$&'()*+,;=:@", False)) + "'", lambda m: f"{m[1]}='{GLib.filename_to_uri(c)}'", x) for x in w]
        subprocess.run(['dconf', 'load', '/'], input='\n'.join(w) + '\n', text=True, capture_output=True)
    ma = set(subprocess.run(['flatpak', 'list', '--app', '--columns=application'], capture_output=True, text=True).stdout.split()); return [x for x in json.loads(z.read('programy.json')) if re.fullmatch(r'[A-Za-z0-9_.-]{3,200}', x) and x not in ma]
def usun(ident):
    """Kopia konta znika z chmury i z tego komputera."""
    s = skyfold.silnik(); s.rclone('delete', s.zd(KAT), '--include', ident + '.*.mist'); wylacz(ident)
