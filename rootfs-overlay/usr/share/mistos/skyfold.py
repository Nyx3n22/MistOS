"""Skyfold: dysk w chmurze. Polaczenie z chmura, usluga w tle i polecenia: mistos-skyfold demon|folder|teraz|wstrzymaj|wznow|link SCIEZKA
Pliki leza w folderze ~/Skyfold i w chmurze, ktora wybral uzytkownik. MistOS nie ma wlasnych serwerow i niczego nie widzi."""
import datetime, hashlib, io, ipaddress, json, os, re, shutil, signal, socket, stat, subprocess, sys, threading, time, urllib.parse, urllib.request, zipfile
from gi.repository import Gio, GLib, GLibUnix
import profil
import skyfold_sync as S
from tlumaczenia import _

KONF = os.path.join(GLib.get_user_config_dir(), 'mistos', 'skyfold'); PLIK = os.path.join(KONF, 'skyfold.json'); RCONF = os.path.join(KONF, 'rclone.conf')
DANE = os.path.join(GLib.get_user_data_dir(), 'mistos', 'skyfold'); WERSJE = os.path.join(DANE, 'wersje'); RC = os.path.join(DANE, 'rclone')
STAN = os.path.join(GLib.get_user_state_dir(), 'mistos', 'skyfold.json'); CZEKA = os.path.join(GLib.get_user_state_dir(), 'mistos', 'skyfold-czeka'); FOLDER = os.path.join(GLib.get_home_dir(), 'Skyfold')
USLUGA = 'mistos-skyfold.service'; ZRODLO = os.environ.get('MISTOS_RCLONE', 'https://downloads.rclone.org')
# nazwa, opis, ikona, kolor, czy przez logowanie w przegladarce
CHMURY = {'onedrive': ('OneDrive', _('Logowanie kontem Microsoft'), 'weather-overcast-symbolic', 'niebieski', True), 'dropbox': ('Dropbox', _('Logowanie w przeglądarce'), 'package-x-generic-symbolic', 'niebieski', True), 'nextcloud': ('Nextcloud', _('Adres serwera, nazwa i hasło'), 'weather-few-clouds-symbolic', 'morski', False), 'webdav': (_('Serwer WebDAV'), _('Własny serwer albo dysk NAS'), 'network-server-symbolic', 'zielony', False),
          'sftp': (_('Serwer SFTP'), _('Własny komputer albo serwer z SSH'), 'utilities-terminal-symbolic', 'szary', False), 'folder': (_('Pendrive albo dysk sieciowy'), _('Dowolny folder, bez internetu'), 'drive-harddisk-usb-symbolic', 'pomarancz', False), 'google': ('Google Drive', _('Dla zaawansowanych: potrzebny własny klucz Google'), 'folder-remote-symbolic', 'czerwony', True)}
def trwa_gra():
    """Znak od pulpitu, ze na calym ekranie dziala gra. Stary znak (ponad 12 h) nie liczy sie."""
    try: return time.time() - os.stat(os.path.join(GLib.get_user_runtime_dir(), 'mistos-gra')).st_mtime < 43200
    except OSError: return False

class Klopot(Exception): pass

def konf():
    try: return json.load(open(PLIK, encoding='utf-8'))
    except (OSError, ValueError): return {}
def _pisz(p, t, tryb=0o600):
    os.makedirs(os.path.dirname(p), mode=0o700, exist_ok=True); fd = os.open(p + '.n', os.O_WRONLY | os.O_CREAT | os.O_TRUNC, tryb)
    with os.fdopen(fd, 'w', encoding='utf-8') as f: f.write(t)
    os.replace(p + '.n', p)
def zmien(**z): k = {**konf(), **z}; _pisz(PLIK, json.dumps(k, ensure_ascii=False)); sygnal(signal.SIGUSR2)
def stan():
    try: return json.load(open(STAN, encoding='utf-8'))
    except (OSError, ValueError): return {}
def polaczony(): return bool(konf().get('zdalny'))
def dostep():
    """Skyfold dziala tylko na koncie, na ktorym go polaczono."""
    p = profil.aktywny(); return bool(p) and konf().get('konto') in (None, p['id'])
def rclone(): return RC if os.access(RC, os.X_OK) else 'rclone'

# ---------------------------------------------------------------- rclone od tworcow
def _pobierz(u, limit=120_000_000):
    with urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'MistOS Skyfold'}), timeout=60) as r: d = r.read(limit + 1)
    if len(d) > limit: raise Klopot(_('Pobrany plik jest za duży'))
    return d
