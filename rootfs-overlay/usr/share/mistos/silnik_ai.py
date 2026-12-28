"""Silnik MistAI: pobranie modelu z Hugging Face (ze sprawdzeniem sumy) i lokalny serwer llama.cpp."""
import hashlib, http.client, json, os, re, secrets, shutil, signal, socket, subprocess, threading, time, urllib.request
from gi.repository import GLib

KATALOG = os.path.join(GLib.get_user_data_dir(), 'mistos', 'ai')
from tlumaczenia import _
HF = os.environ.get('MISTAI_HF', 'https://huggingface.co')
class Model:
    def __init__(self, ident, nazwa, opis, repo, plik, gb, ram, polski=False, oczy=None, oczy_gb=0): self.ident, self.nazwa, self.opis, self.repo, self.plik, self.gb, self.ram, self.polski, self.oczy, self.oczy_gb = ident, nazwa, opis, repo, plik, gb, ram, polski, oczy, oczy_gb
    # "oczy": osobny plik, dzieki ktoremu model rozumie zdjecia; wczytywany dopiero, gdy w rozmowie jest zdjecie
    @property
    def sciezka_oczu(self): return os.path.join(KATALOG, self.ident + '.oczy.gguf')
    @property
    def widzi(self): return bool(self.oczy) and os.path.exists(self.sciezka_oczu)
    @property
    def sciezka(self): return os.path.join(KATALOG, self.ident + '.gguf')
    @property
    def jest(self): return os.path.exists(self.sciezka)
    def rozmiar(self): return f'{self.gb:.1f} GB'.replace('.', ',')
MODELE = [  # tylko modele z otwarta licencja (Apache 2.0); ram = ile GB pamieci ma miec komputer
    Model('Qwen3-0.6B-GGUF', 'Qwen3 0.6B', 'Najszybszy, do prostych pytań', 'ggml-org/Qwen3-0.6B-GGUF', r'^Qwen3-0\.6B-Q4_0\.gguf$', .4, 2.5),
    Model('Qwen3-1.7B-GGUF', 'Qwen3 1.7B', 'Szybki, dobry na słabszy komputer', 'ggml-org/Qwen3-1.7B-GGUF', r'^Qwen3-1\.7B-Q4_K_M\.gguf$', 1.3, 4),
    Model('Bielik-1.5B', 'Bielik 1.5B', 'Mały polski model', 'speakleash/Bielik-1.5B-v3.0-Instruct-GGUF', r'Q8_0\.gguf$', 1.7, 4, True),
    Model('Qwen3.5-2B', 'Qwen3.5 2B', 'Szybki i rozumie zdjęcia', 'unsloth/Qwen3.5-2B-GGUF', r'^Qwen3\.5-2B-Q4_K_M\.gguf$', 1.3, 5, oczy=r'^mmproj-F16\.gguf$', oczy_gb=.7),
    Model('Qwen3-4B-GGUF', 'Qwen3 4B', 'Dokładniejszy, ale wolniejszy', 'ggml-org/Qwen3-4B-GGUF', r'^Qwen3-4B-Q4_K_M\.gguf$', 2.5, 8),
    Model('gemma-4-E2B', 'Gemma 4 E2B', 'Zna wiele języków i rozumie zdjęcia', 'ggml-org/gemma-4-E2B-it-GGUF', r'^gemma-4-E2B-it-Q4_0\.gguf$', 2.8, 8, oczy=r'^mmproj-gemma-4-E2B-it-Q8_0\.gguf$', oczy_gb=.6),
    Model('Qwen3.5-4B', 'Qwen3.5 4B', 'Dobrze pisze, programuje i rozumie zdjęcia', 'ggml-org/Qwen3.5-4B-GGUF', r'^Qwen3\.5-4B-Q4_K_M\.gguf$', 3.0, 8, oczy=r'^mmproj-Qwen3\.5-4B-Q8_0\.gguf$', oczy_gb=.4),
    Model('Bielik-7B', 'Bielik Minitron 7B', 'Bardzo dobra polszczyzna', 'speakleash/Bielik-Minitron-7B-v3.0-Instruct-GGUF', r'Q4_K_M\.gguf$', 4.5, 10, True),
    Model('gemma-4-E4B', 'Gemma 4 E4B', 'Mądrzejszy, rozumie zdjęcia, na mocniejszy komputer', 'ggml-org/gemma-4-E4B-it-GGUF', r'^gemma-4-E4B-it-Q4_0\.gguf$', 4.6, 10, oczy=r'^mmproj-gemma-4-E4B-it-Q8_0\.gguf$', oczy_gb=.6),
    Model('Bielik-11B', 'Bielik 11B', 'Najlepszy po polsku, dla mocnych komputerów', 'speakleash/Bielik-11B-v3.2-Instruct-GGUF', r'Q4_K_M\.gguf$', 6.7, 15, True),
]
# tworzenie obrazow: maly model rysujacy w jednym kroku (licencja OpenRAIL++), program mist-obraz to stable-diffusion.cpp
RYSOWNIK = Model('rysownik', 'SDXS', 'Tworzy obrazy z opisu', 'concedo/sdxs-512-tinySDdistilled-GGUF', r'_Q8_0\.gguf$', .7, 4); RYSOWNIK_PROGRAM = '/usr/lib/mistos/mist-obraz'

