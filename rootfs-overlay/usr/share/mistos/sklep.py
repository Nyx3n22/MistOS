"""MistStore: sklep z programami. Katalog wbudowany dziala od razu i bez internetu, reszte (dzialy, nowosci, zdjecia, wyszukiwanie) daje Flathub."""
import html, os, re, subprocess, threading, unicodedata
from concurrent.futures import ThreadPoolExecutor
import gi
gi.require_version('Gtk', '4.0'); gi.require_version('Adw', '1')
from gi.repository import Adw, Gdk, Gio, GLib, Gtk, Pango
from sklep_dane import istniejace, kategoria, kolekcja, szczegoly, szukaj, wielkosc
import flatpaki
import oceny
import profil
import sklep_profil
import silnik_ai
import styl
import ikony_flathub
from tlumaczenia import EN, _
from wspolne import BARWY, LEKKO, Fale, IkonaProgramu, blad, kafelek, na_okno, tekst, w_tle, zapytaj_ai
from sklep_katalog import KATALOG, KATEGORIE

IKONA_KAT = {k: (i, c) for k, _n, i, c, _f in KATEGORIE}
Z_FLATHUB = {f: k for k, _n, _i, _c, f in KATEGORIE}   # dzial Flathub -> nasz dzial
AFISZE = [('com.discordapp.Discord', 'Rozmawiaj ze znajomymi', 'fiolet'), ('com.spotify.Client', 'Twoja muzyka na pulpicie', 'zielony'), ('org.vinegarhq.Sober', 'Zagraj w Roblox', 'pomarancz'), ('com.obsproject.Studio', 'Nagrywaj i streamuj', 'niebieski'), ('org.blender.Blender', 'Twórz światy w 3D', 'morski')]
NA_START = ('com.discordapp.Discord', 'com.spotify.Client', 'com.valvesoftware.Steam', 'org.vinegarhq.Sober', 'org.mozilla.firefox', 'com.google.Chrome', 'org.telegram.desktop', 'com.obsproject.Studio', 'org.prismlauncher.PrismLauncher', 'org.gimp.GIMP', 'org.localsend.localsend_app', 'com.brave.Browser')
KOLEKCJE = {'popularne': ('Najczęściej instalowane', 'Według liczby instalacji z ostatniego miesiąca'), 'nafali': ('Na fali', 'Programy, które szybko zyskują użytkowników'), 'nowe': ('Nowości', 'Niedawno dodane do sklepu'), 'oceniane': ('Najlepiej oceniane', 'Według opinii użytkowników Linuksa'), 'odswiezone': ('Świeżo zaktualizowane', 'Nowe wersje z ostatnich dni')}
GLOWNE = [('start', 'Odkrywaj', 'starred-symbolic'), ('popularne', 'Popularne', 'view-sort-descending-symbolic'), ('oceniane', 'Najlepiej oceniane', 'non-starred-symbolic'), ('nowe', 'Nowości', 'mail-unread-symbolic'), ('aktualizacje', 'Aktualizacje', 'software-update-available-symbolic'), ('moje', 'Biblioteka', 'view-app-grid-symbolic'), ('osiagniecia', 'Osiągnięcia', 'trophy-symbolic')]

STYL = """
@keyframes migot { 0%, 100% { opacity: .35; } 50% { opacity: .7; } }
.sklep .naglowek-strony { font-size: 28px; font-weight: 700; letter-spacing: -.5px; }
.sklep .dzial { font-size: 19px; font-weight: 700; letter-spacing: -.2px; }
.sklep flowboxchild { padding: 0; border-radius: 16px; } .sklep flowboxchild:focus-visible { outline: 2px solid var(--accent-bg-color); outline-offset: 1px; }
.sklep .karta { padding: 12px 12px; border-radius: 16px; background: var(--card-bg-color); border: 1px solid alpha(currentColor, .08); transition: background-color 160ms ease; }
.sklep flowboxchild:hover .karta { background: alpha(currentColor, .055); }
.sklep .karta-nazwa { font-weight: 600; font-size: 14.5px; } .sklep .karta-opis { font-size: 13px; color: alpha(currentColor, .64); }
.sklep .karta-dol { font-size: 12.5px; color: alpha(currentColor, .5); }
.sklep button.wez { border-radius: 99px; padding: 5px 15px; min-height: 20px; font-size: 13px; font-weight: 600; background: alpha(currentColor, .08); color: var(--window-fg-color); }
.sklep button.wez:hover { background: var(--accent-bg-color); color: var(--accent-fg-color); }
.sklep button.glowny { font-weight: 600; font-size: 15px; padding: 9px 28px; border-radius: 99px; }
.sklep .afisz { border-radius: 24px; } .sklep .afisz-tytul { font-size: 31px; font-weight: 700; color: #fff; letter-spacing: -.6px; } .sklep .afisz-nad { font-weight: 600; font-size: 13.5px; color: rgba(255,255,255,.84); }
.sklep button.afisz-przycisk { background: #fff; color: #1d1d1f; font-weight: 600; padding: 8px 24px; border-radius: 99px; box-shadow: none; } .sklep button.afisz-przycisk label { color: #1d1d1f; } .sklep button.afisz-przycisk:hover { background: #ececef; }
.sklep .afisz-kropka { min-width: 7px; min-height: 7px; padding: 0; border-radius: 99px; background: rgba(255,255,255,.45); } .sklep .afisz-kropka.tu { background: #fff; min-width: 20px; }
.sklep .tytul-programu { font-size: 30px; font-weight: 700; letter-spacing: -.6px; }
.sklep .zdjecie { border-radius: 14px; } .sklep button.strzalka { min-width: 40px; min-height: 40px; padding: 0; border-radius: 99px; background: rgba(28,28,30,.72); color: #fff; }
.sklep .szkielet { background: alpha(currentColor, .08); border-radius: 16px; min-height: 84px; animation: migot 1.3s ease-in-out infinite; }
.sklep .fakty > box { padding: 4px 16px; border-left: 1px solid alpha(currentColor, .12); } .sklep .fakty > box:first-child { border-left: none; }
.sklep .fakt-nazwa { font-size: 12.5px; color: alpha(currentColor, .56); font-weight: 500; } .sklep .fakt { font-size: 17px; font-weight: 600; }
.sklep .uwaga { background: alpha(#e0a030, .16); border-radius: 14px; padding: 12px 16px; }
.sklep .trwa { background: var(--card-bg-color); border: 1px solid alpha(currentColor, .08); border-radius: 14px; padding: 10px 12px; margin: 8px 10px 12px; } .sklep .trwa label { font-size: 13px; font-weight: 500; }
.sklep .odznaka { background: var(--accent-bg-color); color: var(--accent-fg-color); border-radius: 99px; min-width: 20px; min-height: 20px; padding: 0 6px; font-size: 12.5px; font-weight: 700; }
.sklep .strona-sklepu { margin: 2px 26px 34px; } .sklep.waski .strona-sklepu { margin: 2px 14px 24px; }
.sklep .ocena { font-size: 13px; font-weight: 600; } .sklep .duza-ocena { font-size: 52px; font-weight: 700; letter-spacing: -2px; } .sklep .slupek > trough, .sklep .slupek > trough > progress { min-height: 5px; }
.sklep .opinia { padding: 14px 16px; border-radius: 16px; background: var(--card-bg-color); border: 1px solid alpha(currentColor, .08); } .sklep .opinia-tytul { font-weight: 600; font-size: 14.5px; }
.sklep button.gwiazdka { min-width: 34px; min-height: 34px; padding: 0; font-size: 25px; color: alpha(currentColor, .28); background: transparent; box-shadow: none; } .sklep button.gwiazdka.jest, .gwiazdka.jest label { color: #e0a11a; }
.sklep.waski .naglowek-strony { font-size: 23px; } .sklep.waski .tytul-programu { font-size: 24px; } .sklep.waski .afisz-tytul { font-size: 23px; letter-spacing: -.3px; } .sklep.waski .karta { padding: 11px 10px; }
.sklep progressbar > trough, .sklep progressbar > trough > progress { min-height: 6px; border-radius: 99px; }
"""

STYL += sklep_profil.STYL
def podpis_profilu(): return (profil.aktywny() or {}).get('nick') or GLib.get_user_name()
def zwykly(t): return ''.join(c for c in unicodedata.normalize('NFD', t.casefold()) if not unicodedata.combining(c)).replace('ł', 'l')
def w_maszynie():
    try: return subprocess.run(['systemd-detect-virt', '--vm', '--quiet']).returncode == 0
    except OSError: return False
def rozmiar(b): return GLib.format_size(int(b)) if b else '–'
def skrot(n): return f'{n / 1e6:.1f} mln'.replace('.', ',') if n >= 1e6 else f'{n / 1000:.0f} tys.' if n >= 10000 else str(n)
def kiedy(s):
    try: return GLib.DateTime.new_from_unix_local(int(s)).format('%-d %B %Y')
    except (TypeError, ValueError): return ''

# ---------------------------------------------------------------- dane w tle
_watki = ThreadPoolExecutor(6)
def w_watku(praca, koniec, *a):
    """koniec(wynik, blad) wraca do watku okna."""
    def robota():
        try: w, b = praca(*a), None
        except Exception as e: w, b = None, str(e)   # siec, zly JSON: widok zostaje przy katalogu wbudowanym
        na_okno(koniec, w, b)
    _watki.submit(robota)