def nowy_rclone(koniecznie=False):
    """OneDrive, Dropbox i Google zmieniaja sie czesciej niz paczka z Ubuntu, wiec dla nich program pochodzi wprost od tworcow. Suma kontrolna z ich strony musi sie zgadzac."""
    try:
        w = _pobierz(ZRODLO + '/version.txt', 200).decode().strip().split()[-1]
        if not re.fullmatch(r'v\d+\.\d+\.\d+', w): raise Klopot(w[:40])
        if os.access(RC, os.X_OK) and konf().get('rclone') == w: return False
        arch = {'x86_64': 'amd64', 'aarch64': 'arm64'}.get(os.uname().machine, 'amd64'); n = f'rclone-{w}-linux-{arch}.zip'; sumy = _pobierz(f'{ZRODLO}/{w}/SHA256SUMS', 200_000).decode(errors='replace'); m = re.search(r'^([0-9a-f]{64})\s+\*?' + re.escape(n) + '$', sumy, re.M); d = _pobierz(f'{ZRODLO}/{w}/{n}')
        if not m or hashlib.sha256(d).hexdigest() != m[1]: raise Klopot(_('Pobrany program ma złą sumę kontrolną'))
        z = zipfile.ZipFile(io.BytesIO(d)); b = z.read(next(x for x in z.namelist() if x.endswith('/rclone'))); os.makedirs(DANE, exist_ok=True)
        with open(RC + '.n', 'wb') as f: f.write(b)
        os.chmod(RC + '.n', 0o755); os.replace(RC + '.n', RC); _pisz(PLIK, json.dumps({**konf(), 'rclone': w}, ensure_ascii=False)); return True
    except (OSError, ValueError, StopIteration, zipfile.BadZipFile, Klopot) as e:
        if koniecznie and not os.access(RC, os.X_OK): raise Klopot(_('Nie udało się pobrać programu rclone: {}').format(e))
        return False

# ---------------------------------------------------------------- laczenie
_logowanie = [None]
def przerwij_logowanie(): p = _logowanie[0]; p and p.poll() is None and p.terminate()
def _token(rodzaj, klucz=()):
    """Logowanie w przegladarce. Haslo widzi tylko strona Microsoft, Dropbox albo Google; tu wraca zeton dostepu."""
    n = {'google': 'drive'}.get(rodzaj, rodzaj); p = _logowanie[0] = subprocess.Popen([rclone(), '--config', '/dev/null', 'authorize', n, *klucz], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, stdin=subprocess.DEVNULL)
    zegar = threading.Timer(600, przerwij_logowanie); zegar.start(); o = p.communicate()[0]; zegar.cancel(); _logowanie[0] = None; m = re.search(r'^\s*(\{.*"access_token".*\})\s*$', o, re.M)
    if not m: raise Klopot(_('Logowanie przerwane') if p.returncode in (-15, 143) else S.ramka(o) or _('Logowanie się nie udało'))
    return m[1]
def _zaciemnij(h): return subprocess.run(['rclone', 'obscure', '-'], input=h, capture_output=True, text=True, check=True).stdout.strip()
def _adres(u):
    """Bez szyfrowania wolno tylko we wlasnej sieci."""
    u = u.strip().rstrip('/'); u = u if '://' in u else 'https://' + u; a = urllib.parse.urlsplit(u); h = a.hostname or ''
    if a.scheme not in ('https', 'http') or not h or a.username: raise Klopot(_('Nieprawidłowy adres serwera'))
    if a.scheme == 'http':
        try: lok = ipaddress.ip_address(h).is_private
        except ValueError: lok = h == 'localhost' or h.endswith(('.local', '.lan', '.home.arpa'))
        if not lok: raise Klopot(_('Ten adres nie jest szyfrowany. Użyj https://'))
    return u
