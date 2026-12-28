"""Wspolne klocki okien MistOS: animacje, kafelki, ikony programow, banery."""
import cairo, math, os, subprocess, threading
import gi
gi.require_version('Gtk', '4.0'); gi.require_version('Adw', '1')
from gi.repository import Adw, Gdk, Gio, GLib, Gtk
import ikony_flathub
import silnik_ai
from tlumaczenia import _

SLABY = os.environ.get('MISTOS_LEKKO') == '1'   # tryb lekki z Ustawien albo wykryty slaby komputer
LEKKO = os.environ.get('GSK_RENDERER') == 'cairo'   # bez karty 3D: rysuje procesor, wiec bez ciaglych animacji calego okna

def na_okno(co, *a):
    """Wykonaj w watku okna. Zwykly priorytet: ciagle animacje nie moga wstrzymywac wynikow z tla."""
    GLib.idle_add(co, *a, priority=GLib.PRIORITY_DEFAULT)

def _falowanie():
    """Wybor z Ustawien (auto, tak, nie); zmiana dziala od razu, takze w otwartych oknach."""
    s = Gio.SettingsSchemaSource.get_default(); s = s and s.lookup('pl.mistos.pulpit', True)
    return Gio.Settings.new('pl.mistos.pulpit') if s and s.has_key('fale-ruch') else None
_FALE = _falowanie()
def faluje():
    w = _FALE.get_string('fale-ruch') if _FALE else 'auto'; return None if w == 'auto' else w == 'tak'

class Ruchome(Gtk.DrawingArea):
    """Baza dla rysowanych animacji: najwyzej 30 klatek, a na wolnym sprzecie tyle, by rysowanie zajmowalo do ok. 15% czasu."""
    def __init__(self, **kw):
        super().__init__(**kw); self.t = 0.0; self.ost = 0; self.koszt = 0.0; self.set_draw_func(self.mierz); self.add_tick_callback(self.krok)
    def mierz(self, x, c, w, h):
        a = GLib.get_monotonic_time(); self.rysuj(x, c, w, h); self.koszt += .3 * (GLib.get_monotonic_time() - a - self.koszt)
    def krok(self, _x, zegar):
        n = zegar.get_frame_time()
        if n - self.ost > max(33000, 7 * self.koszt):
            w = faluje()
            if self.ost and (not SLABY and self.get_settings().get_property('gtk-enable-animations') if w is None else w): self.t += min((n - self.ost) / 1e6, .5); self.queue_draw()
            self.ost = n
        return True

_PULPIT = Gio.Settings.new('pl.mistos.pulpit') if (_s := Gio.SettingsSchemaSource.get_default()) and (_s := _s.lookup('pl.mistos.pulpit', True)) and _s.has_key('opisy') else None
def opisz(w, t):
    """Krotki opis pod nazwa. Kto nie chce opisow, wylacza je w Personalizacja > Okna i znikaja od razu."""
    def f(*_x): w.set_subtitle(GLib.markup_escape_text(t) if not _PULPIT or _PULPIT.get_boolean('opisy') else '')
    f()
    if _PULPIT: h = _PULPIT.connect('changed::opisy', f); w.connect('destroy', lambda _w: _PULPIT.disconnect(h))
    return w