_znikle = set(); _pamiec = {}
def katalog(): return [p for p in KATALOG if p[0] not in _znikle]
def z_katalogu(p): return {'id': p[0], 'nazwa': p[1], 'opis': _(p[2]), 'ikona': None, 'autor': '', 'pewny': False, 'kat': p[3]}
WBUDOWANE = {p[0]: z_katalogu(p) for p in KATALOG}
def z_kategoria(p): return {**p, 'kat': p.get('kat') or WBUDOWANE.get(p['id'], {}).get('kat') or Z_FLATHUB.get(p.get('dzial'))}
def zastepcza(p, px):
    ik, kol = IKONA_KAT.get(z_kategoria(p)['kat'], ('package-x-generic-symbolic', 'szary')); z = kafelek(ik, kol); z.set_pixel_size(px * 46 // 100); z.set_size_request(px, px); return z
def etykieta(t, *klasy, **kw):
    l = Gtk.Label(label=t, xalign=0, **kw)
    for k in klasy: l.add_css_class(k)
    return l

def gwiazdki(s):
    p = max(0, min(5, round(s))); return f'<span foreground="#e0a11a" alpha="100%">{"★" * p}</span><span alpha="28%">{"★" * (5 - p)}</span>'
def liczba(s): return f'{s:.1f}'.replace('.', ',') if EN is None else f'{s:.1f}'

class Karta(Gtk.Box):
    """Program na liscie: ikona, nazwa, opis i od razu przycisk instalacji."""
    def __init__(self, okno, p):
        super().__init__(spacing=13); self.p, self.okno = p, okno; self.add_css_class('karta'); self.ikona = IkonaProgramu(zastepcza(p, 54), p['id'], 54); self.append(self.ikona)
        v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2, valign=Gtk.Align.CENTER, hexpand=True); n = Gtk.Box(spacing=5)
        # nazwa ma do dwoch linijek: w waskim oknie nic sie nie ucina w polowie slowa
        n.append(etykieta(p['nazwa'], 'karta-nazwa', wrap=True, lines=2, ellipsize=Pango.EllipsizeMode.END, max_width_chars=12, natural_wrap_mode=Gtk.NaturalWrapMode.NONE, tooltip_text=p['nazwa']))
        self.n = n; self.znak = False; self.uzupelnij(p); v.append(n); v.append(etykieta(p['opis'], 'karta-opis', wrap=True, lines=2, ellipsize=Pango.EllipsizeMode.END, max_width_chars=12, natural_wrap_mode=Gtk.NaturalWrapMode.NONE)); self.ocena = etykieta('', 'karta-dol', visible=False, margin_top=1); v.append(self.ocena); self.append(v); self.ocen()
        self.b = Gtk.Button(valign=Gtk.Align.CENTER); self.b.add_css_class('wez'); self.b.connect('clicked', lambda _x: okno.akcja(self.p)); self.append(self.b); self.odswiez()
    def uzupelnij(self, p):
        """Dane, ktore przyszly z sieci do karty juz widocznej na ekranie."""
        self.p = p
        if p.get('pewny') and not self.znak: self.znak = True; self.n.append(Gtk.Image(icon_name='emblem-ok-symbolic', pixel_size=12, opacity=.55, tooltip_text=_('Opublikowany przez autora programu')))
    def ocen(self):
        s, n, _p = oceny.oceny.get(self.p['id'], (0, 0, None))
        if n: self.ocena.set_markup(f'<span foreground="#e0a11a" alpha="100%">★</span> <b>{liczba(s)}</b> · {skrot(n)}'); self.ocena.set_tooltip_text(_('Oceny: {}').format(n)); self.ocena.set_visible(True)
    def odswiez(self):
        u = flatpaki.stan.get(self.p['id']); self.b.set_sensitive(u is None); self.b.set_label(f'{int(u * 100)}%' if u is not None else _('Otwórz') if self.p['id'] in self.okno.mam else _('Pobierz'))

