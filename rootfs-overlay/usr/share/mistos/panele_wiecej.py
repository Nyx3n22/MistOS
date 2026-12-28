"""Dalsze strony i zakladki Ustawien: USB i telefon, czas i region, zrzuty, konta, MistAI oraz rozszerzone strony z panele.py."""
import json, math, os, re, shutil, subprocess, time
import cairo
from gi.repository import Adw, Gdk, Gio, GLib, Gtk
import klawisze
import panele as P
import ustawienia as U
from tlumaczenia import _
from wspolne import blad, kafelek, lista, przelacznik, suwak, w_tle
from panele import Panel, gnome, gs, pisz, tak_nie, wiersz, wynik, wywolaj

IF, WM, PU, MU = U.IFACE, U.WM, U.PULPIT, 'org.gnome.mutter'
def jest(s, *k): return all(U.ustawienie(s, x) for x in k)
# wiersze, ktore znikaja, gdy system nie zna danego ustawienia
def T(t, o, s, k, i, c, odw=False): return tak_nie(t, o, s, k, (i, c), odw) if jest(s, k) else None
def L(t, op, s, k, i, c, o=''):
    if not jest(s, k): return None
    ob = gs(s, k); w = lista(t, op if any(v == ob for v, _n in op) else [(ob, str(ob))] + op, ob, pisz(s, k), ik=(i, c)); o and w.set_subtitle(o); return w
def S(t, o, od, do, krok, s, k, fmt, i, c, znaki=(), cal=True, mn=1):
    return suwak(t, o, od, do, krok, (gs(s, k) or 0) * mn, lambda v: U.zapisz(s, k, int(v / mn) if cal else v / mn), znaki, fmt, ik=(i, c)) if jest(s, k) else None
PROC, MS = (lambda v: f'{int(round(v))}%'), (lambda v: f'{int(v)} ms')
def guzik(napis, f, *kl): b = Gtk.Button(label=napis, valign=Gtk.Align.CENTER, css_classes=list(kl)); b.connect('clicked', lambda _x: f()); return b
def ikonka(ik, opis, f): b = Gtk.Button(icon_name=ik, tooltip_text=opis, valign=Gtk.Align.CENTER, css_classes=['flat']); b.connect('clicked', lambda _x: f()); return b
def dodaj(w, *g): [w.add_suffix(x) for x in g]; return w
def odpal(*p): return lambda: subprocess.Popen(p, start_new_session=True)
def pole(t, wart, zapisz, ik=None, cyfry=False):
    e = Adw.EntryRow(title=t, text=str(wart or ''), show_apply_button=True); ik and e.add_prefix(kafelek(*ik)); cyfry and e.set_input_purpose(Gtk.InputPurpose.DIGITS); e.connect('apply', lambda e: zapisz(e.get_text().strip())); return e
def pytaj(okno, t, o, napis, f, groznie=True):
    d = Adw.AlertDialog(heading=t, body=o); d.add_response('nie', _('Anuluj')); d.add_response('tak', napis); d.set_response_appearance('tak', Adw.ResponseAppearance.DESTRUCTIVE if groznie else Adw.ResponseAppearance.SUGGESTED); d.set_close_response('nie'); d.connect('response', lambda _d, r: r == 'tak' and f()); d.present(okno)
class Plotno(Gtk.DrawingArea):
    """Maly rysunek w kolorze tekstu i wyroznienia."""
    def __init__(self, wys, rysuj, **k): super().__init__(content_height=wys, hexpand=True, **k); self.set_draw_func(lambda _w, c, w, h: rysuj(c, w, h, self.get_color(), Adw.StyleManager.get_default().get_accent_color_rgba()))
def karta(*dzieci, odstep=10):
    r = Adw.PreferencesRow(activatable=False, selectable=False); v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=odstep, margin_top=16, margin_bottom=16, margin_start=18, margin_end=18); [v.append(x) for x in dzieci]; r.set_child(v); return r

# ---------------------------------------------------------------- flagi ukladow klawiatury
FLAGI = {'us': 'us', 'gb': 'gb', 'ara': 'sa', 'latam': 'mx', 'cs': 'cz', 'ge': 'ge', 'epo': None, 'brai': None, 'custom': None, 'mao': 'nz', 'nec_vndr/jp': 'jp', 'cn': 'cn', 'il': 'il', 'in': 'in', 'ir': 'ir', 'iq': 'iq', 'me': 'me', 'mt': 'mt', 'za': 'za', 'tw': 'tw', 'apl': None, 'eu': 'eu', 'trans': None, 'md': 'md'}
def flaga(uklad):
    """'pl+dvorak' -> flaga Polski; uklady bez kraju dostaja znak klawiatury."""
    k = FLAGI.get(uklad.split('+')[0], uklad.split('+')[0]); return ''.join(chr(0x1F1E6 + ord(c) - 97) for c in k) if k and re.fullmatch('[a-z]{2}', k) else ''
def z_flaga(r, uklad):
    f = flaga(uklad); r.add_prefix(Gtk.Label(label=f, css_classes=['flaga']) if f else kafelek('input-keyboard-symbolic', 'szary')); return r

class Klawiatura(P.Klawiatura):
    def buduj(self):
        super().buduj(); self.s = self.zak['pisanie'][1]; K = 'org.gnome.desktop.peripherals.keyboard'; pr = Gtk.Entry(placeholder_text=_('Przytrzymaj tu klawisz, żeby sprawdzić powtarzanie'), hexpand=True)
        self.grupa('', '', S(_('Szybkość powtarzania'), '', 10, 100, 5, K, 'repeat-interval', lambda v: _('{} na sekundę').format(int(1000 / max(10, v))), 'media-seek-forward-symbolic', 'pomarancz'), karta(pr))
        opc = lambda wz: next((o for o in gs(self.ZR, 'xkb-options') or [] if o.startswith(wz)), '')
        def zmien(wz): return lambda v: U.zapisz(self.ZR, 'xkb-options', [o for o in gs(self.ZR, 'xkb-options') or [] if not o.startswith(wz)] + ([v] if v else []))
        self.grupa(_('Klawisze specjalne'), '', T(_('NumLock włączony od razu'), _('Klawiatura numeryczna pisze cyfry zaraz po zalogowaniu'), K, 'numlock-state', 'input-dialpad-symbolic', 'zielony'),
            lista('Caps Lock', [('', _('Zwykły Caps Lock')), ('caps:escape', 'Esc'), ('caps:ctrl_modifier', 'Ctrl'), ('caps:backspace', 'Backspace'), ('caps:none', _('Wyłączony'))], opc('caps:'), zmien('caps:'), ik=('input-keyboard-symbolic', 'fiolet')),
            lista(_('Klawisz do znaków specjalnych'), [('', _('Brak')), ('compose:ralt', _('Prawy Alt')), ('compose:rctrl', _('Prawy Ctrl')), ('compose:menu', 'Menu'), ('compose:ins', 'Insert')], opc('compose:'), zmien('compose:'), ik=('accessories-character-map-symbolic', 'roz')), T(_('Migający kursor tekstu'), '', IF, 'cursor-blink', 'insert-text-symbolic', 'niebieski'))
        self.s = self.zak['uklady'][1]; self.grupa(_('Zmiana układu'), '', lista(_('Skrót zmiany układu'), [('', 'Windows + ' + _('spacja')), ('grp:alt_shift_toggle', 'Alt + Shift'), ('grp:ctrl_shift_toggle', 'Ctrl + Shift'), ('grp:caps_toggle', 'Caps Lock')], opc('grp:'), zmien('grp:'), ik=('input-keyboard-symbolic', 'zielony')), T(_('Osobny układ dla każdego okna'), '', self.ZR, 'per-window', 'focus-windows-symbolic', 'niebieski'))
    def wiersz_ukladu(self, z, nazwa, pierwszy): r = wiersz(nazwa, _('Domyślny') if pierwszy else ''); return z_flaga(r, z[1] if z[0] == 'xkb' else '')
    def ozdob(self, r, i): return z_flaga(r, i)
    def skroty(self): SKROTY(self)