class Strona(Adw.NavigationPage):
    """Strona Ustawien: duzy tytul, pod nim zakladki albo lista podstron. Tresc buduje sie dopiero po otwarciu, wiec strona jest od razu."""
    def __init__(self, tytul, opis='', przycisk=None):
        super().__init__(title=tytul); self.gora = Adw.HeaderBar(show_title=False); self.zak = {}; self.pod = {}; self.s = None; self.nazwa, self.opis = tytul, opis; self.otwarta = None; self.przycisk = przycisk
        g = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2, margin_start=12, margin_end=12, margin_bottom=8); r = Gtk.Box(spacing=12); v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2, hexpand=True)
        self.wroc = Gtk.Button(icon_name='go-previous-symbolic', tooltip_text=_('Wróć'), valign=Gtk.Align.CENTER, visible=False, css_classes=['flat', 'circular', 'wroc']); self.wroc.connect('clicked', lambda _x: self.na_zakladke(next(iter(self.zak)))); r.append(self.wroc)
        self.lt = Gtk.Label(label=tytul, xalign=0, wrap=True, css_classes=['strona-tytul']); self.lo = Gtk.Label(label=opis, xalign=0, wrap=True, visible=bool(opis), css_classes=['strona-opis']); v.append(self.lt); v.append(self.lo)
        r.append(v); g.append(r); przycisk and r.append(przycisk); self.rzad = Adw.WrapBox(child_spacing=6, line_spacing=6, margin_top=14, visible=False); g.append(self.rzad)
        self.stos = Gtk.Stack(vexpand=True, transition_duration=190); self.dymki = Adw.ToastOverlay(child=self.stos)
        w = Adw.ToolbarView(content=self.dymki); w.add_top_bar(self.gora); w.add_top_bar(Adw.Clamp(child=g, maximum_size=600)); self.set_child(w)
        k = Gtk.EventControllerKey(); k.connect('key-pressed', lambda _k, kl, _c, st: kl == Gdk.KEY_Left and bool(st & Gdk.ModifierType.ALT_MASK) and self.wroc.get_visible() and (self.wroc.emit('clicked') or True)); self.add_controller(k)
    def zakladka(self, ident, tytul, ikona=None, buduj=None):
        """Nowa zakladka; self.s wskazuje jej liste. buduj(strona) uruchamia sie przy pierwszym otwarciu."""
        self.s = s = Adw.PreferencesPage(); s.buduj = buduj; self.stos.add_named(s, ident); z = Gtk.Box(spacing=7); z.append(Gtk.Label(label=tytul)); ikona and z.prepend(Gtk.Image(icon_name=ikona, pixel_size=15))
        b = Gtk.ToggleButton(child=z); b.add_css_class('zakladka'); b.connect('clicked', lambda _x: self.na_zakladke(ident)); self.rzad.append(b); self.zak[ident] = (b, s); self.rzad.set_visible(len(self.zak) - len(self.pod) > 1)
        if len(self.zak) == 1: self.na_zakladke(ident)
        return s
    def podstrona(self, ident, tytul, opis, ik, buduj):
        """Strona otwierana z listy; zwraca wiersz do wstawienia na glowna strone."""
        s = Adw.PreferencesPage(); s.buduj = buduj; self.stos.add_named(s, ident); self.zak[ident] = (None, s); self.pod[ident] = (tytul, opis)
        w = opisz(Adw.ActionRow(title=GLib.markup_escape_text(tytul), activatable=True), opis); w.add_prefix(kafelek(*ik)); w.add_suffix(Gtk.Image(icon_name='go-next-symbolic')); w.connect('activated', lambda _x: self.na_zakladke(ident)); return w
    def na_zakladke(self, ident):
        if ident not in self.zak: return
        for i, (b, s) in self.zak.items():
            b and b.set_active(i == ident)
            if i == ident and s.buduj: f, s.buduj = s.buduj, None; poprz, self.s = self.s, s; f(s); self.s = poprz
        p = self.pod.get(ident); self.lt.set_label(p[0] if p else self.nazwa); self.lo.set_label(p[1] if p else self.opis); self.lo.set_visible(bool(self.lo.get_label())); self.wroc.set_visible(bool(p)); self.rzad.set_visible(not p and len(self.zak) - len(self.pod) > 1); self.przycisk and self.przycisk.set_visible(not p)
        self.stos.set_transition_type(Gtk.StackTransitionType.SLIDE_LEFT if p else Gtk.StackTransitionType.SLIDE_RIGHT if self.otwarta in self.pod else Gtk.StackTransitionType.NONE)
        self.stos.set_visible_child_name(ident); self.otwarta = ident
    def dymek(self, t): self.dymki.add_toast(Adw.Toast(title=t))

def tekst(t, *klasy, **kw):
    l = Gtk.Label(label=t, wrap=True, justify=Gtk.Justification.CENTER, **kw)
    for k in klasy: l.add_css_class(k)
    return l

def kafelek(ikona, kolor, maly=False):
    """Kolorowy kafelek z ikona opcji."""
    i = Gtk.Image(icon_name=ikona, pixel_size=14 if maly else 17, valign=Gtk.Align.CENTER, halign=Gtk.Align.CENTER)
    for k in ('kafelek', 'bg-' + kolor) + (('maly',) if maly else ()): i.add_css_class(k)
    return i

class IkonaProgramu(Gtk.Stack):
    """Oficjalna ikona programu (bez tla); do czasu pobrania kolorowy kafelek zastepczy."""
    def __init__(self, zastepcza, ident, px=40):
        super().__init__(valign=Gtk.Align.CENTER); self.px = px; zastepcza.add_css_class('sredni' if 48 <= px < 90 else 'duzy' if px >= 90 else 'zwykly'); self.add_named(zastepcza, 'z'); p = ikony_flathub.sciezka(ident); p and self.ustaw(p)
    def ustaw(self, p):
        if self.get_child_by_name('o'): return
        i = Gtk.Image(file=p, pixel_size=self.px); i.add_css_class('wskok'); self.add_named(i, 'o'); self.set_visible_child_name('o')
def dociagnij_ikony(wiersze):
    """wiersze: {id Flathub: IkonaProgramu}"""
    ikony_flathub.pobierz(list(wiersze), lambda i, p: na_okno(wiersze[i].ustaw, p))

