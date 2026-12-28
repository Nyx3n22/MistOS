"""Ustawienia > Personalizacja: motywy, tapeta, kolory, pasek, Start, gorny pasek, okna, czcionki, kursor i ekran hasla."""
import os
import gi
gi.require_version('Gtk', '4.0'); gi.require_version('Adw', '1')
from gi.repository import Adw, Gdk, Gio, GLib, Gtk
import ustawienia as U
from tlumaczenia import _
from wspolne import SLABY, Strona, faluje, lista, na_okno, przelacznik, suwak, tekst, w_tle, Wybor

MUT, DZW, KAL, BLOK, DOCK, PULP = 'org.gnome.mutter', 'org.gnome.desktop.sound', 'org.gnome.desktop.calendar', 'org.gnome.desktop.screensaver', U.DOK, U.PULPIT
def jest(s, k): return U.ustawienie(s, k) is not None
def prz(t, o, s, k, ik, odwrotnie=False): return przelacznik(t, o, bool(U.czytaj(s, k)) != odwrotnie, lambda a: U.zapisz(s, k, a != odwrotnie), ik=ik) if jest(s, k) else None
def lis(t, opcje, s, k, ik, po=None): return lista(t, opcje, U.czytaj(s, k), lambda w: (U.zapisz(s, k, w), po and po(w)), ik=ik) if jest(s, k) else None
def suw(t, o, od, do, krok, s, k, ik, znaki=(), format=None, mnoz=1, typ=int): return suwak(t, o, od, do, krok, (U.czytaj(s, k) or 0) * mnoz, lambda v: U.zapisz(s, k, typ(v / mnoz)), znaki, format, ik) if jest(s, k) else None
def grupa(strona, tytul, *wiersze, opis=None):
    g = Adw.PreferencesGroup(title=tytul, description=opis)
    for w in wiersze:
        if w: g.add(w)
    strona.add(g); return g
def siatka(kol=4, odstep=14): return Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE, max_children_per_line=kol, min_children_per_line=2, column_spacing=odstep, row_spacing=odstep, homogeneous=True)
def czas(h): return f'{h:02d}:00'
PROC = lambda v: f'{int(round(v))}%'

class Miniatura(Gtk.DrawingArea):
    """Mały rysunek układu pulpitu."""
    def __init__(self, uklad):
        super().__init__(content_width=150, content_height=93); self.u = uklad; self.set_draw_func(self.rysuj)
    def rysuj(self, _x, c, w, h):
        c.scale(w / 168, h / 104); w, h = 168, 104
        def rr(x, y, s, v, r, *k):
            c.new_sub_path(); c.arc(x + s - r, y + r, r, -1.571, 0); c.arc(x + s - r, y + v - r, r, 0, 1.571)
            c.arc(x + r, y + v - r, r, 1.571, 3.142); c.arc(x + r, y + r, r, 3.142, 4.712); c.close_path(); c.set_source_rgba(*k); c.fill()
        rr(0, 0, w, h, 9, .80, .80, .82, 1); rr(0, 0, w, 9, 4, .95, .95, .96, .9)
        x, y, s, v = 36, 20, 96, 52
        rr(x, y, s, v, 5, .99, .99, 1, 1); rr(x, y, s, 11, 5, .92, .92, .94, 1)
        kol = [(.45, .45, .47)] * 3
        for i in range(3):
            c.arc(x + 7 + i * 7 if False else x + s - 7 - i * 7, y + 5.5, 2.2, 0, 6.3); c.set_source_rgb(*kol[i]); c.fill()
        n, r = {'mac': (6, 8), 'windows': (6, 6), 'konsola': (4, 13)}[self.u]
        szer = n * (r + 4) + 4
        if self.u == 'windows': rr(0, h - 13, w, 13, 5, .95, .95, .96, .92); by = h - 9.5
        else: rr((w - szer) / 2, h - r - 11, szer, r + 7, 5, .95, .95, .96, .85); by = h - r - 7.5
        pal = [(.37, .82, .79), (.39, .72, 1), (.55, .41, .88), (1, .68, .44), (.50, .88, .63), (.94, .55, .66)]
        for i in range(n): rr((w - szer) / 2 + 4 + i * (r + 4), by, r, r, r * .3, *pal[i], 1)

def karty_ukladow(po_zmianie=None):
    box = Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE, max_children_per_line=3, min_children_per_line=1, column_spacing=10, row_spacing=12, homogeneous=True)
    pierwszy, obecny = None, U.obecny_uklad()
    for n, (nazwa, opis, _x) in U.UKLADY.items():
        b = Gtk.ToggleButton(tooltip_text=_(opis)); b.add_css_class('uklad'); b.add_css_class('flat')
        v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8); v.append(Miniatura(n)); v.append(tekst(_(nazwa), 'heading'))
        b.set_child(v)
        if pierwszy: b.set_group(pierwszy)
        else: pierwszy = b
        b.set_active(n == obecny)
        def zmiana(btn, n=n):
            if btn.get_active():
                U.zastosuj_uklad(n)
                if po_zmianie: po_zmianie()
        b.connect('toggled', zmiana); box.append(b)
    return box

def kolory(po=None):
    """Kolka wyboru wyroznienia: czarno-biale, dziewiec gotowych i dowolny wlasny."""
    f = Adw.WrapBox(child_spacing=12, line_spacing=10); pierwszy, ob = None, U.obecny_akcent()
    for n, opis in [('mono', 'Czarno-biały')] + [(n, a[0]) for n, a in U.AKCENTY.items()]:
        b = Gtk.ToggleButton(tooltip_text=_(opis), valign=Gtk.Align.CENTER); b.add_css_class('kolor'); b.add_css_class('kolor-' + n); b.update_property([Gtk.AccessibleProperty.LABEL], [_(opis)])
        if pierwszy: b.set_group(pierwszy)
        else: pierwszy = b
        b.set_active(n == ob); b.connect('toggled', lambda b, n=n: b.get_active() and (U.ustaw_wyglad(akcent=n), po and po())); f.append(b)
    c = Gdk.RGBA(); c.parse(ob if ob.startswith('#') else '#7a5cf0'); w = Gtk.ToggleButton(group=pierwszy, active=ob.startswith('#'), valign=Gtk.Align.CENTER, tooltip_text=_('Własny kolor'), css_classes=['kolor', 'wlasny-kolor']); w.update_property([Gtk.AccessibleProperty.LABEL], [_('Własny kolor')])
    def wybrany(d, r):
        try: q = d.choose_rgba_finish(r)
        except GLib.Error: return
        c.parse(q.to_string()); w.set_active(True); U.ustaw_wyglad(akcent='#' + ''.join(f'{round(x * 255):02x}' for x in (q.red, q.green, q.blue))); po and po()
    w.connect('clicked', lambda _w: Gtk.ColorDialog(with_alpha=False, title=_('Własny kolor')).choose_rgba(w.get_root(), c, None, wybrany)); f.append(w); return f

