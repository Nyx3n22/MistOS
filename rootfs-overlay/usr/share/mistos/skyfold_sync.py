"""Skyfold: synchronizacja folderu z chmura. Porownuje trzy obrazy: folder, chmure i stan po ostatniej synchronizacji.
Zasady: nic nie ginie. Usuniete i zastapione pliki leza 30 dni w "wersjach", a gdy ten sam plik zmienil sie w dwoch miejscach, zostaja obie wersje.
Przesyla rclone; tu jest tylko decyzja, co przeslac. Bez okien, wiec da sie to sprawdzac osobno."""
import datetime, json, os, re, shutil, socket, subprocess, tempfile, time

ZNACZNIK = '.mistaccount/skyfold.json'   # po nim wiadomo, ze to wlasciwe miejsce (pendrive albo dysk sieciowy moze byc odlaczony)
POMIN = re.compile(r'(^|/)(\.~lock\.|~\$|\.Trash-|\.goutputstream-|\.nfs|\.directory$|Thumbs\.db$|desktop\.ini$|\.DS_Store$|\.mistaccount(/|$))|\.(part|crdownload|tmp|swp|partial|skyfold)$|~$')
class Blad(Exception): pass
class Brak(Blad): pass          # chmura niedostepna (brak sieci, odlaczony dysk)
class Pytanie(Blad): pass       # zniknelo podejrzanie duzo plikow

def ramka(o):
    """Krotki powod bledu z dlugiego wyjscia rclone."""
    w = [re.sub(r'^\S+ \S+ (ERROR|NOTICE|CRITICAL|Fatal error):?\s*', '', x).strip() for x in o.splitlines() if re.search('ERROR|CRITICAL|Fatal|Failed', x)]
    return (w[-1] if w else o.strip().splitlines()[-1] if o.strip() else '')[:400]
SIEC = re.compile(r'no such host|connection refused|network is unreachable|i/o timeout|no route to host|TLS handshake timeout|context deadline|connection reset|dial tcp|EOF$|503|502', re.I)