def pamiec_gb():
    try: return int(re.search(r'MemTotal:\s+(\d+)', open('/proc/meminfo', encoding='ascii').read())[1]) / 1048576
    except (OSError, TypeError): return 4
def _dostepna_gb():
    try: return int(re.search(r'MemAvailable:\s+(\d+)', open('/proc/meminfo', encoding='ascii').read())[1]) / 1048576
    except (OSError, TypeError): return 2
def pasuje(m): return pamiec_gb() >= m.ram * .88   # maszyna z 8 GB widzi ok. 7,7
def ma_karte():
    """Prawdziwa karta graficzna; w maszynie wirtualnej i na samym procesorze model liczy kilka razy wolniej."""
    return os.environ.get('GSK_RENDERER') != 'cairo' and os.path.exists('/dev/dri/renderD128')
def zalecany(): return next(m for i in (('Qwen3.5-4B',) if ma_karte() or pamiec_gb() > 13 and (os.cpu_count() or 2) >= 8 else ()) + ('Qwen3.5-2B', 'Qwen3-1.7B-GGUF', 'Qwen3-0.6B-GGUF') for m in MODELE if m.ident == i and (pasuje(m) or i == 'Qwen3-0.6B-GGUF'))
_wybor = os.path.join(KATALOG, 'wybrany')
def model():
    """Wybrany model, a bez wyboru najwiekszy z pobranych."""
    try: w = open(_wybor, encoding='utf-8').read().strip()
    except OSError: w = ''
    mam = [m for m in MODELE if m.jest]; return next((m for m in mam if m.ident == w), mam[-1] if mam else None)
def wybierz(m):
    os.makedirs(KATALOG, exist_ok=True)
    with open(_wybor, 'w', encoding='utf-8') as f: f.write(m.ident)
def gotowy(): return model() is not None
def usun(m):
    for p in (m.sciezka, m.sciezka + '.czesc', m.sciezka_oczu, m.sciezka_oczu + '.czesc'):
        if os.path.exists(p): os.remove(p)
    for p in os.listdir(KATALOG):
        if p.startswith(f'stan-{m.ident}-'): os.remove(os.path.join(KATALOG, p))

def pobierz(postep, m=None, stop=lambda: False):
    m = m or zalecany(); return _pobierz(postep, m.repo, m.plik, m.sciezka, stop)