def polacz(rodzaj, pola=None, krok=lambda t: None):
    """Zapisuje polaczenie i robi pierwsza synchronizacje. Wolane w watku; krok(tekst) informuje okno."""
    pola = pola or {}; w = {}; opis = ''
    if rodzaj == 'folder':
        k = os.path.abspath(pola['folder'])
        if k == FOLDER or k.startswith(FOLDER + '/') or FOLDER.startswith(k + '/'): raise Klopot(_('Wybierz miejsce na innym dysku, nie folder domowy'))
        zdalny = os.path.join(k, 'Skyfold'); opis = k
    else:
        zdalny = 'chmura:Skyfold'
        if CHMURY[rodzaj][4]:
            krok(_('Pobieram program do łączenia z chmurą…')); nowy_rclone(True); krok(_('Zaloguj się w przeglądarce, która się otworzyła. Potem wróć tutaj.')); kl = (pola['id'].strip(), pola['sekret'].strip()) if rodzaj == 'google' else (); t = _token(rodzaj, kl); w = {'type': {'google': 'drive'}.get(rodzaj, rodzaj), 'token': t}
            if rodzaj == 'google': w.update(client_id=kl[0], client_secret=kl[1], scope='drive')
            if rodzaj == 'onedrive':
                with urllib.request.urlopen(urllib.request.Request('https://graph.microsoft.com/v1.0/me/drive', headers={'Authorization': 'Bearer ' + json.loads(t)['access_token']}), timeout=30) as r: d = json.load(r)
                w.update(drive_id=d['id'], drive_type=d['driveType']); opis = ((d.get('owner') or {}).get('user') or {}).get('displayName', '')
        elif rodzaj in ('nextcloud', 'webdav'):
            a = _adres(pola['adres']); u = pola['nazwa'].strip()
            if rodzaj == 'nextcloud' and '/remote.php/' not in a: a += '/remote.php/dav/files/' + urllib.parse.quote(u)
            w = {'type': 'webdav', 'url': a, 'vendor': 'nextcloud' if rodzaj == 'nextcloud' else 'other', 'user': u, 'pass': _zaciemnij(pola['haslo'])}; opis = urllib.parse.urlsplit(a).hostname
        else:
            h, _d, po = pola['adres'].strip().partition(':'); po = po or '22'
            if not re.fullmatch(r'[A-Za-z0-9._-]+', h) or h.startswith('-') or not po.isdigit(): raise Klopot(_('Nieprawidłowy adres serwera'))
            krok(_('Sprawdzam serwer…')); kl = subprocess.run(['ssh-keyscan', '-T', '10', '-p', po, h], capture_output=True, text=True).stdout
            if not kl.strip(): raise Klopot(_('Serwer nie odpowiada'))
            _pisz(os.path.join(KONF, 'known_hosts'), kl); w = {'type': 'sftp', 'host': h, 'port': po, 'user': pola['nazwa'].strip(), 'pass': _zaciemnij(pola['haslo']), 'known_hosts_file': os.path.join(KONF, 'known_hosts')}; opis = h
        if any('\n' in str(v) for v in w.values()): raise Klopot(_('Nieprawidłowe dane'))
        _pisz(RCONF, '[chmura]\n' + ''.join(f'{k} = {v}\n' for k, v in w.items()))
    krok(_('Łączę się…')); _pisz(PLIK, json.dumps({**konf(), 'rodzaj': rodzaj, 'zdalny': zdalny, 'opis': opis or '', 'od': int(time.time()), 'wstrzymany': False, 'konto': (profil.aktywny() or {}).get('id')}, ensure_ascii=False)); s = silnik()
    try: s.rclone('mkdir', zdalny); s.przygotuj()
    except S.Blad as e: _pisz(PLIK, json.dumps({k: v for k, v in konf().items() if k == 'rclone'})); shutil.rmtree(RCONF, ignore_errors=True); os.path.exists(RCONF) and os.remove(RCONF); raise Klopot(str(e))
    ozdob(); subprocess.run(['systemctl', '--user', 'enable', '--now', USLUGA], capture_output=True)
def odtworz():
    """Folder w chmurze skasowany gdzie indziej: zaklada go od nowa i wysyla wszystko z komputera."""
    s = silnik(); s.rclone('mkdir', konf()['zdalny']); s.przygotuj(); os.path.exists(s.plik) and os.remove(s.plik); sygnal(signal.SIGUSR1)
def rozlacz():
    """Pliki zostaja i w folderze, i w chmurze; znika tylko polaczenie."""
    subprocess.run(['systemctl', '--user', 'disable', '--now', USLUGA], capture_output=True)
    for p in (RCONF, STAN, CZEKA, os.path.join(DANE, 'stan.json'), os.path.join(KONF, 'known_hosts')):
        if os.path.exists(p): os.remove(p)
    _pisz(PLIK, json.dumps({k: v for k, v in konf().items() if k == 'rclone'})); zakladka(False)
