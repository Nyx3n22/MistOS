"""Rozmowy glosowe dla nakladki do gier. Laczy sie z Discordem na tym komputerze (oficjalne RPC przez gniazdo discord-ipc-N) i podaje pulpitowi przez D-Bus:
serwer, kanal, osoby, kto mowi, wyciszenia i dzwoniace polaczenia. Nic nie wysyla poza Discorda. Bez okien; konczy sie sama, gdy Discord jest zamkniety."""
import base64, concurrent.futures, hashlib, json, os, secrets, struct, sys, time, urllib.error, urllib.parse, urllib.request
from gi.repository import Gio, GLib

API, CDN = 'https://discord.com/api/oauth2/token', 'https://cdn.discordapp.com'; POWROT = 'http://127.0.0.1'
ZAKRES = ['identify', 'rpc', 'rpc.voice.read', 'rpc.voice.write', 'rpc.notifications.read']; PROSTY = ['identify', 'rpc', 'rpc.notifications.read']
KAT = os.path.join(GLib.get_user_data_dir(), 'mistos', 'rozmowy'); KONTO = os.path.join(KAT, 'discord.json'); PAM = os.path.join(GLib.get_user_cache_dir(), 'mistos', 'rozmowy'); WSPOLNA = '/usr/share/mistos/discord-aplikacja'
NAZWA, SCIEZKA = 'pl.mistos.Rozmowy', '/pl/mistos/Rozmowy'
M = lambda n, we='', wy='': f'<method name="{n}">' + ''.join(f'<arg type="{t}" direction="in"/>' for t in we) + ''.join(f'<arg type="{t}" direction="out"/>' for t in wy) + '</method>'
XML = '<node><interface name="pl.mistos.Rozmowy">' + M('Stan', '', 's') + M('Polacz', 'ss', '') + M('Odlacz') + M('Rozlacz') + M('Dolacz', 's') + M('Wycisz', 'b') + M('Ogluchnij', 'b') + M('Glosnosc', 'su') + M('WyciszOsobe', 'sb') + M('Kanaly', '', 's') + M('Odbierz') + M('Odrzuc') + '<signal name="Zmiana"><arg type="s"/></signal><signal name="Mowi"><arg type="s"/><arg type="b"/></signal></interface></node>'

def wczytaj(p):
    try:
        with open(p, encoding='utf-8') as f: w = json.load(f); return w if isinstance(w, dict) else {}
    except (OSError, ValueError): return {}