def pobierz_oczy(postep, m, stop=lambda: False): return _pobierz(postep, m.repo, m.oczy, m.sciezka_oczu, stop)
def _pobierz(postep, repo, wzor, cel, stop):
    os.makedirs(KATALOG, exist_ok=True); czesc = cel + '.czesc'
    if os.path.exists(cel): return cel
    with urllib.request.urlopen(f'{HF}/api/models/{repo}/tree/main', timeout=30) as o: pliki = json.load(o)
    f = next((p for p in pliki if re.search(wzor, p['path'])), None)
    if not f or not f.get('lfs', {}).get('oid'): raise RuntimeError('brak modelu w repozytorium ' + repo)
    rozmiar, suma = f['size'], f['lfs']['oid']; h, jest = hashlib.sha256(), 0
    if os.path.exists(czesc):   # wznowienie przerwanego pobierania
        with open(czesc, 'rb') as p:
            while (b := p.read(1 << 20)): h.update(b); jest += len(b)
        if jest >= rozmiar: os.remove(czesc); h, jest = hashlib.sha256(), 0
    if shutil.disk_usage(KATALOG).free < rozmiar - jest + 1_000_000_000: raise RuntimeError(_('za mało miejsca na dysku'))
    z = urllib.request.Request(f'{HF}/{repo}/resolve/main/{f["path"]}', headers={'Range': f'bytes={jest}-'} if jest else {})
    with urllib.request.urlopen(z, timeout=60) as o:
        if jest and o.status != 206: h, jest = hashlib.sha256(), 0
        with open(czesc, 'ab' if jest else 'wb') as p:
            ost = -1
            while (b := o.read(1 << 20)):
                p.write(b); h.update(b); jest += len(b); u = int(1000 * jest / rozmiar)
                if u != ost: ost = u; postep(jest / rozmiar)
                if stop(): return None   # czesc zostaje, nastepnym razem pobieranie ruszy od tego miejsca
    if h.hexdigest() != suma: os.remove(czesc); raise RuntimeError(_('pobrany plik jest uszkodzony (zła suma kontrolna)'))
    os.replace(czesc, cel); return cel

STRONY = 'personalizacja (look), siec (network, Wi-Fi), bluetooth, ekran (display), dzwiek (sound), zasilanie (power), powiadomienia (notifications), programy (default and startup apps), mysz (mouse), klawiatura (keyboard), jezyk (language), prywatnosc (privacy), ulatwienia (accessibility), drukarki (printers), system (computer info, date, accounts), przegladarki (browsers), aktualizacje (updates), ochrona (antivirus), sterowniki (drivers)'
def instrukcja(wersja):
    """Tekst musi byc staly dla danego komputera: jego przetworzona postac zapisujemy na dysku (patrz Silnik.start)."""
    jez = (os.environ.get('LANG') or 'en').split('.')[0]
    return f'''You are MistAI, the friendly built-in assistant of MistOS {wersja} (a Linux desktop based on Ubuntu 26.04). You run offline on the user's computer: {round(pamiec_gb())} GB RAM, {os.cpu_count()} CPU threads.
Answer in the language the user writes in (system language: {jez}), correctly and naturally. Start with the direct answer. Simple questions: 1-5 short sentences or a short numbered list. Longer texts: write them in full and finish your last sentence. If the request is unclear, ask one short question first. If you do not know, say so; never invent facts, names or links.
About MistOS:
- Start button or Windows key: search apps, files, settings, web; power off is at the bottom.
- One Settings app: look and themes, animated wallpaper, network, sound, display, updates (MistUpdate), antivirus (MistShield), drivers.
- Apps and games: MistStore (shopping bag on the taskbar). Downloaded .deb files: double-click. Windows .exe files: double-click opens Wine, not all work.
- Right-click the desktop: view, sort, new folder or file, personalize.
- 3D games, including Roblox and most Steam games, need a real graphics card and do not start in a virtual machine.
- For everyday tasks never suggest a terminal, commands or sudo; say what to click.
- For programming there is the Terminal app with simple commands: install python (also java, node, git, c++), lib numpy (Python libraries), run test.py, new test.py, update, mist help. Full sudo works only in Terminal (Administrator).
To create a file for the user, write its full content in a code block that starts with ```file:NAME.ext (for example ```file:shopping.csv). Use .docx or .pdf with Markdown text inside, .xlsx or .csv with comma separated rows, .svg for simple drawings, or any text or code file. The user gets a card with a save button, so do not explain how to save it.
If opening a settings page helps, end with [[page]], using only the first word of one of: {STRONY}. Example: [[siec]].
You cannot see the screen or change anything yourself.'''
ZNACZNIK = re.compile(r'\[\[\s*([a-z:-]+)\s*\]\]')
def cele(t): return list(dict.fromkeys(ZNACZNIK.findall(t)))
def bez_znacznikow(t): return re.sub(r'\[\[[^\]]*\]?\]?$', '', ZNACZNIK.sub('', re.sub(r'<think>.*?(</think>|$)', '', t, flags=re.S))).strip()

