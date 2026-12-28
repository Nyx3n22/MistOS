#!/usr/bin/python3
"""Instalator MistOS: pelny ekran, jedna rzecz na raz. Wybor uzytkownika wykonuje silnik.py (root); to okno samo niczego nie zmienia na dysku."""
import json, os, re, subprocess, sys, threading, unicodedata
import gi
gi.require_version('Gtk', '4.0'); gi.require_version('Adw', '1')
from gi.repository import Adw, Gdk, Gio, GLib, Gtk, Pango
sys.path.insert(0, '/usr/share/mistos')
import styl
from fale import FaleTlo
from jezyki import JEZYKI
from tlumaczenia import EN
from wspolne import LEKKO, kafelek, na_okno, tekst

KAT = os.path.dirname(os.path.abspath(__file__)); GiB = 1 << 30; MIN = 20 * GiB; PL = EN is None
T = lambda pl, en: pl if PL else en
STYL = '''
.inst .karta { background: rgba(20,20,22,.58); border: 1px solid rgba(255,255,255,.13); border-radius: 26px; padding: 26px; } .inst .naglowek { font-size: 38px; } .inst .podpis { font-size: 17px; }
.inst button.dysk { background: rgba(255,255,255,.07); border: 2px solid rgba(255,255,255,.10); border-radius: 20px; padding: 18px 20px; color: #fff; font-weight: 400; } .inst button.dysk:hover { background: rgba(255,255,255,.12); } .inst button.dysk:checked { background: rgba(255,255,255,.15); border-color: #fff; } .inst button.dysk:disabled { opacity: .5; }
.inst .dysk-nazwa { font-size: 18px; font-weight: 700; } .inst .dysk-opis { font-size: 14.5px; color: rgba(255,255,255,.75); } .inst .znak { background: #f5f5f7; color: #1d1d1f; border-radius: 99px; padding: 3px; }
.inst .pasek-dysku { border-radius: 7px; } .inst .legenda { font-size: 13px; color: rgba(255,255,255,.75); }
.inst row, .inst .boxed-list { color: #fff; } .inst .boxed-list > row { background: transparent; } .inst .boxed-list > row.activatable:hover { background: rgba(255,255,255,.08); } .inst .boxed-list > row.wybrany { background: rgba(255,255,255,.16); } .inst entry, .inst searchentry { background: rgba(255,255,255,.10); color: #fff; min-height: 42px; border-radius: 14px; font-size: 16px; } .inst .flaga { font-size: 26px; }
.inst .uwaga { background: rgba(255,120,80,.17); border: 1px solid rgba(255,140,100,.45); border-radius: 18px; padding: 16px 18px; } .inst .uwaga label { font-size: 15.5px; } .inst checkbutton label { font-weight: 600; font-size: 15.5px; }
.inst .procent { font-size: 64px; font-weight: 800; letter-spacing: -2px; } .inst progressbar.gruby > trough { min-height: 10px; border-radius: 99px; background: rgba(255,255,255,.16); } .inst progressbar.gruby > trough > progress { min-height: 10px; border-radius: 99px; background: #f5f5f7; }
.inst .krok { font-size: 16px; font-weight: 600; color: rgba(255,255,255,.85); } .inst .slajd { font-size: 25px; font-weight: 800; letter-spacing: -.3px; } .inst .blad { color: #ffb09c; font-weight: 600; } .inst .dobrze { color: #8fe3a8; font-weight: 600; } .inst button.link { background: transparent; color: rgba(255,255,255,.8); font-weight: 600; border-radius: 99px; } .inst button.link:hover { background: rgba(255,255,255,.10); color: #fff; } .inst textview, .inst textview text { background: rgba(0,0,0,.35); color: #e6e6ea; font-size: 12.5px; }
.inst .dziennik { border-radius: 16px; } .inst button.niebezpieczny { background: #ff5b45; } .inst button.niebezpieczny label { color: #fff; } .inst button.niebezpieczny:hover { background: #ff6f5b; }
'''
def znak(u):
    """Flaga kraju przed nazwa ukladu klawiatury."""
    k = {'latam': 'mx'}.get(u, u.partition('+')[0]); return ''.join(chr(0x1F1E6 + ord(c) - 97) for c in k) + '  ' if re.fullmatch('[a-z]{2}', k) else ''
UKLADY = [('pl', 'Polski', 'Polish'), ('us', 'Angielski (USA)', 'English (US)'), ('gb', 'Angielski (Wielka Brytania)', 'English (UK)'), ('de', 'Niemiecki', 'German'), ('fr', 'Francuski', 'French'), ('es', 'Hiszpański', 'Spanish'), ('latam', 'Hiszpański (Ameryka Łacińska)', 'Spanish (Latin America)'), ('it', 'Włoski', 'Italian'), ('pt', 'Portugalski', 'Portuguese'), ('br', 'Portugalski (Brazylia)', 'Portuguese (Brazil)'), ('ua', 'Ukraiński', 'Ukrainian'), ('by', 'Białoruski', 'Belarusian'), ('ru', 'Rosyjski', 'Russian'), ('cz', 'Czeski', 'Czech'), ('sk', 'Słowacki', 'Slovak'), ('lt', 'Litewski', 'Lithuanian'), ('lv', 'Łotewski', 'Latvian'), ('ee', 'Estoński', 'Estonian'), ('hu', 'Węgierski', 'Hungarian'), ('ro', 'Rumuński', 'Romanian'), ('bg', 'Bułgarski', 'Bulgarian'), ('hr', 'Chorwacki', 'Croatian'), ('rs', 'Serbski', 'Serbian'), ('si', 'Słoweński', 'Slovenian'), ('nl', 'Niderlandzki', 'Dutch'), ('be', 'Belgijski', 'Belgian'), ('ch', 'Szwajcarski', 'Swiss'), ('at', 'Austriacki', 'Austrian'), ('se', 'Szwedzki', 'Swedish'), ('no', 'Norweski', 'Norwegian'), ('dk', 'Duński', 'Danish'), ('fi', 'Fiński', 'Finnish'), ('is', 'Islandzki', 'Icelandic'), ('gr', 'Grecki', 'Greek'), ('tr', 'Turecki', 'Turkish'), ('ca', 'Kanadyjski', 'Canadian'), ('jp', 'Japoński', 'Japanese'), ('kr', 'Koreański', 'Korean'), ('vn', 'Wietnamski', 'Vietnamese'), ('in', 'Hinduski', 'Indian'), ('ara', 'Arabski', 'Arabic'), ('il', 'Hebrajski', 'Hebrew'), ('mao', 'Maoryski', 'Maori')]
def rozmiar(b): return f'{b / 1e12:.1f} TB'.replace('.', ',' if PL else '.') if b >= 1e12 else f'{b / 1e9:.0f} GB'