class Skyfold:
    def __init__(self, folder, zdalny, stan, wersje, rclone='rclone', konf=None, opcje=(), postep=None, przerwij=lambda: False):
        self.f, self.z, self.plik, self.wer, self.rc, self.konf, self.opcje, self.postep, self.przerwij = folder.rstrip('/'), zdalny, stan, wersje, rclone, konf, list(opcje), postep or (lambda *_a: None), przerwij; self.proc = None
    # ------------------------------------------------ rclone
    def rclone(self, *p, wejscie=None, dobre=(0,), sledz=None):
        a = [self.rc, *(['--config', self.konf] if self.konf else []), '--retries', '2', '--low-level-retries', '4', '--contimeout', '20s', '--timeout', '60s', '--log-level', 'NOTICE', *self.opcje, *p]
        with tempfile.TemporaryFile('w+b') as we:
            if wejscie is not None: we.write(wejscie.encode()); we.seek(0)
            if sledz: a += ['--stats', '1s', '--stats-one-line', '--stats-log-level', 'NOTICE']
            try: self.proc = subprocess.Popen(a, stdin=we if wejscie is not None else subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE if sledz else subprocess.STDOUT if p[0] != 'lsjson' else subprocess.PIPE, text=True, errors='replace', start_new_session=True)
            except OSError as e: raise Blad(str(e))
            if sledz:
                bl = []
                for w in self.proc.stderr:
                    m = re.search(r'(\d+)%', w)
                    if m and 'ETA' in w: sledz(int(m[1]))
                    else: bl.append(w)
                    if self.przerwij(): self.proc.terminate()
                self.proc.wait(); o, e = '', ''.join(bl)
            else: o, e = self.proc.communicate()
        k = self.proc.returncode; self.proc = None
        if self.przerwij(): raise Brak('przerwane')
        if k == 3 and p[0] == 'lsjson': raise Brak('znacznik')   # nie ma takiego folderu
        if k not in dobre:
            t = ramka((e or '') + ('' if p[0] == 'lsjson' else o or '')); raise (Brak if SIEC.search(t) else Blad)(t or f'rclone: {k}')
        return o
    def zd(self, p=''): return self.z if not p else self.z.rstrip('/') + '/' + p if not self.z.endswith(':') else self.z + p
    # ------------------------------------------------ trzy obrazy
    def lokalne(self):
        pl, ka = {}, set()
        for k, dirs, files in os.walk(self.f):
            w = os.path.relpath(k, self.f); w = '' if w == '.' else w + '/'
            dirs[:] = [d for d in dirs if not os.path.islink(k + '/' + d) and not POMIN.search(w + d)]; ka.update(w + d for d in dirs)
            for n in files:
                if POMIN.search(w + n): continue
                try: s = os.stat(k + '/' + n, follow_symlinks=False)
                except OSError: continue
                if (s.st_mode & 0o170000) == 0o100000: pl[w + n] = [s.st_size, s.st_mtime_ns]
        return pl, ka
    def zdalne(self):
        pl, ka = {}, set(); jest = False
        for x in json.loads(self.rclone('lsjson', '-R', '--no-mimetype', self.zd()) or '[]'):
            p = x['Path']
            if p == ZNACZNIK: jest = True
            if POMIN.search(p): continue
            if x['IsDir']: ka.add(p)
            elif x['Size'] >= 0: pl[p] = [x['Size'], x.get('ModTime', '')]   # -1: dokument Google, ktorego nie da sie pobrac jako plik
        if not jest: raise Brak('znacznik')
        return pl, ka
    def czytaj(self):
        try: d = json.load(open(self.plik, encoding='utf-8')); return d if d.get('gdzie') == self.z else {}
        except (OSError, ValueError): return {}
    def zapisz(self, pl, ka):
        os.makedirs(os.path.dirname(self.plik), exist_ok=True)
        with open(self.plik + '.n', 'w', encoding='utf-8') as f: json.dump({'gdzie': self.z, 'pliki': pl, 'katalogi': sorted(ka)}, f, ensure_ascii=False)
        os.replace(self.plik + '.n', self.plik)
    @staticmethod
    def czas(t):
        """Czas z chmury w sekundach."""
        try: return datetime.datetime.fromisoformat(re.sub(r'\.(\d{1,6})\d*', r'.\1', t.replace('Z', '+00:00'))).timestamp()
        except ValueError: return 0
    def plan(self, L, R, S):
        """Co zrobic z kazdym plikiem: wyslij, pobierz, usun tu, usun tam, konflikt."""
        w = {'wyslij': [], 'pobierz': [], 'usun_tu': [], 'usun_tam': [], 'konflikt': [], 'zgodne': []}
        for p in sorted(set(L) | set(R) | set(S)):
            l, r, s = L.get(p), R.get(p), S.get(p); lz, rz = (l != s[0:2], r != s[2:4]) if s else (True, True)
            if l and r:
                if not s or lz and rz: w['zgodne' if l[0] == r[0] and abs(l[1] / 1e9 - self.czas(r[1])) < 2.1 else 'konflikt'].append(p)
                elif lz: w['wyslij'].append(p)
                elif rz: w['pobierz'].append(p)
            elif l: w['wyslij' if not s or lz else 'usun_tu'].append(p)
            elif r: w['pobierz' if not s or rz else 'usun_tam'].append(p)
        return w
    # ------------------------------------------------ jedna synchronizacja
    def przygotuj(self):
        """Pierwsze polaczenie: folder i znacznik w chmurze."""
        with tempfile.NamedTemporaryFile('w', suffix='.json') as f: json.dump({'skyfold': 1}, f); f.flush(); self.rclone('copyto', f.name, self.zd(ZNACZNIK))
        os.makedirs(self.f, exist_ok=True)
    def odloz(self, p):
        """Plik, ktory znika z folderu, trafia do wersji z data."""
        c = os.path.join(self.wer, time.strftime('%Y-%m-%d'), p); b, e = os.path.splitext(c); i = 2; n = c
        while os.path.exists(n): n = f'{b} ({i}){e}'; i += 1
        os.makedirs(os.path.dirname(n), exist_ok=True); shutil.move(os.path.join(self.f, p), n)
    def sprzataj(self, dni=30):
        for d in os.listdir(self.wer) if os.path.isdir(self.wer) else []:
            if re.fullmatch(r'\d{4}-\d\d-\d\d', d) and time.time() - time.mktime(time.strptime(d, '%Y-%m-%d')) > dni * 86400: shutil.rmtree(os.path.join(self.wer, d), ignore_errors=True)
    def synchronizuj(self, zgoda=None):
        """zgoda: 'usun' (naprawde usun) albo 'przywroc' po Pytaniu. Zwraca liczby wykonanych operacji."""
        st = self.czytaj(); S, SK = st.get('pliki', {}), set(st.get('katalogi', []))
        if not os.path.isdir(self.f):
            if S and zgoda != 'usun': S, SK = {}, set()   # skasowany caly folder: pobierz od nowa zamiast kasowac chmure
            os.makedirs(self.f, exist_ok=True)
        R, RK = self.zdalne(); L, LK = self.lokalne()
        if zgoda == 'przywroc': S = {p: s for p, s in S.items() if p in L and p in R}
        w = self.plan(L, R, S); swieze = {p for p in w['wyslij'] if time.time_ns() - L[p][1] < 1_500_000_000}; w['wyslij'] = [p for p in w['wyslij'] if p not in swieze]   # wlasnie zapisywane: za chwile
        for k in ('usun_tu', 'usun_tam'):
            if len(w[k]) > 10 and len(w[k]) > len(S) / 2 and zgoda is None: e = Pytanie(k); e.ile, e.z = len(w[k]), len(S); raise e
        # ta sama wielkosc, inny czas (np. chmura nie zapisuje czasu): decyduje zawartosc
        rowne = [p for p in w['konflikt'] if L[p][0] == R[p][0]]
        if rowne: r = self.rozne(rowne); w['zgodne'] += [p for p in rowne if p not in r]; w['konflikt'] = [p for p in w['konflikt'] if p not in rowne or p in r]
        for p in w['konflikt']:   # obie wersje zostaja: ta z chmury pod stara nazwa, ta z komputera obok
            b, e = os.path.splitext(p); n = f'{b} ({socket.gethostname()} {time.strftime("%Y-%m-%d %H.%M")}){e}'; i = 2
            while n in L or n in R or os.path.exists(os.path.join(self.f, n)): n = f'{b} ({socket.gethostname()} {time.strftime("%Y-%m-%d %H.%M")}, {i}){e}'; i += 1
            os.rename(os.path.join(self.f, p), os.path.join(self.f, n)); s = os.stat(os.path.join(self.f, n)); L[n] = [s.st_size, s.st_mtime_ns]; L.pop(p); w['wyslij'].append(n); w['pobierz'].append(p)
        ile = {k: len(v) for k, v in w.items()}; raz = len(w['wyslij']) + len(w['pobierz']); self.czekaja = w['wyslij'] + w['pobierz']; nowy = {p: S[p] for p in S if p in L and p in R and p not in self.czekaja}
        nowy.update({p: [*L[p], *R[p]] for p in w['zgodne']}); self.zapisz(nowy, SK)   # przerwanie w dowolnym miejscu jest bezpieczne
        if w['wyslij']: self.postep('wyslij', 0, raz); self.rclone('copy', self.f, self.zd(), '--ignore-times', '--files-from-raw', '-', wejscie='\n'.join(w['wyslij']) + '\n', dobre=(0, 1, 3, 6), sledz=lambda x: self.postep('wyslij', x, raz))
        if w['pobierz']: self.pobierz(w['pobierz'], L, lambda x: self.postep('pobierz', x, raz))
        if w['usun_tam']: self.rclone('delete', self.zd(), '--files-from-raw', '-', wejscie='\n'.join(w['usun_tam']) + '\n', dobre=(0, 1, 3))
        for p in w['usun_tu']:
            q = os.path.join(self.f, p)
            try: s = os.stat(q); [s.st_size, s.st_mtime_ns] == L[p] and self.odloz(p)   # zmieniony w ostatniej chwili zostaje i pojdzie do chmury
            except OSError: pass
        # katalogi, takze puste
        for d in sorted((LK | RK) - (LK & RK), key=lambda d: d.count('/')):
            if d in LK and d not in SK: self.rclone('mkdir', self.zd(d))
            elif d in RK and d not in SK: os.makedirs(os.path.join(self.f, d), exist_ok=True)
        for d in sorted(SK, key=lambda d: -d.count('/')):
            if d in RK and d not in LK: self.rclone('rmdir', self.zd(d), dobre=(0, 1, 3, 9))
            elif d in LK and d not in RK:
                try: os.rmdir(os.path.join(self.f, d))
                except OSError: pass   # cos w nim jeszcze jest
        if any(ile[k] for k in ('wyslij', 'pobierz', 'usun_tu', 'usun_tam', 'konflikt')) or (LK ^ RK): R, RK = self.zdalne()
        L2, LK2 = self.lokalne(); st = {}
        for p in set(L2) & set(R):
            l, r = L2[p], R[p]
            if p in nowy and nowy[p][:2] == l and nowy[p][2:] == r: st[p] = nowy[p]
            elif p in w['zgodne'] or p in w['wyslij'] and l == L.get(p) and l[0] == r[0] or p in w['pobierz'] and self.pobrane.get(p) == l: st[p] = [*l, *r]
            elif p in S: st[p] = S[p]   # zmienil sie w trakcie: nastepna synchronizacja zdecyduje
        self.zapisz(st, LK2 & RK); ile['zostalo'] = len([p for p in set(w['wyslij'] + w['pobierz']) if p not in st]) + len(swieze); self.czekaja = [p for p in w['wyslij'] + w['pobierz'] if p not in st]; ile['konflikty'] = w['konflikt']; ile['razem'] = len(st); self.sprzataj(); return ile
    pobrane = {}; czekaja = []
    def oczekujace(self):
        """Pliki zmienione od ostatniej udanej synchronizacji (gdy chmura jest niedostepna)."""
        S = self.czytaj().get('pliki', {}); return [p for p, l in self.lokalne()[0].items() if p not in S or S[p][:2] != l]
    def rozne(self, pp):
        """Ktore z plikow maja inna zawartosc. Bez wspolnej sumy kontrolnej pobiera je i porownuje."""
        o = self.rclone('check', self.f, self.zd(), '--one-way', '--download', '--files-from-raw', '-', '--match', '-', wejscie='\n'.join(pp) + '\n', dobre=(0, 1)); m = set(o.splitlines()); return [p for p in pp if p not in m]
    def pobierz(self, pp, L, sledz):
        """Najpierw obok, potem podmiana calego pliku: program nigdy nie zobaczy polowy, a wlasnie zmieniony plik nie zostanie nadpisany."""
        t = os.path.join(os.path.dirname(self.plik), 'pobieranie'); shutil.rmtree(t, ignore_errors=True); os.makedirs(t); self.pobrane = {}
        self.rclone('copy', self.zd(), t, '--files-from-raw', '-', wejscie='\n'.join(pp) + '\n', dobre=(0, 1, 3, 6), sledz=sledz)
        for p in pp:
            a, b = os.path.join(t, p), os.path.join(self.f, p)
            if not os.path.isfile(a): continue
            try: s = os.stat(b); teraz = [s.st_size, s.st_mtime_ns]
            except OSError: teraz = None
            if teraz != L.get(p): continue
            if teraz: self.odloz(p)
            os.makedirs(os.path.dirname(b), exist_ok=True); shutil.move(a, b); s = os.stat(b); self.pobrane[p] = [s.st_size, s.st_mtime_ns]
        shutil.rmtree(t, ignore_errors=True)