def zapisz(d):
    """Klucz dostepu do Discorda czyta tylko wlasciciel."""
    os.makedirs(KAT, mode=0o700, exist_ok=True); t = KONTO + '.nowy'; f = os.open(t, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(f, 'w', encoding='utf-8') as g: json.dump(d, g)
    os.replace(t, KONTO)
def gniazda():
    r = GLib.get_user_runtime_dir(); k = [os.path.join(r, 'app', a) for a in ('com.discordapp.Discord', 'com.discordapp.DiscordCanary', 'dev.vencord.Vesktop', 'xyz.armcord.ArmCord')] + [os.path.join(r, '.flatpak', 'com.discordapp.Discord', 'xdg-run'), os.path.join(r, 'snap.discord'), r, '/tmp']
    return [p for d in k for n in range(10) if os.path.exists(p := os.path.join(d, f'discord-ipc-{n}'))]

class Discord:
    """Jedno polaczenie z programem Discord. Ramka: rodzaj i dlugosc (2 x int32), potem JSON."""
    def __init__(self, zmiana, mowi): self.zmiana, self.mowi_ = zmiana, mowi; self.konto = wczytaj(KONTO); self.pol = None; self.czeka = {}; self.pula = concurrent.futures.ThreadPoolExecutor(3); self.nowa_proba = 0; self.wyzeruj()
    def wyzeruj(self): self.gotowe = False; self.powod = ''; self.ja = None; self.kanal = None; self.osoby = {}; self.serwer = {}; self.glos = {}; self.lacze = {}; self.dzwoni = None; self.sub = None
    @property
    def aplikacja(self): return self.konto.get('aplikacja') or (open(WSPOLNA, encoding='utf-8').read().strip() if os.path.exists(WSPOLNA) else '')
    # ---------------------------------------------------------------- polaczenie
    def otworz(self):
        """Prawda, gdy jest z czym rozmawiac."""
        if self.pol: return True
        g = gniazda()
        if not self.aplikacja: self.powod = 'brak-konta'; return False
        if not g: self.powod = 'brak-discorda'; return False
        self.proba = list(g); self.kolejne(); return True
    def kolejne(self):
        if not self.proba: self.powod = 'brak-discorda'; self.zmiana(); return
        p = self.proba.pop(0); self.pol = object(); moje = self.pol
        def mam(k, r):
            try: s = k.connect_finish(r)
            except GLib.Error: self.pol = None; self.kolejne(); return   # gniazdo zostalo po zamknietym programie
            if self.pol is not moje: s.close(None); return
            self.pol = s; self.we, self.wy = s.get_input_stream(), s.get_output_stream(); self.glowa(s); self.ramka(0, {'v': 1, 'client_id': self.aplikacja})
        Gio.SocketClient().connect_async(Gio.UnixSocketAddress.new(p), None, mam)
    def zamknij(self, powod=''):
        p, self.pol = self.pol, None; self.czeka = {}; self.wyzeruj(); self.powod = powod
        if isinstance(p, Gio.SocketConnection): p.close_async(GLib.PRIORITY_DEFAULT, None, None)
        self.zmiana()
    def wez(self, n, s, po, bufor=b''):
        """Czyta dokladnie n bajtow."""
        def mam(we, r):
            try: b = we.read_bytes_finish(r).get_data() or b''
            except GLib.Error: b = b''
            if self.pol is not s: return
            if not b: self.zamknij('brak-discorda'); return
            c = bufor + b
            if len(c) < n: self.wez(n, s, po, c)
            else: po(c)
        self.we.read_bytes_async(n - len(bufor), GLib.PRIORITY_DEFAULT, None, mam)
    def glowa(self, s):
        def mam(b):
            op, n = struct.unpack('<ii', b)
            if not 0 <= n < 16_000_000: self.zamknij('blad'); return
            if n: self.wez(n, s, lambda t: (self.odebrano(op, t), self.pol is s and self.glowa(s)))
            else: self.odebrano(op, b'{}'); self.pol is s and self.glowa(s)
        self.wez(8, s, mam)
    def ramka(self, op, d):
        if not isinstance(self.pol, Gio.SocketConnection): return
        b = json.dumps(d).encode()
        try: self.wy.write_all(struct.pack('<ii', op, len(b)) + b, None)   # male ramki do gniazda na tym samym komputerze
        except GLib.Error: self.zamknij('brak-discorda')
    def wolaj(self, cmd, args=None, po=None, evt=None):
        n = secrets.token_hex(8); d = {'cmd': cmd, 'args': args or {}, 'nonce': n}
        if evt: d['evt'] = evt
        if po: self.czeka[n] = po
        self.ramka(1, d)
    def odebrano(self, op, t):
        if op == 3: self.ramka(4, json.loads(t or b'{}')); return
        if op == 2:
            try: k = json.loads(t).get('code')
            except ValueError: k = 0
            self.zamknij('zla-aplikacja' if k == 4000 else 'brak-discorda'); return
        if op != 1: return
        try: d = json.loads(t)
        except ValueError: return
        po = self.czeka.pop(d.get('nonce'), None); blad = d.get('evt') == 'ERROR'
        if po: po(None if blad else d.get('data') or {}, d.get('data') if blad else None); return
        if d.get('cmd') == 'DISPATCH': self.zdarzenie(d.get('evt'), d.get('data') or {})
    # ---------------------------------------------------------------- logowanie
    def zdarzenie(self, e, d):
        if e == 'READY': self.zaloguj(); return
        if e == 'VOICE_CHANNEL_SELECT': self.dzwoni = None if self.dzwoni and d.get('channel_id') == self.dzwoni['kanal'] else self.dzwoni; self.pytaj_kanal() if d.get('channel_id') else self.nowy_kanal(None)
        elif e in ('VOICE_STATE_CREATE', 'VOICE_STATE_UPDATE'): self.osoba(d); self.zmiana()
        elif e == 'VOICE_STATE_DELETE': self.osoby.pop((d.get('user') or {}).get('id'), None); self.zmiana()
        elif e in ('SPEAKING_START', 'SPEAKING_STOP'):
            o = self.osoby.get(d.get('user_id'))
            if o: o['mowi'] = e == 'SPEAKING_START'; self.mowi_(d['user_id'], o['mowi'])
        elif e == 'VOICE_SETTINGS_UPDATE': self.glos = d; self.zmiana()
        elif e == 'VOICE_CONNECTION_STATUS': self.lacze = {'stan': d.get('state', ''), 'ping': round(d.get('last_ping') or d.get('average_ping') or 0)}; self.zmiana()
        elif e == 'NOTIFICATION_CREATE': self.powiadomienie(d)
    def zaloguj(self):
        t = self.konto.get('dostep')
        if not t: self.powod = 'zgoda'; self.zmiana(); return
        def po(d, blad):
            if d is not None: self.zalogowany(d); return
            self.odswiez_dostep()
        self.wolaj('AUTHENTICATE', {'access_token': t}, po)
    def zapytaj_siec(self, dane, po):
        """Wymiana kodu na klucz dostepu, w osobnym watku."""
        dane = {'client_id': self.aplikacja, **dane}
        if self.konto.get('sekret'): dane['client_secret'] = self.konto['sekret']
        def praca():
            try:
                q = urllib.request.Request(API, urllib.parse.urlencode(dane).encode(), {'Content-Type': 'application/x-www-form-urlencoded', 'User-Agent': 'MistOS (https://github.com/Nyx3n22/MistOS, 1)'})
                with urllib.request.urlopen(q, timeout=15) as o: w = json.load(o)
            except urllib.error.HTTPError as e:
                try: o = json.load(e); w = {'blad': o.get('error_description') or o.get('error')}
                except (ValueError, AttributeError): w = {'blad': f'HTTP {e.code}'}
            except (OSError, ValueError) as e: w = {'blad': 'siec', 'opis': str(e)}
            GLib.idle_add(lambda: po(w) and False)
        self.pula.submit(praca)
    def przyjmij(self, w):
        if not w.get('access_token'): self.powod = 'siec' if w.get('blad') == 'siec' else 'odmowa'; self.opis = str(w.get('blad') or ''); self.zmiana(); return
        self.konto.update(dostep=w['access_token'], odnowa=w.get('refresh_token', ''), do=time.time() + (w.get('expires_in') or 0)); self.konto.setdefault('aplikacja', self.aplikacja); zapisz(self.konto); self.zaloguj()
    def odswiez_dostep(self):
        o = self.konto.pop('odnowa', '')
        if not o: self.konto.pop('dostep', None); self.powod = 'zgoda'; self.zmiana(); return
        def po(w):
            if w.get('blad') == 'siec': self.konto['odnowa'] = o   # brak internetu: klucz zostaje na pozniej
            self.przyjmij(w)
        self.zapytaj_siec({'grant_type': 'refresh_token', 'refresh_token': o}, po)
    def popros(self, zakres=ZAKRES):
        """Okienko zgody w Discordzie. Tylko po kliknieciu Polacz, nigdy samo z siebie."""
        kod = base64.urlsafe_b64encode(secrets.token_bytes(48)).decode().rstrip('='); skrot = base64.urlsafe_b64encode(hashlib.sha256(kod.encode()).digest()).decode().rstrip('='); self.powod = 'czekam-na-zgode'; self.zmiana()
        def po(d, blad):
            if blad and zakres is ZAKRES and blad.get('code') not in (5001, 4007): self.popros(PROSTY); return   # Discord nie dal pelnych uprawnien glosu: probujemy podstawowych
            if not d or not d.get('code'): self.powod = 'odmowa' if not blad or blad.get('code') != 4007 else 'zla-aplikacja'; self.opis = (blad or {}).get('message', ''); self.zmiana(); return
            self.zapytaj_siec({'grant_type': 'authorization_code', 'code': d['code'], 'redirect_uri': POWROT, 'code_verifier': kod}, self.przyjmij)
        self.wolaj('AUTHORIZE', {'client_id': self.aplikacja, 'scopes': zakres, 'code_challenge': skrot, 'code_challenge_method': 'S256'}, po)
    def zalogowany(self, d):
        u = d.get('user') or {}; self.ja = u.get('id'); self.gotowe = True; self.powod = ''; self.imie = u.get('global_name') or u.get('username') or ''
        for e in ('VOICE_CHANNEL_SELECT', 'VOICE_SETTINGS_UPDATE', 'VOICE_CONNECTION_STATUS', 'NOTIFICATION_CREATE'): self.wolaj('SUBSCRIBE', {}, lambda *_a: None, e)
        def glos(d, _b): self.glos = d or {}; self.zmiana()
        self.wolaj('GET_VOICE_SETTINGS', {}, glos); self.pytaj_kanal(); self.zmiana()
    # ---------------------------------------------------------------- kanal i osoby
    def pytaj_kanal(self): self.wolaj('GET_SELECTED_VOICE_CHANNEL', {}, lambda d, _b: self.nowy_kanal(d or None))
    def nowy_kanal(self, d):
        st = self.sub; nowy = d and d.get('id'); ZD = ('VOICE_STATE_CREATE', 'VOICE_STATE_UPDATE', 'VOICE_STATE_DELETE', 'SPEAKING_START', 'SPEAKING_STOP')
        if st and st != nowy: [self.wolaj('UNSUBSCRIBE', {'channel_id': st}, lambda *_a: None, e) for e in ZD]; self.sub = None
        if not nowy: self.kanal = None; self.osoby = {}; self.lacze = {}; self.serwer = {}; self.zmiana(); return
        if st != nowy: self.sub = nowy; [self.wolaj('SUBSCRIBE', {'channel_id': nowy}, lambda *_a: None, e) for e in ZD]
        self.kanal = {'id': nowy, 'nazwa': d.get('name') or '', 'typ': {1: 'osoba', 3: 'grupa', 13: 'scena'}.get(d.get('type'), 'kanal'), 'serwer_id': d.get('guild_id') or '', 'limit': d.get('user_limit') or 0, 'od': self.kanal['od'] if self.kanal and self.kanal['id'] == nowy else time.time()}; stare = self.osoby; self.osoby = {}
        for v in d.get('voice_states') or []: self.osoba(v, stare)
        g = d.get('guild_id')
        if g and self.serwer.get('id') != g:
            self.serwer = {'id': g, 'nazwa': '', 'ikona': ''}
            def serwer(s, _b):
                if s and self.serwer.get('id') == g: self.serwer.update(nazwa=s.get('name') or ''); self.obraz(s.get('icon_url'), lambda p: self.serwer.get('id') == g and self.serwer.update(ikona=p)); self.zmiana()
            self.wolaj('GET_GUILD', {'guild_id': g}, serwer)
        elif not g: self.serwer = {}
        self.zmiana()
    def osoba(self, v, stare=None):
        u, s = v.get('user') or {}, v.get('voice_state') or {}; i = u.get('id')
        if not i: return
        o = self.osoby.get(i) or (stare or {}).get(i) or {'id': i, 'mowi': False, 'awatar': ''}
        o.update(nazwa=v.get('nick') or u.get('global_name') or u.get('username') or '?', bez_mikrofonu=bool(s.get('self_mute') or s.get('mute') or s.get('suppress')), bez_dzwieku=bool(s.get('self_deaf') or s.get('deaf')), ja=i == self.ja, uciszony=bool(v.get('mute')), glosnosc=round(v.get('volume') if v.get('volume') is not None else 100), bot=bool(u.get('bot')))
        if o['bez_mikrofonu']: o['mowi'] = False
        self.osoby[i] = o; a = u.get('avatar')
        try: dom = (int(i) >> 22) % 6
        except ValueError: dom = 0
        self.obraz(f'{CDN}/avatars/{i}/{a}.png?size=64' if a else f'{CDN}/embed/avatars/{dom}.png', lambda p: o.update(awatar=p))
    def obraz(self, adres, gotowe):
        """Awatar albo ikona serwera, z pamieci podrecznej na dysku. Tylko z serwera obrazow Discorda."""
        if not adres or not adres.startswith(CDN + '/'): return
        p = os.path.join(PAM, hashlib.sha1(adres.encode()).hexdigest() + '.png')
        if os.path.exists(p): gotowe(p); return
        def praca():
            try:
                with urllib.request.urlopen(urllib.request.Request(adres, headers={'User-Agent': 'MistOS'}), timeout=12) as o: b = o.read(3_000_000)
                os.makedirs(PAM, exist_ok=True); t = f'{p}.{secrets.token_hex(4)}'
                with open(t, 'wb') as f: f.write(b)
                os.replace(t, p)
            except (OSError, ValueError): return
            GLib.idle_add(lambda: (gotowe(p), self.zmiana()) and False)
        self.pula.submit(praca)
    # ---------------------------------------------------------------- dzwoniace polaczenie
    def powiadomienie(self, d):
        m = d.get('message') or {}; a = m.get('author') or {}
        if m.get('type') != 3 or a.get('id') == self.ja: return   # 3 = polaczenie w rozmowie prywatnej albo grupie
        if self.kanal and self.kanal['id'] == d.get('channel_id'): return
        self.dzwoni = z = {'kanal': d.get('channel_id'), 'kto': a.get('global_name') or a.get('username') or d.get('title') or '?', 'awatar': '', 'od': time.time(), 'program': 'Discord'}; self.obraz(f"{CDN}/avatars/{a.get('id')}/{a['avatar']}.png?size=64" if a.get('avatar') else d.get('icon_url'), lambda p: z.update(awatar=p)); self.zmiana()
        GLib.timeout_add_seconds(35, lambda: self.dzwoni is z and (setattr(self, 'dzwoni', None), self.zmiana()) and False)
    # ---------------------------------------------------------------- co widzi pulpit
    def stan(self):
        g = self.glos; o = sorted(self.osoby.values(), key=lambda x: (not x['ja'], x['nazwa'].casefold()))
        return {'gotowe': self.gotowe, 'powod': self.powod, 'opis': getattr(self, 'opis', ''), 'imie': getattr(self, 'imie', ''), 'kanal': self.kanal, 'serwer': self.serwer, 'osoby': o, 'wyciszony': bool(g.get('mute')), 'gluchy': bool(g.get('deaf')), 'lacze': self.lacze, 'dzwoni': self.dzwoni}
    def dolacz(self, k):
        def po(_d, b): b and b.get('code') == 5003 and self.wolaj('SELECT_VOICE_CHANNEL', {'channel_id': k, 'force': True}, lambda *_a: None)   # klikniecie w kanal jest zgoda na zmiane
        self.wolaj('SELECT_VOICE_CHANNEL', {'channel_id': k}, po)
    def kanaly(self, po):
        g = self.kanal and self.kanal['serwer_id']
        if not self.gotowe or not g: po([]); return
        self.wolaj('GET_CHANNELS', {'guild_id': g}, lambda d, _b: po([{'id': c['id'], 'nazwa': c.get('name') or ''} for c in (d or {}).get('channels', []) if c.get('type') in (2, 13)]))

class Usluga:
    def __init__(self, petla): self.petla = petla; self.d = Discord(self.zmiana, self.mowi); self.szyna = None; self.czeka = 0; self.pusto = time.time(); self.uzyto = time.time(); GLib.timeout_add_seconds(5, self.pilnuj)
    def zmiana(self):
        if not self.czeka: self.czeka = GLib.timeout_add(70, self.wyslij)   # kilka zmian naraz to jeden sygnal
    def wyslij(self): self.czeka = 0; self.szyna and self.szyna.emit_signal(None, SCIEZKA, NAZWA, 'Zmiana', GLib.Variant('(s)', (json.dumps(self.d.stan()),))); return False
    def mowi(self, kto, czy): self.szyna and self.szyna.emit_signal(None, SCIEZKA, NAZWA, 'Mowi', GLib.Variant('(sb)', (kto, czy)))
    def pilnuj(self):
        """Discord wlaczony pozniej podlacza sie sam; bez niego usluga konczy prace po minucie."""
        if self.d.pol or self.d.powod != 'zla-aplikacja' and self.d.otworz(): self.pusto = time.time()
        elif time.time() - max(self.pusto, self.uzyto) > 60: self.petla.quit(); return False
        return True
    def wolanie(self, _c, _n, _s, _i, m, a, w):
        d = self.d; self.uzyto = time.time(); x = a.unpack(); ok = lambda *v: w.return_value(GLib.Variant('(s)', v) if v else None)
        if m == 'Stan': d.otworz(); ok(json.dumps(d.stan())); return
        if m == 'Kanaly': d.kanaly(lambda k: ok(json.dumps(k))); return
        if m == 'Polacz': self.polacz(*x)
        elif m == 'Odlacz':
            d.konto = {}
            try: os.remove(KONTO)
            except OSError: pass
            d.zamknij('brak-konta')
        elif m == 'Odrzuc': d.dzwoni = None; self.zmiana()
        elif d.gotowe:
            if m == 'Rozlacz': d.wolaj('SELECT_VOICE_CHANNEL', {'channel_id': None}, lambda *_a: None)
            elif m == 'Dolacz': d.dolacz(x[0])
            elif m == 'Odbierz' and d.dzwoni: k = d.dzwoni['kanal']; d.dzwoni = None; d.dolacz(k); self.zmiana()
            elif m == 'Wycisz': d.wolaj('SET_VOICE_SETTINGS', {'mute': x[0]}, lambda *_a: None)
            elif m == 'Ogluchnij': d.wolaj('SET_VOICE_SETTINGS', {'deaf': x[0]}, lambda *_a: None)
            elif m in ('Glosnosc', 'WyciszOsobe') and x[0] in d.osoby:
                o = d.osoby[x[0]]; o['glosnosc' if m == 'Glosnosc' else 'uciszony'] = min(200, x[1]) if m == 'Glosnosc' else x[1]; d.wolaj('SET_USER_VOICE_SETTINGS', {'user_id': x[0], 'volume': min(200, x[1])} if m == 'Glosnosc' else {'user_id': x[0], 'mute': x[1]}, lambda *_a: None); self.zmiana()
        ok()
    def polacz(self, aplikacja, sekret):
        """Z Ustawien: zapamietuje aplikacje Discord i prosi o zgode. Puste pola zostawiaja to, co jest."""
        d = self.d; aplikacja = aplikacja.strip()
        if aplikacja and (aplikacja != d.konto.get('aplikacja') or sekret.strip()): d.konto = {'aplikacja': aplikacja, 'sekret': sekret.strip()}; zapisz(d.konto); d.pol and d.zamknij()
        def prosba(n=[0]):
            n[0] += 1
            if d.gotowe: return False
            if d.powod in ('zgoda', 'odmowa', 'siec'): d.popros(); return False
            if not d.pol and not d.otworz(): self.zmiana(); return False
            return n[0] < 40
        if not prosba(): return
        GLib.timeout_add(250, prosba)

def main():
    p = GLib.MainLoop(); u = Usluga(p)
    def jest(c, _n): u.szyna = c; c.register_object(SCIEZKA, Gio.DBusNodeInfo.new_for_xml(XML).interfaces[0], u.wolanie, None, None); u.d.otworz()
    Gio.bus_own_name(Gio.BusType.SESSION, NAZWA, Gio.BusNameOwnerFlags.NONE, jest, None, lambda *_x: p.quit()); p.run(); return 0
if __name__ == '__main__': sys.exit(main())