class Fale(Ruchome):
    """Ruchome fale mgly na gradiencie (tlo banera)."""
    def __init__(self, a, b, wys=132): self.a, self.b = a, b; super().__init__(content_height=wys, hexpand=True)
    def rysuj(self, _x, c, w, h):
        r = 26; c.new_sub_path(); c.arc(w - r, r, r, -1.571, 0); c.arc(w - r, h - r, r, 0, 1.571); c.arc(r, h - r, r, 1.571, 3.142); c.arc(r, r, r, 3.142, 4.712); c.close_path(); c.clip()
        g = cairo.LinearGradient(0, 0, w, h); g.add_color_stop_rgb(0, *self.a); g.add_color_stop_rgb(1, *self.b); c.set_source(g); c.paint()
        for i in range(4):
            c.move_to(0, h)
            for x in range(0, int(w) + 13, 12): c.line_to(x, h * (.52 + .13 * i) + 12 * math.sin(x / (95 + 28 * i) + self.t * (.9 - .13 * i) + i * 1.7) + 5 * math.sin(x / 41 - self.t * .6 + i))
            c.line_to(w, h); c.close_path(); c.set_source_rgba(1, 1, 1, .075 + .02 * i); c.fill()

BARWY = {'morski': ((.10, .42, .47), (.16, .66, .62)), 'niebieski': ((.15, .29, .72), (.27, .62, .95)), 'fiolet': ((.33, .19, .68), (.86, .40, .68)), 'zielony': ((.07, .40, .36), (.27, .74, .47)), 'pomarancz': ((.72, .27, .20), (.97, .65, .31))}
def w_tle(polecenia, koniec):
    """Uruchamia kolejne polecenia; koniec(ok, ostatnie_wiersze) wraca do watku okna."""
    def praca():
        log = ''
        for p in polecenia:
            try: r = subprocess.run(p, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True); log = r.stdout; ok = r.returncode == 0
            except OSError as e: log, ok = str(e), False
            if not ok: break
        na_okno(koniec, ok, log.strip()[-600:])
    threading.Thread(target=praca, daemon=True).start()

def zapytaj_ai(pytanie, tekst_=None):
    """Otwiera MistAI z gotowym pytaniem albo z tekstem, o ktory uzytkownik chce zapytac."""
    subprocess.Popen(['mistos-ai'] + (['--pytanie', pytanie[:1500]] if pytanie else ['--tekst', tekst_[:6000]]), start_new_session=True)
def blad(okno, naglowek, tresc):
    d = Adw.AlertDialog(heading=naglowek, body=tresc)
    if silnik_ai.gotowy():
        d.add_response('ai', _('Zapytaj MistAI')); d.connect('response', lambda _d, r: r == 'ai' and zapytaj_ai(_('W MistOS pojawił się błąd „{}”. Treść: {}. Co to znaczy i co mam zrobić?').format(naglowek, tresc)))
    d.add_response('ok', _('Zamknij')); d.set_default_response('ok'); d.present(okno)

def suwak(tytul, podpis, od, do, krok, wartosc, ustaw, znaki=(), format=None, ik=None):
    w = Adw.ActionRow(title=tytul, subtitle=podpis)
    if ik: w.add_prefix(kafelek(*ik))
    s = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, od, do, krok)
    s.set_value(wartosc); s.set_size_request(230, -1); s.set_valign(Gtk.Align.CENTER); s.set_draw_value(True); s.set_value_pos(Gtk.PositionType.LEFT)
    if format: s.set_format_value_func(lambda _, v: format(v))
    for z in znaki: s.add_mark(z, Gtk.PositionType.BOTTOM, None)
    s.connect('value-changed', lambda s: ustaw(s.get_value())); w.add_suffix(s); w.suwak = s
    return w

def przelacznik(tytul, podpis, stan, ustaw, ik=None):
    w = Adw.SwitchRow(title=tytul, subtitle=podpis, active=bool(stan))
    if ik: w.add_prefix(kafelek(*ik))
    w.connect('notify::active', lambda w, _: ustaw(w.get_active())); return w

def lista(tytul, opcje, obecna, ustaw, ik=None):
    """opcje: [(wartosc, opis)]"""
    w = Adw.ComboRow(title=tytul, model=Gtk.StringList.new([o for _, o in opcje])); wart = [v for v, _ in opcje]
    if ik: w.add_prefix(kafelek(*ik))
    if obecna in wart: w.set_selected(wart.index(obecna))
    ost = [obecna]
    def zmiana(w, _p):   # tylko prawdziwy wybor: przebudowa listy (np. wlaczenie wyszukiwarki) nie moze niczego przestawic
        v = wart[w.get_selected()] if w.get_selected() < len(wart) else ost[0]
        if v != ost[0]: ost[0] = v; ustaw(v)
    w.connect('notify::selected', zmiana); return w

def Wybor(**k):
    """Okno wyboru plikow MistOS; te same metody co Gtk.FileDialog."""
    import wybor
    return wybor.Dialog(**k)