W, G, X, MK = 'org.gnome.desktop.wm.keybindings', 'org.gnome.shell.keybindings', 'org.gnome.mutter.keybindings', klawisze.SKROTY
TA = 'org.gnome.shell.extensions.tiling-assistant'; TA = TA if Gio.SettingsSchemaSource.get_default().lookup(TA, True) else None   # ukladanie okien w Ubuntu ma wlasne skroty
SPIS = (
    ('Okna', 'focus-windows-symbolic', 'niebieski', (('Zamknij okno', W, 'close'), ('Zmaksymalizuj albo przywróć', TA or W, 'tile-maximize' if TA else 'toggle-maximized'), ('Zminimalizuj', W, 'minimize'), ('Połowa ekranu z lewej', TA or X, 'tile-left-half' if TA else 'toggle-tiled-left'), ('Połowa ekranu z prawej', TA or X, 'tile-right-half' if TA else 'toggle-tiled-right'), ('Przełączaj okna', W, 'switch-windows'), ('Przełączaj programy', W, 'switch-applications'), ('Pokaż pulpit', W, 'show-desktop'), ('Zawsze na wierzchu', W, 'always-on-top'), ('Pełny ekran', W, 'toggle-fullscreen'))),
    ('Pulpity', 'view-grid-symbolic', 'fiolet', (('Wszystkie okna i pulpity', G, 'toggle-overview'), ('Następny pulpit', W, 'switch-to-workspace-right'), ('Poprzedni pulpit', W, 'switch-to-workspace-left'), ('Przenieś okno na następny pulpit', W, 'move-to-workspace-right'), ('Przenieś okno na poprzedni pulpit', W, 'move-to-workspace-left'), ('Pulpit 1', W, 'switch-to-workspace-1'), ('Pulpit 2', W, 'switch-to-workspace-2'), ('Pulpit 3', W, 'switch-to-workspace-3'))),
    ('Zrzuty i nagrania', 'camera-photo-symbolic', 'roz', (('Zrzut ekranu', G, 'show-screenshot-ui'), ('Od razu cały ekran', G, 'screenshot'), ('Od razu okno', G, 'screenshot-window'), ('Nagrywanie ekranu', G, 'show-screen-recording-ui'))),
    ('System', 'system-lock-screen-symbolic', 'czerwony', (('Terminal', MK, 'terminal'), ('Zablokuj ekran', MK, 'screensaver'), ('Wyloguj', MK, 'logout'), ('Pliki', MK, 'home'), ('Ustawienia', MK, 'control-center'), ('Przeglądarka', MK, 'www'), ('Lista powiadomień', G, 'toggle-message-tray'), ('Szybkie ustawienia', G, 'toggle-quick-settings'), ('Uruchom polecenie', W, 'panel-run-dialog'), ('Zmień układ klawiatury', W, 'switch-input-source'))),
    ('Programy MistOS', 'view-app-grid-symbolic', 'morski', None),
    ('Dźwięk', 'audio-speakers-symbolic', 'zielony', (('Głośniej', MK, 'volume-up'), ('Ciszej', MK, 'volume-down'), ('Wycisz', MK, 'volume-mute'), ('Wycisz mikrofon', MK, 'mic-mute'), ('Odtwórz albo zatrzymaj', MK, 'play'), ('Następny utwór', MK, 'next'), ('Poprzedni utwór', MK, 'previous'))),
)
class Wlasny:
    """Skrot uzytkownika: nazwa, polecenie i klawisze."""
    def __init__(self, s): self.s, self.g = s, Gio.Settings.new_with_path(MK + '.custom-keybinding', s)
    def jest(self): return self.g.get_string('binding')
    def ustaw(self, b): self.g.set_string('binding', b)
    def zajety(self, b): return klawisze.kto_ma(b, self.s)
def SKROTY(p):
    """Wszystkie skroty systemu; kazdy mozna zmienic klikajac klawisz."""
    p.zakladka('skroty', _('Skróty'), 'preferences-desktop-keyboard-shortcuts-symbolic'); wl = Gio.Settings.new(MK); w = []
    for n, ik, kol, sk in SPIS:
        def buduj(_s, sk=sk, ik=ik, kol=kol):
            if sk is None: zr = [(_(t), '', klawisze.Klucz(PU, k)) for t, k in ((_('Szukaj'), 'skrot-szukaj'), ('MistAI', 'mistai'), (_('Menedżer zadań'), 'zadania'), (_('Menu systemu'), 'menu-systemu'), (_('Schowaj wszystkie okna'), 'skrot-minimalizuj'), (_('Przywróć schowane okna'), 'skrot-przywroc'), (_('Nowy pulpit'), 'pulpit-nowy'), (_('Zamknij pulpit'), 'pulpit-zamknij'), (_('Nakładka do gier'), 'nakladka'), (_('Komunikator nad grą'), 'skrot-komunikator'), (_('Przeglądarka nad grą'), 'skrot-przegladarka')) if jest(PU, k)]
            else: zr = [(_(t), '', klawisze.Klucz(s, k)) for t, s, k in sk if jest(s, k)]
            p.grupa('', _('Kliknij klawisz, żeby go zmienić.'), *(klawisze.wiersz_skrotu(t, o, k, kafelek(ik, kol)) for t, o, k in zr))
        ile = _('Szukaj, MistAI, Menedżer zadań, nakładka') if sk is None else ', '.join(_(x[0]) for x in sk[:3]) + '…'; w.append(p.podstrona('sk-' + n.split()[0].casefold(), _(n), ile, (ik, kol), buduj))
    p.grupa(_('Skróty systemu'), '', *w)
    def wlasne():
        r = []
        for s in wl.get_strv('custom-keybindings'):
            x = Wlasny(s); y = klawisze.wiersz_skrotu(x.g.get_string('name') or s, x.g.get_string('command'), x, kafelek('utilities-terminal-symbolic', 'szary')); y.add_suffix(ikonka('user-trash-symbolic', _('Usuń'), lambda s=s: (wl.set_strv('custom-keybindings', [q for q in wl.get_strv('custom-keybindings') if q != s]), wlasne()))); r.append(y)
        p.podmien('wlasne', _('Własne skróty'), r, '' if r else _('Klawisze, które uruchamiają wybrany program albo polecenie.'), ikonka('list-add-symbolic', _('Dodaj'), nowy))
    def nowy():
        a, b = Adw.EntryRow(title=_('Nazwa')), Adw.EntryRow(title=_('Polecenie albo program')); g = Adw.PreferencesGroup(); g.add(a); g.add(b); d = Adw.AlertDialog(heading=_('Nowy skrót'), body=_('Na przykład polecenie: nautilus. Klawisze wybierzesz za chwilę.'), extra_child=g); d.add_response('nie', _('Anuluj')); d.add_response('tak', _('Dalej')); d.set_response_appearance('tak', Adw.ResponseAppearance.SUGGESTED); d.set_response_enabled('tak', False); [e.connect('changed', lambda _e: d.set_response_enabled('tak', bool(a.get_text().strip() and b.get_text().strip()))) for e in (a, b)]
        def odp(_d, o):
            if o != 'tak': return
            ob = wl.get_strv('custom-keybindings'); s = next(q for i in range(999) if (q := f'{klawisze.SK_KAT}mistos{i}/') not in ob); x = Wlasny(s); x.g.set_string('name', a.get_text().strip()); x.g.set_string('command', b.get_text().strip()); wl.set_strv('custom-keybindings', ob + [s]); wlasne(); GLib.timeout_add(250, lambda: klawisze.zlap(p.get_root(), x, wlasne) and False)
        d.connect('response', odp); d.present(p)
    wlasne()

class Mysz(P.Mysz):
    def buduj(self):
        super().buduj(); M, T_ = 'org.gnome.desktop.peripherals.mouse', 'org.gnome.desktop.peripherals.touchpad'; self.s = self.zak['mysz'][1]
        pr = Gtk.Button(label=_('Kliknij tu dwa razy'), css_classes=['pill'], halign=Gtk.Align.CENTER); g = Gtk.GestureClick(propagation_phase=Gtk.PropagationPhase.CAPTURE); g.connect('pressed', lambda _g, n, _x, _y: pr.set_label(_('Podwójne kliknięcie działa') if n >= 2 else _('Kliknij tu dwa razy'))); pr.add_controller(g); self.grupa('', '', karta(pr))
        self.s = self.zak['plytka'][1]
        self.grupa(_('Gesty i klikanie'), '', T(_('Przeciąganie stuknięciem'), _('Stuknij dwa razy i przy drugim przytrzymaj'), T_, 'tap-and-drag', 'input-touchpad-symbolic', 'fiolet'), L(_('Prawy przycisk'), [('fingers', _('Kliknięcie dwoma palcami')), ('areas', _('Prawy dolny róg')), ('default', _('Domyślnie'))], T_, 'click-method', 'input-mouse-symbolic', 'pomarancz'), T(_('Przewijanie dwoma palcami'), '', T_, 'two-finger-scrolling-enabled', 'view-sort-ascending-symbolic', 'zielony'), T(_('Przewijanie przy krawędzi'), '', T_, 'edge-scrolling-enabled', 'format-justify-right-symbolic', 'szary'),
            L(_('Płytka dotykowa'), [('enabled', _('Zawsze włączona')), ('disabled-on-external-mouse', _('Wyłączona, gdy jest mysz')), ('disabled', _('Wyłączona'))], T_, 'send-events', 'input-touchpad-symbolic', 'niebieski'))
        self.grupa(_('Trzy palce'), '', wiersz(_('W górę'), _('Wszystkie okna i pulpity'), ('go-up-symbolic', 'morski')), wiersz(_('W lewo i w prawo'), _('Przełączanie pulpitów'), ('object-flip-horizontal-symbolic', 'morski')))
        self.s = self.zak['mysz'][1]
        self.grupa(_('Środkowy przycisk'), '', T(_('Wklejanie środkowym przyciskiem'), _('Wkleja ostatnio zaznaczony tekst'), IF, 'gtk-enable-primary-paste', 'edit-paste-symbolic', 'pomarancz'), T(_('Lewy i prawy naraz jako środkowy'), '', M, 'middle-click-emulation', 'input-mouse-symbolic', 'roz'))
        self.grupa(_('Wygląd'), '', wiersz(_('Kursor i ikony'), _('Wielkość i styl strzałki'), ('input-mouse-symbolic', 'morski'), lambda: self.get_root().otworz('personalizacja:kursor')), wiersz(_('Klikanie w paski okien'), _('Podwójne kliknięcie i środkowy przycisk'), ('focus-windows-symbolic', 'niebieski'), lambda: self.get_root().otworz('personalizacja:okna')))