class Sklep(Adw.ApplicationWindow):
    def __init__(self, app, co=None):
        super().__init__(application=app, title='MistStore', width_request=360, height_request=420); styl.rozmiar_okna(self, 1140, 770)
        for k in ('mist', 'sklep'): self.add_css_class(k)
        self.mam = {}; self.karty = []; self.program = None; self.historia = []; self.widok = None; self.zapytanie = 0; self.zamkniete = False; self.cicho = False; self.nowsze = None; self.nazwy = {}; self.aktualizowane = set()
        # z lewej: wyszukiwarka, strony glowne i dzialy
        self.pole = Gtk.SearchEntry(placeholder_text=_('Szukaj programów i gier'), margin_start=12, margin_end=12, margin_bottom=8); self.pole.set_search_delay(280); self.pole.connect('search-changed', self.szukaj); self.pole.connect('stop-search', lambda _x: self.pole.set_text('')); self.pole.set_key_capture_widget(self)
        self.lista = Gtk.ListBox(); self.lista.add_css_class('navigation-sidebar'); self.wiersze = {}; self.odznaka = Gtk.Label(visible=False, valign=Gtk.Align.CENTER); self.odznaka.add_css_class('odznaka')
        for k, n, i in GLOWNE: self.wiersz(k, n, Gtk.Image(icon_name=i, pixel_size=17, margin_start=4, margin_end=3), self.odznaka if k == 'aktualizacje' else None)
        for k, n, i, kol, _f in KATEGORIE: self.wiersz(k, n, kafelek(i, kol, True))
        def naglowek(r, p):
            if p is not None and r.klucz == KATEGORIE[0][0]: l = etykieta(_('Kategorie'), 'dzial-boczny'); r.set_header(l)
        self.lista.set_header_func(naglowek); self.lista.connect('row-activated', lambda _x, r: self.pokaz(r.klucz))
        self.trwa = Gtk.Button(visible=False); self.trwa.add_css_class('trwa'); self.trwa_opis = etykieta('', ellipsize=Pango.EllipsizeMode.END); self.trwa_pasek = Gtk.ProgressBar(); v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=7); v.append(self.trwa_opis); v.append(self.trwa_pasek); self.trwa.set_child(v); self.trwa.connect('clicked', self.pokaz_trwajacy)
        t = Gtk.Box(spacing=9); t.append(Gtk.Image(icon_name='mistos-sklep', pixel_size=24)); l = Gtk.Label(label='MistStore'); l.add_css_class('heading'); t.append(l)
        w = Adw.ToolbarView(content=Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER, child=self.lista)); g = Adw.HeaderBar(show_title=False); g.pack_start(t); w.add_top_bar(g); w.add_top_bar(self.pole); w.add_bottom_bar(self.trwa); self.konto = sklep_profil.Konto(self); w.add_bottom_bar(self.konto)
        # z prawej: strona
        self.wst = Gtk.Button(icon_name='go-previous-symbolic', tooltip_text=_('Wstecz'), visible=False); self.wst.connect('clicked', lambda _x: self.wroc()); self.boczny = Gtk.Button(icon_name='sidebar-show-symbolic', tooltip_text=_('Kategorie'), visible=False); self.boczny.connect('clicked', lambda _x: self.podzial.set_show_content(False)); g = Adw.HeaderBar(show_title=False, show_back_button=False); g.pack_start(self.boczny); g.pack_start(self.wst)
        self.baner = Adw.Banner(title=_('Brak internetu. Widać tylko część programów.'), button_label=_('Spróbuj ponownie')); self.baner.connect('button-clicked', lambda _x: self.od_nowa())
        self.stos = Gtk.Stack(vexpand=True); self.dymki = Adw.ToastOverlay(child=self.stos); p = Adw.ToolbarView(content=self.dymki); p.add_top_bar(g); p.add_top_bar(self.baner)
        self.podzial = Adw.NavigationSplitView(sidebar=Adw.NavigationPage(title='MistStore', child=w), content=Adw.NavigationPage(title='MistStore', child=p), min_sidebar_width=224, max_sidebar_width=250, sidebar_width_fraction=.24)
        self.podzial.bind_property('collapsed', self.boczny, 'visible', 2); self.set_content(self.podzial); b = Adw.Breakpoint.new(Adw.BreakpointCondition.parse('max-width: 720sp')); b.add_setter(self.podzial, 'collapsed', True); self.add_breakpoint(b)
        self.waski = False; self.uklady = []; b = Adw.Breakpoint.new(Adw.BreakpointCondition.parse('max-width: 540sp')); b.add_setter(self.podzial, 'collapsed', True); b.connect('apply', lambda _x: self.zwez(True)); b.connect('unapply', lambda _x: self.zwez(False)); self.add_breakpoint(b)
        self.nr = 0; self.sluchacz = lambda i, u, bl: na_okno(self.postep, i, u, bl); flatpaki.sluchacze.append(self.sluchacz)
        mysz = Gtk.GestureClick(button=8); mysz.connect('pressed', lambda *_x: self.wst.get_visible() and self.wroc()); self.add_controller(mysz)
        self.connect('close-request', self.zamykanie); w_watku(oceny.wczytaj, self.sa_oceny); w_watku(istniejace, self.sprawdz_katalog); self.pokaz('start'); self.odswiez_moje(); self.sprawdz_nowsze()
        if co: self.otworz(co)
    def otworz(self, co):
        """Strona sklepu (@osiagniecia, @profil...) albo program o podanym identyfikatorze."""
        if co.startswith('@'): self.pokaz(co[1:])
        else: self.pokaz_program(WBUDOWANE.get(co) or {'id': co, 'nazwa': co.rsplit('.', 1)[-1], 'opis': '', 'ikona': None, 'autor': '', 'pewny': False})
    def sa_oceny(self, w, _b):
        if not w: return
        for k in self.karty: k.ocen()
        if self.widok == 'start' and not self.program: self.najlepsze()
        elif self.widok == 'oceniane' and not self.program: self.strona_ocen()
        elif self.program: self.ocena_programu()
    def sprawdz_katalog(self, w, _b):
        """Program wycofany z Flathub nie moze stac na polce: znika, zamiast pokazywac blad przy instalacji."""
        if not w: return
        _znikle.update(p[0] for p in KATALOG if p[0] not in w)
        for k in [k for k in self.karty if k.p['id'] in _znikle]: r = k.get_parent(); r and r.get_parent() and r.get_parent().remove(r); self.karty.remove(k)
    def zwez(self, w):
        """Waskie okno: mniejsze marginesy i tytuly, bloki jeden pod drugim."""
        self.waski = w; (self.add_css_class if w else self.remove_css_class)('waski')
        for f in self.uklady: f(w)
    def przy_szerokosci(self, f): self.uklady.append(f); f(self.waski)
    def wiersz(self, k, nazwa, ikona, dodatek=None):
        b = Gtk.Box(spacing=11); b.append(ikona); b.append(etykieta(_(nazwa), hexpand=True)); dodatek and b.append(dodatek); r = Gtk.ListBoxRow(child=b); r.klucz = k; self.wiersze[k] = r; self.lista.append(r)
    def zamykanie(self, _x):
        if flatpaki.stan:   # instalacja dokonczy sie w tle i pokaze powiadomienie
            self.zamkniete = True; self.set_visible(False); return True
        flatpaki.sluchacze.remove(self.sluchacz); return False
    def do_show(self): self.zamkniete = False; Adw.ApplicationWindow.do_show(self)

    # ------------------------------------------------ nawigacja
    def ustaw(self, v, szer=1080):
        s = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER, child=Adw.Clamp(child=v, maximum_size=szer, tightening_threshold=szer)); self.nr += 1; stary = self.stos.get_visible_child(); self.stos.add_named(s, str(self.nr)); self.stos.set_visible_child(s)
        if stary: self.stos.remove(stary)   # stara strona znika od razu, nic sie na siebie nie naklada
    def pokaz(self, widok, zapisz=True):
        if zapisz and self.widok is not None and (self.widok != widok or self.program): self.zapamietaj()
        self.widok = widok; self.program = None; self.karty = []; self.zapytanie += 1; self.wst.set_visible(bool(self.historia)); self.podzial.set_show_content(True); r = self.wiersze.get(widok); self.lista.select_row(r) if r else self.lista.unselect_all()
        if widok != 'wyniki' and self.pole.get_text(): self.cicho = True; self.pole.set_text('')
        if widok == 'wyniki': return
        (self.konto.add_css_class if widok == 'profil' else self.konto.remove_css_class)('tu')
        f = {'profil': lambda: sklep_profil.strona_profil(self), 'osiagniecia': lambda: sklep_profil.strona_osiagniecia(self), 'oceniane': self.strona_ocen, 'start': self.strona_start, 'moje': self.strona_moje, 'aktualizacje': self.strona_aktualizacje}.get(widok); f() if f else self.strona_listy(widok)
    def zapamietaj(self): self.historia.append(('program', self.program) if self.program else ('szukaj', self.ostatnie) if self.widok == 'wyniki' else self.widok); self.historia = self.historia[-40:]
    def wroc(self):
        cel = self.historia.pop() if self.historia else 'start'
        if isinstance(cel, tuple) and cel[0] == 'program': self.pokaz_program(cel[1], zapisz=False)
        elif isinstance(cel, tuple): self.cicho = True; self.pole.set_text(cel[1]); self.pokaz_wyniki(cel[1], zapisz=False)
        else: self.pokaz(cel, zapisz=False)
    def od_nowa(self):
        self.baner.set_revealed(False)
        if self.program: self.pokaz_program(self.program, zapisz=False)
        elif self.widok == 'wyniki': self.pokaz_wyniki(self.ostatnie, zapisz=False)
        else: self.pokaz(self.widok, zapisz=False)
    def siec(self, b): self.baner.set_revealed(bool(b))
    def kolumna(self): self.uklady = []; v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16); v.add_css_class('strona-sklepu'); return v
    def naglowek(self, v, t, opis='', dalej=None, glowny=False):
        h = Gtk.Box(spacing=12, margin_top=0 if glowny else 10); w = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1, hexpand=True); l = etykieta(t, 'naglowek-strony' if glowny else 'dzial', wrap=True); w.append(l); opis and w.append(etykieta(opis, 'dim-label', wrap=True)); h.append(w)
        if dalej: b = Gtk.Button(label=_('Zobacz wszystkie'), valign=Gtk.Align.CENTER); b.add_css_class('flat'); b.connect('clicked', lambda _x: self.pokaz(dalej)); h.append(b)
        v.append(h); h.tytul = l; return h
    def siatka(self, v, pozycje, kolumn=3):
        f = Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE, homogeneous=True, min_children_per_line=1, max_children_per_line=kolumn, column_spacing=10, row_spacing=10, valign=Gtk.Align.START); f.connect('child-activated', lambda _x, d: self.pokaz_program(d.get_child().p)); self.dosyp(f, pozycje); v.append(f); return f
    def dosyp(self, f, pozycje):
        nowe = []
        for p in pozycje: k = Karta(self, p); k.set_size_request(296, -1); f.append(Gtk.FlowBoxChild(child=k)); self.karty.append(k); nowe.append(k); self.nazwy[p['id']] = p['nazwa']
        mapa = {}
        for k in nowe: mapa.setdefault(k.p['id'], []).append(k)
        ikony_flathub.pobierz([i for i in mapa if not ikony_flathub.sciezka(i)], lambda i, p: na_okno(lambda: [k.ikona.ustaw(p) for k in mapa[i]] and False), {k.p['id']: k.p['ikona'] for k in nowe if k.p.get('ikona')})
    def szkielety(self, v, ile=6):
        f = Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE, homogeneous=True, min_children_per_line=1, max_children_per_line=3, column_spacing=10, row_spacing=10)
        for _i in range(ile): b = Gtk.Box(width_request=296); b.add_css_class('szkielet'); f.append(b)
        v.append(f); return f

    # ------------------------------------------------ strony z programami
    def strona_start(self):
        v = self.kolumna(); v.append(self.afisze()); self.naglowek(v, _('Na dobry początek')); self.siatka(v, [WBUDOWANE[i] for i in NA_START if i in WBUDOWANE and i not in _znikle]); nr = self.zapytanie; widziane = set(NA_START)
        for k in ('popularne', 'nafali', 'nowe'):
            m = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14); v.append(m); self.naglowek(m, _(KOLEKCJE[k][0]), _(KOLEKCJE[k][1]), k); szk = self.szkielety(m, 3)
            def przyszlo(w, b, m=m, szk=szk):
                if nr != self.zapytanie: return
                m.remove(szk)
                if not w: m.set_visible(False); self.siec(b); return
                wyb = [p for p in w if p['id'] not in widziane][:6]; widziane.update(p['id'] for p in wyb); self.siatka(m, wyb)
            w_watku(kolekcja, przyszlo, k)
        self.polka_ocen = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14, visible=False); v.append(self.polka_ocen); self.najlepsze()
        self.naglowek(v, _('Do grania'), '', 'gry'); self.siatka(v, [z_katalogu(p) for p in katalog() if p[3] == 'gry'][:6]); self.ustaw(v)
    def oceniane(self, ile): return [z_katalogu(p) for p in sorted((p for p in katalog() if oceny.waga(p[0])), key=lambda p: -oceny.waga(p[0]))[:ile]]
    def najlepsze(self):
        w = [p for p in self.oceniane(20) if p['id'] not in NA_START][:6]
        if len(w) < 3 or self.polka_ocen.get_visible(): return
        self.polka_ocen.set_visible(True); self.naglowek(self.polka_ocen, _(KOLEKCJE['oceniane'][0]), _(KOLEKCJE['oceniane'][1]), 'oceniane'); self.siatka(self.polka_ocen, w)
    def strona_ocen(self):
        self.karty = []; v = self.kolumna(); w = self.oceniane(60); self.naglowek(v, _(KOLEKCJE['oceniane'][0]), _(KOLEKCJE['oceniane'][1]), glowny=True)
        if w: self.siatka(v, w)
        else: v.append(Adw.StatusPage(icon_name='starred-symbolic', title=_('Oceny jeszcze się nie wczytały'), description=_('Do pobrania ocen potrzebny jest internet.')))
        self.ustaw(v)
    def afisze(self):
        s = Gtk.Stack(transition_type=Gtk.StackTransitionType.NONE if LEKKO else Gtk.StackTransitionType.SLIDE_LEFT_RIGHT, transition_duration=420); n = len(AFISZE); ik = {}; kr = Gtk.Box(spacing=6, halign=Gtk.Align.CENTER, valign=Gtk.Align.END, margin_bottom=14)
        for i, (ident, haslo, barwa) in enumerate(AFISZE):
            p = WBUDOWANE[ident]; o = Gtk.Overlay(child=Fale(*BARWY[barwa], 216), overflow=Gtk.Overflow.HIDDEN); o.add_css_class('afisz'); b = Gtk.Box(spacing=26, margin_start=40, margin_end=40, valign=Gtk.Align.CENTER); im = IkonaProgramu(zastepcza(p, 104), ident, 104); ik[ident] = im; b.append(im); self.przy_szerokosci(lambda w, b=b, im=im: (im.set_visible(not w), b.set_margin_start(22 if w else 40), b.set_margin_end(22 if w else 40)))
            t = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4, valign=Gtk.Align.CENTER, hexpand=True); t.append(etykieta(p['nazwa'], 'afisz-nad')); t.append(etykieta(_(haslo), 'afisz-tytul', wrap=True))
            g = Gtk.Button(label=_('Zobacz'), halign=Gtk.Align.START, margin_top=10); g.add_css_class('afisz-przycisk'); g.connect('clicked', lambda _x, p=p: self.pokaz_program(p)); t.append(g); b.append(t); o.add_overlay(b); s.add_named(o, str(i))
            d = Gtk.Button(valign=Gtk.Align.CENTER); d.add_css_class('afisz-kropka'); d.connect('clicked', lambda _x, i=i: s.set_visible_child_name(str(i))); kr.append(d)
        def zaznacz(*_x):
            d = kr.get_first_child(); i = 0
            while d: (d.add_css_class if str(i) == s.get_visible_child_name() else d.remove_css_class)('tu'); d = d.get_next_sibling(); i += 1
        s.connect('notify::visible-child', zaznacz); zaznacz()
        def dalej():
            if not s.get_root(): return False
            if s.get_mapped(): s.set_visible_child_name(str((int(s.get_visible_child_name()) + 1) % n))
            return True
        GLib.timeout_add(7000, dalej); ikony_flathub.pobierz([i for i in ik if not ikony_flathub.sciezka(i)], lambda i, p: na_okno(ik[i].ustaw, p)); c = Gtk.Overlay(child=s); c.add_overlay(kr); return c
    def strona_listy(self, k):
        """Kolekcja (popularne, nowosci...) albo dzial: sortowanie, filtry i kolejne strony."""
        v = self.kolumna(); dz = next((x for x in KATEGORIE if x[0] == k), None); moje = [z_katalogu(p) for p in katalog() if p[3] == k] if dz else []; nr = self.zapytanie; stan = {'strona': 1, 'wszystko': list(moje), 'koniec': False}
        pyt = (lambda s: kategoria(dz[4], s)) if dz else (lambda s: kolekcja(k, s, 60)); h = self.naglowek(v, _(dz[1] if dz else KOLEKCJE[k][0]), '' if dz else _(KOLEKCJE[k][1]), glowny=True)
        SORT = [('domyslne', _('Polecane') if dz else _('Domyślnie')), ('pobran', _('Najpopularniejsze')), ('ocena', _('Najlepiej oceniane')), ('nazwa', _('Nazwa: A–Z')), ('dodany', _('Najnowsze')), ('zmieniony', _('Ostatnio zmienione'))]
        wyb = Gtk.DropDown.new_from_strings([n for _k, n in SORT]); wyb.set_valign(Gtk.Align.CENTER); wyb.set_tooltip_text(_('Kolejność')); pew, wol = Gtk.ToggleButton(label=_('Od autora')), Gtk.ToggleButton(label=_('Otwarte'))
        pew.set_tooltip_text(_('Tylko programy opublikowane przez ich autorów')); wol.set_tooltip_text(_('Tylko programy z otwartym kodem'))
        r = Adw.WrapBox(child_spacing=8, line_spacing=8); v.append(r); r.append(wyb)
        for b in (pew, wol): b.add_css_class('zakladka'); b.set_valign(Gtk.Align.CENTER); r.append(b)
        f = self.siatka(v, []); szk = self.szkielety(v, 6); wiecej = Gtk.Button(label=_('Pokaż więcej'), halign=Gtk.Align.CENTER, visible=False, margin_top=8); wiecej.add_css_class('pill'); v.append(wiecej); pusto = tekst(_('Żaden program nie pasuje do filtrów.'), 'dim-label'); pusto.set_visible(False); v.append(pusto)
        def widoczne():
            w = [p for p in stan['wszystko'] if (not pew.get_active() or p.get('pewny')) and (not wol.get_active() or p.get('wolny'))]; s = SORT[wyb.get_selected()][0]
            return w if s == 'domyslne' else sorted(w, key=(lambda p: zwykly(p['nazwa'])) if s == 'nazwa' else (lambda p: -oceny.waga(p['id'])) if s == 'ocena' else (lambda p: -(p.get(s) or 0)))
        def uloz(*_x): f.remove_all(); self.karty = []; w = widoczne(); self.dosyp(f, w); pusto.set_visible(not w and not szk.get_parent())
        def przyszlo(w, b):
            if nr != self.zapytanie: return
            if szk.get_parent(): v.remove(szk)
            wiecej.set_sensitive(True); self.siec(b); znane = {p['id']: i for i, p in enumerate(stan['wszystko'])}; nowe = []
            for p in w or []:
                p = {**p, 'kat': k if dz else None}
                if p['id'] in znane: i = znane[p['id']]; stan['wszystko'][i] = {**p, 'nazwa': stan['wszystko'][i]['nazwa'], 'opis': stan['wszystko'][i]['opis']}
                else: nowe.append(p)
            if b is not None and not nowe and not stan['wszystko']: nowe = [z_katalogu(p) for p in katalog()][:40]   # bez internetu: programy z katalogu w systemie zamiast pustej strony
            stan['wszystko'] += nowe; stan['koniec'] = b is not None or len(w or []) < 60; wiecej.set_visible(not stan['koniec'])
            if wyb.get_selected() == 0 and not pew.get_active() and not wol.get_active():   # karty, ktore juz widac, zostaja na miejscu; nowe dochodza na dole
                pelne = {p['id']: p for p in stan['wszystko']}; [x.uzupelnij(pelne[x.p['id']]) for x in self.karty if x.p['id'] in pelne]; self.dosyp(f, nowe)
            else: uloz()
        def pobierz(s):
            """Raz otwarty dzial pamietamy 10 minut, wiec powrot do niego nie wczytuje sie od nowa."""
            z = _pamiec.get((k, s))
            if z and GLib.get_monotonic_time() - z[0] < 600_000_000: przyszlo(z[1], None); return
            w_watku(pyt, lambda w, b: (b is None and w and _pamiec.__setitem__((k, s), (GLib.get_monotonic_time(), w)), przyszlo(w, b)) and False, s)
        def nastepna(_x): stan['strona'] += 1; wiecej.set_sensitive(False); pobierz(stan['strona'])
        wiecej.connect('clicked', nastepna); wyb.connect('notify::selected', uloz); pew.connect('toggled', uloz); wol.connect('toggled', uloz); self.dosyp(f, moje); pobierz(1); self.ustaw(v)
    def szukaj(self, _x):
        if self.cicho: self.cicho = False; return
        q = self.pole.get_text().strip()
        if q: self.pokaz_wyniki(q)
        elif self.widok == 'wyniki': self.historia = [h for h in self.historia if not isinstance(h, tuple) or h[0] != 'szukaj']; self.pokaz('start', zapisz=False)
    def pokaz_wyniki(self, q, zapisz=True):
        if zapisz and (self.widok != 'wyniki' or self.program): self.zapamietaj()
        self.pokaz('wyniki', zapisz=False); self.ostatnie = q; v = self.kolumna(); h = self.naglowek(v, _('Wyniki dla „{}”').format(q), glowny=True); s = zwykly(q).split()
        lok = sorted((z_katalogu(p) for p in katalog() if all(re.search(r'(^|[^a-z0-9])' + re.escape(k), zwykly(p[1] + ' ' + p[2] + ' ' + _(p[2]) + ' ' + p[0])) for k in s)), key=lambda p: not zwykly(p['nazwa']).startswith(s[0])); f = self.siatka(v, lok); nr = self.zapytanie; szk = self.szkielety(v, 3)
        def przyszlo(w, b):
            if nr != self.zapytanie: return
            v.remove(szk); mam = {p['id'] for p in lok}; nowe = [p for p in w or [] if p['id'] not in mam]; self.dosyp(f, nowe); self.siec(b)
            if not b and not nowe and not lok: h.tytul.set_label(_('Nic nie znaleziono dla „{}”').format(q)); v.append(etykieta(_('Sprawdź pisownię albo wpisz, do czego program ma służyć, na przykład „edytor zdjęć”.'), 'dim-label', wrap=True))
            if silnik_ai.gotowy(): g = Gtk.Button(label=_('Nie to? Poproś MistAI o polecenie programu'), halign=Gtk.Align.CENTER, margin_top=8); g.add_css_class('pill'); g.connect('clicked', lambda _x: zapytaj_ai(_('Szukam w MistStore programu: {}. Co polecasz i jak się nazywa?').format(q))); v.append(g)
        w_watku(szukaj, przyszlo, q); self.ustaw(v)

    # ------------------------------------------------ zainstalowane i aktualizacje
    def odswiez_moje(self):
        def przyszlo(w, _b):
            if w is not None and w == self.mam and self.karty: return
            self.mam = w or {}
            for k in self.karty: k.odswiez()
            if self.program: self.przyciski()
            elif self.widok == 'moje': self.strona_moje()
        w_watku(flatpaki.zainstalowane, przyszlo)
    def rzad(self, ident, nazwa, opis, *koncowki):
        r = Adw.ActionRow(title=GLib.markup_escape_text(nazwa), subtitle=GLib.markup_escape_text(opis), activatable=True); im = IkonaProgramu(zastepcza({'id': ident}, 42), ident, 42); im.set_margin_top(8); im.set_margin_bottom(8); r.add_prefix(im)
        if not ikony_flathub.sciezka(ident): ikony_flathub.pobierz([ident], lambda _i, s: na_okno(im.ustaw, s))
        for k in koncowki: k.set_valign(Gtk.Align.CENTER); r.add_suffix(k)
        r.connect('activated', lambda _x: self.pokaz_program({**WBUDOWANE.get(ident, {'opis': '', 'ikona': None, 'autor': '', 'pewny': False, 'kat': None}), 'id': ident, 'nazwa': nazwa})); self.nazwy[ident] = nazwa; return r
    def strona_moje(self):
        """Biblioteka: zainstalowane programy z czasem uzycia, jak na Steam."""
        v = self.kolumna(); w = list(self.mam.items()); razem = sum(x[1][2] for x in w); p = profil.aktywny(); cz = profil.stan(p['id'])['czas'] if p else {}; self.naglowek(v, _('Biblioteka'), _('Programy: {} · zajmują {}').format(len(w), rozmiar(razem)) if w else '', glowny=True)
        if not w:
            b = Gtk.Button(label=_('Odkrywaj programy'), halign=Gtk.Align.CENTER); b.add_css_class('pill'); b.connect('clicked', lambda _x: self.pokaz('start')); v.append(Adw.StatusPage(icon_name='mistos-sklep', title=_('Jeszcze nic tu nie ma'), description=_('Programy zainstalowane w MistStore pojawią się tutaj.'), child=b)); self.ustaw(v, 780); return
        gra = lambda i: bool(cz.get(i, {}).get('g')) or WBUDOWANE.get(i, {}).get('kat') == 'gry' or 'Game' in flatpaki.kategorie(i); r = Adw.WrapBox(child_spacing=8, line_spacing=8); v.append(r); wyb = Gtk.DropDown.new_from_strings([_('Ostatnio używane'), _('Najdłużej używane'), _('Nazwa: A–Z'), _('Największe')]); wyb.set_selected(0 if cz else 2); r.append(wyb); wsz, gry = Gtk.ToggleButton(label=_('Wszystkie'), active=True), Gtk.ToggleButton(label=_('Gry')); gry.set_group(wsz)
        for b in (wsz, gry): b.add_css_class('zakladka'); r.append(b)
        l = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE); l.add_css_class('boxed-list'); l.set_placeholder(Gtk.Label(label=_('Nie masz jeszcze żadnej gry.'), margin_top=26, margin_bottom=26, css_classes=['dim-label'])); v.append(l)
        def uloz(*_x):
            l.remove_all(); s = wyb.get_selected()
            for i, (n, wer, roz) in sorted((x for x in w if not gry.get_active() or gra(x[0])), key=(lambda x: -(cz.get(x[0], {}).get('o') or 0)) if s == 0 else (lambda x: -(cz.get(x[0], {}).get('s') or 0)) if s == 1 else (lambda x: zwykly(x[1][0])) if s == 2 else (lambda x: -x[1][2])):
                o = Gtk.Button(label=_('Otwórz')); o.add_css_class('wez'); o.connect('clicked', lambda _x, i=i: flatpaki.otworz(i)); u = Gtk.Button(icon_name='user-trash-symbolic', tooltip_text=_('Usuń')); u.add_css_class('flat'); u.connect('clicked', lambda _x, i=i, n=n: self.pytaj_usun({'id': i, 'nazwa': n})); c = cz.get(i); l.append(self.rzad(i, n, ' · '.join(x for x in ((profil.godziny(c.get('s', 0)) + ' · ' + sklep_profil.kiedy_uzyty(c.get('o'))) if c else '', rozmiar(roz)) if x), o, u))
        wyb.connect('notify::selected', uloz); gry.connect('toggled', uloz); uloz()
        if not p: v.append(etykieta(_('Zaloguj się na dole z lewej, żeby widzieć czas w grach i programach.'), 'dim-label', wrap=True))
        self.ustaw(v, 780)
    def sprawdz_nowsze(self):
        def przyszlo(w, b):
            self.nowsze = ('blad', b) if b else w; n = len([x for x in w or [] if x[4]]); self.odznaka.set_label(str(n)); self.odznaka.set_visible(n > 0)
            if self.widok == 'aktualizacje' and not self.program: self.strona_aktualizacje()
        self.nowsze = None; w_watku(flatpaki.do_aktualizacji, przyszlo)
    def strona_aktualizacje(self):
        v = self.kolumna(); w = self.nowsze; app = [x for x in w if x[4]] if isinstance(w, list) else []; reszta = [x for x in w if not x[4]] if isinstance(w, list) else []; h = self.naglowek(v, _('Aktualizacje'), _('Programy z MistStore. System aktualizuje MistUpdate.'), glowny=True)
        if 'aktualizacje' in flatpaki.stan: v.append(Adw.StatusPage(icon_name='folder-download-symbolic', title=_('Aktualizuję programy…'), description=_('Możesz dalej korzystać z komputera.')))
        elif w is None: v.append(Adw.StatusPage(child=Adw.Spinner(width_request=42, height_request=42), title=_('Sprawdzam nowe wersje…')))
        elif not app and not reszta:
            zle = isinstance(w, tuple); b = Gtk.Button(label=_('Sprawdź ponownie'), halign=Gtk.Align.CENTER); b.add_css_class('pill'); b.connect('clicked', lambda _x: (self.sprawdz_nowsze(), self.strona_aktualizacje())); v.append(Adw.StatusPage(icon_name='network-offline-symbolic' if zle else 'object-select-symbolic', title=_('Nie udało się sprawdzić') if zle else _('Wszystko aktualne'), description=_('Sprawdź połączenie z internetem i spróbuj ponownie.') if zle else _('Każdy program ma najnowszą wersję.'), child=b))
        else:
            b = Gtk.Button(label=_('Aktualizuj wszystko'), valign=Gtk.Align.CENTER); b.add_css_class('glowny'); b.add_css_class('suggested-action'); b.connect('clicked', lambda _x: self.aktualizuj('aktualizacje', [x[5] for x in w])); h.append(b); l = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE); l.add_css_class('boxed-list'); v.append(l)
            for i, n, wer, ile, _a, ref in app: a = Gtk.Button(label=_('Aktualizuj')); a.add_css_class('wez'); a.connect('clicked', lambda _x, i=i, ref=ref: self.aktualizuj(i, [ref])); l.append(self.rzad(i, n, f'{wer} · {rozmiar(ile)}'.strip(' ·'), a))
            if reszta: r = Adw.ActionRow(title=_('Wspólne składniki programów') + f' ({len(reszta)})', subtitle=rozmiar(sum(x[3] for x in reszta))); r.add_prefix(kafelek('application-x-addon-symbolic', 'szary')); l.append(r)
        self.ustaw(v, 780)
    def aktualizuj(self, ident, refy):
        self.aktualizowane.add(ident); self.nazwy.setdefault('aktualizacje', _('Aktualizacje')); flatpaki.stan[ident] = 0.0; self.postep(ident, 0.0, None)
        if ident == 'aktualizacje': self.strona_aktualizacje()
        def praca():
            try: flatpaki.aktualizuj(ident, refy)
            except Exception: pass   # przyczyne pokazuje postep()
        threading.Thread(target=praca, daemon=True).start()

    # ------------------------------------------------ strona programu
    def pokaz_program(self, p, zapisz=True):
        if zapisz: self.zapamietaj()
        p = z_kategoria(p); self.zapytanie += 1; nr = self.zapytanie; self.karty = []; self.program = p; self.nazwy[p['id']] = p['nazwa']; self.wst.set_visible(True); self.podzial.set_show_content(True); v = self.kolumna(); v.set_spacing(22)
        h = Gtk.Box(spacing=22, margin_top=6); im = IkonaProgramu(zastepcza(p, 112), p['id'], 112); im.set_halign(Gtk.Align.START); im.set_valign(Gtk.Align.START); h.append(im); self.przy_szerokosci(lambda w: (h.set_orientation(Gtk.Orientation.VERTICAL if w else Gtk.Orientation.HORIZONTAL), h.set_spacing(12 if w else 22)))
        if not ikony_flathub.sciezka(p['id']): ikony_flathub.pobierz([p['id']], lambda _i, s: na_okno(im.ustaw, s), {p['id']: p['ikona']} if p.get('ikona') else None)
        t = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=3, valign=Gtk.Align.CENTER, hexpand=True); l = etykieta(p['nazwa'], 'tytul-programu', wrap=True); t.append(l); a = Gtk.Box(spacing=6); autor = etykieta(p['autor'], 'dim-label', ellipsize=Pango.EllipsizeMode.END); a.append(autor); pewny = Gtk.Image(icon_name='emblem-ok-symbolic', pixel_size=13, opacity=.6, visible=bool(p.get('pewny')), tooltip_text=_('Opublikowany przez autora programu')); a.append(pewny); t.append(a); o = etykieta(p['opis'], wrap=True, margin_top=3); t.append(o)
        b = Gtk.Box(spacing=10, margin_top=12); self.b1 = Gtk.Button(valign=Gtk.Align.CENTER); self.b1.add_css_class('glowny'); self.b1.add_css_class('suggested-action'); self.b1.connect('clicked', lambda _x: self.akcja(self.program or p)); self.b2 = Gtk.Button(label=_('Usuń'), valign=Gtk.Align.CENTER); self.b2.add_css_class('glowny'); self.b2.connect('clicked', lambda _x: self.pytaj_usun(p))
        self.pasek = Gtk.ProgressBar(hexpand=True, valign=Gtk.Align.CENTER, visible=False); self.ile = Gtk.Label(visible=False, width_chars=5); self.ile.add_css_class('heading'); self.stop = Gtk.Button(icon_name='window-close-symbolic', tooltip_text=_('Anuluj'), visible=False, valign=Gtk.Align.CENTER); self.stop.add_css_class('circular'); self.stop.connect('clicked', lambda _x: flatpaki.anuluj(p['id']))
        for x in (self.b1, self.b2, self.pasek, self.ile, self.stop): b.append(x)
        t.append(b); h.append(t); v.append(h); self.przyciski()
        if p.get('kat') == 'gry' and w_maszynie():
            u = Gtk.Box(spacing=12); u.add_css_class('uwaga'); u.append(Gtk.Image(icon_name='dialog-warning-symbolic')); u.append(etykieta(_('To maszyna wirtualna bez prawdziwej karty graficznej. Gry 3D mogą się tu nie uruchomić, na zwykłym komputerze działają.'), wrap=True, hexpand=True)); v.append(u)
        fakty = Gtk.Box(homogeneous=True, visible=False); fakty.add_css_class('fakty'); v.append(Gtk.ScrolledWindow(vscrollbar_policy=Gtk.PolicyType.NEVER, hscrollbar_policy=Gtk.PolicyType.EXTERNAL, child=fakty)); pola = {}
        for k, n in (('ocena', _('Ocena')), ('pobran', _('Instalacje w miesiącu')), ('waga', _('Do pobrania')), ('wersja', _('Wersja')), ('wiek', _('Wiek')), ('kod', _('Licencja'))): x = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=3, visible=False); x.append(Gtk.Label(label=n, css_classes=['fakt-nazwa'])); y = Gtk.Label(css_classes=['fakt'], ellipsize=Pango.EllipsizeMode.END if k == 'wersja' else Pango.EllipsizeMode.NONE, max_width_chars=14, width_chars=5 if k == 'wersja' else -1); x.append(y); fakty.append(x); pola[k] = (x, y)
        def fakt(k, w):
            if w: pola[k][1].set_label(str(w)); pola[k][0].set_visible(True); fakty.set_visible(True)
        fakt('pobran', p.get('pobran') and skrot(p['pobran'])); self.fakt = fakt
        czesci = {k: Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10) for k in ('zdjecia', 'opis', 'nowe', 'oceny', 'prawa', 'info', 'podobne')}
        for x in czesci.values(): v.append(x)
        self.miejsce_ocen = czesci['oceny']; self.ocena_programu()
        def puste(*_x): [x.set_visible(x.get_first_child() is not None) for x in czesci.values()]   # pusta czesc zostawialaby dziure
        puste()
        w_watku(oceny.opinie, lambda w, _b: self.pokaz_opinie(w) if nr == self.zapytanie and w else None, p['id'])
        def przyszlo(d, bl):
            if nr != self.zapytanie: return
            self.siec(bl)
            if not d: return
            pew = bool((d.get('metadata') or {}).get('flathub::verification::verified')); self.program = {**p, 'ref': (d.get('bundle') or {}).get('value')}; l.set_label(d.get('name') or p['nazwa']); o.set_label(d.get('summary') or p['opis']); autor.set_label(d.get('developer_name') or ''); pewny.set_visible(pew)
            self.zdjecia(czesci['zdjecia'], d.get('screenshots') or [], nr); self.zwijany(czesci['opis'], '', oczysc(d.get('description') or ''), 7); r = (d.get('releases') or [{}])[0]; fakt('wersja', r.get('version')); fakt('kod', _('Otwarta') if d.get('is_free_license') else _('Własnościowa')); wiek = wiek_z(d.get('content_rating_details')); fakt('wiek', wiek)
            if r.get('version'): self.zwijany(czesci['nowe'], _('Co nowego'), GLib.markup_escape_text(' · '.join(x for x in (_('Wersja') + ' ' + r['version'], kiedy(r.get('timestamp'))) if x)) + ('\n\n' + oczysc(r['description']) if r.get('description') else ''), 5)
            g = Adw.PreferencesGroup(title=_('Informacje')); czesci['info'].append(g); ad = d.get('urls') or {}
            for n, w in ((_('Licencja'), 'LicenseRef' in (d.get('project_license') or '') and _('Własnościowa') or d.get('project_license')), (_('Identyfikator'), p['id'])): w and g.add(Adw.ActionRow(title=n, subtitle=GLib.markup_escape_text(w), subtitle_selectable=True, css_classes=['property']))
            for k, n in (('homepage', _('Strona internetowa')), ('help', _('Pomoc')), ('bugtracker', _('Zgłoś błąd')), ('donation', _('Wesprzyj autora'))):
                if str(ad.get(k, '')).startswith('https://'): r = Adw.ActionRow(title=n, subtitle=GLib.markup_escape_text(ad[k].removeprefix('https://').rstrip('/')), activatable=True); r.add_suffix(Gtk.Image(icon_name='adw-external-link-symbolic')); r.connect('activated', lambda _x, u=ad[k]: Gtk.UriLauncher(uri=u).launch(self)); g.add(r)
        def waga(d, _b):
            if nr != self.zapytanie or not d: return
            fakt('waga', rozmiar(d.get('download_size'))); pr = uprawnienia((d.get('metadata') or {}).get('permissions') or {}); g = Adw.PreferencesGroup(title=_('Do czego ma dostęp'), description=_('Program działa w izolacji i widzi tylko to, co jest na liście.')); czesci['prawa'].append(g)
            for ik, kol, n, op in pr: r = Adw.ActionRow(title=n, subtitle=op); r.add_prefix(kafelek(ik, kol)); g.add(r)
        def podobne(w, _b):
            wyb = [x for x in w or [] if x['id'] != p['id']][:6]
            if nr == self.zapytanie and wyb: self.naglowek(czesci['podobne'], _('Podobne programy'), '', p['kat']); self.siatka(czesci['podobne'], [{**x, 'kat': p['kat']} for x in wyb])
        w_watku(szczegoly, lambda *x: (przyszlo(*x), puste()), p['id']); w_watku(wielkosc, lambda *x: (waga(*x), puste()), p['id'])
        if p.get('kat'): w_watku(kategoria, lambda *x: (podobne(*x), puste()), next(x[4] for x in KATEGORIE if x[0] == p['kat']))
        self.ustaw(v, 900)
    def ocena_programu(self):
        """Srednia, rozklad glosow i wlasna ocena; opinie dochodza pod spodem, gdy odpowie baza."""
        m = self.miejsce_ocen; p = self.program
        while m.get_first_child(): m.remove(m.get_first_child())
        s, n, roz = oceny.oceny.get(p['id'], (0, 0, None)); h = self.naglowek(m, _('Oceny i opinie')); b = Gtk.Button(label=_('Oceń program'), valign=Gtk.Align.CENTER); b.add_css_class('wez'); b.connect('clicked', lambda _x: self.napisz_opinie()); h.append(b)
        if n:
            self.fakt('ocena', f'{liczba(s)} ★'); r = Gtk.Box(spacing=26); l = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, valign=Gtk.Align.CENTER); l.append(Gtk.Label(label=liczba(s), css_classes=['duza-ocena'])); g = Gtk.Label(); g.set_markup(gwiazdki(s)); l.append(g); l.append(Gtk.Label(label=_('Oceny: {}').format(n), css_classes=['karta-dol'])); r.append(l)
            v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=5, valign=Gtk.Align.CENTER, hexpand=True)
            for i in range(5, 0, -1): w = Gtk.Box(spacing=9); w.append(Gtk.Label(label=str(i), width_chars=1, css_classes=['karta-dol'])); x = Gtk.ProgressBar(fraction=roz[i - 1] / n, hexpand=True, valign=Gtk.Align.CENTER); x.add_css_class('slupek'); w.append(x); v.append(w)
            r.append(v); m.append(r)
        else: m.append(etykieta(_('Nikt jeszcze nie ocenił tego programu.'), 'dim-label', wrap=True))
        ja = oceny.moje().get(p['id'])
        if ja: x = etykieta('', 'ocena'); x.set_markup(GLib.markup_escape_text(_('Twoja ocena:')) + ' ' + gwiazdki(ja[0])); m.append(x)
    def pokaz_opinie(self, w):
        lista = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10); self.miejsce_ocen.append(lista); wiecej = Gtk.Button(label=_('Więcej opinii'), halign=Gtk.Align.START); wiecej.add_css_class('flat'); self.miejsce_ocen.append(wiecej); stan = [0]
        def dodaj(*_x):
            for o in w[stan[0]:stan[0] + 4]:
                k = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4); k.add_css_class('opinia'); g = Gtk.Box(spacing=8); s = Gtk.Label(); s.set_markup(gwiazdki(o['rating'] / 20)); g.append(s); g.append(etykieta(' · '.join(x for x in (o.get('user_display') or '', kiedy(o.get('date_created'))) if x), 'karta-dol', hexpand=True, ellipsize=Pango.EllipsizeMode.END)); k.append(g)
                k.append(etykieta(str(o['summary'])[:120], 'opinia-tytul', wrap=True)); self.zwijany(k, '', GLib.markup_escape_text(str(o.get('description') or '')[:3000]), 4); lista.append(k)
            stan[0] += 4; wiecej.set_visible(stan[0] < len(w))
        wiecej.connect('clicked', dodaj); dodaj()
    def napisz_opinie(self):
        """Sama ocena zostaje na tym komputerze; opinia ze zgoda uzytkownika trafia do publicznej bazy."""
        p = self.program; stan = [(oceny.moje().get(p['id']) or [0])[0]]; d = Adw.AlertDialog(heading=_('Oceń {}').format(p['nazwa'])); v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14); g = Gtk.Box(halign=Gtk.Align.CENTER, spacing=2); przy = []
        def ustaw(n):
            stan[0] = n
            for i, b in enumerate(przy): (b.add_css_class if i < n else b.remove_css_class)('jest')
            d.set_response_enabled('tak', n > 0)
        for i in range(5): b = Gtk.Button(label='★', tooltip_text=str(i + 1)); b.add_css_class('gwiazdka'); b.connect('clicked', lambda _x, i=i: ustaw(i + 1)); przy.append(b); g.append(b)
        v.append(g); gr = Adw.PreferencesGroup(description=_('Tytuł i opis są nieobowiązkowe. Jeśli je wpiszesz, opinia trafi do publicznej bazy GNOME i zobaczą ją użytkownicy innych Linuksów.')); ty, op, po = Adw.EntryRow(title=_('Tytuł')), Adw.EntryRow(title=_('Opis')), Adw.EntryRow(title=_('Podpis')); po.set_text(podpis_profilu())
        for x in (ty, op, po): gr.add(x)
        v.append(gr); d.set_extra_child(v); d.add_response('nie', _('Anuluj')); d.add_response('tak', _('Zapisz')); d.set_response_appearance('tak', Adw.ResponseAppearance.SUGGESTED); ustaw(stan[0])
        def gotowe(_d, r):
            if r != 'tak': return
            n, a, b, c = stan[0], ty.get_text().strip(), op.get_text().strip(), po.get_text().strip() or _('Użytkownik MistOS'); oceny.zapisz_moja(p['id'], n); profil.dodaj('oceny'); self.ocena_programu()
            if not a or not b: self.dymki.add_toast(Adw.Toast(title=_('Ocena zapisana na tym komputerze'))); return
            w_watku(oceny.opublikuj, lambda w, bl: blad(self, _('Nie udało się wysłać opinii'), str(bl or w)) if bl or w else self.dymki.add_toast(Adw.Toast(title=_('Dziękujemy, opinia wysłana'))), p['id'], '', n, a, b, c)
        d.connect('response', gotowe); d.present(self)
    def zwijany(self, v, tytul, markup, linie):
        """Dluzszy tekst: kilka linii i przycisk Wiecej."""
        if not markup: return
        tytul and v.append(etykieta(tytul, 'dzial')); l = Gtk.Label(xalign=0, wrap=True, selectable=False, lines=linie, ellipsize=Pango.EllipsizeMode.END); l.add_css_class('body'); l.set_markup(markup); v.append(l)
        if markup.count('\n') + len(markup) / 105 > linie:
            b = Gtk.Button(label=_('Więcej'), halign=Gtk.Align.START); b.add_css_class('flat')
            def zmien(_x): zw = l.get_lines() > 0; l.set_lines(-1 if zw else linie); l.set_ellipsize(Pango.EllipsizeMode.NONE if zw else Pango.EllipsizeMode.END); b.set_label(_('Mniej') if zw else _('Więcej'))
            b.connect('clicked', zmien); v.append(b)
    def zdjecia(self, v, lista, nr):
        adresy = []
        for z in lista[:8]:
            r = [x for x in z.get('sizes') or [] if str(x.get('src', '')).startswith(ikony_flathub.SKAD) and str(x.get('width', '')).isdigit()]
            if r: adresy.append((min(r, key=lambda x: abs(int(x['width']) - 752))['src'], max(r, key=lambda x: int(x['width']) if int(x['width']) <= 1600 else 0)['src']))
        if not adresy: return
        k = Adw.Carousel(spacing=14, allow_scroll_wheel=False); kr = Adw.CarouselIndicatorDots(carousel=k); ov = Gtk.Overlay(child=k); v.append(ov)
        if len(adresy) > 1:
            v.append(kr)
            for ik, w, d in (('go-previous-symbolic', Gtk.Align.START, -1), ('go-next-symbolic', Gtk.Align.END, 1)): s = Gtk.Button(icon_name=ik, halign=w, valign=Gtk.Align.CENTER, margin_start=12, margin_end=12); s.add_css_class('strzalka'); s.connect('clicked', lambda _x, d=d: k.scroll_to(k.get_nth_page(max(0, min(len(adresy) - 1, round(k.get_position()) + d))), True)); ov.add_overlay(s)
        def obraz(p, a):
            def przyszlo(b, _b):
                if not b or not p.get_root(): return
                try: p.set_paintable(Gdk.Texture.new_from_bytes(GLib.Bytes.new(b))); p.remove_css_class('szkielet')
                except GLib.Error: pass
            w_watku(lambda a: ikony_flathub.otworz(a).read(16_000_000), przyszlo, a)
        def powieksz(a): d = Adw.Dialog(content_width=1200, content_height=760, title=_('Zdjęcie')); p = Gtk.Picture(content_fit=Gtk.ContentFit.CONTAIN, vexpand=True, margin_start=8, margin_end=8, margin_bottom=8); w = Adw.ToolbarView(content=p); w.add_top_bar(Adw.HeaderBar(show_title=False)); d.set_child(w); d.present(self); obraz(p, a)
        for maly, duzy in adresy:
            p = Gtk.Picture(content_fit=Gtk.ContentFit.CONTAIN, height_request=372, hexpand=True, cursor=Gdk.Cursor.new_from_name('zoom-in')); p.add_css_class('zdjecie'); p.add_css_class('szkielet'); self.przy_szerokosci(lambda w, p=p: p.set_size_request(-1, 196 if w else 372)); g = Gtk.GestureClick(); g.connect('released', lambda *_x, a=duzy: powieksz(a)); p.add_controller(g); k.append(p); GLib.idle_add(lambda p=p, a=maly: obraz(p, a) and False)
    def przyciski(self):
        p = self.program; u = flatpaki.stan.get(p['id']); mam = p['id'] in self.mam; trwa = u is not None; self.b1.set_label(_('Otwórz') if mam else _('Zainstaluj')); self.b1.set_visible(not trwa); self.b2.set_visible(mam and not trwa)
        for x in (self.pasek, self.ile, self.stop): x.set_visible(trwa)
        if trwa: self.pasek.set_fraction(u); self.ile.set_label(f'{int(u * 100)}%' if u else '…')
    def akcja(self, p):
        if p['id'] in self.mam: flatpaki.otworz(p['id']); return
        if p['id'] in flatpaki.stan: return
        ref = p.get('ref'); flatpaki.stan[p['id']] = 0.0; self.postep(p['id'], 0.0, None)
        def praca():
            try: flatpaki.zainstaluj(p['id'], ref if ref and ref.startswith('app/') else None); ikony_flathub.skrot_na_pulpicie(p['id'])
            except Exception: pass   # przyczyne pokazuje postep()
        threading.Thread(target=praca, daemon=True).start()
    def pytaj_usun(self, p):
        dane = Gtk.CheckButton(label=_('Usuń też dane i ustawienia programu'), halign=Gtk.Align.CENTER); d = Adw.AlertDialog(heading=_('Usunąć {}?').format(p['nazwa']), body=_('Program zniknie z komputera. Możesz go potem zainstalować jeszcze raz.'), extra_child=dane); d.add_response('nie', _('Anuluj')); d.add_response('tak', _('Usuń')); d.set_response_appearance('tak', Adw.ResponseAppearance.DESTRUCTIVE)
        def praca(z):
            try: flatpaki.usun(p['id'], z)
            except Exception: pass   # jak wyzej
        d.connect('response', lambda _d, r: r == 'tak' and threading.Thread(target=praca, args=(dane.get_active(),), daemon=True).start()); d.present(self)
    def pokaz_trwajacy(self, _x):
        i = next(iter(flatpaki.stan), None)
        if i == 'aktualizacje': self.pokaz('aktualizacje')
        elif i: self.pokaz_program(WBUDOWANE.get(i) or {'id': i, 'nazwa': self.nazwy.get(i, i), 'opis': '', 'ikona': None, 'autor': '', 'pewny': False})
    def postep(self, ident, u, bl):
        for k in self.karty:
            if k.p['id'] == ident: k.odswiez()
        if self.program and self.program['id'] == ident: self.przyciski()
        st = flatpaki.stan; self.trwa.set_visible(bool(st))
        if st: i, x = next(iter(st.items())); self.trwa_opis.set_label(self.nazwy.get(i, i) + (f' {int(x * 100)}%' if x else '…') + (f'  +{len(st) - 1}' if len(st) > 1 else '')); self.trwa_pasek.set_fraction(sum(st.values()) / len(st))
        if u is not None: return
        nazwa = self.nazwy.get(ident) or WBUDOWANE.get(ident, {}).get('nazwa') or ident
        if bl == flatpaki.PRZERWANE: self.dymki.add_toast(Adw.Toast(title=nazwa + ': ' + _('przerwano')))
        elif bl:
            if not self.zamkniete: blad(self, _('Nie udało się: {}').format(nazwa), wyjasnij(bl))
        elif self.zamkniete: n = Gio.Notification.new(nazwa); n.set_body(_('Gotowe')); self.get_application().send_notification(ident, n)
        else: self.dymki.add_toast(Adw.Toast(title=nazwa + ': ' + _('Gotowe').lower()))
        if not bl: profil.dodaj('aktualizacje' if ident == 'aktualizacje' or ident in self.aktualizowane else 'usuniecia' if ident in self.mam else 'instalacje'); self.aktualizowane.discard(ident)
        if self.zamkniete and not flatpaki.stan: self.destroy(); return
        self.odswiez_moje()
        if not flatpaki.stan: self.sprawdz_nowsze()