class KartaMotywu(Gtk.ToggleButton):
    """Podglad motywu: tapeta, okno, pasek z ikonami i wyroznienie."""
    def __init__(self, nazwa, szer=168, wys=100):
        opis, jasna, ciemna, akcent, ciemny, pasek = U.MOTYWY[nazwa]; super().__init__(tooltip_text=_(opis)); self.add_css_class('flat'); self.add_css_class('motyw'); tapeta = ciemna if ciemny and ciemna else jasna
        o = Gtk.Overlay(overflow=Gtk.Overflow.HIDDEN, child=Gtk.Picture(file=Gio.File.new_for_path(os.path.join(U.TAPETY, 'mini', tapeta + '.jpg')), content_fit=Gtk.ContentFit.COVER)); o.set_size_request(szer, wys); o.add_css_class('motyw-tlo')
        okno = Gtk.Box(halign=Gtk.Align.CENTER, valign=Gtk.Align.CENTER, margin_bottom=14); okno.add_css_class('motyw-okno'); okno.add_css_class('ciemne' if ciemny else 'jasne'); k = Gtk.Box(halign=Gtk.Align.START, valign=Gtk.Align.START, margin_start=8, margin_top=8); k.add_css_class('motyw-kolor'); k.add_css_class('kolor-' + akcent); okno.append(k); o.add_overlay(okno)
        pas = Gtk.Box(spacing=4, valign=Gtk.Align.END); pas.add_css_class('motyw-pasek'); rodzaj = ('ciemny' if ciemny else 'jasny') if pasek == 'auto' else pasek
        for x in ('pasek-' + rodzaj, 'kolor-' + akcent) if rodzaj == 'kolor' else ('pasek-' + rodzaj,): pas.add_css_class(x)
        for i in ('morski', 'niebieski', 'fiolet', 'pomarancz', 'zielony', 'roz'): d = Gtk.Box(); d.add_css_class('motyw-ikona'); d.add_css_class('bg-' + i); pas.append(d)
        o.add_overlay(pas); v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=7); v.append(o); v.append(tekst(_(opis), 'heading')); self.set_child(v)