# ---------------------------------------------------------------- co jest na dyskach
def dyski():
    """Dyski bez nosnika, z ktorego dziala instalator. Opis zawartosci pochodzi z typow partycji, niczego nie montuje."""
    p = os.environ.get('MISTOS_LSBLK'); o = open(p, encoding='utf-8').read() if p else subprocess.run(['sudo', '-n', 'lsblk', '-J', '-b', '-o', 'NAME,PATH,SIZE,MODEL,SERIAL,TRAN,TYPE,FSTYPE,LABEL,PARTTYPE,RM,ROTA,MOUNTPOINTS'], capture_output=True, text=True).stdout; w = []
    for d in json.loads(o)['blockdevices']:
        cz = d.get('children') or []; pod = [x for c in [d, *cz] for x in [c, *(c.get('children') or [])]]
        if d['type'] != 'disk' or d['name'].startswith(('zram', 'loop', 'ram', 'fd')) or any(m and (m.startswith('/cdrom') or m == '/run/live/medium') for x in pod for m in x.get('mountpoints') or []): continue
        d['size'] = int(d['size']); ty = [(x.get('parttype') or '').lower() for x in cz]; fs = [x.get('fstype') or '' for x in pod]; co = []
        if 'e3c9e316-0b5c-4db8-817d-f92df00215ae' in ty or 'de94bba4-06d1-4d40-a16a-bfd50179d6ac' in ty or 'BitLocker' in fs or any(x.get('fstype') == 'ntfs' and (x.get('label') or '').lower() in ('windows', 'system', 'os', 'zastrzeżone przez system', 'system reserved') for x in cz): co.append('Windows')
        if any(f in ('ext4', 'ext3', 'btrfs', 'xfs', 'crypto_LUKS', 'LVM2_member') for f in fs): co.append('MistOS' if any(x.get('label') == 'mistos' for x in pod) else 'Linux')
        if 'apfs' in fs or 'hfsplus' in fs: co.append('macOS')
        d['co'] = co; d['pusty'] = not cz and not d.get('fstype'); d['efi_jest'] = any(t == 'c12a7328-f81f-11d2-ba4b-00a0c93ec93b' and x.get('fstype') == 'vfat' for t, x in zip(ty, cz)); d['zajete'] = sum(int(x['size']) for x in cz); d['wolne'] = 0; w.append(d)
        if cz and d['efi_jest'] and not p:
            o2 = subprocess.run(['sudo', '-n', 'parted', '-ms', d['path'], 'unit', 'B', 'print', 'free'], capture_output=True, text=True).stdout; d['wolne'] = max([int(b) - int(a) for a, b in re.findall(r'^\d+:(\d+)B:(\d+)B:\d+B:free;', o2, re.M)], default=0)
        elif p: d['wolne'] = d.get('test_wolne', 0)
    return sorted(w, key=lambda d: (bool(d.get('rm')), d['size'] < MIN, -d['size']))
def strefy():
    w = {}
    try:
        for l in open('/usr/share/zoneinfo/zone.tab', encoding='utf-8'):
            if not l.startswith('#'): k, _w, s = l.strip().split('\t')[:3]; w.setdefault(k, []).append(s)
    except OSError: pass
    return w
STREFY = strefy()
def strefa(jezyk): k = jezyk.split('_')[1]; return {'US': 'America/New_York', 'CA': 'America/Toronto', 'AU': 'Australia/Sydney', 'NZ': 'Pacific/Auckland', 'RU': 'Europe/Moscow', 'BR': 'America/Sao_Paulo', 'MX': 'America/Mexico_City', 'UA': 'Europe/Kyiv', 'ES': 'Europe/Madrid', 'PT': 'Europe/Lisbon', 'DE': 'Europe/Berlin', 'CN': 'Asia/Shanghai'}.get(k) or (STREFY.get(k) or ['Europe/Warsaw'])[0]
MIASTA = {'Warsaw': 'Warszawa', 'London': 'Londyn', 'Paris': 'Paryż', 'Prague': 'Praga', 'Rome': 'Rzym', 'Vienna': 'Wiedeń', 'Kyiv': 'Kijów', 'Vilnius': 'Wilno', 'Brussels': 'Bruksela', 'Copenhagen': 'Kopenhaga', 'Lisbon': 'Lizbona', 'Athens': 'Ateny', 'Moscow': 'Moskwa', 'Budapest': 'Budapeszt', 'Bucharest': 'Bukareszt', 'Bratislava': 'Bratysława', 'Zurich': 'Zurych', 'Madrid': 'Madryt', 'Minsk': 'Mińsk', 'Riga': 'Ryga', 'Belgrade': 'Belgrad', 'Zagreb': 'Zagrzeb', 'Sofia': 'Sofia', 'New_York': 'Nowy Jork', 'Mexico_City': 'Meksyk', 'Tokyo': 'Tokio', 'Seoul': 'Seul', 'Shanghai': 'Szanghaj', 'Jerusalem': 'Jerozolima', 'Dubai': 'Dubaj', 'Cairo': 'Kair', 'Istanbul': 'Stambuł'}
KRAINY = {'Europe': 'Europa', 'America': 'Ameryka', 'Asia': 'Azja', 'Africa': 'Afryka', 'Pacific': 'Pacyfik', 'Atlantic': 'Atlantyk', 'Indian': 'Ocean Indyjski', 'Antarctica': 'Antarktyda', 'Arctic': 'Arktyka'}
def miasto(s): m = s.split('/', 1)[-1]; return (MIASTA.get(m) if PL else None) or m.replace('_', ' ').replace('/', ', ')
def login_z(nazwa):
    t = unicodedata.normalize('NFD', nazwa.strip().split(' ')[0].lower().replace('ł', 'l')); return re.sub(r'^[^a-z_]+', '', re.sub(r'[^a-z0-9_-]', '', t))[:30]