def wiek_z(d):
    """Oznaczenie wieku z danych Flathub: polskie albo dowolne."""
    if not isinstance(d, dict) or not d: return ''
    x = d.get('pl_PL') or next(iter(d.values())); w = x.get('minimumAge') if isinstance(x, dict) else None; return f'{w}+' if w else ''
def uprawnienia(p):
    """Uprawnienia flatpaka po ludzku: (ikona, kolor, nazwa, opis)."""
    w = []; pliki = [str(f) for f in p.get('filesystems') or []]; gn = p.get('sockets') or []; urz = p.get('devices') or []; pelne = [f for f in pliki if re.match(r'(host|home)(:|$)', f)]
    if 'network' in (p.get('shared') or []): w.append(('network-wireless-symbolic', 'niebieski', _('Internet'), _('Może łączyć się z siecią')))
    if pelne: w.append(('folder-symbolic', 'pomarancz', _('Wszystkie Twoje pliki'), _('Tylko odczyt') if all(f.endswith(':ro') for f in pelne) else _('Może je czytać i zmieniać')))
    else:
        N = {'xdg-download': _('Pobrane'), 'xdg-documents': _('Dokumenty'), 'xdg-pictures': _('Obrazy'), 'xdg-music': _('Muzyka'), 'xdg-videos': _('Wideo'), 'xdg-desktop': _('Pulpit')}; f = [n for k, n in N.items() if any(x.startswith(k) for x in pliki)]
        w.append(('folder-symbolic', 'pomarancz', _('Wybrane foldery'), ', '.join(f)) if f else ('folder-symbolic', 'zielony', _('Bez dostępu do Twoich plików'), _('Widzi tylko te, które sam otworzysz')))
    if 'pulseaudio' in gn: w.append(('audio-speakers-symbolic', 'zielony', _('Dźwięk i mikrofon'), ''))
    if 'all' in urz: w.append(('camera-web-symbolic', 'czerwony', _('Urządzenia'), _('Kamera, pady i inne podłączone urządzenia')))
    elif 'input' in urz: w.append(('input-gaming-symbolic', 'fiolet', _('Pady i kontrolery'), ''))
    if 'dri' in urz: w.append(('video-display-symbolic', 'fiolet', _('Karta graficzna'), _('Szybkie rysowanie obrazu')))
    return w