def watki():
    """Zawsze zostaje procesor dla pulpitu: inaczej podczas pisania odpowiedzi przycina caly system."""
    n = os.cpu_count() or 2; m = moc()
    if m == 'oszczednie': return max(1, n // 3)
    return max(1, n - 1) if n <= 4 else n - 2 if n < 8 or m == 'pelna' else n // 2
def moc():
    """Ustawienia > MistAI > Moc: oszczednie, zwykle albo pelna."""
    import ustawienia; return ustawienia.czytaj(ustawienia.PULPIT, 'ai-moc') or 'zwykle'

def na_uboczu():
    """Poczatek polecenia, dzieki ktoremu ciezka praca nie przeszkadza reszcie systemu. Samo "nice" nie wystarcza: pulpit i programy
    sa w osobnych grupach, a procesor dzielony jest najpierw miedzy grupy, po rowno. Grupa mistai.slice dostaje tylko to, co wolne."""
    if moc() == 'pelna': return ['nice', '-n', '5']
    w = ['ionice', '-c', '3', 'nice', '-n', '15']
    if os.path.exists(os.path.join(os.environ.get('XDG_RUNTIME_DIR', '/nic'), 'systemd', 'private')) and shutil.which('systemd-run'): w = ['systemd-run', '--user', '--scope', '--quiet', '--collect', '--slice=mistai.slice', '--'] + w
    return w

class Silnik:
    """Serwer llama.cpp dostepny tylko z tego komputera i tylko z losowym kluczem; konczy sie razem z oknem."""
    def __init__(self): self.p = None; self.model = None; self.wzrok = False; self.szybkosc = 0; self.kontekst = 6144; self.klucz = secrets.token_hex(24); self.port = 0
    def dziala(self): return self.p is not None and self.p.poll() is None
    def start(self, system=None, wzrok=False):
        m = model(); self.model = m; self.wzrok = wzrok = wzrok and m.widzi; self.kontekst = 8192 if pamiec_gb() > 9 and m.ram < 15 else 6144
        # bez "-cram 0" serwer odklada stare rozmowy w pamieci, domyslnie do 8 GB: na komputerze z 8 GB zatykalo to caly system
        zwykle = ['-m', m.sciezka, '-c', str(self.kontekst), '-np', '1', '--no-webui', '--reasoning-budget', '0', '--no-warmup', '-t', str(watki()), '-tb', str(watki() if moc() == 'oszczednie' else os.cpu_count() or 2)] + (['--mmproj', m.sciezka_oczu, '--image-max-tokens', '560'] if wzrok else ['--slot-save-path', KATALOG, '--swa-full'])
        # q8_0 zmniejsza pamiec rozmowy o polowe, ale procesor liczy przez to o 10-20 % wolniej: tylko tam, gdzie pamieci brakuje. Bez "poll" watki zasypiaja miedzy krokami, co w maszynie wirtualnej trwa dlugo
        oszczednie = ['-cram', '0', '-fa', 'on'] + (['--poll', '0', '--poll-batch', '0'] if moc() == 'oszczednie' else []) + (['-ctk', 'q8_0', '-ctv', 'q8_0'] if pamiec_gb() < 6 else []) + ([] if ma_karte() else ['--device', 'none', '--no-mmproj-offload'])
        for dod in (oszczednie, ['-cram', '0'], []):   # nowsza albo starsza wersja serwera moze nie znac ktorejs opcji
            if self._wstan(zwykle + dod): break
        else: raise RuntimeError(_('Model nie wystartował. Zamknij inne programy, żeby zwolnić pamięć.'))
        if system and not wzrok: self._rozgrzej(system)
    def _wstan(self, opcje):
        with socket.socket() as s: s.bind(('127.0.0.1', 0)); self.port = s.getsockname()[1]
        # powloka trzyma koniec potoku: gdy program zniknie w jakikolwiek sposob, potok sie zamyka i silnik jest zabijany
        straznik = 'exec 3<&0; "$@" </dev/null 3<&- & p=$!; (read -r _ <&3; kill $p 2>/dev/null) & wait $p'
        try: self.p = subprocess.Popen(['sh', '-c', straznik, 'mistai', *na_uboczu(), 'llama-server', '--host', '127.0.0.1', '--port', str(self.port), *opcje], env={**os.environ, 'LLAMA_API_KEY': self.klucz}, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
        except OSError as e: raise RuntimeError(str(e)) from e
        for _i in range(1500):   # wczytanie modelu z wolnego dysku moze potrwac
            if not self.dziala(): return False
            try:
                c = http.client.HTTPConnection('127.0.0.1', self.port, timeout=3); c.request('GET', '/health')
                if c.getresponse().status == 200: return True
            except OSError: pass
            time.sleep(.12)
        self.stop(); raise RuntimeError(_('Model wczytuje się zbyt długo.'))
    def przerwij_krotkie(self):
        c = getattr(self, 'krotkie', None); self.krotkie = None
        try: c and c.sock and c.sock.shutdown(socket.SHUT_RDWR)   # serwer przerywa liczenie, gdy klient sie rozlaczy
        except OSError: pass
    def _wyslij(self, sciezka, dane, limit=300, krotkie=False):
        c = http.client.HTTPConnection('127.0.0.1', self.port, timeout=limit); self.krotkie = c if krotkie else None; c.request('POST', sciezka, json.dumps(dane), {'Content-Type': 'application/json', 'Authorization': 'Bearer ' + self.klucz}); o = c.getresponse(); return o.status, o.read()
    def _rozgrzej(self, system):
        """Najwolniejsza czesc budzenia to przeczytanie instrukcji przez model. Robimy to raz i zapisujemy stan na dysku."""
        nazwa = f'stan-{self.model.ident}-' + hashlib.sha1(f'{system}|{self.kontekst}|{os.path.getsize(self.model.sciezka)}'.encode()).hexdigest()[:16]; p = os.path.join(KATALOG, nazwa)
        try:
            if os.path.exists(p) and self._wyslij('/slots/0?action=restore', {'filename': nazwa})[0] == 200: return
            self._wyslij('/v1/chat/completions', {'messages': [{'role': 'system', 'content': system}, {'role': 'user', 'content': '.'}], 'max_tokens': 1, 'chat_template_kwargs': {'enable_thinking': False}})
            for s in os.listdir(KATALOG):
                if s.startswith(f'stan-{self.model.ident}-'): os.remove(os.path.join(KATALOG, s))   # stara instrukcja
            self._wyslij('/slots/0?action=save', {'filename': nazwa})
        except (OSError, http.client.HTTPException): pass   # bez zapisu tez dziala, tylko wolniej
    def krotko(self, wiadomosci, ile=80, wzor=None):
        """Jedna krotka odpowiedz bez strumienia; wzor (JSON Schema) wymusza jej ksztalt, np. dokladnie trzy pytania."""
        s, b = self._wyslij('/v1/chat/completions', {'messages': self._przytnij(wiadomosci, self.znakow()), 'max_tokens': ile, 'temperature': .7 if not wzor else .95, 'chat_template_kwargs': {'enable_thinking': False}, **({'response_format': {'type': 'json_schema', 'json_schema': {'name': 'x', 'schema': wzor}}} if wzor else {})}, 120, True)
        return json.loads(b)['choices'][0]['message'].get('content') or '' if s == 200 else ''
    def pytania(self, wiadomosci, byly=()):
        """Trzy propozycje tego, o co uzytkownik moze teraz poprosic."""
        w = {'type': 'array', 'items': {'type': 'string', 'minLength': 8, 'maxLength': 70}, 'minItems': 3, 'maxItems': 4}
        try: p = json.loads(self.krotko(wiadomosci + [{'role': 'user', 'content': _('Zaproponuj 3 różne, konkretne rzeczy, o które mogę Cię teraz poprosić w tej rozmowie. Pisz moimi słowami, krótko, do 8 słów. Podaj listę JSON.') + (' ' + _('Nie powtarzaj tych:') + ' ' + '; '.join(byly) if byly else '')}], 240, w))
        except ValueError: return []
        return list(dict.fromkeys(x.strip(' "„”*-') for x in p if isinstance(x, str) and len(x.strip()) > 5))[:4]
    def znakow(self): return int((self.kontekst - 1900) * 2.3)
    @staticmethod
    def _przytnij(wiadomosci, znakow):
        """Instrukcja zostaje zawsze, z rozmowy tyle ostatnich wypowiedzi, ile miesci sie w pamieci modelu."""
        w, suma = [], len(wiadomosci[0]['content'])
        for m in reversed(wiadomosci[1:]):
            c = m['content']; suma += len(c) if isinstance(c, str) else sum(len(x.get('text', '')) + (1300 if x['type'] == 'image_url' else 0) for x in c)
            if w and suma > znakow: break
            w.append({**m, 'content': c[-znakow:] if isinstance(c, str) else c})
        return [wiadomosci[0]] + w[::-1]
    def rozmowa(self, wiadomosci):
        """Strumien odpowiedzi. Gdy model dojdzie do limitu dlugosci, odpowiedz jest dokanczana od miejsca przerwania."""
        b = self.biezaca = {'stop': False, 'pol': None}; wiadomosci = self._przytnij(wiadomosci, self.znakow()); calosc = ''
        for _proba in range(4):
            koniec = None
            try:
                for t, k in self._zapytaj(wiadomosci + ([{'role': 'assistant', 'content': calosc}] if calosc else []), b):
                    koniec = k or koniec
                    if t: calosc += t; yield t
            except RuntimeError:
                if not calosc: raise
                return   # to, co juz jest na ekranie, zostaje
            if koniec != 'length' or b['stop']: return
    def _zapytaj(self, wiadomosci, b):
        pol = b['pol'] = http.client.HTTPConnection('127.0.0.1', self.port, timeout=300)
        pol.request('POST', '/v1/chat/completions', json.dumps({'messages': wiadomosci, 'stream': True, 'temperature': .6, 'top_p': .9, 'repeat_penalty': 1.05, 'max_tokens': 1800, 'chat_template_kwargs': {'enable_thinking': False}}), {'Content-Type': 'application/json', 'Authorization': 'Bearer ' + self.klucz})
        o = pol.getresponse()
        if o.status != 200: raise RuntimeError(_('Błąd silnika') + f' ({o.status})')
        for l in o:
            if b['stop']: break
            if not l.startswith(b'data: ') or l.strip() == b'data: [DONE]': continue
            zd = json.loads(l[6:])
            if 'error' in zd: raise RuntimeError(str(zd['error'].get('message', 'Błąd silnika'))[:160])
            if (tm := zd.get('timings')) and tm.get('predicted_n', 0) > 12: self.szybkosc = tm['predicted_per_second']
            w = (zd.get('choices') or [{}])[0]; yield (w.get('delta') or {}).get('content') or '', w.get('finish_reason')
        pol.close()
    biezaca = None
    def przerwij(self):
        """Natychmiast: rozlaczenie konczy liczenie takze wtedy, gdy model dopiero czyta pytanie i nie napisal jeszcze slowa."""
        b = self.biezaca
        if not b: return
        b['stop'] = True
        try: b['pol'] and b['pol'].sock and b['pol'].sock.shutdown(socket.SHUT_RDWR)
        except OSError: pass
    def stop(self):
        self.przerwij(); p = self.p
        if not self.dziala(): return
        os.killpg(p.pid, signal.SIGTERM)
        def dopilnuj():
            try: p.wait(4)
            except subprocess.TimeoutExpired: os.killpg(p.pid, signal.SIGKILL); p.wait()
        threading.Thread(target=dopilnuj, daemon=True).start()

def rozgrzej_dysk():
    """Po zalogowaniu: model trafia do pamieci podrecznej dysku, zeby pierwsze otwarcie MistAI bylo szybkie. Pamiec oddaje sie sama, gdy jest potrzebna."""
    import ustawienia; m = model() if ustawienia.czytaj(ustawienia.PULPIT, 'ai-start') is not False else None
    if not m or _dostepna_gb() < os.path.getsize(m.sciezka) / 1073741824 + 1.5: return
    def spokoj():   # nikt nie czeka teraz na procesor ani na dysk
        try: return all(float(re.search(r'some avg10=([\d.]+)', open('/proc/pressure/' + x, encoding='ascii').read())[1]) < g for x, g in (('cpu', 12), ('io', 4)))
        except (OSError, TypeError): return True
    ile = 0
    for _i in range(80):   # do 20 minut; potem rezygnujemy, MistAI i tak sie otworzy, tylko troche wolniej
        ile = ile + 1 if spokoj() else 0
        if ile >= 2: break
        time.sleep(15)
    else: return
    with open(m.sciezka, 'rb') as f:
        while f.read(4 << 20):
            time.sleep(.05)
            while not spokoj(): time.sleep(10)