def silnik(**k):
    c = konf(); o = ['--bwlimit', f"{c['limit']}k"] if c.get('limit') else []
    if c.get('rodzaj') == 'google': o += ['--drive-skip-gdocs']
    return S.Skyfold(FOLDER, c['zdalny'], os.path.join(DANE, 'stan.json'), WERSJE, rclone(), RCONF if os.path.exists(RCONF) else '/dev/null', o, **k)
def miejsce():
    """Zajete i wolne miejsce w chmurze; nie kazdy serwer je podaje."""
    try: d = json.loads(silnik().rclone('about', '--json', konf()['zdalny'].split(':')[0] + ':' if ':' in konf()['zdalny'] else konf()['zdalny'])); return d.get('used'), d.get('total')
    except (S.Blad, ValueError, KeyError): return None, None
def zakladka(jest=True):
    """Skyfold na bocznej liscie w Plikach."""
    p = os.path.join(GLib.get_user_config_dir(), 'gtk-3.0', 'bookmarks'); u = GLib.filename_to_uri(FOLDER) + ' Skyfold'
    try: w = open(p, encoding='utf-8').read().splitlines()
    except OSError: w = []
    n = [x for x in w if x.split(' ')[0] != u.split(' ')[0]] + ([u] if jest else [])
    if n != w: os.makedirs(os.path.dirname(p), exist_ok=True); open(p, 'w', encoding='utf-8').write('\n'.join(n) + '\n')
def ozdob():
    os.makedirs(FOLDER, exist_ok=True); zakladka()
    try: Gio.File.new_for_path(FOLDER).set_attribute_string('metadata::custom-icon-name', 'folder-skyfold', 0, None)
    except GLib.Error: pass   # bez metadanych folder ma zwykla ikone
def link(p):
    """Adres do udostepnienia pliku; daja go OneDrive, Dropbox, Nextcloud i Google."""
    w = os.path.relpath(os.path.abspath(p), FOLDER)
    if w.startswith('..'): raise Klopot(_('Ten plik nie leży w folderze Skyfold'))
    if not dostep(): raise Klopot(_('Zaloguj się do MistAccount, żeby udostępniać pliki'))
    s = silnik()
    try: o = s.rclone('link', s.zd(w)).strip()
    except S.Brak: raise Klopot(_('Brak połączenia z chmurą'))
    except S.Blad as e: raise Klopot(_('Ta chmura nie daje linków do plików') if "doesn't support" in str(e) or 'not supported' in str(e) else str(e))
    return o.splitlines()[-1]

# ---------------------------------------------------------------- usluga
def pid():
    try: p = int(subprocess.run(['systemctl', '--user', 'show', '-p', 'MainPID', '--value', USLUGA], capture_output=True, text=True).stdout or 0)
    except (OSError, ValueError): p = 0
    return p or stan().get('pid') or 0
def sygnal(s):
    p = pid()
    try: p and b'skyfold' in open(f'/proc/{p}/cmdline', 'rb').read() and os.kill(p, s)
    except OSError: pass