class Drukarki(P.Drukarki):
    OPIS = 'Drukarki, kolejka i skanery'
    def buduj(self):
        self.zakladka('druk', _('Drukarki'), 'printer-symbolic'); super().buduj(); self.zakladka('kolejka', _('Kolejka'), 'view-list-symbolic'); self.kolejka(); self.co(4000, self.kolejka); self.zakladka('skan', _('Skanowanie'), 'scanner-symbolic')
        mam = shutil.which('simple-scan'); self.grupa(_('Skaner'), _('Większość skanerów sieciowych i USB działa bez instalowania sterowników.'), wiersz(_('Skanuj dokument'), _('Zapis do PDF albo zdjęcia') if mam else _('Zainstaluj program do skanowania'), ('scanner-symbolic', 'niebieski'), odpal('simple-scan') if mam else odpal('mistos-ustawienia', 'sklep', 'org.gnome.SimpleScan')))
    def pokaz(self, d, dom):
        def rob(f, po): self.pozniej(lambda: self._cups(f), lambda e: (e and blad(self, _('Nie udało się'), e), self.od_nowa(), None if e else self.info(po)))
        ob, self.s = self.s, self.zak['druk'][1]; w = []
        for n, x in d.items():
            e = Adw.ExpanderRow(title=GLib.markup_escape_text(x.get('printer-info') or n), subtitle=GLib.markup_escape_text((_('Domyślna') + ' · ' if n == dom else '') + {3: _('Gotowa'), 4: _('Drukuje'), 5: _('Zatrzymana')}.get(x.get('printer-state'), ''))); e.add_prefix(kafelek('printer-symbolic', 'zielony' if n == dom else 'niebieski'))
            e.add_row(wiersz(_('Model'), x.get('printer-make-and-model') or '–')); a = wiersz(_('Co zrobić')); a.set_title(_('Drukarka')); a.add_suffix(guzik(_('Strona testowa'), lambda n=n: rob(lambda c: c.printTestPage(n), _('Wysłano do drukarki'))))
            if n != dom: a.add_suffix(guzik(_('Ustaw jako domyślną'), lambda n=n: rob(lambda c: c.setDefault(n), _('Zapisano'))))
            a.add_suffix(ikonka('user-trash-symbolic', _('Usuń'), lambda n=n: pytaj(self, _('Usunąć drukarkę „{}”?').format(n), _('W każdej chwili dodasz ją ponownie.'), _('Usuń'), lambda: rob(lambda c: c.deletePrinter(n), _('Usunięto'))))); e.add_row(a); w.append(e)
        self.podmien('druk', _('Twoje drukarki'), w, '' if w else _('Nie znaleziono drukarki. Włącz ją i podłącz kablem albo do tej samej sieci Wi-Fi.')); self.s = ob
    @staticmethod
    def _cups(f):
        try: import cups; f(cups.Connection())
        except Exception as e: return str(e) or 'cups'
    def od_nowa(self):
        def praca():
            import cups; c = cups.Connection(); return c.getPrinters(), c.getDefault()
        self.pozniej(lambda: (lambda: praca())() if shutil.which('lpstat') else ({}, None), lambda w: w and self.pokaz(*w))
    def kolejka(self):
        def daj(): return [l.split(None, 3) for l in wynik('lpstat', '-o').splitlines() if len(l.split()) >= 4] if shutil.which('lpstat') else []
        def pokaz(z):
            if not self.zywy() and self.grupy.get('kol'): return
            ob, self.s = self.s, self.zak['kolejka'][1]; self.podmien('kol', _('Czekają na wydruk'), [dodaj(wiersz(n, f'{GLib.format_size(int(b)) if b.isdigit() else b} · {k}', ('printer-printing-symbolic', 'pomarancz')), ikonka('process-stop-symbolic', _('Anuluj'), lambda n=n: (subprocess.run(['cancel', n]), self.kolejka()))) for n, _u, b, k in z or []], '' if z else _('Kolejka jest pusta.')); self.s = ob
        self.pozniej(daj, pokaz)

class Usb(Panel):
    TYTUL, OPIS, IKONA = 'USB i telefon', 'Pendrive, telefon i podłączone urządzenia', 'mistos-usb'
    def buduj(self):
        H = 'org.gnome.desktop.media-handling'; self.zakladka('usb', _('Podłączone'), 'media-removable-symbolic'); self.podpis = None; self.vm = Gio.VolumeMonitor.get(); self.podmien('nosn', _('Pendrive i dyski zewnętrzne'), []); self.podmien('usb', _('Urządzenia USB'), []); self.odswiez(); self.co(2500, self.odswiez); ids = [self.vm.connect(x, lambda *_a: self.odswiez(True)) for x in ('mount-added', 'mount-removed', 'volume-added', 'volume-removed')]; self.connect('unrealize', lambda _x: [self.vm.disconnect(i) for i in ids] and ids.clear())
        self.grupa('', '', wiersz(_('Menedżer urządzeń'), _('Sterowniki i szczegóły całego sprzętu'), ('computer-symbolic', 'szary'), odpal('mistos-urzadzenia')))
        self.zakladka('opcje', _('Po podłączeniu'), 'preferences-system-symbolic')
        self.grupa(_('Po włożeniu pendrive’a albo dysku'), '', T(_('Podłączaj od razu'), _('Pendrive jest gotowy bez klikania'), H, 'automount', 'drive-removable-media-symbolic', 'niebieski'), T(_('Otwieraj folder'), '', H, 'automount-open', 'folder-open-symbolic', 'zielony'), T(_('Pytaj przed uruchomieniem programu z nośnika'), _('Wyłączone: programy z pendrive’a nigdy nie startują same'), H, 'autorun-never', 'security-high-symbolic', 'czerwony', True))
        osz = os.path.exists('/etc/udev/rules.d/60-mistos-usb.rules'); r = przelacznik(_('Oszczędzaj energię na USB'), _('Nieużywane urządzenia zasypiają. Wyłącz, gdy mysz albo pad reaguje z opóźnieniem'), not osz, lambda a: w_tle([['pkexec', '/usr/lib/mistos/mist-root', 'usb', 'oszczedzaj' if a else 'zawsze']], lambda ok, _l: self.info(_('Zapisano. Podłącz urządzenie jeszcze raz') if ok else _('Nie zmieniono'))), ik=('battery-symbolic', 'pomarancz')); self.grupa(_('Zasilanie'), '', r)
        self.zakladka('telefon', _('Telefon'), 'phone-symbolic', self.telefon)
    def odswiez(self, wymus=False):
        def daj(): import urzadzenia_dane as D; return [(u.nazwa, u.opis, next((w for e, w in u.szczeg if e == _('Szybkość')), ''), u.dzial) for u in D.usb()]
        def pokaz(l):
            l = l or []; no = [(m.get_name(), (m.get_root().get_path() or m.get_root().get_uri()), m) for m in self.vm.get_mounts() if m.can_eject() or m.can_unmount() and not (m.get_root().get_path() or '').startswith(('/boot', '/home'))]; pod = (l, [x[:2] for x in no])
            if pod == self.podpis and not wymus: return
            self.podpis = pod; IK = {'wejscie': 'input-gaming-symbolic', 'kamery': 'camera-web-symbolic', 'dzwiek': 'audio-headphones-symbolic', 'dyski': 'drive-harddisk-usb-symbolic', 'siec': 'network-wireless-symbolic'}; w = []
            for n, s, m in no:
                try: d = shutil.disk_usage(s); op = _('{} wolne z {}').format(GLib.format_size(d.free), GLib.format_size(d.total))
                except OSError: op = ''
                def wysun(m=m):
                    def kon(o, r):
                        try: (o.eject_with_operation_finish if o.can_eject() else o.unmount_with_operation_finish)(r); self.info(_('Możesz już wyjąć'))
                        except GLib.Error as e: blad(self, _('Nie udało się wysunąć'), e.message)
                    (m.eject_with_operation if m.can_eject() else m.unmount_with_operation)(Gio.MountUnmountFlags.NONE, Gio.MountOperation(), None, kon)
                w.append(dodaj(wiersz(n, op, ('drive-removable-media-symbolic', 'zielony')), guzik(_('Otwórz'), odpal('xdg-open', s)), ikonka('media-eject-symbolic', _('Bezpiecznie wysuń'), wysun)))
            self.podmien('nosn', _('Pendrive i dyski zewnętrzne'), w); self.podmien('usb', _('Urządzenia USB'), [wiersz(n, ' · '.join(x for x in (o, sz) if x), (IK.get(dz, 'media-removable-symbolic'), 'niebieski')) for n, o, sz, dz in l], '' if l else _('Nic nie jest podłączone.'))
        self.pozniej(daj, pokaz)
    def telefon(self, _s):
        def pokaz():
            tel = [v for v in self.vm.get_volumes() if (r := v.get_activation_root()) and r.get_uri_scheme() in ('mtp', 'gphoto2', 'afc')]
            def otworz(v): (lambda: v.mount(0, Gtk.MountOperation(parent=self.get_root()), None, lambda o, r: odpal('xdg-open', v.get_activation_root().get_uri())()) if not v.get_mount() else odpal('xdg-open', v.get_activation_root().get_uri())())()
            self.podmien('tel', _('Podłączone kablem'), [dodaj(wiersz(v.get_name(), {'mtp': 'Android', 'afc': 'iPhone'}.get(v.get_activation_root().get_uri_scheme(), _('Aparat')), ('phone-symbolic', 'fiolet')), guzik(_('Otwórz pliki'), lambda v=v: otworz(v), 'suggested-action')) for v in tel], '' if tel else _('Podłącz telefon kablem i wybierz na nim „Przesyłanie plików”.'))
        pokaz(); s = self.s; self.co(2500, lambda: (setattr(self, 's', s), pokaz()))
        LS = 'org.localsend.localsend_app'; mam = any(os.path.isdir(os.path.join(k, 'app', LS)) for k in (os.path.join(GLib.get_user_data_dir(), 'flatpak'), '/var/lib/flatpak'))
        self.grupa(_('Bez kabla'), '', wiersz('LocalSend', _('Wysyłanie plików i zdjęć między telefonem i komputerem przez Wi-Fi. Zainstaluj ją też na telefonie'), ('send-to-symbolic', 'morski'), odpal('flatpak', 'run', LS) if mam else odpal('mistos-ustawienia', 'sklep', LS)), wiersz('Skyfold', _('Twój dysk w chmurze, dostępny też z telefonu'), ('folder-remote-symbolic', 'niebieski'), lambda: self.get_root().otworz('skyfold')), wiersz(_('Internet z telefonu'), _('Włącz w telefonie hotspot albo tethering USB, a potem wybierz sieć'), ('network-cellular-symbolic', 'pomarancz'), lambda: self.get_root().otworz('siec')))