def wyjasnij(b):
    """Prosty powod po ludzku, pod nim oryginalny komunikat."""
    m = b.casefold()
    if any(x in m for x in ('resolve', 'connect', 'network', 'timed out', 'unreachable', 'urlopen')): t = _('Nie ma połączenia z internetem albo serwer nie odpowiada.')
    elif any(x in m for x in ('space', 'min-free')): t = _('Brakuje miejsca na dysku. W trybie bez instalacji miejsca jest mało: najpierw zainstaluj MistOS na dysku.') if os.path.exists('/cdrom/casper') else _('Brakuje miejsca na dysku.')
    else: t = _('Spróbuj ponownie za chwilę.')
    return t + '\n\n' + b[:300]
def oczysc(t):
    """Opis z Flathub (HTML) -> bezpieczny Pango markup."""
    t = re.sub(r'\s+', ' ', t); t = re.sub(r'<li[^>]*>', '\n  •  ', t); t = re.sub(r'</(p|ul|ol)>', '\n\n', t)
    for a in ('em', 'code'): t = re.sub(f'</?{a}[^>]*>', '', t)
    t = html.unescape(re.sub(r'<[^>]+>', '', t)); return GLib.markup_escape_text(re.sub(r'[ \t]*\n[ \t]*(?!  •)', '\n', re.sub(r'\n{3,}', '\n\n', t)).strip())