class Demon:
    def __init__(self):
        self.petla = GLib.MainLoop(); self.mon = {}; self.pracuje = False; self.znow = False; self.zgoda = None; self.opoznienie = 0; self.bledy = 0; self.koniec = False; self.siec = Gio.NetworkMonitor.get_default(); self.siec.connect('network-changed', lambda *_x: self.za(4)); self.ost = stan().get('kiedy')
        for s, f in ((signal.SIGUSR1, lambda: self.za(0)), (signal.SIGUSR2, self.nowa_konf), (signal.SIGTERM, self.stop), (signal.SIGINT, self.stop)): GLibUnix.signal_add(GLib.PRIORITY_DEFAULT, s, lambda f=f: (f(), True)[1])
        self.kto = Gio.File.new_for_path(profil.AKTYWNY).monitor_file(Gio.FileMonitorFlags.WATCH_MOVES, None); self.kto.connect('changed', lambda *_x: self.za(1))   # zalogowanie i wylogowanie
        self.sledz(); GLib.timeout_add_seconds(self.odstep(), self.okresowo); GLib.timeout_add_seconds(1800, lambda: (self.konto(), True)[1]); GLib.timeout_add_seconds(86400, lambda: (konf().get('rclone') and threading.Thread(target=nowy_rclone, daemon=True).start(), True)[1]); self.za(1)
    def odstep(self): return max(30, int(konf().get('co', 60 if konf().get('rodzaj') == 'folder' else 120)))
    def okresowo(self): self.za(0); GLib.timeout_add_seconds(self.odstep(), self.okresowo); return False
    def stop(self): self.koniec = True; self.petla.quit()
    def nowa_konf(self):
        if konf().get('wstrzymany'): self.zapisz('wstrzymany')
        else: self.za(0)
    def sledz(self):
        """Pilnuje folderu i podfolderow; przy bardzo wielu podfolderach wystarcza sprawdzanie co pewien czas."""
        jest = set()
        for k, d, _f in os.walk(FOLDER):
            jest.add(k); d[:] = [x for x in d if not S.POMIN.search(x)]
            if len(jest) > 3000: break
        for k in set(self.mon) - jest: self.mon.pop(k).cancel()
        for k in jest - set(self.mon):
            try: m = Gio.File.new_for_path(k).monitor_directory(Gio.FileMonitorFlags.WATCH_MOVES, None); m.connect('changed', self.zmiana); self.mon[k] = m
            except GLib.Error: break
    def zmiana(self, _m, f, _o, co):
        if co != Gio.FileMonitorEvent.ATTRIBUTE_CHANGED and not self.pobieram and not S.POMIN.search(f.get_basename() or ''): self.za(2.5)
    pobieram = False
    def za(self, s):
        """Kolejne zmiany w krotkim czasie to jedna synchronizacja."""
        if self.opoznienie: GLib.source_remove(self.opoznienie)
        def start():
            self.opoznienie = 0
            if trwa_gra(): self.za(120)   # gra ma pierwszenstwo: synchronizacja czeka na jej koniec
            else: self.start()
            return False
        self.opoznienie = GLib.timeout_add(int(s * 1000) + 10, start)
    def zapisz(self, st, **w):
        k = konf(); d = {'stan': st, 'kiedy': self.ost, 'pid': os.getpid(), 'chmura': CHMURY.get(k.get('rodzaj'), ('',))[0], **w}; t = json.dumps(d, ensure_ascii=False)
        if t != getattr(self, 'zap', None): self.zap = t; _pisz(STAN, t, 0o600)
    def start(self):
        k = konf()
        if not k.get('zdalny') or self.koniec: return
        if not dostep(): self.zapisz('wylogowany'); return
        if k.get('wstrzymany'): self.zapisz('wstrzymany'); return
        if self.pracuje: self.znow = True; return
        if k['rodzaj'] != 'folder' and (not self.siec.get_network_available()): self.zapisz('offline'); return
        if k.get('oszczedzaj') and self.siec.get_network_metered(): self.zapisz('limit'); return
        d = os.path.join(DANE, 'decyzja')
        if os.path.exists(d): self.zgoda = open(d).read().strip(); os.remove(d)
        self.pracuje, self.znow, z, self.zgoda = True, False, self.zgoda, None; threading.Thread(target=self.praca, args=(z,), daemon=True).start()
    def praca(self, zgoda):
        def postep(co, ile, z): GLib.idle_add(self.zapisz, 'praca'); self.pobieram = co == 'pobierz'; GLib.idle_add(lambda: self.zapisz('praca', co=co, ile=ile, z=z) and False)
        s = silnik(postep=postep, przerwij=lambda: self.koniec or konf().get('wstrzymany', False) or not dostep()); w = None; st = ('ok', {})
        try: w = s.synchronizuj(zgoda if zgoda in ('usun', 'przywroc') else None)
        except S.Pytanie as e: st = ('pytanie', {'co': str(e), 'ile': e.ile, 'z': e.z})
        except S.Brak as e: st = ('blad', {'opis': _('W chmurze nie ma już folderu Skyfold'), 'znikl': True}) if str(e) == 'znacznik' and konf().get('rodzaj') != 'folder' else ('offline', {'opis': '' if str(e) in ('przerwane', 'znacznik') else str(e)[:200], 'dysk': konf().get('rodzaj') == 'folder'})
        except (S.Blad, OSError, ValueError) as e: st = ('blad', {'opis': str(e)[:300]})
        GLib.idle_add(self.po, s, w, st)
    def po(self, s, w, st):
        self.pracuje = False; self.pobieram = False
        try: _pisz(CZEKA, '\n'.join(s.czekaja if w is not None else s.oczekujace()))
        except OSError: pass
        if w is not None:
            self.ost = int(time.time()); self.bledy = 0; self.zapisz('ok', plikow=w['razem'], zostalo=w['zostalo'])
            if w['konflikty']: powiadom(_('Dwie wersje pliku'), _('{} zmienił się w dwóch miejscach. Obie wersje są w folderze Skyfold.').format(os.path.basename(w['konflikty'][0])))
            if w['zostalo']: self.za(4)
        else:
            self.zapisz(st[0], **st[1])
            if st[0] == 'pytanie' and not getattr(self, 'pytano', False): self.pytano = True; powiadom('Skyfold', _('Zniknęło {} z {} plików. Otwórz Skyfold i zdecyduj, czy usunąć je też w drugim miejscu.').format(st[1]['ile'], st[1]['z']))
            if st[0] == 'blad': self.bledy += 1; self.za(min(1800, 30 * 2 ** self.bledy))
        if st[0] != 'pytanie': self.pytano = False
        self.sledz(); self.znow and self.za(1); self.ost and not getattr(self, 'kopia', 0) and self.konto(); return False
    def konto(self):
        """Kopia ustawien i osiagniec MistAccount, gdy cos sie zmienilo."""
        self.kopia = 1
        def praca():
            try: import konto_chmura; konto_chmura.wyslij()
            except Exception as e: print('MistAccount:', e, file=sys.stderr)   # kopia konta nie moze zatrzymac plikow
        self.ost and not konf().get('wstrzymany') and threading.Thread(target=praca, daemon=True).start()