class Czas(Panel):
    TYTUL, OPIS, IKONA = 'Czas i region', 'Zegar, strefa, kalendarz i formaty', 'mistos-czas'
    def buduj(self):
        self.zakladka('zegar', _('Zegar'), 'preferences-system-time-symbolic'); g = Gtk.Label(css_classes=['zegar-duzy'], xalign=0); d = Gtk.Label(css_classes=['dim-label'], xalign=0)
        def tyk(): n = GLib.DateTime.new_now_local(); g.set_label(n.format('%H:%M:%S' if gs(IF, 'clock-format') != '12h' else '%I:%M:%S %p')); d.set_label(n.format('%A, %-d %B %Y') + ' · ' + (n.get_timezone_abbreviation() or ''))
        tyk(); self.co(1000, tyk); self.grupa('', '', karta(g, d, odstep=2)); self.podmien('czas', _('Data i godzina'), [wiersz(_('Sprawdzam…'), '', ('preferences-system-time-symbolic', 'niebieski'))]); self.pozniej(lambda: (wynik('timedatectl', 'show'), wynik('timedatectl', 'list-timezones').split()), lambda w: P.czas(self, w))
        self.grupa(_('Zegar na górnym pasku'), '', T(_('Sekundy'), '', IF, 'clock-show-seconds', 'preferences-system-time-symbolic', 'zolty'), T(_('Dzień tygodnia'), '', IF, 'clock-show-weekday', 'x-office-calendar-symbolic', 'fiolet'), T(_('Data'), '', IF, 'clock-show-date', 'x-office-calendar-symbolic', 'niebieski'))
        self.zakladka('kalendarz', _('Kalendarz'), 'x-office-calendar-symbolic'); self.grupa(_('Kalendarz'), '', L(_('Pierwszy dzień tygodnia'), [('default', _('Jak w regionie')), ('monday', _('Poniedziałek')), ('sunday', _('Niedziela')), ('saturday', _('Sobota'))], 'org.gnome.desktop.calendar', 'week-start-day', 'x-office-calendar-symbolic', 'niebieski'), T(_('Numery tygodni'), '', 'org.gnome.desktop.calendar', 'show-weekdate', 'view-list-ordered-symbolic', 'zielony'))
        self.zakladka('region', _('Formaty'), 'preferences-desktop-locale-symbolic', self.region)
    def region(self, _s):
        from jezyki import JEZYKI
        R = 'org.gnome.system.locale'; ob = (gs(R, 'region') or os.environ.get('LANG') or 'pl_PL').split('.')[0]; moz = [('', _('Jak język systemu'))] + [(j[0] + '.UTF-8', f'{j[1]}  {j[2]}') for j in JEZYKI]
        self.pr = {k: wiersz(t, '', (i, c)) for k, t, i, c in (('d', _('Data'), 'x-office-calendar-symbolic', 'niebieski'), ('g', _('Godzina'), 'preferences-system-time-symbolic', 'zolty'), ('l', _('Liczby'), 'accessories-calculator-symbolic', 'zielony'), ('p', _('Kwoty'), 'x-office-spreadsheet-symbolic', 'pomarancz'))}
        def zmien(v):
            if jest(R, 'region'): U.zapisz(R, 'region', v)
            przyklad(v or os.environ.get('LANG') or 'pl_PL.UTF-8'); self.info(_('Zmiana zadziała po ponownym zalogowaniu'))
        def przyklad(l):
            def daj():
                sk = 'printf "%s\\n" "$(date "+%x")" "$(date "+%X")" "$(printf "%\'.2f" 12345,67 2>/dev/null || printf "%\'.2f" 12345.67)" "$(locale currency_symbol 2>/dev/null)"'
                return subprocess.run(['bash', '-c', sk], capture_output=True, text=True, env={**os.environ, 'LC_ALL': l if '.' in l else l + '.UTF-8'}).stdout.splitlines()
            self.pozniej(daj, lambda w: w and len(w) >= 3 and [self.pr[k].set_subtitle(GLib.markup_escape_text(t)) for k, t in zip('dglp', w[:3] + [(w[2] + ' ' + (w[3] if len(w) > 3 else '')).strip()])])
        ls = lista(_('Region'), moz, next((v for v, _n in moz if v.split('.')[0] == ob and gs(R, 'region')), ''), zmien, ik=('preferences-desktop-locale-symbolic', 'morski')); ls.set_enable_search(True); ls.set_expression(Gtk.PropertyExpression.new(Gtk.StringObject, None, 'string')); self.grupa(_('Formaty'), _('Zapis dat, liczb i kwot. Język programów zmienisz osobno.'), ls); self.grupa(_('Tak to wygląda'), '', *self.pr.values()); przyklad(ob); self.grupa('', '', wiersz(_('Język systemu'), '', ('preferences-desktop-locale-symbolic', 'fiolet'), lambda: self.get_root().otworz('jezyk')))

class Zrzuty(Panel):
    TYTUL, OPIS, IKONA = 'Zrzuty i nagrania', 'Zdjęcia i filmy tego, co jest na ekranie', 'mistos-zrzuty'
    def buduj(self):
        self.zakladka('zrzuty', _('Zrzuty'), 'camera-photo-symbolic'); K = klawisze.Klucz; ob = GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_PICTURES) or GLib.get_home_dir(); fi = GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_VIDEOS) or GLib.get_home_dir()
        self.grupa('', '', T(_('Zapisuj od razu po zaznaczeniu'), _('Bez dodatkowego przycisku'), PU, 'zrzut-od-razu', 'media-floppy-symbolic', 'niebieski'), L(_('Opóźnienie'), [(0, _('Bez')), (3, '3 s'), (5, '5 s'), (10, '10 s')], PU, 'zrzut-opoznienie', 'preferences-system-time-symbolic', 'zolty', _('Czas na przygotowanie okna albo menu')), wiersz(_('Folder ze zrzutami'), os.path.join(ob, _('Zrzuty ekranu')), ('folder-pictures-symbolic', 'zielony'), odpal('xdg-open', ob)))
        self.grupa(_('Skróty'), _('Kliknij klawisz, żeby go zmienić.'), *(klawisze.wiersz_skrotu(_(t), '', K(s, k), kafelek('camera-photo-symbolic' if 'rec' not in k else 'media-record-symbolic', 'roz' if 'rec' not in k else 'czerwony')) for t, s, k in SPIS[2][3] if jest(s, k)))
        self.zakladka('film', _('Nagrywanie'), 'media-record-symbolic')
        self.grupa(_('Obraz'), '', L(_('Płynność'), [(30, _('30 klatek')), (60, _('60 klatek'))], PU, 'nagranie-klatki', 'video-x-generic-symbolic', 'niebieski'), L(_('Jakość'), [('mala', _('Mały plik')), ('srednia', _('Zwykła')), ('duza', _('Wysoka'))], PU, 'nagranie-jakosc', 'starred-symbolic', 'zolty'), T(_('Pokazuj kursor'), '', PU, 'nagranie-kursor', 'input-mouse-symbolic', 'fiolet'), T(_('Odliczanie 3, 2, 1'), '', PU, 'nagranie-odliczanie', 'preferences-system-time-symbolic', 'pomarancz'))
        self.grupa(_('Dźwięk'), '', T(_('Dźwięk z komputera'), _('Gra, muzyka i rozmowy'), PU, 'nagranie-dzwiek', 'audio-speakers-symbolic', 'zielony'), T(_('Mikrofon'), '', PU, 'nagranie-mikrofon', 'audio-input-microphone-symbolic', 'czerwony')); self.grupa('', '', wiersz(_('Folder z nagraniami'), fi, ('folder-videos-symbolic', 'morski'), odpal('xdg-open', fi)))