class Personalizacja(Strona):
    def __init__(self, zakladka=None):
        r = Gtk.Button(icon_name='edit-undo-symbolic', tooltip_text=_('Przywróć wygląd domyślny'), valign=Gtk.Align.START); r.add_css_class('flat'); r.connect('clicked', self.reset)
        super().__init__(_('Personalizacja'), _('Twój pulpit, po Twojemu'), r); s = self.zakladka('spis', _('Personalizacja')); self.szybkie(s)
        for dzial, poz in ((_('Wygląd'), (('motywy', _('Motywy'), _('Tapeta, kolory i pasek jednym kliknięciem'), 'starred-symbolic', 'zolty', self.motywy), ('tapeta', _('Tapeta'), _('Obraz, kolor, pokaz slajdów i ruchome fale'), 'image-x-generic-symbolic', 'niebieski', self.tapeta), ('kolory', _('Kolory'), _('Jasny lub ciemny, kolor wyróżnienia, przezroczystość'), 'preferences-color-symbolic', 'roz', self.barwy), ('tekst', _('Czcionki'), _('Krój i wielkość liter'), 'preferences-desktop-font-symbolic', 'szary', self.czcionki), ('kursor', _('Kursor i ikony'), _('Strzałka myszy, ikony na pulpicie i w Plikach'), 'input-mouse-symbolic', 'morski', self.kursor))),
                           (_('Pulpit'), (('pasek', _('Pasek zadań'), _('Położenie, wielkość i zachowanie paska'), 'view-continuous-symbolic', 'fiolet', self.pasek), ('start', _('Menu Start'), _('Wielkość, układ i wyszukiwarka'), 'view-app-grid-symbolic', 'niebieski', self.start), ('gora', _('Górny pasek'), _('Zegar, znaczki i szybkie ustawienia'), 'preferences-system-time-symbolic', 'zielony', self.gorny), ('okna', _('Okna'), _('Przyciski, układanie okien i pulpity'), 'focus-windows-symbolic', 'pomarancz', self.okna), ('ruch', _('Animacje'), _('Jak otwierają się okna i jak szybko'), 'media-playback-start-symbolic', 'czerwony', self.ruch))),
                           (_('Hasło i dźwięk'), (('blokada', _('Ekran hasła'), _('Tło, zegar i czas do zablokowania'), 'system-lock-screen-symbolic', 'szary', self.blokada), ('dzwieki', _('Dźwięki'), _('Powiadomienia i kliknięcia'), 'audio-volume-high-symbolic', 'zielony', self.dzwieki)))):
            grupa(s, dzial, *(self.podstrona(i, t, o, (ik, k), f) for i, t, o, ik, k, f in poz))
        self.na_zakladke(zakladka or 'spis')
    def szybkie(self, s):
        """Na gorze trzy motywy pod reka; reszta w Motywach."""
        ob = U.obecny_motyw(); f = Gtk.Box(homogeneous=True, spacing=8); pierwszy = None; self.karty = {}
        for n in (['klasyczny', 'klasyczny-ciemny'] + [ob if ob and ob not in ('klasyczny', 'klasyczny-ciemny') else 'szary']):
            b = KartaMotywu(n, 140, 92)
            if pierwszy: b.set_group(pierwszy)
            else: pierwszy = b
            b.set_active(n == ob); b.connect('toggled', lambda b, n=n: b.get_active() and not self.cicho and (U.zastosuj_motyw(n), self.od_nowa())); f.append(b); self.karty[n] = b
        grupa(s, '', f)
    karty, cicho = {}, False
    def na_zakladke(self, ident):
        if ident == 'spis' and self.karty:   # motyw mogl sie zmienic na innej stronie
            ob = U.obecny_motyw(); self.cicho = True; [b.set_active(n == ob) for n, b in self.karty.items()]; self.cicho = False
        super().na_zakladke(ident)
    def od_nowa(self, *idy):
        """Zbuduj zakladki jeszcze raz (np. po zmianie motywu); otwarta od razu, reszte dopiero przy otwarciu."""
        F = {'motywy': self.motywy, 'tapeta': self.tapeta, 'kolory': self.barwy, 'pasek': self.pasek, 'start': self.start, 'gora': self.gorny, 'okna': self.okna, 'ruch': self.ruch, 'tekst': self.czcionki, 'kursor': self.kursor, 'blokada': self.blokada, 'dzwieki': self.dzwieki}
        def robota():
            ot = self.otwarta
            for i in idy or F:
                if self.zak[i][1].buduj: continue   # jeszcze nieotwarta
                b, stara = self.zak[i]; s = Adw.PreferencesPage(); s.buduj = F[i]; self.stos.remove(stara); self.stos.add_named(s, i); self.zak[i] = (b, s)
            self.na_zakladke(ot); return False
        na_okno(robota)
    def reset(self, _x):
        d = Adw.AlertDialog(heading=_('Przywrócić domyślny wygląd?'), body=_('Motyw, kolory, tapeta, pasek, animacje, czcionki i kursor wrócą do ustawień MistOS. Zapisane motywy zostaną.'))
        d.add_response('nie', _('Anuluj')); d.add_response('tak', _('Przywróć')); d.set_response_appearance('tak', Adw.ResponseAppearance.DESTRUCTIVE)
        d.connect('response', lambda _d, r: r == 'tak' and (U.przywroc_domyslne(), self.od_nowa())); d.present(self)

    # ---------------------------------------------------------------- motywy
    def motywy(self, s):
        dod = Gtk.Button(label=_('Zapisz obecny…'), valign=Gtk.Align.CENTER); dod.add_css_class('flat'); dod.connect('clicked', self.zapisz_motyw); wl = U.wlasne_motywy()
        if wl:
            g = grupa(s, _('Twoje motywy'))
            for n in wl:
                r = Adw.ActionRow(title=GLib.markup_escape_text(n), activatable=True); r.connect('activated', lambda _x, n=n: (U.zastosuj_wlasny(n), self.od_nowa(), self.dymek(_('Motyw włączony')))); u = Gtk.Button(icon_name='user-trash-symbolic', tooltip_text=_('Usuń'), valign=Gtk.Align.CENTER); u.add_css_class('flat'); u.connect('clicked', lambda _x, n=n: (U.usun_motyw(n), self.od_nowa('motywy'))); r.add_suffix(u); g.add(r)
        g = grupa(s, _('Gotowe motywy'), opis=_('Jedno kliknięcie zmienia tapetę, kolory i pasek.')); g.set_header_suffix(dod); f = siatka(3); ob, pierwszy = U.obecny_motyw(), None
        for n in U.MOTYWY:
            b = KartaMotywu(n)
            if pierwszy: b.set_group(pierwszy)
            else: pierwszy = b
            b.set_active(n == ob); b.connect('toggled', lambda b, n=n: b.get_active() and (U.zastosuj_motyw(n), self.od_nowa(*[i for i in self.zak if i != 'motywy']))); f.append(b)
        g.add(f); g = grupa(s, _('Układ pulpitu')); g.add(karty_ukladow(lambda: self.od_nowa('pasek', 'okna')))
    def zapisz_motyw(self, _x):
        d = Adw.AlertDialog(heading=_('Zapisz obecny wygląd'), body=_('Zapamiętam tapetę, kolory, pasek, przyciski okien, czcionki i kursor.')); p = Adw.EntryRow(title=_('Nazwa motywu')); lb = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE); lb.add_css_class('boxed-list'); lb.append(p); d.set_extra_child(lb)
        d.add_response('nie', _('Anuluj')); d.add_response('tak', _('Zapisz')); d.set_response_appearance('tak', Adw.ResponseAppearance.SUGGESTED); d.set_default_response('tak'); d.set_response_enabled('tak', False); p.connect('changed', lambda _p: d.set_response_enabled('tak', bool(p.get_text().strip()))); p.connect('entry-activated', lambda _p: p.get_text().strip() and d.emit('response', 'tak'))
        def odp(_d, r):
            if r == 'tak' and p.get_text().strip(): U.zapisz_motyw(p.get_text().strip()[:40]); d.force_close(); self.od_nowa('motywy'); self.dymek(_('Motyw zapisany'))
        d.connect('response', odp); d.present(self)

    # ---------------------------------------------------------------- tapeta
    def tapeta(self, s):
        # dwa przelaczniki na samej gorze; lista "Animacja" nizej pokazuje to samo dla pulpitu
        pul = przelacznik(_('Fale na pulpicie'), _('Tapeta powoli faluje. Staje, gdy zasłoni ją okno'), U.czytaj(PULP, 'animowane-tlo') == 'krajobraz', lambda a: U.czytaj(PULP, 'animowane-tlo') != ('krajobraz' if a else 'brak') and (a or U.czytaj(PULP, 'animowane-tlo') == 'krajobraz') and (U.zapisz(PULP, 'animowane-tlo', 'krajobraz' if a else 'brak'), anim.set_selected(1 if a else 0)), ik=('weather-windy-symbolic', 'morski'))
        okn = przelacznik(_('Fale w oknach i na ekranie hasła'), _('Powitanie, banery i blokada ekranu'), faluje() if faluje() is not None else not SLABY and self.get_settings().get_property('gtk-enable-animations'), lambda a: U.zapisz(PULP, 'fale-ruch', 'tak' if a else 'nie'), ik=('view-paged-symbolic', 'niebieski'))
        grupa(s, _('Falowanie'), pul, okn, opis=_('Bez karty graficznej fale trochę obciążają procesor.'))
        g = grupa(s, _('Wybierz tapetę')); b = Gtk.Button(label=_('Własny obraz…'), valign=Gtk.Align.CENTER); b.connect('clicked', self.wlasna); g.set_header_suffix(b); t = siatka(3, 12); ob, pierwszy = str(U.czytaj(U.TLO, 'picture-uri-dark' if U.ciemny() else 'picture-uri', '')), None
        for p in U.tapety():
            n = os.path.basename(p)[:-4]; b = Gtk.ToggleButton(); b.add_css_class('tapeta'); mini = os.path.join(U.TAPETY, 'mini', n + '.jpg'); o = Gtk.Picture(file=Gio.File.new_for_path(mini if os.path.exists(mini) else p), content_fit=Gtk.ContentFit.COVER, overflow=Gtk.Overflow.HIDDEN); o.set_size_request(168, 96); b.set_child(o)
            if pierwszy: b.set_group(pierwszy)
            else: pierwszy = b
            b.set_active(ob.endswith('/' + os.path.basename(p))); b.connect('toggled', lambda b, p=p: b.get_active() and (U.ustaw_tapete(p), U.zapisz(U.TLO, 'picture-options', 'zoom'))); t.append(b)
        g.add(t)
        def kolor(k):
            c = Gdk.RGBA(); c.parse(U.czytaj(U.TLO, k, '#1c1c1e')); w = Gtk.ColorDialogButton(dialog=Gtk.ColorDialog(with_alpha=False), rgba=c, valign=Gtk.Align.CENTER)
            w.connect('notify::rgba', lambda w, _p: (U.zapisz(U.TLO, k, '#' + ''.join(f'{round(x * 255):02x}' for x in (w.get_rgba().red, w.get_rgba().green, w.get_rgba().blue))), U.zapisz(U.TLO, 'picture-options', 'none'))); return w
        def wiersz_kolor(t, o, k): r = Adw.ActionRow(title=t, subtitle=o); r.add_suffix(kolor(k)); return r
        grupa(s, _('Dopasowanie'), lis(_('Ułożenie obrazu'), [('zoom', _('Wypełnij ekran')), ('scaled', _('Zmieść w całości')), ('stretched', _('Rozciągnij')), ('centered', _('Na środku')), ('wallpaper', _('Kafelki')), ('spanned', _('Na wszystkich ekranach')), ('none', _('Sam kolor'))], U.TLO, 'picture-options', ('view-fullscreen-symbolic', 'niebieski')))
        grupa(s, _('Kolor zamiast obrazu'), wiersz_kolor(_('Kolor'), _('Wybranie koloru chowa obraz'), 'primary-color'), lis(_('Przejście'), [('solid', _('Jednolity')), ('vertical', _('Pionowe')), ('horizontal', _('Poziome'))], U.TLO, 'color-shading-type', ('view-continuous-symbolic', 'fiolet')), wiersz_kolor(_('Drugi kolor'), _('Do przejścia'), 'secondary-color'))
        fol = Adw.ActionRow(title=_('Folder ze zdjęciami'), subtitle=GLib.markup_escape_text(U.czytaj(PULP, 'slajdy-folder') or _('Tapety MistOS')), activatable=True); fol.add_suffix(Gtk.Image(icon_name='go-next-symbolic'))
        def wybor(_x):
            def got(d, r):
                try: p = d.select_folder_finish(r).get_path()
                except GLib.Error: return
                U.zapisz(PULP, 'slajdy-folder', p); fol.set_subtitle(GLib.markup_escape_text(p))
            Wybor(title=_('Folder ze zdjęciami')).select_folder(self.get_root(), None, got)
        fol.connect('activated', wybor)
        grupa(s, _('Pokaz slajdów'), prz(_('Zmieniaj tapetę sama'), '', PULP, 'pokaz-slajdow', ('view-refresh-symbolic', 'zielony')), lis(_('Co ile'), [(1, '1 min'), (5, '5 min'), (10, '10 min'), (30, '30 min'), (60, '1 h'), (360, '6 h'), (1440, _('Raz dziennie'))], PULP, 'slajdy-minuty', ('preferences-system-time-symbolic', 'zolty')), fol)
        ile = suw(_('Ilość'), '', 20, 200, 10, PULP, 'animowane-ile', ('view-more-horizontal-symbolic', 'niebieski'), (100,), PROC); ob = U.czytaj(PULP, 'animowane-tlo', 'brak'); ile.set_sensitive(ob not in ('brak', 'krajobraz'))
        temp = suw(_('Szybkość'), '', 20, 300, 10, PULP, 'animowane-tempo', ('media-seek-forward-symbolic', 'pomarancz'), (100,), PROC); temp.set_sensitive(ob != 'brak')
        anim = lis(_('Animacja'), [('brak', _('Brak')), ('krajobraz', _('Płynące fale (żywa tapeta)')), ('gwiazdy', _('Migoczące gwiazdy')), ('swietliki', _('Świetliki')), ('snieg', _('Śnieg')), ('deszcz', _('Deszcz')), ('mgla', _('Płynąca mgła')), ('babelki', _('Bąbelki')), ('iskry', _('Iskry')), ('liscie', _('Spadające liście'))], PULP, 'animowane-tlo', ('weather-snow-symbolic', 'morski'), lambda w: (ile.set_sensitive(w not in ('brak', 'krajobraz')), temp.set_sensitive(w != 'brak'), pul.set_active(w == 'krajobraz')))
        grupa(s, _('Animowane tło'), anim, temp, ile, opis=_('Zatrzymuje się samo, gdy okno zasłania pulpit, więc nie spowalnia gier. Bez karty graficznej obciąża procesor.'))
    def wlasna(self, _x):
        f = Gtk.FileFilter(name=_('Obrazy')); f.add_mime_type('image/*'); m = Gio.ListStore.new(Gtk.FileFilter); m.append(f)
        def gotowe(d, r):
            try: U.ustaw_tapete(d.open_finish(r).get_path()); U.zapisz(U.TLO, 'picture-options', 'zoom'); self.dymek(_('Tapeta zmieniona')); self.od_nowa('tapeta')
            except GLib.Error: pass   # zamknieto okno wyboru
        Wybor(title=_('Wybierz tapetę'), filters=m).open(self.get_root(), None, gotowe)

    # ---------------------------------------------------------------- kolory
    def barwy(self, s):
        N = 'org.gnome.settings-daemon.plugins.color'; h = U.czytaj(PULP, 'harmonogram'); tryb = 'noc' if h else U.ciemny(); od, do = (lis(t, [(g, czas(g)) for g in range(24)], PULP, k, ik) for t, k, ik in ((_('Ciemny od'), 'harmonogram-od', ('weather-clear-night-symbolic', 'fiolet')), (_('Jasny od'), 'harmonogram-do', ('weather-clear-symbolic', 'zolty'))))
        for w in (od, do): w.set_visible(bool(h))
        def zmien(w):
            U.zapisz(PULP, 'harmonogram', w == 'noc'); od.set_visible(w == 'noc'); do.set_visible(w == 'noc')
            if w != 'noc': U.ustaw_wyglad(czy_ciemny=w)
            self.od_nowa('motywy')
        grupa(s, _('Jasny czy ciemny'), lista(_('Motyw'), [(False, _('Jasny')), (True, _('Ciemny')), ('noc', _('Ciemny tylko w nocy'))], tryb, zmien, ik=('weather-clear-night-symbolic', 'szary')), od, do)
        w = Adw.PreferencesRow(activatable=False, title=_('Kolor wyróżnienia')); v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12, margin_top=14, margin_bottom=16, margin_start=14, margin_end=14); v.append(Gtk.Label(label=_('Przyciski, przełączniki, zaznaczenie i foldery'), xalign=0)); v.append(kolory(lambda: self.od_nowa('motywy'))); w.set_child(v)
        grupa(s, _('Kolor wyróżnienia'), w, opis=_('Otwarte programy pokażą nowy kolor po ponownym uruchomieniu.'))
        grupa(s, _('Efekty'), prz(_('Przezroczystość'), _('Lekko przezroczyste panele i menu'), PULP, 'przezroczystosc', ('view-reveal-symbolic', 'niebieski')), prz(_('Wysoki kontrast'), _('Wyraźniejsze krawędzie i napisy'), 'org.gnome.desktop.a11y.interface', 'high-contrast', ('display-brightness-symbolic', 'szary')))
        grupa(s, _('Nocne światło'), prz(_('Cieplejsze kolory wieczorem'), _('Mniej męczy oczy'), N, 'night-light-enabled', ('night-light-symbolic', 'pomarancz')), prz(_('Od zachodu do wschodu słońca'), '', N, 'night-light-schedule-automatic', ('find-location-symbolic', 'zielony')), suwak(_('Ciepło kolorów'), '', 1700, 4700, 100, 6400 - (U.czytaj(N, 'night-light-temperature') or 2700), lambda v: U.zapisz(N, 'night-light-temperature', int(6400 - v)), format=lambda v: PROC((v - 1700) / 30), ik=('display-brightness-symbolic', 'czerwony')))

    # ---------------------------------------------------------------- pasek zadan
    def pasek(self, s):
        grupa(s, _('Wygląd'), lis(_('Pokazywanie programów'), [('auto', _('Jak wybrany układ')), ('windows', _('Jak Windows: podgląd okien po najechaniu')), ('mac', _('Jak Mac: ikony unoszą się pod kursorem'))], PULP, 'pasek-styl', ('view-continuous-symbolic', 'fiolet')), lista(_('Kolor paska'), [('auto', _('Jak motyw')), ('jasny', _('Jasny')), ('ciemny', _('Ciemny')), ('kolor', _('Kolor wyróżnienia')), ('przezroczysty', _('Przezroczysty'))], U.czytaj(PULP, 'pasek-kolor'), U.kolor_paska, ik=('preferences-color-symbolic', 'roz')),
            suw(_('Krycie paska'), '', 0, 100, 5, DOCK, 'background-opacity', ('display-brightness-symbolic', 'zolty'), (), PROC, 100, float), suw(_('Wielkość ikon'), '', 24, 96, 2, DOCK, 'dash-max-icon-size', ('view-grid-symbolic', 'niebieski'), (32, 44, 64, 80), lambda v: f'{int(v)} px'))
        self.znacznik(s)
        grupa(s, _('Położenie'), lis(_('Krawędź ekranu'), [('BOTTOM', _('Na dole')), ('LEFT', _('Po lewej')), ('RIGHT', _('Po prawej')), ('TOP', _('U góry'))], DOCK, 'dock-position', ('view-continuous-symbolic', 'fiolet')), lista(_('Start i ikony na pasku'), [(True, _('Na środku')), (False, _('Z lewej strony'))], U.czytaj(DOCK, 'always-center-icons'), lambda w: U.zapisz(DOCK, 'always-center-icons', w), ik=('format-justify-center-symbolic', 'morski')),
            prz(_('Pasek przez cały ekran'), _('Wyłączone: pasek ma szerokość swoich ikon'), DOCK, 'extend-height', ('view-fullscreen-symbolic', 'niebieski')), prz(_('Chowaj automatycznie'), _('Pasek znika, gdy zasłania go okno'), DOCK, 'dock-fixed', ('view-conceal-symbolic', 'szary'), True), prz(_('Na wszystkich ekranach'), '', DOCK, 'multi-monitor', ('view-dual-symbolic', 'pomarancz')))
        grupa(s, _('Zachowanie'), lis(_('Kliknięcie otwartego programu'), [('minimize-or-previews', _('Minimalizuje albo pokazuje podgląd')), ('minimize', _('Minimalizuje')), ('focus-or-appspread', _('Pokazuje wszystkie jego okna')), ('previews', _('Zawsze podgląd')), ('cycle-windows', _('Przełącza kolejne okna'))], DOCK, 'click-action', ('input-mouse-symbolic', 'niebieski')),
            lis(_('Kółko myszy na ikonie'), [('do-nothing', _('Nic nie robi')), ('cycle-windows', _('Przełącza okna programu')), ('switch-workspace', _('Zmienia pulpit'))], DOCK, 'scroll-action', ('view-sort-ascending-symbolic', 'zielony')), lis(_('Środkowy przycisk myszy'), [('launch', _('Nowe okno')), ('minimize', _('Minimalizuje')), ('quit', _('Zamyka program')), ('skip', _('Nic nie robi'))], DOCK, 'middle-click-action', ('input-mouse-symbolic', 'szary')),
            prz(_('Uruchamianie Super + cyfra'), _('Super + 1 otwiera pierwszy program na pasku'), DOCK, 'hot-keys', ('input-keyboard-symbolic', 'fiolet')))
        grupa(s, _('Co jest na pasku'), prz(_('Otwarte programy'), _('Także te, które nie są przypięte'), DOCK, 'show-running', ('focus-windows-symbolic', 'morski')), prz(_('Liczniki powiadomień'), '', DOCK, 'show-icons-notifications-counter', ('preferences-system-notifications-symbolic', 'czerwony')), prz(_('Pendrive i dyski'), '', DOCK, 'show-mounts', ('drive-removable-media-symbolic', 'zolty')), prz(_('Kosz'), '', DOCK, 'show-trash', ('user-trash-symbolic', 'szary')))

    def znacznik(self, s):
        """Znak pod ikona otwartego programu: ksztalt, wielkosc i kolor, z podgladem na zywo."""
        cz = lambda k: U.czytaj(PULP, k); kol = cz('znacznik-kolor') or 'auto'; wl = Gtk.ColorDialogButton(dialog=Gtk.ColorDialog(with_alpha=False), valign=Gtk.Align.CENTER, visible=kol.startswith('#')); c = Gdk.RGBA(); c.parse(kol if kol.startswith('#') else '#3584e4'); wl.set_rgba(c)
        def wlasny(b, _p): r = b.get_rgba(); U.zapisz(PULP, 'znacznik-kolor', '#' + ''.join(f'{round(x * 255):02x}' for x in (r.red, r.green, r.blue)))
        wl.connect('notify::rgba', wlasny); w = lista(_('Kolor'), [('auto', _('Pasuje do paska')), ('akcent', _('Kolor wyróżnienia')), ('ikona', _('Kolor ikony programu')), ('wlasny', _('Własny'))], 'wlasny' if kol.startswith('#') else kol, lambda v: (wl.set_visible(v == 'wlasny'), wlasny(wl, None) if v == 'wlasny' else U.zapisz(PULP, 'znacznik-kolor', v)), ik=('preferences-color-symbolic', 'roz')); w.add_suffix(wl)
        grupa(s, _('Znak otwartego programu'), lis(_('Kształt'), [('auto', _('Jak układ paska')), ('kreska', _('Kreska')), ('kropki', _('Kropki, tyle co okien')), ('linia', _('Linia na szerokość ikony')), ('poswiata', _('Poświata')), ('brak', _('Bez znaku'))], PULP, 'znacznik', ('radio-checked-symbolic', 'zielony')), lis(_('Wielkość'), [('maly', _('Mały')), ('sredni', _('Średni')), ('duzy', _('Duży'))], PULP, 'znacznik-wielkosc', ('zoom-in-symbolic', 'niebieski')), w)

    # ---------------------------------------------------------------- Start
    def start(self, s):
        grupa(s, _('Menu Start'), lis(_('Po otwarciu pokazuj'), [('przypiete', _('Przypięte i najczęstsze')), ('wszystkie', _('Wszystkie programy od A do Z'))], PULP, 'start-uklad', ('starred-symbolic', 'zolty')), lis(_('Wielkość'), [('maly', _('Małe')), ('sredni', _('Średnie')), ('duzy', _('Duże'))], PULP, 'start-rozmiar', ('view-app-grid-symbolic', 'niebieski')), lis(_('Liczba kolumn'), [(0, _('Dobrana sama'))] + [(n, str(n)) for n in range(4, 10)], PULP, 'start-kolumny', ('view-grid-symbolic', 'fiolet')))
        grupa(s, _('Wyszukiwarka'), lis(_('Obok przycisku Start'), [('pole', _('Pole z napisem')), ('ikona', _('Sama ikona')), ('ukryte', _('Ukryta'))], PULP, 'szukaj', ('system-search-symbolic', 'morski')), opis=_('Klawisz Windows otwiera Start, a potem od razu możesz pisać.'))
        r = Adw.ActionRow(title=_('Programy na pasku i w Starcie'), subtitle=_('Kliknij program prawym przyciskiem, żeby go przypiąć albo odpiąć')); grupa(s, _('Przypinanie'), r)
        self.ukryte(s)
    def ukryte(self, s):
        """Programy ukryte we Wlasciwosciach (tylko te, ktore ukryl uzytkownik) i powrot jednym kliknieciem."""
        kat = os.path.join(GLib.get_user_data_dir(), 'applications'); w = []
        for n in sorted(os.listdir(kat)) if os.path.isdir(kat) else []:
            f = GLib.KeyFile()
            try:
                f.load_from_file(os.path.join(kat, n), GLib.KeyFileFlags.KEEP_COMMENTS | GLib.KeyFileFlags.KEEP_TRANSLATIONS)
                if not f.get_boolean('Desktop Entry', 'NoDisplay') or not f.get_boolean('Desktop Entry', 'X-MistOS-Zmiana'): continue
                r = Adw.ActionRow(title=GLib.markup_escape_text(f.get_locale_string('Desktop Entry', 'Name', None)))
            except GLib.Error: continue   # skrot innego programu albo bez tych pol
            b = Gtk.Button(label=_('Pokaż w Starcie'), valign=Gtk.Align.CENTER)
            def pokaz(b, f=f, n=n): f.set_boolean('Desktop Entry', 'NoDisplay', False); f.save_to_file(os.path.join(kat, n)); b.set_sensitive(False); self.dymek(_('Program wrócił do Startu'))
            b.connect('clicked', pokaz); r.add_suffix(b); w.append(r)
        if w: grupa(s, _('Ukryte programy'), *w)

    # ---------------------------------------------------------------- gorny pasek i szybkie ustawienia
    def gorny(self, s):
        grupa(s, _('Wygląd'), lis(_('Kolor'), [('zwykly', _('Jak motyw')), ('jasny', _('Jasny')), ('ciemny', _('Ciemny')), ('przezroczysty', _('Przezroczysty')), ('kolor', _('Kolor wyróżnienia'))], PULP, 'gorny-pasek', ('view-continuous-symbolic', 'fiolet')))
        grupa(s, _('Zegar'), lis(_('Format godziny'), [('24h', '15:30'), ('12h', '3:30 PM')], U.IFACE, 'clock-format', ('preferences-system-time-symbolic', 'niebieski')), prz(_('Data'), '', U.IFACE, 'clock-show-date', ('x-office-calendar-symbolic', 'czerwony')), prz(_('Dzień tygodnia'), '', U.IFACE, 'clock-show-weekday', ('x-office-calendar-symbolic', 'pomarancz')), prz(_('Sekundy'), '', U.IFACE, 'clock-show-seconds', ('preferences-system-time-symbolic', 'morski')), prz(_('Numer tygodnia w kalendarzu'), '', KAL, 'show-weekdate', ('x-office-calendar-symbolic', 'szary')))
        grupa(s, _('Znaczki'), prz(_('Steam'), _('Obok baterii i sieci. Otwiera bibliotekę, sklep i pobieranie'), PULP, 'steam-znaczek', ('input-gaming-symbolic', 'niebieski')), prz(_('Procent baterii'), _('Tylko w laptopach'), U.IFACE, 'show-battery-percentage', ('battery-symbolic', 'zielony')))
        grupa(s, _('Szybkie ustawienia'), lis(_('Kolumny'), [(1, _('Jedna')), (2, _('Dwie')), (3, _('Trzy'))], PULP, 'szybkie-kolumny', ('view-grid-symbolic', 'niebieski')), prz(_('Stan pod nazwą'), _('Na przykład nazwa sieci albo „Wyłączone”'), PULP, 'szybkie-podpisy', ('format-text-bold-symbolic', 'fiolet')), opis=_('Menu, które otwiera się po kliknięciu w prawym górnym rogu.'))

    # ---------------------------------------------------------------- okna
    def okna(self, s):
        styl = lambda w: U.styl_programow()
        grupa(s, _('Przyciski okien'), lista(_('Strona'), [('prawo', _('Po prawej')), ('lewo', _('Po lewej'))], 'lewo' if str(U.czytaj(U.WM, 'button-layout', '')).startswith('close') else 'prawo', lambda v: U.zapisz(U.WM, 'button-layout', U.PRZYCISKI[v]), ik=('window-close-symbolic', 'czerwony')), lis(_('Wygląd'), [('plaskie', _('Płaskie')), ('kola', _('Koła')), ('duze', _('Duże, jak w Windows'))], PULP, 'przyciski-styl', ('window-maximize-symbolic', 'niebieski'), styl), opis=_('Otwarte programy zmienią przyciski po ponownym uruchomieniu.'))
        grupa(s, _('Kształt'), lis(_('Zaokrąglenie menu i paneli'), [('duze', _('Duże')), ('srednie', _('Średnie')), ('male', _('Małe'))], PULP, 'rog', ('checkbox-symbolic', 'fiolet')))
        TA = 'org.gnome.shell.extensions.tiling-assistant'
        grupa(s, _('Układanie okien'), prz(_('Przyciąganie do krawędzi'), _('Okno przeciągnięte do boku zajmuje pół ekranu'), MUT, 'edge-tiling', ('view-dual-symbolic', 'niebieski')) if not jest(TA, 'enable-tiling-popup') else None, prz(_('Podpowiedź drugiego okna'), _('Po ułożeniu jednego proponuje, co dać obok'), TA, 'enable-tiling-popup', ('view-dual-symbolic', 'niebieski')), suw(_('Odstęp między oknami'), '', 0, 32, 2, TA, 'window-gap', ('view-grid-symbolic', 'morski'), (), lambda v: f'{int(v)} px'), prz(_('Nowe okna na środku'), '', MUT, 'center-new-windows', ('format-justify-center-symbolic', 'zielony')))
        KL = [('toggle-maximize', _('Powiększa')), ('minimize', _('Minimalizuje')), ('menu', _('Pokazuje menu')), ('lower', _('Chowa pod inne okna')), ('none', _('Nic nie robi'))]
        grupa(s, _('Belka tytułowa'), lis(_('Podwójne kliknięcie'), KL, U.WM, 'action-double-click-titlebar', ('input-mouse-symbolic', 'szary')), lis(_('Środkowy przycisk'), KL, U.WM, 'action-middle-click-titlebar', ('input-mouse-symbolic', 'szary')), lis(_('Aktywuj okno'), [('click', _('Kliknięciem')), ('sloppy', _('Najechaniem myszą')), ('mouse', _('Tylko pod myszą'))], U.WM, 'focus-mode', ('focus-windows-symbolic', 'pomarancz')))
        grupa(s, _('Pulpity'), lis(_('Liczba pulpitów'), [(n, str(n)) for n in range(1, 4)], U.WM, 'num-workspaces', ('view-paged-symbolic', 'fiolet')), prz(_('Tylko na głównym ekranie'), '', MUT, 'workspaces-only-on-primary', ('video-display-symbolic', 'szary')), prz(_('Aktywny róg'), _('Mysz w lewym górnym rogu pokazuje wszystkie okna'), U.IFACE, 'enable-hot-corners', ('view-grid-symbolic', 'morski')))
        grupa(s, _('Ustawienia'), prz(_('Opisy pod nazwami'), _('Szary tekst z wyjaśnieniem na listach w Ustawieniach'), PULP, 'opisy', ('format-justify-left-symbolic', 'niebieski')))
    def ruch(self, s):
        grupa(s, '', prz(_('Animacje'), _('Wyłącz, jeśli komputer jest wolny albo ruch Ci przeszkadza'), U.IFACE, 'enable-animations', ('media-playback-start-symbolic', 'zielony')), lis(_('Otwieranie okien'), [('plynne', _('Spokojne')), ('sprezyste', _('Sprężyste')), ('przyblizenie', _('Przybliżenie')), ('unoszenie', _('Wjazd od dołu'))], PULP, 'okna', ('focus-windows-symbolic', 'niebieski')), lis(_('Zamykanie okien'), [('zanikanie', _('Zanikanie')), ('opadanie', _('Opadanie')), ('poswiata', _('Poświata')), ('brak', _('Od razu'))], PULP, 'okna-zamykanie', ('window-close-symbolic', 'czerwony')), suw(_('Szybkość'), '', 50, 250, 10, PULP, 'szybkosc', ('media-seek-forward-symbolic', 'pomarancz'), (100,), PROC, 100, float), suw(_('Chowanie paska'), '', 50, 600, 50, DOCK, 'animation-time', ('view-continuous-symbolic', 'fiolet'), (200,), lambda v: f'{int(v)} ms', 1000, float))

    # ---------------------------------------------------------------- czcionki
    CZCIONKI = ('Adwaita Sans', 'Ubuntu Sans', 'Roboto', 'Open Sans', 'Lato', 'Quicksand Medium', 'Comfortaa', 'Noto Sans', 'Noto Serif', 'DejaVu Sans'); STALE = ('Ubuntu Sans Mono', 'Adwaita Mono', 'DejaVu Sans Mono', 'Noto Sans Mono', 'Liberation Mono')
    def czcionki(self, s):
        def rozbij(k, d): a = str(U.czytaj(U.IFACE, k, d)).rsplit(' ', 1); return (a[0], int(a[1])) if len(a) == 2 and a[1].isdigit() else (d.rsplit(' ', 1)[0], 11)
        sa = {f.get_name() for f in self.get_pango_context().list_families()}; ile = {k: rozbij(k, d) for k, d in (('font-name', 'Adwaita Sans 11'), ('document-font-name', 'Adwaita Sans 11'), ('monospace-font-name', 'Ubuntu Sans Mono 13'))}
        def ustaw(k, n=None, r=None): ile[k] = (n or ile[k][0], int(r or ile[k][1])); U.zapisz(U.IFACE, k, f'{ile[k][0]} {ile[k][1]}')
        def wybor(t, k, nazwy, ik): ob = ile[k][0]; op = [n for n in nazwy if n.replace(' Medium', '') in sa or n in sa]; return lista(t, [(n, n.replace(' Medium', '')) for n in ([ob] if ob not in op else []) + op], ob, lambda n: ustaw(k, n), ik=ik)
        def rozm(t, k, ik): return suwak(t, '', 8, 20, 1, ile[k][1], lambda v: ustaw(k, r=v), (11,), lambda v: f'{int(v)} pt', ik)
        grupa(s, _('Czcionki'), wybor(_('Menu i okna'), 'font-name', self.CZCIONKI, ('preferences-desktop-font-symbolic', 'niebieski')), rozm(_('Wielkość w oknach'), 'font-name', ('format-text-bold-symbolic', 'niebieski')), wybor(_('Dokumenty'), 'document-font-name', self.CZCIONKI, ('x-office-document-symbolic', 'pomarancz')), wybor(_('Kod i Terminal'), 'monospace-font-name', self.STALE, ('utilities-terminal-symbolic', 'szary')), rozm(_('Wielkość w Terminalu'), 'monospace-font-name', ('utilities-terminal-symbolic', 'szary')))
        grupa(s, _('Czytelność'), suw(_('Powiększenie całego tekstu'), '', 80, 200, 5, U.IFACE, 'text-scaling-factor', ('zoom-in-symbolic', 'zielony'), (100,), PROC, 100, float), lis(_('Wygładzanie'), [('grayscale', _('Zwykłe')), ('rgba', _('Do ekranów LCD')), ('none', _('Brak'))], U.IFACE, 'font-antialiasing', ('format-text-italic-symbolic', 'fiolet')), lis(_('Wyostrzanie liter'), [('none', _('Brak')), ('slight', _('Lekkie')), ('medium', _('Średnie')), ('full', _('Mocne'))], U.IFACE, 'font-hinting', ('format-text-underline-symbolic', 'morski')))
        t = Gtk.Label(label=_('Zażółć gęślą jaźń 0123456789\nTak wygląda tekst w Twoim systemie.'), xalign=0, margin_top=14, margin_bottom=14, margin_start=16, margin_end=16, wrap=True); r = Adw.PreferencesRow(activatable=False, child=t); grupa(s, _('Podgląd'), r)

    # ---------------------------------------------------------------- kursor i ikony
    KURSORY = (('Yaru', 'Yaru'), ('Adwaita', 'Adwaita'), ('breeze_cursors', 'Breeze'), ('Breeze_Light', 'Breeze Light'), ('DMZ-White', 'DMZ White'), ('DMZ-Black', 'DMZ Black'))
    def kursor(self, s):
        NI, NP = 'org.gnome.nautilus.icon-view', 'org.gnome.nautilus.preferences'
        grupa(s, _('Kursor'), lis(_('Styl'), [k for k in self.KURSORY if os.path.isdir(f'/usr/share/icons/{k[0]}/cursors')], U.IFACE, 'cursor-theme', ('input-mouse-symbolic', 'morski')), lis(_('Wielkość'), [(24, _('Zwykła')), (32, _('Średnia')), (48, _('Duża')), (64, _('Bardzo duża'))], U.IFACE, 'cursor-size', ('zoom-in-symbolic', 'pomarancz')), prz(_('Pokaż kursor klawiszem Ctrl'), _('Kółko wokół kursora po naciśnięciu Ctrl'), U.IFACE, 'locate-pointer', ('find-location-symbolic', 'zielony')), prz(_('Migająca kreska w tekście'), '', U.IFACE, 'cursor-blink', ('format-text-italic-symbolic', 'szary')))
        grupa(s, _('Kosz'), prz(_('Kosz na pulpicie'), '', U.IKONY, 'show-trash', ('user-trash-symbolic', 'szary')), przelacznik(_('Kosz w Starcie i wyszukiwarce'), _('Usunięte pliki zawsze znajdziesz też w Plikach'), U.czytaj(PULP, 'kosz') is not False, U.kosz, ik=('view-app-grid-symbolic', 'niebieski')))
        grupa(s, _('Ikony na pulpicie'), lis(_('Wielkość'), [('tiny', _('Bardzo małe')), ('small', _('Małe')), ('standard', _('Średnie')), ('large', _('Duże'))], U.IKONY, 'icon-size', ('user-desktop-symbolic', 'niebieski')), prz(_('Katalog domowy'), '', U.IKONY, 'show-home', ('user-home-symbolic', 'morski')), prz(_('Dyski i pendrive'), '', U.IKONY, 'show-volumes', ('drive-harddisk-symbolic', 'zolty')), lis(_('Nowe ikony układaj'), [('top-left', _('Od lewej u góry')), ('top-right', _('Od prawej u góry')), ('bottom-left', _('Od lewej na dole')), ('bottom-right', _('Od prawej na dole'))], U.IKONY, 'start-corner', ('view-grid-symbolic', 'fiolet')))
        grupa(s, _('Okno plików'), lis(_('Widok'), [('icon-view', _('Ikony')), ('list-view', _('Lista'))], NP, 'default-folder-viewer', ('view-list-symbolic', 'niebieski')), lis(_('Wielkość folderów'), [('small', _('Małe')), ('small-plus', _('Średnie')), ('medium', _('Duże')), ('large', _('Bardzo duże')), ('extra-large', _('Największe'))], NI, 'default-zoom-level', ('folder-symbolic', 'pomarancz')))

    # ---------------------------------------------------------------- ekran hasla
    def blokada(self, s):
        grupa(s, _('Ekran blokady'), lis(_('Tło'), [('krajobraz', _('Płynące fale (ruchome)')), ('tapeta', _('Twoja tapeta')), ('rozmyte', _('Rozmyta tapeta'))], PULP, 'blokada-tlo', ('weather-windy-symbolic', 'morski')), lis(_('Zegar'), [('gruby', _('Duży, gruby')), ('cienki', _('Duży, cienki')), ('maly', _('Mały')), ('ukryty', _('Tylko data'))], PULP, 'blokada-zegar', ('preferences-system-time-symbolic', 'niebieski')), prz(_('Zdjęcie konta przy haśle'), '', PULP, 'blokada-avatar', ('avatar-default-symbolic', 'fiolet')), prz(_('Powiadomienia na ekranie blokady'), '', 'org.gnome.desktop.notifications', 'show-in-lock-screen', ('preferences-system-notifications-symbolic', 'pomarancz')), opis=_('Pojawia się po wygaszeniu ekranu i po Super + L.'))
        try: ob = open('/etc/mistos/logowanie', encoding='utf-8').read().strip()
        except OSError: ob = '0-klasyczna-ciemna'
        nazwy = {'0-klasyczna-jasna': _('Klasyczna jasna'), '0-klasyczna-szara': _('Klasyczna szara'), '0-klasyczna-ciemna': _('Klasyczna ciemna')}; nazwy.update({m[1]: _(m[0]) for m in U.MOTYWY.values() if m[1] not in nazwy}); op = [(os.path.basename(p)[:-4], nazwy.get(os.path.basename(p)[:-4], '?')) for p in U.tapety()]
        try: falo = open('/etc/mistos/logowanie-fale', encoding='ascii').read().strip()
        except OSError: falo = 'auto'
        def loguj(n): w_tle([['pkexec', '/usr/lib/mistos/logowanie-root', n]], lambda ok, log: self.dymek(_('Zmiana pojawi się przy następnym logowaniu')) if ok else (None if not log else self.dymek(_('Nie zmieniono'))))
        grupa(s, _('Ekran logowania'), lista(_('Kolory fal'), op, ob, loguj, ik=('preferences-color-symbolic', 'roz')), przelacznik(_('Falowanie'), '', falo == 'tak' or falo != 'nie' and not SLABY, lambda a: loguj('fale-tak' if a else 'fale-nie'), ik=('weather-windy-symbolic', 'morski')), opis=_('Wspólny dla wszystkich kont, dlatego pyta o hasło.'))
        grupa(s, _('Kiedy blokować'), prz(_('Blokuj po wygaszeniu'), _('Powrót wymaga hasła'), BLOK, 'lock-enabled', ('system-lock-screen-symbolic', 'niebieski')), lis(_('Kiedy pytać o hasło'), [(0, _('Gdy tylko ekran zgaśnie')), (30, _('30 sekund po zgaśnięciu ekranu')), (60, _('Minutę po zgaśnięciu ekranu')), (300, _('5 minut po zgaśnięciu ekranu')), (1800, _('Pół godziny po zgaśnięciu ekranu')), (3600, _('Godzinę po zgaśnięciu ekranu'))], BLOK, 'lock-delay', ('preferences-system-time-symbolic', 'zolty')), lis(_('Wygaś ekran po'), [(60, '1 min'), (120, '2 min'), (300, '5 min'), (600, '10 min'), (900, '15 min'), (1800, '30 min'), (0, _('Nigdy'))], 'org.gnome.desktop.session', 'idle-delay', ('video-display-symbolic', 'szary')))
    def dzwieki(self, s):
        zest = [(n, {'Yaru': 'Yaru', 'freedesktop': _('Klasyczne')}.get(n, n)) for n in sorted(os.listdir('/usr/share/sounds')) if os.path.exists(f'/usr/share/sounds/{n}/index.theme')] if os.path.isdir('/usr/share/sounds') else []
        grupa(s, _('Dźwięki systemu'), prz(_('Dźwięki powiadomień i zdarzeń'), '', DZW, 'event-sounds', ('preferences-system-notifications-symbolic', 'zolty')), prz(_('Dźwięk klikania'), _('Przy naciskaniu przycisków w oknach'), DZW, 'input-feedback-sounds', ('input-mouse-symbolic', 'szary')), lis(_('Zestaw dźwięków'), zest, DZW, 'theme-name', ('audio-speakers-symbolic', 'zielony')) if len(zest) > 1 else None)