def powiadom(t, o): subprocess.Popen(['notify-send', '-a', 'Skyfold', '-i', 'mistos-skyfold', t, o], stderr=subprocess.DEVNULL)
def decyzja(co): os.makedirs(DANE, exist_ok=True); open(os.path.join(DANE, 'decyzja'), 'w').write(co); sygnal(signal.SIGUSR1)

def opis_stanu(d=None):
    """(ikona, kolor, tekst) do okna."""
    d = stan() if d is None else d; s = d.get('stan'); k = d.get('kiedy'); min_ = int((time.time() - k) / 60) if k else None; kiedy = '' if k is None else _('przed chwilą') if min_ < 2 else _('{} min temu').format(min_) if min_ < 60 else GLib.DateTime.new_from_unix_local(k).format('%-d.%m, %H:%M')
    return {'ok': ('object-select-symbolic', 'zielony', _('Wszystko zsynchronizowane, {}').format(kiedy)), 'praca': ('view-refresh-symbolic', 'niebieski', (_('Wysyłam: {}%') if d.get('co') == 'wyslij' else _('Pobieram: {}%')).format(d.get('ile', 0)) if d.get('co') else _('Synchronizuję…')), 'wstrzymany': ('media-playback-pause-symbolic', 'szary', _('Wstrzymane')), 'limit': ('network-cellular-symbolic', 'zolty', _('Czeka na sieć bez limitu danych')),
            'offline': ('network-offline-symbolic', 'szary', _('Podłącz dysk z folderem Skyfold') if d.get('dysk') else _('Brak połączenia. Pliki czekają na internet.')), 'pytanie': ('dialog-question-symbolic', 'pomarancz', _('Zniknęło {} z {} plików. Czekam na decyzję.').format(d.get('ile'), d.get('z'))), 'blad': ('dialog-warning-symbolic', 'czerwony', _('Błąd: {}').format(d.get('opis', '')))}.get(s, ('content-loading-symbolic', 'szary', _('Uruchamiam…')))

def main():
    a = sys.argv[1:] or ['folder']; c = a[0]
    if c == 'demon':
        if polaczony(): os.makedirs(FOLDER, exist_ok=True); Demon().petla.run()
    elif c == 'folder': os.execvp('nautilus', ['nautilus', FOLDER]) if polaczony() and dostep() else os.execvp('mistos-ustawienia', ['mistos-ustawienia', 'skyfold'])
    elif c == 'teraz': sygnal(signal.SIGUSR1)
    elif c in ('wstrzymaj', 'wznow'): zmien(wstrzymany=c == 'wstrzymaj')
    elif c == 'link' and len(a) > 1: import skyfold_link; skyfold_link.main(a[1])
    else: sys.exit('mistos-skyfold folder|teraz|wstrzymaj|wznow|link PLIK')
if __name__ == '__main__': main()