class Konta(Panel):
    TYTUL, OPIS, IKONA = 'Konta i logowanie', 'Użytkownicy komputera i sposób logowania', 'mistos-konta'
    A = ('system', 'org.freedesktop.Accounts')
    def buduj(self):
        self.zakladka('konta', _('Użytkownicy'), 'system-users-symbolic'); self.podmien('uz', _('Na tym komputerze'), [wiersz(_('Sprawdzam…'), '', ('system-users-symbolic', 'niebieski'))]); self.od_nowa(); self.grupa('', '', wiersz(_('Dodaj użytkownika'), _('Hasło, zdjęcie i uprawnienia, w osobnym oknie'), ('list-add-symbolic', 'zielony'), lambda: gnome('system', 'users')))
        self.zakladka('log', _('Logowanie'), 'dialog-password-symbolic'); self.podmien('log', _('Logowanie'), []); L_ = 'org.gnome.desktop.screensaver'
        self.grupa(_('Po powrocie do komputera'), '', T(_('Pytaj o hasło po wygaszeniu ekranu'), '', L_, 'lock-enabled', 'system-lock-screen-symbolic', 'niebieski'), T(_('Pytaj o hasło po uśpieniu'), '', L_, 'ubuntu-lock-on-suspend', 'weather-clear-night-symbolic', 'fiolet')); self.grupa('', '', wiersz(_('Tło ekranu logowania'), _('W Personalizacji'), ('preferences-desktop-wallpaper-symbolic', 'roz'), lambda: self.get_root().otworz('personalizacja')))
        self.zakladka('sieciowe', _('Internetowe'), 'emblem-shared-symbolic'); self.grupa(_('Konta internetowe'), '', wiersz('MistAccount', _('Profil, osiągnięcia i ustawienia w chmurze'), ('avatar-default-symbolic', 'morski'), lambda: self.get_root().otworz('konto')), wiersz('Google, Microsoft', _('Kalendarz, poczta i pliki'), ('emblem-shared-symbolic', 'roz'), lambda: gnome('online-accounts')))
    def od_nowa(self):
        def daj():
            N = self.A[1]; w = []
            for s in wywolaj('system', N, '/org/freedesktop/Accounts', N, 'ListCachedUsers')[0]: w.append((s, wywolaj('system', N, s, 'org.freedesktop.DBus.Properties', 'GetAll', GLib.Variant('(s)', (N + '.User',)))[0]))
            return w
        def pokaz(l):
            if l is None: self.podmien('uz', _('Na tym komputerze'), [wiersz(GLib.get_user_name(), _('To Ty'), ('avatar-default-symbolic', 'niebieski'))]); return
            ja = os.getuid(); w = []
            for s, u in sorted(l, key=lambda x: x[1].get('Uid') != ja):
                n = u.get('RealName') or u.get('UserName'); r = Adw.ActionRow(title=GLib.markup_escape_text(n), subtitle=GLib.markup_escape_text((_('To Ty') + ' · ' if u.get('Uid') == ja else '') + (_('Administrator') if u.get('AccountType') else _('Zwykłe konto')))); a = Adw.Avatar(size=40, text=n, show_initials=True, margin_top=8, margin_bottom=8); ic = u.get('IconFile')
                try: ic and os.path.exists(ic) and a.set_custom_image(Gdk.Texture.new_from_filename(ic))
                except GLib.Error: pass
                r.add_prefix(a); u.get('Uid') == ja and r.add_suffix(guzik(_('Zmień hasło lub zdjęcie'), lambda: gnome('system', 'users'))); w.append(r)
                if u.get('Uid') == ja:
                    def auto(v, s=s):
                        def praca():
                            try: wywolaj('system', self.A[1], s, self.A[1] + '.User', 'SetAutomaticLogin', GLib.Variant('(b)', (v,)), limit=120000)
                            except GLib.Error as e: return e.message
                        self.pozniej(praca, lambda e: self.info(_('Nie zmieniono') if e else _('Zapisano')))
                    ob, self.s = self.s, self.zak['log'][1]; self.podmien('log', _('Po włączeniu komputera'), [przelacznik(_('Loguj bez hasła'), _('Każdy, kto włączy komputer, zobaczy Twój pulpit'), u.get('AutomaticLogin'), auto, ik=('changes-allow-symbolic', 'pomarancz'))]); self.s = ob
            ob, self.s = self.s, self.zak['konta'][1]; self.podmien('uz', _('Na tym komputerze'), w); self.s = ob
        self.pozniej(daj, pokaz)

class Prywatnosc(P.Prywatnosc):
    def buduj(self):
        super().buduj(); self.s = self.zak['blokada'][1]
        self.grupa('', '', T(_('Blokuj po uśpieniu'), _('Na przykład po zamknięciu laptopa'), 'org.gnome.desktop.screensaver', 'ubuntu-lock-on-suspend', 'weather-clear-night-symbolic', 'fiolet'), T(_('Pokazuj powiadomienia na blokadzie'), '', 'org.gnome.desktop.notifications', 'show-in-lock-screen', 'preferences-system-notifications-symbolic', 'zolty'), wiersz(_('Zablokuj teraz'), 'Windows + L', ('system-lock-screen-symbolic', 'czerwony'), odpal('loginctl', 'lock-session')))
        self.s = self.zak['historia'][1]; R = 'org.gnome.desktop.privacy'
        self.grupa(_('Jak długo'), '', L(_('Pamiętaj ostatnie pliki przez'), [(1, _('1 dzień')), (7, _('7 dni')), (30, _('30 dni')), (-1, _('Zawsze'))], R, 'recent-files-max-age', 'document-open-recent-symbolic', 'niebieski'), L(_('Opróżniaj kosz z plików starszych niż'), [(1, _('1 dzień')), (7, _('7 dni')), (14, _('14 dni')), (30, _('30 dni'))], R, 'old-files-age', 'user-trash-symbolic', 'szary') if jest(R, 'old-files-age') else None, T(_('Zapamiętuj używane programy'), _('Dzięki temu Start podpowiada najczęstsze'), R, 'remember-app-usage', 'view-app-grid-symbolic', 'morski'))
        self.grupa(_('Wysyłanie danych'), _('MistOS sam nie wysyła żadnych danych o tym, co robisz.'), T(_('Zgłaszaj awarie programów'), _('Raporty trafiają do Ubuntu, nie do MistOS'), R, 'report-technical-problems', 'dialog-warning-symbolic', 'pomarancz'))

class Ulatwienia(P.Ulatwienia):
    LU = 'org.gnome.desktop.a11y.magnifier'; FILTRY = {'brak': (1.0, False, 0.0, 0.0), 'szary': (0.0, False, 0.0, 0.0), 'odwroc': (1.0, True, 0.0, 0.0), 'szary-odwroc': (0.0, True, 0.0, 0.0), 'kontrast': (1.0, False, .35, 0.0), 'ciemniej': (1.0, False, 0.0, -.3)}
    def buduj(self):
        super().buduj(); A, K, D, Z = 'org.gnome.desktop.a11y.applications', 'org.gnome.desktop.a11y.keyboard', 'org.gnome.desktop.a11y.mouse', self.LU; self.s = self.zak['wzrok'][1]
        def filtr(n):
            s, o, k, j = self.FILTRY[n]; U.zapisz(Z, 'color-saturation', s); U.zapisz(Z, 'invert-lightness', o); [(U.zapisz(Z, f'contrast-{b}', k), U.zapisz(Z, f'brightness-{b}', j)) for b in ('red', 'green', 'blue')]
            if n != 'brak' and not gs(A, 'screen-magnifier-enabled'): U.zapisz(Z, 'mag-factor', 1.0); U.zapisz(A, 'screen-magnifier-enabled', True)
            elif n == 'brak' and gs(Z, 'mag-factor') == 1.0: U.zapisz(A, 'screen-magnifier-enabled', False); U.zapisz(Z, 'mag-factor', 2.0)
        ob = next((n for n, f in self.FILTRY.items() if gs(A, 'screen-magnifier-enabled') and (gs(Z, 'color-saturation'), gs(Z, 'invert-lightness'), gs(Z, 'contrast-red'), gs(Z, 'brightness-red')) == f), 'brak')
        self.grupa(_('Filtr kolorów'), '', lista(_('Filtr'), [('brak', _('Brak')), ('szary', _('Odcienie szarości')), ('odwroc', _('Odwrócona jasność')), ('szary-odwroc', _('Szarości, odwrócone')), ('kontrast', _('Mocniejsze kolory')), ('ciemniej', _('Ciemniejszy obraz'))], ob, filtr, ik=('preferences-color-symbolic', 'fiolet')))
        self.grupa(_('Lupa'), '', suwak(_('Powiększenie'), '', 1, 8, .5, gs(Z, 'mag-factor') or 2, pisz(Z, 'mag-factor'), (2,), lambda v: f'{v:g}×'.replace('.', ','), ik=('zoom-in-symbolic', 'zielony')), L(_('Obszar lupy'), [('full-screen', _('Cały ekran')), ('top-half', _('Górna połowa')), ('bottom-half', _('Dolna połowa')), ('left-half', _('Lewa połowa')), ('right-half', _('Prawa połowa'))], Z, 'screen-position', 'view-fullscreen-symbolic', 'niebieski'), L(_('Podążanie za kursorem'), [('proportional', _('Płynnie')), ('centered', _('Kursor zawsze na środku')), ('push', _('Dopiero przy krawędzi'))], Z, 'mouse-tracking', 'input-mouse-symbolic', 'morski'), T(_('Krzyżyk na kursorze'), '', Z, 'show-cross-hairs', 'list-add-symbolic', 'czerwony'))
        self.grupa(_('Kursor i okna'), '', L(_('Rozmiar kursora'), [(24, _('Zwykły')), (32, _('Większy')), (48, _('Duży')), (64, _('Bardzo duży')), (96, _('Ogromny'))], IF, 'cursor-size', 'input-mouse-symbolic', 'niebieski'), T(_('Pokaż kursor po naciśnięciu Ctrl'), '', IF, 'locate-pointer', 'find-location-symbolic', 'pomarancz'), T(_('Znaki na przełącznikach'), _('Kreska i kółko oprócz koloru'), 'org.gnome.desktop.a11y.interface', 'show-status-shapes', 'object-select-symbolic', 'zielony'), T(_('Zawsze widoczne paski przewijania'), '', IF, 'overlay-scrolling', 'view-more-symbolic', 'szary', True), T(_('Ikona ułatwień na górnym pasku'), '', 'org.gnome.desktop.a11y', 'always-show-universal-access-status', 'preferences-desktop-accessibility-symbolic', 'niebieski'))
        self.s = self.zak['sluch'][1]; mono = 'node.features.audio.mono'
        def dzw(t): self.podmien('mono', _('Dźwięk'), [przelacznik(_('Dźwięk mono'), _('Oba głośniki albo słuchawki grają to samo'), 'true' in (t or '').lower().split('value')[-1][:20], lambda a: subprocess.Popen(['wpctl', 'settings', '--save', mono, 'true' if a else 'false']), ik=('audio-headphones-symbolic', 'niebieski'))] if t else [])
        s = self.s; self.pozniej(lambda: wynik('wpctl', 'settings', mono), lambda t: (setattr(self, 's', s), dzw(t)))
        self.s = self.zak['pisanie'][1]
        self.grupa(_('Klawiatura'), '', S(_('Czas trzymania klawisza'), _('Dla powolnych klawiszy'), 100, 1000, 50, K, 'slowkeys-delay', MS, 'preferences-system-time-symbolic', 'zolty'), T(_('Pomijaj podwójne naciśnięcia'), _('Drugie naciśnięcie zaraz po pierwszym się nie liczy'), K, 'bouncekeys-enable', 'input-keyboard-symbolic', 'fiolet'), S(_('Przerwa między naciśnięciami'), '', 50, 900, 50, K, 'bouncekeys-delay', MS, 'preferences-system-time-symbolic', 'szary'), T(_('Dźwięk Caps Lock i Num Lock'), '', K, 'togglekeys-enable', 'audio-speakers-symbolic', 'zielony'))
        self.grupa(_('Klikanie'), '', T(_('Klikanie przez zatrzymanie kursora'), _('Bez naciskania przycisku'), D, 'dwell-click-enabled', 'input-mouse-symbolic', 'niebieski'), suwak(_('Czas do kliknięcia'), '', .2, 3, .1, gs(D, 'dwell-time') or 1.2, pisz(D, 'dwell-time'), (), lambda v: f'{v:.1f} s'.replace('.', ','), ik=('preferences-system-time-symbolic', 'zolty')) if jest(D, 'dwell-time') else None, T(_('Prawy przycisk przez przytrzymanie lewego'), '', D, 'secondary-click-enabled', 'input-mouse-symbolic', 'pomarancz'))