class OknoPliku(Adw.ApplicationWindow):
    """Instalacja pobranego pliku .deb albo .flatpakref po dwukrotnym kliknieciu."""
    def __init__(self, app, plik):
        super().__init__(application=app, title='MistStore', default_width=520, default_height=560); self.add_css_class('mist'); self.add_css_class('sklep'); self.plik = os.path.abspath(plik); self.deb = plik.endswith('.deb')
        nazwa, opis = os.path.basename(plik), ''
        if self.deb:
            r = subprocess.run(['dpkg-deb', '-f', self.plik, 'Package', 'Version', 'Description'], capture_output=True, text=True); d = dict(l.split(': ', 1) for l in r.stdout.splitlines() if ': ' in l and not l.startswith(' ')); nazwa = d.get('Package', nazwa); opis = (d.get('Description', '') + '\n' + _('Wersja') + ' ' + d.get('Version', '')).strip()
        self.system = self.deb and nazwa == 'mistos-system'; wer = d.get('Version', '') if self.deb else ''
        if self.system: nazwa, opis = 'MistOS ' + wer, _('Nowa wersja systemu. Twoje pliki i ustawienia zostają.')
        self.opis = opis; self.s = Adw.StatusPage(icon_name='mistos-aktualizacje' if self.system else 'mistos-sklep', title=GLib.markup_escape_text(nazwa), description=GLib.markup_escape_text(opis + '\n\n' + _('Instaluj tylko pliki z zaufanych stron.'))); self.b = Gtk.Button(label=_('Zainstaluj'), halign=Gtk.Align.CENTER); self.b.add_css_class('glowny'); self.b.add_css_class('suggested-action'); self.b.connect('clicked', self.instaluj)
        self.pasek = Gtk.ProgressBar(width_request=260, halign=Gtk.Align.CENTER, visible=False); self.krok = Gtk.Label(css_classes=['dim-label'], visible=False, wrap=True, justify=Gtk.Justification.CENTER); v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14); [v.append(x) for x in (self.b, self.pasek, self.krok)]; self.s.set_child(v)
        w = Adw.ToolbarView(content=self.s); w.add_top_bar(Adw.HeaderBar()); self.set_content(w)
    KROKI = (('update-initramfs', _('Przygotowuję start systemu…')), ('Processing triggers', _('Kończę…')), ('Setting up', _('Ustawiam…')), ('Unpacking', _('Rozpakowuję…')), ('Get:', _('Pobieram brakujące składniki…')), ('Reading', _('Sprawdzam…')))
    def instaluj(self, _x):
        """Instalacja z podpisem, co sie teraz dzieje: na slabszym komputerze trwa kilka minut."""
        self.b.set_visible(False); self.pasek.set_visible(True); self.krok.set_visible(True); self.krok.set_label(_('Czekam na hasło…') if self.deb else _('Instaluję…')); self.pracuje = True
        def puls(): self.pasek.pulse(); return self.pracuje
        GLib.timeout_add(180, puls)
        def koniec(ok, log):
            self.pracuje = False; self.pasek.set_visible(False); self.b.set_visible(True); self.krok.set_visible(ok and self.system)
            if ok and self.system: self.krok.set_label(_('Gotowe. Zmiany zobaczysz po ponownym uruchomieniu.')); self.b.set_label(_('Uruchom ponownie')); self.b.disconnect_by_func(self.instaluj); self.b.connect('clicked', lambda _b: subprocess.Popen(['gnome-session-quit', '--reboot'])); return
            self.b.set_sensitive(not ok); self.b.set_label(_('Gotowe') if ok else _('Spróbuj ponownie'))
            if not ok: blad(self, _('Nie udało się zainstalować'), log)
        def praca():
            log = []
            try:
                p = subprocess.Popen(['pkexec', '/usr/lib/mistos/plik-root', self.plik] if self.deb else ['flatpak', 'install', '--user', '-y', '--noninteractive', '--from', self.plik], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors='replace')
                for l in p.stdout:
                    log.append(l.strip()); n = next((o for z, o in self.KROKI if z in l), None); n and na_okno(self.krok.set_label, n)
                ok = p.wait() == 0
            except OSError as e: ok = False; log.append(str(e))
            na_okno(koniec, ok, '\n'.join(l for l in log if l)[-900:])
        threading.Thread(target=praca, daemon=True).start()