class PasekDysku(Gtk.DrawingArea):
    """Jak dysk wyglada teraz i jak bedzie wygladal."""
    BARWY = {'ntfs': (.35, .6, .95), 'BitLocker': (.35, .6, .95), 'ext4': (.95, .62, .3), 'btrfs': (.95, .62, .3), 'crypto_LUKS': (.95, .62, .3), 'vfat': (.62, .62, .68), 'mistos': (.96, .96, .97), None: (1, 1, 1)}
    def __init__(self, czesci): super().__init__(content_height=16, hexpand=True, css_classes=['pasek-dysku'], overflow=Gtk.Overflow.HIDDEN); self.cz = czesci; self.set_draw_func(self.rysuj)
    def rysuj(self, _a, c, w, h):
        s = sum(x for x, _k in self.cz) or 1; x = 0; c.set_source_rgba(1, 1, 1, .12); c.paint()
        for n, k in self.cz:
            sz = max(3, w * n / s)
            if k: c.set_source_rgba(*self.BARWY.get(k, (.7, .7, .75)), .95); c.rectangle(x, 0, max(1, sz - 2), h); c.fill()
            x += sz

class Okno(Adw.ApplicationWindow):
    KROKI = ('jezyk', 'klawiatura', 'dysk', 'konto', 'podsumowanie')
    def __init__(self, app, stan=None):
        super().__init__(application=app, title=T('Instalator MistOS', 'MistOS installer'), default_width=1100, default_height=760, width_request=360, height_request=480); [self.add_css_class(k) for k in ('mist', 'scena', 'inst')]; self.w = {'jezyk': (os.environ.get('LANG') or 'pl_PL').split('.')[0], 'tryb': 'caly', 'komputer': 'mistos', 'auto': False}; self.w.update(stan or {}); self.w.setdefault('klawiatura', self.uklad_jezyka()); self.w.setdefault('strefa', strefa(self.w['jezyk'])); self.dysk = None; self.pracuje = False; self.proc = None
        self.stos = Gtk.Stack(transition_type=Gtk.StackTransitionType.NONE if LEKKO else Gtk.StackTransitionType.CROSSFADE, transition_duration=240, vexpand=True); self.strony = {}
        self.wst = Gtk.Button(label=T('Wstecz', 'Back'), css_classes=['wstecz']); self.wst.connect('clicked', lambda _x: self.idz(self.nr - 1)); self.dal = Gtk.Button(css_classes=['dalej']); self.dal.connect('clicked', lambda _x: self.dalej()); self.kropki = Gtk.Box(spacing=8, halign=Gtk.Align.CENTER)
        for _k in self.KROKI: self.kropki.append(Gtk.Box(valign=Gtk.Align.CENTER, css_classes=['kropka']))
        self.dol = Gtk.CenterBox(start_widget=self.wst, center_widget=self.kropki, end_widget=self.dal, margin_start=34, margin_end=34, margin_bottom=28, margin_top=10); g = Adw.HeaderBar(show_title=False); v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL); v.append(g); v.append(self.stos); v.append(self.dol); o = Gtk.Overlay(child=FaleTlo()); o.add_overlay(v); self.dymki = Adw.ToastOverlay(child=o); self.set_content(self.dymki)
        self.connect('close-request', self.zamykanie); self.nr = 0; self.idz(self.w.pop('krok', 0)); self.fullscreen()
        k = Gtk.EventControllerKey(); k.connect('key-pressed', lambda _c, kl, *_x: kl == Gdk.KEY_F11 and (self.unfullscreen() if self.is_fullscreen() else self.fullscreen()) and False); self.add_controller(k)
    # ------------------------------------------------ szkielet
    def uklad_jezyka(self): return next((j[4].partition('+')[0] for j in JEZYKI if j[0] == self.w['jezyk']), 'us')
    def zamykanie(self, _x):
        if self.pracuje: self.dymki.add_toast(Adw.Toast(title=T('Instalacja trwa. Poczekaj, aż się skończy.', 'Installation is running. Please wait until it finishes.'))); return True
        return False
    def naglowek(self, v, t, o=''): v.append(tekst(t, 'naglowek')); o and v.append(tekst(o, 'podpis', max_width_chars=60))
    def strona(self, *dzieci, szer=680): v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16, valign=Gtk.Align.CENTER, margin_start=20, margin_end=20, margin_top=4, margin_bottom=12); [v.append(x) for x in dzieci]; return v, Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER, child=Adw.Clamp(child=v, maximum_size=szer))
    def idz(self, n):
        self.nr = max(0, min(len(self.KROKI) - 1, n)); k = self.KROKI[self.nr]; st = self.stos.get_child_by_name(k); nowa = getattr(self, 's_' + k)(); st and self.stos.remove(st); self.stos.add_named(nowa, k); self.stos.set_visible_child_name(k); self.wst.set_visible(self.nr > 0); c = self.kropki.get_first_child(); i = 0
        while c: (c.add_css_class if i == self.nr else c.remove_css_class)('tu'); c = c.get_next_sibling(); i += 1
        self.dal.remove_css_class('niebezpieczny'); self.dal.set_label(T('Dalej', 'Next')); self.sprawdz()
    def sprawdz(self):
        k = self.KROKI[self.nr]; self.dal.set_sensitive({'dysk': lambda: self.dysk is not None and (not self.szyfr.get_enable_expansion() or self.szyfr_ok()), 'konto': lambda: self.konto_ok(), 'podsumowanie': lambda: self.zgoda is None or self.zgoda.get_active()}.get(k, lambda: True)())
        if k == 'podsumowanie': self.dal.set_label(T('Zainstaluj', 'Install')); self.dysk and not self.dysk['pusty'] and self.w['tryb'] == 'caly' and self.dal.add_css_class('niebezpieczny')
    def dalej(self):
        k = self.KROKI[self.nr]
        if k == 'jezyk' and self.w['jezyk'].startswith('pl') != PL:   # napisy instalatora po polsku albo po angielsku: okno otwiera sie od nowa w dobrym jezyku
            os.environ['LANG'] = self.w['jezyk'] + '.UTF-8'; os.environ.pop('LC_ALL', None); os.environ.pop('LC_MESSAGES', None); os.environ['LANGUAGE'] = self.w['jezyk'].split('_')[0]; os.environ['MISTOS_STAN'] = json.dumps({'jezyk': self.w['jezyk'], 'krok': 1}); os.execv(sys.executable, [sys.executable, os.path.abspath(__file__)])
        if k == 'dysk': self.w['szyfr'] = self.szyfr_h.get_text() if self.szyfr.get_enable_expansion() else None
        if k == 'podsumowanie': self.instaluj(); return
        self.idz(self.nr + 1)
    # ------------------------------------------------ 1. jezyk
    def s_jezyk(self):
        v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12, margin_start=20, margin_end=20, vexpand=True); lo = Gtk.Image(icon_name='mistos', pixel_size=76, css_classes=['wskok']); v.append(lo); self.naglowek(v, T('Zainstaluj MistOS', 'Install MistOS'), 'Wybierz język · Choose your language')
        sz = Gtk.SearchEntry(placeholder_text=T('Szukaj języka', 'Search languages')); l = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE, css_classes=['boxed-list'], valign=Gtk.Align.START); wier = []; ob = self.w['jezyk']
        for j in sorted(JEZYKI, key=lambda j: j[0] != ob):
            r = Adw.ActionRow(title=j[2], subtitle=j[3] if PL else '', activatable=True); r.add_prefix(Gtk.Label(label=j[1], css_classes=['flaga'])); z = Gtk.Image(icon_name='object-select-symbolic', css_classes=['znak'], valign=Gtk.Align.CENTER, visible=j[0] == ob); r.add_suffix(z); r.kod, r.z, r.dane = j[0], z, f'{j[2]} {j[3]} {j[0]}'.casefold(); l.append(r); wier.append(r); j[0] == ob and r.add_css_class('wybrany')
        def wybierz(_l, r): self.w.update(jezyk=r.kod, strefa=strefa(r.kod)); self.w['klawiatura'] = self.uklad_jezyka(); [(x.z.set_visible(x is r), (x.add_css_class if x is r else x.remove_css_class)('wybrany')) for x in wier]
        l.connect('row-activated', wybierz); l.set_filter_func(lambda r: sz.get_text().strip().casefold() in r.dane); sz.connect('search-changed', lambda _x: l.invalidate_filter()); k = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12, css_classes=['karta'], vexpand=True); k.append(sz); k.append(Gtk.ScrolledWindow(child=l, vexpand=True, hscrollbar_policy=Gtk.PolicyType.NEVER)); v.append(k); return Adw.Clamp(child=v, maximum_size=560)
    # ------------------------------------------------ 2. klawiatura i strefa
    def s_klawiatura(self):
        k = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16, css_classes=['karta']); g = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE, css_classes=['boxed-list']); uk = sorted(UKLADY, key=lambda x: x[1 if PL else 2]); uk = uk if any(x[0] == self.w['klawiatura'] for x in uk) else uk + [(self.w['klawiatura'],) * 3]
        def lista(tyt, ik, kol, poz, ob, ust): r = Adw.ComboRow(title=tyt, model=Gtk.StringList.new([n for _k, n in poz]), enable_search=True, expression=Gtk.PropertyExpression.new(Gtk.StringObject, None, 'string')); r.add_prefix(kafelek(ik, kol)); r.set_selected(next((i for i, (x, _n) in enumerate(poz) if x == ob), 0)); r.connect('notify::selected', lambda r, _p: ust(poz[r.get_selected()][0])); g.append(r)
        def ust_kl(x): self.w['klawiatura'] = x; self.zastosuj_uklad()
        lista(T('Układ klawiatury', 'Keyboard layout'), 'input-keyboard-symbolic', 'niebieski', [(x[0], znak(x[0]) + x[1 if PL else 2]) for x in uk], self.w['klawiatura'], ust_kl); lista(T('Strefa czasowa', 'Time zone'), 'preferences-system-time-symbolic', 'zielony', [(s, miasto(s) + '  ·  ' + (PL and KRAINY.get(s.split('/')[0]) or s.split('/')[0])) for s in sorted({s for x in STREFY.values() for s in x} | {self.w['strefa']}, key=miasto)], self.w['strefa'], lambda x: self.w.update(strefa=x)); k.append(g)
        k.append(Gtk.Entry(placeholder_text=T('Sprawdź klawiaturę: wpisz ąęłóżź', 'Try your keyboard here'))); v, s = self.strona(szer=600); self.naglowek(v, T('Klawiatura i czas', 'Keyboard and time'), T('Dobraliśmy je do języka. Zmień, jeśli coś się nie zgadza.', 'We matched them to your language. Change them if something is off.')); v.append(k); self.zastosuj_uklad(); return s
    def zastosuj_uklad(self):
        try: Gio.Settings.new('org.gnome.desktop.input-sources').set_value('sources', GLib.Variant('a(ss)', [('xkb', self.w['klawiatura'])]))
        except GLib.Error: pass
    # ------------------------------------------------ 3. dysk
    def s_dysk(self):
        v, s = self.strona(szer=720); self.naglowek(v, T('Gdzie zainstalować?', 'Where to install?'), T('Teraz nic się jeszcze nie zmieni. Przed instalacją zobaczysz podsumowanie.', 'Nothing changes yet. You will see a summary before installing.')); k = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12, css_classes=['karta']); v.append(k); self.dysk_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12); k.append(self.dysk_box); self.szyfr = Adw.ExpanderRow(title=T('Zaszyfruj dysk', 'Encrypt the disk'), subtitle=T('Bez hasła nikt nie odczyta plików, nawet po wyjęciu dysku', 'Nobody can read your files without the password, even with the disk removed'), show_enable_switch=True, enable_expansion=bool(self.w.get('szyfr'))); self.szyfr.add_prefix(kafelek('channel-secure-symbolic', 'fiolet'))
        self.szyfr_h, self.szyfr_h2 = Adw.PasswordEntryRow(title=T('Hasło szyfrowania (co najmniej 8 znaków)', 'Encryption password (at least 8 characters)')), Adw.PasswordEntryRow(title=T('Powtórz hasło', 'Repeat the password')); [self.szyfr.add_row(x) for x in (self.szyfr_h, self.szyfr_h2)]; [(x.set_text(self.w.get('szyfr') or ''), x.connect('changed', lambda _x: self.sprawdz())) for x in (self.szyfr_h, self.szyfr_h2)]; self.szyfr.connect('notify::enable-expansion', lambda r, _p: (r.set_expanded(r.get_enable_expansion()), r.get_enable_expansion() and GLib.timeout_add(320, lambda: self.szyfr_h.grab_focus() and False), self.sprawdz())); self.szyfr_i = Gtk.Label(xalign=0, wrap=True, margin_start=12, visible=False, css_classes=['blad']); g = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE, css_classes=['boxed-list']); g.append(self.szyfr); k.append(g); k.append(self.szyfr_i)
        r = Gtk.Box(spacing=8, halign=Gtk.Align.CENTER); o = Gtk.Button(label=T('Odśwież listę', 'Refresh'), css_classes=['link']); o.connect('clicked', lambda _x: self.szukaj_dyskow()); z = Gtk.Button(label=T('Zaawansowane: własne partycje', 'Advanced: custom partitions'), css_classes=['link']); z.connect('clicked', lambda _x: self.zaawansowane()); r.append(o); r.append(z); v.append(r); self.szukaj_dyskow(); return s
    def szyfr_ok(self):
        a, b = self.szyfr_h.get_text(), self.szyfr_h2.get_text(); t = '' if not a else T('Hasło jest za krótkie', 'The password is too short') if len(a) < 8 else T('Hasła są różne', 'The passwords do not match') if b and a != b else T('Zapamiętaj to hasło. Bez niego nie odzyskasz plików.', 'Remember this password. Without it your files are gone.') if a == b else ''; self.szyfr_i.set_label(t); self.szyfr_i.set_visible(bool(t)); (self.szyfr_i.remove_css_class if a == b and len(a) >= 8 else self.szyfr_i.add_css_class)('blad'); return len(a) >= 8 and a == b
    def szukaj_dyskow(self):
        [self.dysk_box.remove(c) for c in list(self.dysk_box)]; self.dysk_box.append(Adw.Spinner(width_request=36, height_request=36, margin_top=20, margin_bottom=20)); stary = self.dysk and (self.dysk['path'], self.w['tryb']); self.dysk = None
        def praca():
            try: w = dyski()
            except (ValueError, KeyError, OSError) as e: w = []; print('dyski:', e, file=sys.stderr)
            na_okno(lambda: self.pokaz_dyski(w, stary) and False)
        threading.Thread(target=praca, daemon=True).start()
    def pokaz_dyski(self, w, stary):
        [self.dysk_box.remove(c) for c in list(self.dysk_box)]; gr = None; efi = os.path.isdir('/sys/firmware/efi') or bool(os.environ.get('MISTOS_LSBLK'))
        if not w: self.dysk_box.append(tekst(T('Nie widać żadnego dysku. W VirtualBox dodaj dysk do maszyny, a w komputerze sprawdź w BIOS-ie, czy dysk jest w trybie AHCI.', 'No disk found. In VirtualBox add a disk to the machine; on a computer check that the disk is in AHCI mode in the BIOS.'), 'podpis'))
        opcje = [(d, 'wolne') for d in w if efi and d['wolne'] >= MIN and d['co']] + [(d, 'caly') for d in w]; pierwszy = None
        for d, tryb in opcje:
            za_maly = tryb == 'caly' and d['size'] < MIN; h = Gtk.Box(spacing=16); u = Gtk.Image(icon_name='media-removable' if d.get('rm') else 'drive-harddisk-solidstate' if not d.get('rota') else 'drive-harddisk', pixel_size=46, valign=Gtk.Align.START); h.append(u); b = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=5, hexpand=True); model = re.sub(r'\s+', ' ', (d.get('model') or '').replace('_', ' ')).strip() or T('Dysk', 'Disk')
            if tryb == 'wolne': n, op = T('Obok: {}', 'Alongside {}').format(' + '.join(d['co'])), T('{} wolnego miejsca na dysku {}. Obecny system i pliki zostają, a przy starcie wybierzesz, który uruchomić.', '{} of free space on {}. Your current system and files stay, and you choose what to start at boot.').format(rozmiar(d['wolne']), model)
            else: n, op = f'{model} · {rozmiar(d["size"])}', T('Za mały: potrzeba co najmniej 20 GB', 'Too small: at least 20 GB is needed') if za_maly else T('Pusty dysk', 'Empty disk') if d['pusty'] else T('Teraz: {}. Wszystko z tego dysku zostanie usunięte.', 'Now: {}. Everything on this disk will be deleted.').format(' + '.join(d['co']) or T('pliki', 'files'))
            b.append(Gtk.Label(label=n, xalign=0, wrap=True, css_classes=['dysk-nazwa'])); b.append(Gtk.Label(label=op, xalign=0, wrap=True, css_classes=['dysk-opis'])); cz = [(int(x['size']), x.get('fstype') or '?') for x in d.get('children') or []]
            if cz: b.append(PasekDysku(cz + ([(d['size'] - d['zajete'], None)] if d['size'] - d['zajete'] > GiB else [])))
            h.append(b); zn = Gtk.Image(icon_name='object-select-symbolic', css_classes=['znak'], valign=Gtk.Align.CENTER, opacity=0); h.append(zn); p = Gtk.ToggleButton(child=h, css_classes=['dysk'], group=gr, sensitive=not za_maly); gr = gr or p; p.connect('toggled', lambda p, d=d, t=tryb, zn=zn: (zn.set_opacity(1 if p.get_active() else 0), p.get_active() and (setattr(self, 'dysk', d), self.w.update(tryb=t)), p.get_active() or GLib.idle_add(lambda: (any(isinstance(x, Gtk.ToggleButton) and x.get_active() for x in self.dysk_box) or p.set_active(True)) and False), self.sprawdz()))   # ponowne klikniecie nie odznacza dysku
            self.dysk_box.append(p)
            if not za_maly and (stary == (d['path'], tryb) or pierwszy is None and not stary and (d['pusty'] and not d.get('rm') and len(w) == 1)): pierwszy = p
        pierwszy and pierwszy.set_active(True); self.sprawdz()
    def zaawansowane(self):
        d = Adw.AlertDialog(heading=T('Otworzyć tryb zaawansowany?', 'Open the advanced mode?'), body=T('Otworzy się drugi instalator, w którym sam ustawisz partycje. Wybierz go, jeśli wiesz, czym są partycje i punkty montowania.', 'A second installer will open where you set up partitions yourself. Choose it if you know what partitions and mount points are.')); d.add_response('nie', T('Anuluj', 'Cancel')); d.add_response('tak', T('Otwórz', 'Open')); d.connect('response', lambda _d, r: r == 'tak' and (subprocess.Popen(['mistos-calamares'], start_new_session=True), self.close())); d.present(self)
    # ------------------------------------------------ 4. konto
    def s_konto(self):
        v, s = self.strona(szer=600); self.naglowek(v, T('Twoje konto', 'Your account'), T('Tym hasłem zalogujesz się i potwierdzisz ważne zmiany.', 'You will use this password to sign in and confirm important changes.')); k = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14, css_classes=['karta']); g = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE, css_classes=['boxed-list']); P = lambda t, h=False: (Adw.PasswordEntryRow if h else Adw.EntryRow)(title=t)
        self.k_n, self.k_l, self.k_h, self.k_h2, self.k_k = P(T('Imię', 'Name')), P(T('Nazwa logowania', 'Login name')), P(T('Hasło (co najmniej 6 znaków)', 'Password (at least 6 characters)'), True), P(T('Powtórz hasło', 'Repeat the password'), True), P(T('Nazwa komputera', 'Computer name')); [g.append(x) for x in (self.k_n, self.k_l, self.k_h, self.k_h2, self.k_k)]; self.k_n.set_text(self.w.get('nazwa', '')); self.k_l.set_text(self.w.get('login', '')); self.k_h.set_text(self.w.get('haslo', '')); self.k_h2.set_text(self.w.get('haslo', '')); self.k_k.set_text(self.w['komputer']); self.reczny = bool(self.w.get('login')) and self.w['login'] != login_z(self.w.get('nazwa', ''))
        def imie(_x):
            if not self.reczny: self.sam = True; self.k_l.set_text(login_z(self.k_n.get_text())); self.sam = False
            self.sprawdz()
        def login(_x): self.reczny = self.reczny or not getattr(self, 'sam', False); self.sprawdz()
        self.k_n.connect('changed', imie); self.k_l.connect('changed', login); [x.connect('changed', lambda _x: self.sprawdz()) for x in (self.k_h, self.k_h2, self.k_k)]; self.k_h2.connect('entry-activated', lambda _x: self.dal.get_sensitive() and self.dalej()); self.k_a = Adw.SwitchRow(title=T('Loguj bez hasła', 'Sign in without a password'), subtitle=T('Komputer sam otworzy pulpit po włączeniu', 'The desktop opens by itself after start'), active=self.w['auto']); self.k_a.add_prefix(kafelek('changes-allow-symbolic', 'pomarancz')); g.append(self.k_a); k.append(g); self.k_i = Gtk.Label(xalign=0, wrap=True, margin_start=12, css_classes=['blad'], visible=False); k.append(self.k_i); v.append(k); GLib.idle_add(lambda: self.k_n.grab_focus() and False); return s
    def konto_ok(self):
        n, l, h, h2, k = self.k_n.get_text().strip(), self.k_l.get_text().strip(), self.k_h.get_text(), self.k_h2.get_text(), self.k_k.get_text().strip(); t = ''
        if any(c in n for c in ':,='): t = T('Imię nie może zawierać znaków : , =', 'The name cannot contain : , =')
        elif l and (not re.fullmatch(r'[a-z_][a-z0-9_-]{0,30}', l) or l in ('root', 'mist', 'admin', 'daemon', 'bin', 'sys', 'games', 'man', 'mail', 'news', 'backup', 'nobody', 'gdm', 'messagebus', 'sudo', 'adm', 'audio', 'video', 'input', 'plugdev', 'users', 'staff', 'operator')): t = T('Nazwa logowania: małe litery bez polskich znaków, cyfry i - (nie „{}”)', 'Login name: lowercase letters, digits and - (not “{}”)').format(l)
        elif h and len(h) < 6: t = T('Hasło jest za krótkie', 'The password is too short')
        elif h2 and h != h2: t = T('Hasła są różne', 'The passwords do not match')
        elif k and not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9-]{0,62}', k): t = T('Nazwa komputera: litery bez polskich znaków, cyfry i -', 'Computer name: letters, digits and -')
        self.k_i.set_label(t); self.k_i.set_visible(bool(t)); self.w.update(nazwa=n, login=l, haslo=h, komputer=k, auto=self.k_a.get_active()); return bool(n and l and h and k and h == h2 and len(h) >= 6 and not t)
    # ------------------------------------------------ 5. podsumowanie
    def s_podsumowanie(self):
        self.w['auto'] = self.k_a.get_active(); d, w = self.dysk, self.w; v, s = self.strona(szer=640); self.naglowek(v, T('Wszystko się zgadza?', 'Does everything look right?')); k = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16, css_classes=['karta']); g = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE, css_classes=['boxed-list']); mod = (d.get('model') or T('Dysk', 'Disk')).replace('_', ' ').strip(); j = next(x for x in JEZYKI if x[0] == w['jezyk'])
        for ik, kol, t, o, nr in (('drive-harddisk-symbolic', 'pomarancz', f'{mod} · {rozmiar(d["size"])}', (T('Obok obecnego systemu', 'Alongside the current system') if w['tryb'] == 'wolne' else T('Cały dysk', 'Whole disk')) + (T(', zaszyfrowany', ', encrypted') if w.get('szyfr') else ''), 2), ('system-users-symbolic', 'fiolet', w['nazwa'], T('Login: {} · komputer: {}', 'Login: {} · computer: {}').format(w['login'], w['komputer']) + (T(' · bez hasła przy starcie', ' · no password at start') if w['auto'] else ''), 3), ('preferences-desktop-locale-symbolic', 'niebieski', f'{j[1]}  {j[2]}', T('Klawiatura: {} · {}', 'Keyboard: {} · {}').format(next((x[1 if PL else 2] for x in UKLADY if x[0] == w['klawiatura']), w['klawiatura']), miasto(w['strefa'])), 1)): r = Adw.ActionRow(title=GLib.markup_escape_text(t), subtitle=GLib.markup_escape_text(o), activatable=True); r.add_prefix(kafelek(ik, kol)); r.add_suffix(Gtk.Label(label=T('Zmień', 'Change'), css_classes=['dysk-opis'])); r.connect('activated', lambda _r, n=nr: self.idz(n)); g.append(r)
        k.append(g); self.zgoda = None
        if w['tryb'] == 'caly' and not d['pusty']:
            u = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12, css_classes=['uwaga']); u.append(Gtk.Label(label=T('Z dysku „{}” zniknie wszystko: {}. Tego nie da się cofnąć.', 'Everything on “{}” will be deleted: {}. This cannot be undone.').format(mod, ', '.join(d['co'] + [T('wszystkie pliki', 'all files')])), wrap=True, xalign=0)); self.zgoda = Gtk.CheckButton(label=T('Rozumiem, usuń wszystko z tego dysku', 'I understand, delete everything on this disk')); self.zgoda.connect('toggled', lambda _x: self.sprawdz()); u.append(self.zgoda); k.append(u)
        else: k.append(Gtk.Label(label=T('Dysk jest pusty, więc nic nie stracisz.', 'The disk is empty, so nothing will be lost.') if w['tryb'] == 'caly' else T('MistOS zajmie tylko wolne miejsce. Dla pewności zrób kopię ważnych plików.', 'MistOS will use only the free space. Back up important files to be safe.'), wrap=True, xalign=0, css_classes=['dysk-opis'], margin_start=6))
        v.append(k); return s
    # ------------------------------------------------ 6. instalacja
    SLAJDY = [('mistos-sklep', 'Ponad 200 programów i gier w MistStore', 'Over 200 apps and games in MistStore'), ('mistos-skyfold', 'Skyfold: te same pliki na każdym komputerze', 'Skyfold: the same files on every computer'), ('mistos-personalizacja', 'Pulpit jak w Windows albo jak na Macu', 'A desktop like Windows or like a Mac'), ('mistos-kod', 'MistCode: pisz i uruchamiaj programy', 'MistCode: write and run programs'), ('mistos-foto', 'MistFoto: popraw zdjęcia jednym kliknięciem', 'MistFoto: fix photos with one click'), ('mistos-ai', 'MistAI działa na Twoim komputerze, bez internetu', 'MistAI runs on your computer, without the internet'), ('mistos-ochrona', 'Bez reklam i bez śledzenia', 'No ads and no tracking')]
    ETAPY = {'dysk': ('Przygotowuję dysk', 'Preparing the disk'), 'kopia': ('Kopiuję MistOS', 'Copying MistOS'), 'ustawienia': ('Tworzę konto i ustawienia', 'Creating your account and settings'), 'porzadki': ('Sprzątam po instalatorze', 'Cleaning up'), 'rozruch': ('Ustawiam uruchamianie systemu', 'Setting up system start'), 'koniec': ('Zapisuję wszystko na dysku', 'Saving everything to the disk')}
    def instaluj(self):
        self.pracuje = True; self.dol.set_visible(False); d = self.dysk; u = {k: self.w.get(k) for k in ('tryb', 'szyfr', 'nazwa', 'login', 'haslo', 'komputer', 'auto', 'jezyk', 'klawiatura', 'strefa')}; u.update(dysk=d['path'], rozmiar=d['size'], seryjny=d.get('serial') or '', wariant=''); self.cookie = self.get_application().inhibit(self, Gtk.ApplicationInhibitFlags.SUSPEND | Gtk.ApplicationInhibitFlags.IDLE | Gtk.ApplicationInhibitFlags.LOGOUT, T('Trwa instalacja MistOS', 'Installing MistOS'))
        v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=18, valign=Gtk.Align.CENTER, margin_start=24, margin_end=24); self.sl = Gtk.Stack(transition_type=Gtk.StackTransitionType.NONE if LEKKO else Gtk.StackTransitionType.CROSSFADE, transition_duration=600, vhomogeneous=True)
        for i, (ik, p, e) in enumerate(self.SLAJDY): b = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=18); b.append(Gtk.Image(icon_name=ik, pixel_size=110)); b.append(tekst(T(p, e), 'slajd')); self.sl.add_named(b, str(i))
        v.append(self.sl); self.ktory = 0; self.pr = Gtk.Label(label='0%', css_classes=['procent'], margin_top=14); self.pa = Gtk.ProgressBar(css_classes=['gruby']); self.et = Gtk.Label(css_classes=['krok']); [v.append(x) for x in (self.pr, self.pa, self.et)]; v.append(tekst(T('Zwykle trwa to kilka minut. Nie wyłączaj komputera.', 'This usually takes a few minutes. Keep the computer on.'), 'dysk-opis')); self.stos.add_named(Adw.Clamp(child=v, maximum_size=600), 'praca'); self.stos.set_visible_child_name('praca')
        def nastepny(): self.ktory = (self.ktory + 1) % len(self.SLAJDY); self.sl.set_visible_child_name(str(self.ktory)); return self.pracuje
        self.jest = self.do = 0
        def pelznij():   # dlugi krok bez wlasnego postepu: pasek powoli zbliza sie do nastepnego progu, zeby bylo widac, ze praca trwa
            if self.pracuje and self.do - self.jest > .3: self.pasek(self.jest + (self.do - self.jest) * .035)
            return self.pracuje
        GLib.timeout_add(3000, pelznij); GLib.timeout_add(6500, nastepny); threading.Thread(target=self.praca, args=(u,), daemon=True).start()
    def praca(self, u):
        bl, ok = '', False
        try:
            p = self.proc = subprocess.Popen(json.loads(os.environ.get('MISTOS_SILNIK', 'null')) or ['sudo', '-n', '/usr/bin/python3', '-I', KAT + '/silnik.py'], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True); p.stdin.write(json.dumps(u) + '\n'); p.stdin.close()
            for l in p.stdout:
                try: d = json.loads(l)
                except ValueError: continue
                if 'blad' in d: bl = d['blad']
                elif d.get('ok'): ok = True
                else: na_okno(self.postep, d['p'], d['k'])
            p.wait()
        except OSError as e: bl = str(e)
        na_okno(lambda: self.koniec(ok, bl) and False)
    def pasek(self, p): self.jest = p; self.pr.set_label(f'{int(p)}%'); self.pa.set_fraction(p / 100)
    def postep(self, p, k): self.pasek(max(p, self.jest)); self.do = next((x for x in (6, 82, 86, 94, 98) if x > p), p) if k != 'kopia' else p; self.et.set_label(T(*self.ETAPY.get(k, (k, k)))); return False
    def koniec(self, ok, bl):
        self.pracuje = False; self.get_application().uninhibit(self.cookie); v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=18, valign=Gtk.Align.CENTER, margin_start=24, margin_end=24); b = Adw.WrapBox(child_spacing=12, line_spacing=12, align=.5, margin_top=10); P = lambda t, f, *k: (lambda x: (x.connect('clicked', lambda _y: f()), b.append(x)))(Gtk.Button(label=t, css_classes=list(k)))
        if ok:
            v.append(Gtk.Image(icon_name='mistos', pixel_size=124, css_classes=['wskok'])); self.naglowek(v, T('MistOS jest zainstalowany', 'MistOS is installed'), T('Uruchom komputer ponownie i wyjmij pendrive albo płytę.', 'Restart the computer and remove the USB drive or disc.')); P(T('Uruchom ponownie', 'Restart'), lambda: subprocess.Popen(['sudo', '-n', 'systemctl', 'reboot']), 'dalej'); P(T('Zostań w wersji próbnej', 'Stay in the live system'), self.close, 'wstecz')
        else:
            v.append(Gtk.Image(icon_name='dialog-warning', pixel_size=96)); self.naglowek(v, T('Instalacja się nie udała', 'Installation failed'), bl); self.dziennik = Gtk.ScrolledWindow(visible=False, min_content_height=170, vexpand=True, css_classes=['dziennik'], overflow=Gtk.Overflow.HIDDEN); v.append(self.dziennik); P(T('Spróbuj ponownie', 'Try again'), lambda: (self.dol.set_visible(True), self.idz(2)), 'dalej'); P(T('Pokaż szczegóły', 'Show details'), self.szczegoly, 'wstecz')
        v.append(b); s = self.stos.get_child_by_name('koniec'); s and self.stos.remove(s); self.stos.add_named(Adw.Clamp(child=v, maximum_size=680), 'koniec'); self.stos.set_visible_child_name('koniec'); p = self.stos.get_child_by_name('praca'); p and self.stos.remove(p)
    def szczegoly(self):
        t = subprocess.run(['sudo', '-n', 'tail', '-n', '60', '/tmp/mistos-instalator.log'], capture_output=True, text=True).stdout; w = Gtk.TextView(editable=False, monospace=True, wrap_mode=Gtk.WrapMode.WORD_CHAR, left_margin=12, top_margin=10); w.get_buffer().set_text(t or '?'); self.dziennik.set_child(w); self.dziennik.set_visible(True)

def main():
    app = Adw.Application(application_id='pl.mistos.instalator')
    def start(a):
        o = a.get_active_window()
        if not o: styl.zaloz(a, STYL, 'ciemny'); o = Okno(a, json.loads(os.environ.pop('MISTOS_STAN', '{}')))
        o.present()
    app.connect('activate', start); sys.exit(app.run([]))
if __name__ == '__main__': main()