class Bluetooth(P.Bluetooth):
    OPIS = 'Słuchawki, pady, telefony i myszy'
    def buduj(self):
        super().buduj(); self.ad = None; w = self.wid = przelacznik(_('Widoczny dla innych urządzeń'), _('Potrzebne, gdy łączysz się z telefonu albo innego komputera'), False, self.widoczny, ik=('view-reveal-symbolic', 'morski')); w.set_sensitive(False)
        self.grupa(_('Więcej'), '', w, wiersz(_('Wyślij plik'), _('Na telefon albo inny komputer'), ('document-send-symbolic', 'niebieski'), odpal('bluetooth-sendto')) if shutil.which('bluetooth-sendto') else None, wiersz(_('Dźwięk słuchawek'), _('Wybór słuchawek i mikrofonu'), ('audio-headphones-symbolic', 'fiolet'), lambda: self.get_root().otworz('dzwiek')))
    def widoczny(self, a):
        if self.ad and a != self.jest_wid: self.jest_wid = a; self.pozniej(lambda: wywolaj('system', 'org.bluez', self.ad, 'org.freedesktop.DBus.Properties', 'Set', GLib.Variant('(ssv)', ('org.bluez.Adapter1', 'Discoverable', GLib.Variant('b', a)))), lambda _w: None)
    jest_wid = False
    def pokaz(self, ob):
        super().pokaz(ob)
        if not hasattr(self, 'wid'): return
        s, a = next(((s, o['org.bluez.Adapter1']) for s, o in (ob or {}).items() if 'org.bluez.Adapter1' in o), (None, {})); self.ad = s; self.wid.set_sensitive(bool(s) and bool(a.get('Powered'))); self.jest_wid = bool(a.get('Discoverable')); self.wid.set_active(self.jest_wid)

class Ekran(P.Ekran):
    def buduj(self):
        super().buduj(); N = 'org.gnome.settings-daemon.plugins.color'; self.s = self.zak['kolory'][1]; g = lambda t, k, i: lista(t, [(h / 2, f'{h // 2:02}:{h % 2 * 30:02}') for h in range(48)], round((gs(N, k) or 0) * 2) / 2, pisz(N, k), ik=(i, 'zolty'))
        a, b = g(_('Od'), 'night-light-schedule-from', 'weather-clear-night-symbolic'), g(_('Do'), 'night-light-schedule-to', 'weather-clear-symbolic'); pokaz = lambda auto: [x.set_visible(not auto) for x in (a, b)]; pokaz(gs(N, 'night-light-schedule-automatic'))
        self.grupa(_('Kiedy'), '', lista(_('Godziny'), [(True, _('Od zachodu do wschodu słońca')), (False, _('Wybrane godziny'))], gs(N, 'night-light-schedule-automatic'), lambda v: (U.zapisz(N, 'night-light-schedule-automatic', v), pokaz(v)), ik=('preferences-system-time-symbolic', 'niebieski')), a, b)
        self.s = self.zak['wygaszanie'][1]; E = 'org.gnome.settings-daemon.plugins.power'; self.grupa(_('Jasność'), '', T(_('Przyciemniaj, gdy nieużywany'), '', E, 'idle-dim', 'display-brightness-symbolic', 'zolty'), T(_('Dopasowuj jasność do otoczenia'), _('Tylko z czujnikiem światła'), E, 'ambient-enabled', 'weather-clear-symbolic', 'pomarancz')); self.grupa('', '', wiersz(_('Wielkość tekstu'), _('W Ułatwieniach dostępu'), ('format-text-bold-symbolic', 'niebieski'), lambda: self.get_root().otworz('ulatwienia')))

class Dzwiek(P.Dzwiek):
    def buduj(self):
        super().buduj(); st = self.s; self.zakladka('programy', _('Programy'), 'view-app-grid-symbolic'); self.pp = None; self.programy(); self.co(2500, self.programy); self.s = st; Z = 'org.gnome.desktop.sound'
        self.grupa('', '', T(_('Dźwięki klikania'), _('Przyciski i pola'), Z, 'input-feedback-sounds', 'input-mouse-symbolic', 'szary'), dodaj(wiersz(_('Sprawdź głośniki'), _('Lewy, a potem prawy'), ('audio-speakers-symbolic', 'zielony')), guzik(_('Odtwórz'), self.sprawdz)))
    def sprawdz(self): subprocess.Popen(['sh', '-c', 'cd /usr/share/sounds; for f in $(find . -iname "*front-left.*" | head -1) $(find . -iname "*front-right.*" | head -1); do pw-play "$f"; done'])
    def programy(self):
        def daj(): return [(x['index'], (p := x.get('properties', {})).get('application.name') or p.get('media.name') or '?', p.get('application.icon_name') or p.get('application.id') or p.get('application.process.binary') or '', max((int(re.sub(r'\D', '', k.get('value_percent', '0')) or 0) for k in (x.get('volume') or {}).values()), default=0), x.get('mute')) for x in json.loads(wynik('pactl', '-f', 'json', 'list', 'sink-inputs') or '[]')]
        def pokaz(l):
            l = l or []; pod = [x[:2] + x[4:] for x in l]
            if pod == self.pp: return
            self.pp = pod; w = []; ob, self.s = self.s, self.zak['programy'][1]
            for i, n, ik, gl, cicho in l: s = suwak(GLib.markup_escape_text(n), '', 0, 100, 1, gl, lambda v, i=i: subprocess.Popen(['pactl', 'set-sink-input-volume', str(i), f'{int(v)}%']), (), PROC); s.add_prefix(Gtk.Image(icon_name=ik if Gtk.IconTheme.get_for_display(self.get_display()).has_icon(ik) else 'application-x-executable', pixel_size=30)); c = Gtk.ToggleButton(icon_name='audio-volume-muted-symbolic', active=bool(cicho), tooltip_text=_('Wycisz'), valign=Gtk.Align.CENTER, css_classes=['flat']); c.connect('toggled', lambda c, i=i: subprocess.Popen(['pactl', 'set-sink-input-mute', str(i), '1' if c.get_active() else '0'])); s.add_suffix(c); w.append(s)
            self.podmien('prog', _('Głośność programów'), w, '' if w else _('Teraz nic nie gra. Uruchom muzykę albo grę, a pojawi się tutaj.')); self.s = ob
        self.pozniej(daj, pokaz)

class Zasilanie(P.Zasilanie):
    def buduj(self):
        super().buduj(); E, S_ = 'org.gnome.settings-daemon.plugins.power', 'org.gnome.desktop.session'; self.s = self.zak['tryb'][1]
        if self.jest_bat: self.grupa(_('Oszczędzanie'), '', T(_('Oszczędzaj, gdy bateria jest słaba'), _('Włącza się poniżej 20%'), E, 'power-saver-profile-on-low-battery', 'power-profile-power-saver-symbolic', 'zielony')); self.podmien('prog', _('Dbanie o baterię'), []); self.podmien('zdrowie', _('Stan baterii'), []); self.pozniej(self.szczegoly, self.pokaz_szczegoly)
        self.zakladka('rady', _('Zalecenia'), 'emblem-ok-symbolic', self.rady)
    @staticmethod
    def szczegoly():
        b = next((s for s in wywolaj('system', 'org.freedesktop.UPower', '/org/freedesktop/UPower', 'org.freedesktop.UPower', 'EnumerateDevices')[0] if '/battery_BAT' in s), None); N = 'org.freedesktop.UPower.Device'
        if not b: return None
        p = wywolaj('system', 'org.freedesktop.UPower', b, 'org.freedesktop.DBus.Properties', 'GetAll', GLib.Variant('(s)', (N,)))[0]
        try: h = wywolaj('system', 'org.freedesktop.UPower', b, N, 'GetHistory', GLib.Variant('(suu)', ('charge', 86400, 200)))[0]
        except GLib.Error: h = []
        return b, p, sorted((t, v) for t, v, s in h if s)
    def pokaz_szczegoly(self, w):
        if not w: return
        s, p, h = w; ob, self.s = self.s, self.zak['tryb'][1]; r = []
        if len(h) > 3:
            def rys(c, sz, wy, k, a):
                t0, t1 = h[0][0], max(h[-1][0], h[0][0] + 1); xy = [((t - t0) / (t1 - t0) * sz, 4 + (wy - 8) * (1 - v / 100)) for t, v in h]
                c.set_source_rgba(k.red, k.green, k.blue, .09); [(c.move_to(0, y), c.line_to(sz, y), c.stroke()) for y in (4.5, wy / 2, wy - 4.5)]; c.move_to(xy[0][0], wy); [c.line_to(*q) for q in xy]; c.line_to(xy[-1][0], wy); c.close_path(); c.set_source_rgba(a.red, a.green, a.blue, .16); c.fill(); c.move_to(*xy[0]); [c.line_to(*q) for q in xy[1:]]; c.set_source_rgba(a.red, a.green, a.blue, 1); c.set_line_width(2); c.set_line_join(cairo.LINE_JOIN_ROUND); c.stroke()
            r.append(karta(Gtk.Label(label=_('Ostatnie 24 godziny'), xalign=0, css_classes=['heading']), Plotno(110, rys)))
        if p.get('Capacity'): r.append(wiersz(_('Kondycja'), _('{}% pojemności nowej baterii').format(int(p['Capacity'])), ('battery-symbolic', 'zielony' if p['Capacity'] > 75 else 'pomarancz')))
        if p.get('ChargeCycles', -1) > 0: r.append(wiersz(_('Pełne ładowania'), str(p['ChargeCycles']), ('view-refresh-symbolic', 'niebieski')))
        if p.get('EnergyRate'): r.append(wiersz(_('Pobór mocy teraz'), f"{p['EnergyRate']:.1f} W".replace('.', ','), ('power-profile-performance-symbolic', 'czerwony')))
        self.podmien('zdrowie', _('Stan baterii'), r)
        if p.get('ChargeThresholdSupported'): self.podmien('prog', _('Dbanie o baterię'), [przelacznik(_('Ładuj najwyżej do {}%').format(p.get('ChargeEndThreshold') or 80), _('Bateria w laptopie stojącym przy gniazdku starzeje się wtedy dużo wolniej'), p.get('ChargeThresholdEnabled'), lambda a: self.pozniej(lambda: wywolaj('system', 'org.freedesktop.UPower', s, 'org.freedesktop.UPower.Device', 'EnableChargeThreshold', GLib.Variant('(b)', (a,))), lambda _w: None), ik=('battery-symbolic', 'zielony'))])
        self.s = ob
    def rady(self, s):
        E, S_ = 'org.gnome.settings-daemon.plugins.power', 'org.gnome.desktop.session'; RADY = [(_('Wygaszaj ekran po 5 minutach'), _('Ekran zużywa najwięcej prądu'), 'video-display-symbolic', lambda: 0 < (gs(S_, 'idle-delay') or 0) <= 300, lambda: U.zapisz(S_, 'idle-delay', 300)), (_('Usypiaj po 30 minutach bez użycia'), '', 'weather-clear-night-symbolic', lambda: gs(E, 'sleep-inactive-ac-type') == 'suspend' and 0 < (gs(E, 'sleep-inactive-ac-timeout') or 0) <= 1800, lambda: (U.zapisz(E, 'sleep-inactive-ac-type', 'suspend'), U.zapisz(E, 'sleep-inactive-ac-timeout', 1800))), (_('Przyciemniaj nieużywany ekran'), '', 'display-brightness-symbolic', lambda: bool(gs(E, 'idle-dim')), lambda: U.zapisz(E, 'idle-dim', True)), (_('Zatrzymaj ruchomą tapetę'), _('Animacja pracuje cały czas, gdy widać pulpit'), 'preferences-desktop-wallpaper-symbolic', lambda: gs(PU, 'animowane-tlo') == 'brak', lambda: U.zapisz(PU, 'animowane-tlo', 'brak')), (_('Ciemny wygląd'), _('Oszczędza prąd na ekranach OLED'), 'weather-clear-night-symbolic', U.ciemny, lambda: U.zapisz(IF, 'color-scheme', 'prefer-dark'))]
        def rysuj():
            ob, self.s = self.s, s; w = []; ok = 0
            for t, o, i, jest_, zrob in RADY:
                d = jest_(); ok += d; r = wiersz(t, o, (i, 'zielony' if d else 'szary')); r.add_suffix(Gtk.Image(icon_name='object-select-symbolic', margin_end=8, css_classes=['success']) if d else guzik(_('Zastosuj'), lambda z=zrob: (z(), GLib.timeout_add(150, lambda: rysuj() and False)))); w.append(r)
            self.podmien('rady', _('Zalecenia dotyczące energii'), w, _('Zastosowano {} z {}.').format(ok, len(RADY))); self.s = ob
        rysuj()

class Siec(P.Siec):
    OPIS = 'Połączenie, użycie danych, VPN i hotspot'
    def buduj(self):
        super().buduj()
        if not hasattr(self, 'k'): return
        g = self.zak['wiecej'][1]; self.s = g; R = ('sesja', 'org.gnome.SettingsDaemon.Rfkill', '/org/gnome/SettingsDaemon/Rfkill', 'org.freedesktop.DBus.Properties'); PX = 'org.gnome.system.proxy'
        sam = przelacznik(_('Tryb samolotowy'), _('Wyłącza Wi-Fi i Bluetooth'), False, lambda a: getattr(sam, 'gotowy', False) and self.pozniej(lambda: wywolaj(*R, 'Set', GLib.Variant('(ssv)', (R[1], 'AirplaneMode', GLib.Variant('b', a)))), lambda _w: None), ik=('airplane-mode-symbolic', 'pomarancz')); self.pozniej(lambda: wywolaj(*R, 'Get', GLib.Variant('(ss)', (R[1], 'AirplaneMode')))[0], lambda w: (sam.set_active(bool(w)), setattr(sam, 'gotowy', True)))
        akt = next((a for a in self.k.get_active_connections() if a.get_connection_type() in ('802-3-ethernet', '802-11-wireless')), None); n = akt.get_id() if akt else None; ob = wynik('nmcli', '-g', 'connection.metered', 'connection', 'show', n).strip() if n else ''
        tar = przelacznik(_('Połączenie taryfowe'), _('Aktualizacje i Skyfold nie pobierają wtedy dużych plików same'), ob == 'yes', lambda a: w_tle([['nmcli', 'connection', 'modify', n, 'connection.metered', 'yes' if a else 'unknown']], lambda ok, _l: self.info(_('Zapisano') if ok else _('Nie zmieniono'))), ik=('network-cellular-symbolic', 'czerwony')) if n else None
        self.grupa(_('Połączenie'), '', sam, tar, wiersz(_('Zresetuj sieć'), _('Usuwa zapisane sieci i hasła do nich'), ('edit-undo-symbolic', 'szary'), self.reset)); tr = gs(PX, 'mode'); h = PX + '.http'
        rz = [pole(_('Adres serwera'), gs(h, 'host'), lambda t: [U.zapisz(f'{PX}.{x}', 'host', t) for x in ('http', 'https')], ('network-server-symbolic', 'niebieski')), pole(_('Port'), gs(h, 'port'), lambda t: t.isdigit() and [U.zapisz(f'{PX}.{x}', 'port', int(t)) for x in ('http', 'https')], ('network-wired-symbolic', 'szary'), True)]; au = pole(_('Adres konfiguracji'), gs(PX, 'autoconfig-url'), pisz(PX, 'autoconfig-url'), ('network-server-symbolic', 'niebieski')); pk = lambda m: ([x.set_visible(m == 'manual') for x in rz], au.set_visible(m == 'auto')); pk(tr)
        self.grupa(_('Serwer proxy'), '', lista('Proxy', [('none', _('Wyłączone')), ('manual', _('Własny serwer')), ('auto', _('Automatyczne'))], tr, lambda m: (U.zapisz(PX, 'mode', m), pk(m)), ik=('network-server-symbolic', 'fiolet')), *rz, au)
        self.zakladka('dane', _('Dane'), 'network-transmit-receive-symbolic', self.dane); self.zakladka('vpn', 'VPN', 'network-vpn-symbolic', self.vpn); self.zakladka('hotspot', 'Hotspot', 'network-wireless-hotspot-symbolic', self.hotspot)
    def reset(self): pytaj(self, _('Zresetować sieć?'), _('Zapisane sieci Wi-Fi i ich hasła znikną. Połączysz się z nimi ponownie, wpisując hasło.'), _('Zresetuj'), lambda: ([c.delete_async(None, lambda *_a: None) for c in self.k.get_connections() if c.get_connection_type() == '802-11-wireless'], self.info(_('Gotowe'))))
    def dane(self, s):
        plik = os.path.join(GLib.get_user_data_dir(), 'mistos', 'uzycie-sieci.json'); lb = {k: wiersz(t, '', (i, c)) for k, t, i, c in (('dzis', _('Dzisiaj'), 'x-office-calendar-symbolic', 'niebieski'), ('mies', _('Ostatnie 30 dni'), 'x-office-calendar-symbolic', 'fiolet'), ('start', _('Od włączenia komputera'), 'system-shutdown-symbolic', 'szary'))}; dni = []; F = GLib.format_size
        def rys(c, sz, wy, k, a):
            mx = max((sum(v) for _d, v in dni), default=0) or 1; kr = sz / 30
            for i, (_d, v) in enumerate(dni):
                h = max(2, (wy - 6) * sum(v) / mx); x = i * kr + 1.5; c.set_source_rgba(a.red, a.green, a.blue, 1 if i == 29 else .55) if sum(v) else c.set_source_rgba(k.red, k.green, k.blue, .12); r = min(3, h / 2); y = wy - h; b = kr - 3; c.new_sub_path(); c.arc(x + b - r, y + r, r, -1.571, 0); c.line_to(x + b, wy); c.line_to(x, wy); c.arc(x + r, y + r, r, 3.142, 4.712); c.close_path(); c.fill()
        pl = Plotno(110, rys)
        def licz():
            try: d = json.load(open(plik, encoding='utf-8'))
            except (OSError, ValueError): d = {}
            n = GLib.DateTime.new_now_local(); dni[:] = [(x, d.get(x, [0, 0])) for x in (n.add_days(i - 29).format('%Y-%m-%d') for i in range(30))]; t = lambda v: _('Pobrano {} · Wysłano {}').format(F(int(v[0])), F(int(v[1]))); lb['dzis'].set_subtitle(t(dni[-1][1])); lb['mies'].set_subtitle(t([sum(v[i] for _d, v in dni) for i in (0, 1)])); r = [0, 0]
            for l in open('/proc/net/dev', encoding='ascii').read().splitlines()[2:]:
                i, x = l.split(':'); x = x.split()
                if i.strip() != 'lo' and os.path.exists(f'/sys/class/net/{i.strip()}/device'): r[0] += int(x[0]); r[1] += int(x[8])
            lb['start'].set_subtitle(t(r)); pl.queue_draw()
        licz(); self.co(5000, licz); self.grupa(_('Użycie danych'), '', karta(pl), *lb.values())
    def vpn(self, s):
        def pokaz():
            ob, self.s = self.s, s; w = []; akt = {a.get_uuid() for a in self.k.get_active_connections()}
            for c in self.k.get_connections():
                if c.get_connection_type() not in ('vpn', 'wireguard'): continue
                u = c.get_uuid(); r = przelacznik(GLib.markup_escape_text(c.get_id()), 'WireGuard' if c.get_connection_type() == 'wireguard' else 'VPN', u in akt, lambda a, u=u: w_tle([['nmcli', 'connection', 'up' if a else 'down', u]], lambda ok, l: ok or blad(self, _('Nie udało się połączyć'), l)), ik=('network-vpn-symbolic', 'zielony' if u in akt else 'szary')); r.add_suffix(ikonka('user-trash-symbolic', _('Usuń'), lambda c=c: pytaj(self, _('Usunąć „{}”?').format(c.get_id()), '', _('Usuń'), lambda: (c.delete_async(None, lambda *_a: None), GLib.timeout_add(500, lambda: pokaz() and False))))); w.append(r)
            self.podmien('vpn', 'VPN', w, '' if w else _('VPN szyfruje połączenie i pozwala wejść do sieci firmy albo szkoły.')); self.s = ob
        def wczytaj():
            from wspolne import Wybor
            f = Wybor(title=_('Wybierz plik WireGuard (.conf) albo OpenVPN (.ovpn)'))
            def kon(d, r):
                try: p = d.open_finish(r).get_path()
                except GLib.Error: return
                w_tle([['nmcli', 'connection', 'import', 'type', 'openvpn' if p.endswith('.ovpn') else 'wireguard', 'file', p]], lambda ok, l: (pokaz(), self.info(_('Dodano')) if ok else blad(self, _('Nie udało się dodać'), l)))
            f.open(self.get_root(), None, kon)
        pokaz(); self.grupa('', '', wiersz(_('Dodaj z pliku'), _('Plik od dostawcy VPN: .conf albo .ovpn'), ('document-open-symbolic', 'niebieski'), wczytaj), wiersz(_('Dodaj ręcznie'), _('W osobnym oknie'), ('list-add-symbolic', 'zielony'), lambda: gnome('network')))
    def hotspot(self, s):
        wifi = [d for d in self.k.get_devices() if d.get_device_type() == self.NM.DeviceType.WIFI]
        if not wifi: self.grupa('Hotspot', _('Do udostępniania internetu potrzebna jest karta Wi-Fi.')); return
        plik = os.path.join(GLib.get_user_config_dir(), 'mistos', 'hotspot.json')
        try: st = json.load(open(plik, encoding='utf-8'))
        except (OSError, ValueError): import secrets; st = {'nazwa': 'MistOS', 'haslo': ''.join(secrets.choice('abcdefghjkmnpqrstuvwxyz23456789') for _i in range(10))}
        def zap(k): return lambda t: (st.__setitem__(k, t), os.makedirs(os.path.dirname(plik), exist_ok=True), open(os.open(plik, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), 'w', encoding='utf-8').write(json.dumps(st)))
        zap('nazwa')(st['nazwa']); wl = any(a.get_id() == 'MistOS Hotspot' for a in self.k.get_active_connections())
        def przel(a):
            if a and len(st['haslo']) < 8: self.info(_('Hasło musi mieć co najmniej 8 znaków')); r.set_active(False); return
            w_tle([['nmcli', 'device', 'wifi', 'hotspot', 'con-name', 'MistOS Hotspot', 'ssid', st['nazwa'], 'password', st['haslo']]] if a else [['nmcli', 'connection', 'down', 'MistOS Hotspot']], lambda ok, l: ok or not a or (r.set_active(False), blad(self, _('Nie udało się włączyć hotspotu'), l)))
        r = przelacznik('Hotspot', _('Udostępnia internet telefonom i innym komputerom. Połączenie z siecią Wi-Fi zostanie na ten czas przerwane'), wl, przel, ik=('network-wireless-hotspot-symbolic', 'zielony')); self.grupa('', '', r); self.grupa(_('Sieć hotspotu'), '', pole(_('Nazwa'), st['nazwa'], zap('nazwa'), ('network-wireless-symbolic', 'niebieski')), pole(_('Hasło'), st['haslo'], zap('haslo'), ('dialog-password-symbolic', 'zolty')))

class Ai(Panel):
    TYTUL, OPIS, IKONA = 'MistAI', 'Modele, szybkość i rozmowy', 'mistos-ai'
    def buduj(self):
        import silnik_ai as A; self.A = A; self.zakladka('modele', _('Modele'), 'mistos-ai-symbolic'); self.modele()
        self.grupa('', '', wiersz(_('Otwórz MistAI'), 'Windows + I', ('mistos-ai-symbolic', 'fiolet'), odpal('mistos-ai')))
        self.zakladka('praca', _('Szybkość'), 'power-profile-performance-symbolic')
        self.grupa(_('Szybkość'), _('Odpowiedzi liczy Twój komputer, bez internetu. Karta graficzna robi to wiele razy szybciej niż procesor.'), L(_('Moc'), [('oszczednie', _('Oszczędnie')), ('zwykle', _('Zwykle')), ('pelna', _('Cała moc'))], PU, 'ai-moc', 'power-profile-performance-symbolic', 'pomarancz', _('Przy całej mocy inne programy mogą zwolnić')), T(_('Przygotuj po zalogowaniu'), _('Pierwsza odpowiedź przyjdzie szybciej. Wczytuje się dopiero, gdy komputer nic nie robi'), PU, 'ai-start', 'media-playback-start-symbolic', 'zielony'), wiersz(_('Liczy na'), _('Karcie graficznej') if A.ma_karte() else _('Procesorze'), ('media-flash-symbolic', 'szary')))
        self.zakladka('rozmowy', _('Rozmowy'), 'user-available-symbolic'); kat = os.path.join(GLib.get_user_data_dir(), 'mistos', 'rozmowy-ai'); self.grupa(_('Prywatność'), _('Rozmowy zostają na tym komputerze i nikt poza Tobą ich nie widzi.'), T(_('Zapamiętuj rozmowy'), '', PU, 'ai-historia', 'document-open-recent-symbolic', 'niebieski'), T(_('Podpowiadaj następne pytania'), '', PU, 'ai-propozycje', 'dialog-question-symbolic', 'fiolet'))
    def modele(self):
        A = self.A; ob = A.model(); w = []
        for m in A.MODELE:
            if not m.jest: continue
            r = wiersz(m.nazwa, f'{_(m.opis)} · {m.rozmiar()}', ('mistos-ai-symbolic', 'zielony' if m is ob else 'szary')); r.add_suffix(Gtk.Label(label=_('Używany'), css_classes=['dim-label']) if m is ob else guzik(_('Używaj'), lambda m=m: (A.wybierz(m), self.modele()))); r.add_suffix(ikonka('user-trash-symbolic', _('Usuń'), lambda m=m: pytaj(self, _('Usunąć model {}?').format(m.nazwa), _('Zwolni to {}. Możesz go pobrać ponownie w MistAI.').format(m.rozmiar()), _('Usuń'), lambda: (A.usun(m), self.modele())))); w.append(r)
        self.podmien('modele', _('Pobrane modele'), w, '' if w else _('Nie masz jeszcze modelu. Otwórz MistAI, żeby go pobrać.'))

STRONY = {**P.STRONY, 'siec': Siec, 'bluetooth': Bluetooth, 'ekran': Ekran, 'dzwiek': Dzwiek, 'zasilanie': Zasilanie, 'mysz': Mysz, 'klawiatura': Klawiatura, 'prywatnosc': Prywatnosc, 'ulatwienia': Ulatwienia, 'drukarki': Drukarki, 'usb': Usb, 'czas': Czas, 'zrzuty': Zrzuty, 'konta': Konta, 'ai': Ai}
