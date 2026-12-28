"""Menedzer zadan MistOS: procesy, wydajnosc i programy przy starcie."""
import os, re, shlex, signal, subprocess, sys, threading
from collections import deque
import cairo
import gi
gi.require_version('Gtk', '4.0'); gi.require_version('Adw', '1')
from gi.repository import Adw, Gdk, Gio, GLib, GObject, Gtk, Pango
import narzedzie, styl
import zadania_dane as Z
from tlumaczenia import _
from wspolne import LEKKO, Wybor, blad, kafelek, na_okno

CO_ILE = 2000 if LEKKO else 1500; PUNKTY = 60
KOL = {'cpu': (.23, .51, .88), 'mem': (.53, .35, .84), 'dysk': (.22, .64, .36), 'siec': (.90, .49, .20), 'gpu': (.84, .34, .56)}
CSS = narzedzie.CSS + '''
.zadania .kolumny { padding: 5px 14px 4px 14px; border-bottom: 1px solid alpha(currentColor, .09); } .zadania .kolumny button { padding: 4px 8px; border-radius: 9px; font-weight: 400; } .zadania .kolumny .suma { font-size: 19px; font-weight: 600; letter-spacing: -.3px; } .zadania .kolumny .nazwa { font-size: 13px; opacity: .65; }
.zadania .miary { margin: 4px 22px 12px; } .zadania .miara { padding: 11px 13px 10px; border-radius: 15px; background: var(--card-bg-color); border: 1px solid alpha(currentColor, .085); box-shadow: none; } .zadania .miara:hover { background: alpha(currentColor, .045); } .zadania .miara .t { font-size: 13px; font-weight: 600; opacity: .70; } .zadania .miara .w { font-size: 20px; font-weight: 700; letter-spacing: -.4px; font-variant-numeric: tabular-nums; }
.zadania .ramka { margin: 0 22px 14px; } .zadania .ramka > scrolledwindow { border-radius: 0 0 14px 14px; } .zadania .stan-us { min-width: 9px; min-height: 9px; border-radius: 99px; background: #37a35d; } .zadania .stan-us.stoi { background: alpha(currentColor, .28); } .zadania .stan-us.blad { background: #d94a52; }
.zadania listview.proc { background: none; padding: 4px 8px 14px; } .zadania listview.proc > row { border-radius: 9px; padding: 0 8px; min-height: 36px; margin: 0; } .zadania listview.proc > row:hover { background: alpha(currentColor, .05); } .zadania listview.proc > row:selected { background: alpha(var(--accent-bg-color), .14); box-shadow: inset 0 0 0 1.5px var(--accent-bg-color); color: inherit; }
.zadania .dzial { font-size: 13px; font-weight: 700; opacity: .62; } .zadania .glowa { padding: 10px 6px 2px; } .zadania .ile { font-size: 13px; opacity: .55; } .zadania .cicha { opacity: .5; } .zadania .strz { min-width: 22px; min-height: 22px; padding: 0; border-radius: 7px; } .zadania .dziecko label.naz { opacity: .78; }
.zadania .kom { font-size: 14px; font-variant-numeric: tabular-nums; border-radius: 7px; padding: 5px 9px; margin: 2px 2px; } .zadania .c1 { background: rgba(59,130,224,.09); } .zadania .c2 { background: rgba(59,130,224,.20); } .zadania .c3 { background: rgba(59,130,224,.36); } .zadania .c4 { background: rgba(230,126,52,.42); } .zadania .c5 { background: rgba(217,74,82,.55); }
.zadania popover.menu contents { padding: 6px; min-width: 216px; } .zadania popover.menu button { font-weight: 450; padding: 4px 11px; min-height: 26px; border-radius: 8px; }
.zadania .dol { padding: 0 22px 16px; } .zadania .drobne { font-size: 13px; opacity: .62; }
.zadania .zasoby { background: none; padding: 6px 10px; } .zadania .zasoby row { border-radius: 13px; padding: 9px 11px; margin: 2px 0; } .zadania .zasoby row:selected { background: alpha(currentColor, .10); color: inherit; } .zadania .zasoby .nazwa { font-weight: 600; } .zadania .zas-tyt { font-size: 25px; font-weight: 700; letter-spacing: -.4px; } .zadania .wart { font-size: 19px; font-weight: 600; font-variant-numeric: tabular-nums; }
.zadania progressbar.cz > trough { min-height: 7px; } .zadania progressbar.cz > trough > progress { min-height: 7px; background: #37a35d; }
'''
def rozmiar(b): return GLib.format_size(int(b))
def tempo(b): return _('{}/s').format(rozmiar(b)) if b >= 1000 else _('0 MB/s')
def okres(s): s = int(s); return (f'{s // 86400} d ' if s >= 86400 else '') + f'{s // 3600 % 24}:{s // 60 % 60:02}:{s % 60:02}'
def cieplo(k, v): return next((n for n, p in zip((5, 4, 3, 2, 1), {'cpu': (60, 30, 12, 4, .6), 'mem': (3e9, 1.4e9, 6e8, 2e8, 6e7), 'dysk': (8e7, 2.5e7, 5e6, 5e5, 2e3)}[k]) if v >= p), 0)

# ---------------------------------------------------------------- lista procesow
class Wpis(GObject.Object):
    """Wiersz listy: naglowek dzialu, program (grupa procesow) albo pojedynczy proces."""
    def __init__(self, rodz, klucz, nazwa, ikona=None): super().__init__(); self.rodz, self.klucz, self.nazwa, self.ikona = rodz, klucz, nazwa, ikona; self.cpu = self.mem = self.dysk = 0; self.pr = []; self.program = None; self.rozw = self.cicha = False; self.dzial = 0
    def policz(self, pr): self.pr = pr; self.cpu, self.mem, self.dysk = sum(p.cpu for p in pr), sum(p.mem for p in pr), sum(p.dysk for p in pr)
class Wiersz(Gtk.Box):
    def __init__(self, okno):
        super().__init__(spacing=9); self.o = okno; self.w = None; self.stan = {}; self.strz = Gtk.Button(icon_name='pan-end-symbolic', css_classes=['flat', 'strz'], valign=Gtk.Align.CENTER); self.strz.connect('clicked', lambda _b: self.o.rozwin(self.w)); self.pusty = Gtk.Box(width_request=22); self.ik = Gtk.Image(pixel_size=24, width_request=24); self.naz = Gtk.Label(xalign=0, ellipsize=Pango.EllipsizeMode.END, css_classes=['naz']); self.ile = Gtk.Label(css_classes=['ile']); self.stop = Gtk.Label(css_classes=['ile'], label=_('wstrzymany'), visible=False); s = Gtk.Box(spacing=7, hexpand=True); [s.append(x) for x in (self.naz, self.ile, self.stop)]; [self.append(x) for x in (self.strz, self.pusty, self.ik, s)]; self.kom = {}
        for k, sz in SZER.items(): l = Gtk.Label(xalign=1, width_request=sz, css_classes=['kom']); self.kom[k] = l; self.append(l)
        g = Gtk.GestureClick(button=3); g.connect('pressed', lambda _g, _n, x, y: self.w and self.w.rodz != 'dzial' and self.o.menu(self, self.w, x, y)); self.add_controller(g)
    def wez(self, w):
        self.w = w; self.stan = {}; dz, gr = w.rodz == 'dzial', w.rodz == 'grupa'; [l.set_visible(not dz) for l in self.kom.values()]; self.ik.set_visible(gr); self.set_css_classes(['dziecko'] if w.rodz == 'proces' else ['glowa'] if dz else []); (self.naz.add_css_class if dz else self.naz.remove_css_class)('dzial'); self.pusty.set_visible(not dz); self.pusty.set_size_request(55 if w.rodz == 'proces' else 22, -1); gr and (self.ik.set_from_gicon(w.ikona), self.ik.set_pixel_size(17 if w.cicha else 24), (self.ik.add_css_class if w.cicha else self.ik.remove_css_class)('cicha')); self.odswiez()
    def daj(self, k, v, f):
        if self.stan.get(k) != v: self.stan[k] = v; f(v)
    def odswiez(self):
        w = self.w; self.daj('naz', w.nazwa, self.naz.set_label); n = len(w.pr); gr = w.rodz == 'grupa'; self.daj('ile', f'({n})' if gr and n > 1 else str(n) if w.rodz == 'dzial' else '', self.ile.set_label); wiele = gr and n > 1; self.daj('strz', wiele, lambda v: (self.strz.set_visible(v), gr and self.pusty.set_visible(not v))); gr or self.strz.set_visible(False); self.daj('roz', w.rozw, lambda v: self.strz.set_icon_name('pan-down-symbolic' if v else 'pan-end-symbolic')); self.daj('stop', bool(w.rodz != 'dzial' and w.pr and all(p.stan == 'T' for p in w.pr)), self.stop.set_visible)
        if w.rodz == 'dzial': return
        for k, t, v in (('cpu', '0%' if w.cpu < .05 else f'{w.cpu:.1f}%'.replace('.', PRZECINEK), w.cpu), ('mem', rozmiar(w.mem) if w.mem else '', w.mem), ('dysk', tempo(w.dysk), w.dysk)):
            l = self.kom[k]; self.daj(k, t, l.set_label); self.daj('c' + k, cieplo(k, v), lambda c, l=l: l.set_css_classes(['kom', f'c{c}'] if c else ['kom']))
SZER = {'cpu': 92, 'mem': 104, 'dysk': 104}; PRZECINEK = __import__('locale').localeconv()['decimal_point'] or '.'

# ---------------------------------------------------------------- wykresy
class Wykres(Gtk.DrawingArea):
    """Jedna albo dwie linie z ostatniej minuty. skala: stala albo None (dopasowuje sie do najwiekszej wartosci)."""
    def __init__(self, kolor, skala=100, maly=False, **k): super().__init__(**k); self.kol, self.skala, self.maly = kolor, skala, maly; self.dane = [[]]; self.gora = skala or 1; self.set_draw_func(self.rysuj)
    def ustaw(self, *dane):
        self.dane = dane
        if not self.skala: m = max([1e5] + [x for d in dane for x in d]); self.gora = next(p * 10 ** e for e in range(4, 13) for p in (1, 2, 5) if p * 10 ** e >= m * 1.05)
        self.queue_draw()
    def rysuj(self, _d, c, w, h):
        r = 7 if self.maly else 13; f = self.get_color(); c.new_sub_path(); [c.arc(x, y, r, a, a + 1.571) for x, y, a in ((w - r - .5, r + .5, -1.571), (w - r - .5, h - r - .5, 0), (r + .5, h - r - .5, 1.571), (r + .5, r + .5, 3.142))]; c.close_path(); c.set_source_rgba(*self.kol, .07); c.fill_preserve(); obrys = c.copy_path(); c.clip()
        if not self.maly:
            c.set_line_width(1); c.set_source_rgba(f.red, f.green, f.blue, .07)
            for i in range(1, 4): c.move_to(0, round(h * i / 4) + .5); c.line_to(w, round(h * i / 4) + .5)
            for i in range(1, 6): c.move_to(round(w * i / 6) + .5, 0); c.line_to(round(w * i / 6) + .5, h)
            c.stroke()
        for n, d in enumerate(self.dane):
            if len(d) < 2: continue
            k = w / (PUNKTY - 1); p = [(w - (len(d) - 1 - i) * k, h - 1.5 - min(1, v / self.gora) * (h - 4)) for i, v in enumerate(d)]; c.move_to(*p[0]); [c.line_to(*x) for x in p[1:]]; linia = c.copy_path(); c.line_to(w, h); c.line_to(p[0][0], h); c.close_path(); g = cairo.LinearGradient(0, 0, 0, h); g.add_color_stop_rgba(0, *self.kol, .34 if not n else .12); g.add_color_stop_rgba(1, *self.kol, .06); c.set_source(g); c.fill(); c.new_path(); c.append_path(linia); c.set_source_rgba(*self.kol, 1 if not n else .55); c.set_line_width(1.3 if self.maly else 1.9); c.set_line_join(cairo.LINE_JOIN_ROUND); c.set_dash([5, 4] if n else []); c.stroke()
        c.set_dash([]); c.reset_clip(); c.new_path(); c.append_path(obrys); c.set_source_rgba(*self.kol, .38); c.set_line_width(1); c.stroke()

class Zasob:
    def __init__(self, rodz, ident, nazwa, model, kolor, skala, serii=1): self.rodz, self.ident, self.nazwa, self.model, self.kolor, self.skala = rodz, ident, nazwa, model, kolor, skala; self.h = [deque(maxlen=PUNKTY) for _x in range(serii)]; self.krotko = ''; self.staty = []; self.wiersz = None

class Okno(narzedzie.OknoNarzedzia):
    def __init__(self, app):
        super().__init__(app, _('Menedżer zadań'), 'mistos-zadania', 1040, 720, 'zadania'); self.pom = Z.Pomiar(); self.programy = {}; self.wpisy = {}; self.dzialy = {n: Wpis('dzial', f'd{n}', t) for n, t in enumerate((_('Programy'), _('W tle'), _('System')))}; self.sort, self.malej = 'cpu', True; self.zwiaz = {}; self.nad = False; self.trwa = False; self.zas = {}; self.szukane = ''; self.dane = None; self.okna = {}; self.zaznacz_po = None; self.licz = 0
        self.b_szu = Gtk.ToggleButton(icon_name='system-search-symbolic', tooltip_text=_('Szukaj (Ctrl+F)'), css_classes=['flat']); n = Gtk.Button(child=Adw.ButtonContent(icon_name='list-add-symbolic', label=_('Uruchom zadanie')), css_classes=['flat']); n.connect('clicked', lambda _b: self.uruchom()); self.akcje.append(self.b_szu); self.akcje.append(n)
        self.szu = Gtk.SearchEntry(placeholder_text=_('Nazwa programu albo numer procesu'), hexpand=True); self.pas = Gtk.SearchBar(child=Adw.Clamp(child=self.szu, maximum_size=460)); self.pas.connect_entry(self.szu); self.pas.set_key_capture_widget(self); self.b_szu.bind_property('active', self.pas, 'search-mode-enabled', GObject.BindingFlags.BIDIRECTIONAL); self.szu.connect('search-changed', lambda e: (setattr(self, 'szukane', e.get_text().strip().casefold()), self.uloz(True))); self.prawa.insert_child_after(self.pas, self.belka)
        for i, t, ik, s in (('procesy', _('Procesy'), ('view-list-symbolic', 'niebieski'), self.s_procesy()), ('wydajnosc', _('Wydajność'), ('utilities-system-monitor-symbolic', 'zielony'), self.s_wydajnosc()), ('start', _('Autostart'), ('media-playback-start-symbolic', 'fiolet'), self.s_start()), ('uslugi', _('Usługi'), ('emblem-system-symbolic', 'szary'), self.s_uslugi())): self.dodaj(i, t, ik, s)
        self.waskie = False
        k = Gtk.EventControllerKey(); k.connect('key-pressed', self.klawisz); self.add_controller(k); self.connect('notify::suspended', lambda *_x: self.is_suspended() or self.takt()); self.idz('procesy'); self.wczytaj_programy(); Gio.AppInfoMonitor.get().connect('changed', lambda _m: self.wczytaj_programy()); self.takt(); GLib.timeout_add(450, lambda: self.takt() and False); GLib.timeout_add(CO_ILE, self.takt)
    def wczytaj_programy(self): self.programy = {a.get_id().removesuffix('.desktop'): a for a in Gio.AppInfo.get_all() if a.get_id()}
    def waskie_okno(self, t):
        super().waskie_okno(t); self.waskie = t; self.kol['dysk'].set_visible(not t); [w.kom['dysk'].set_visible(not t and w.w.rodz != 'dzial') for w in self.zwiaz.values()]; self.podz.set_orientation(Gtk.Orientation.VERTICAL if t else Gtk.Orientation.HORIZONTAL); self.zl_s.set_size_request(-1 if t else 236, 190 if t else -1); self.zl_s.set_vexpand(not t); [m.set_visible(not t or i < 2) for i, m in enumerate(self.miary.values())]
    def przy_zmianie(self, i): self.b_szu.set_visible(i == 'procesy'); i != 'procesy' and self.b_szu.set_active(False); i == 'start' and self.lista_startu(); i == 'uslugi' and self.lista_uslug(); self.dane and self.pokaz()
    # ---------------------------------------------------------------- pomiar
    def takt(self):
        if self.is_suspended() or self.trwa: return True   # zminimalizowane okno nic nie liczy
        self.trwa = True
        try: self.get_application().get_dbus_connection().call('org.gnome.Shell', '/pl/mistos/Okna', 'pl.mistos.Okna', 'Lista', None, GLib.VariantType('(a(uss))'), Gio.DBusCallFlags.NONE, 700, None, self.mam_okna)
        except AttributeError: self.licz_w_tle(None)
        return True
    def mam_okna(self, c, r):
        try: o = c.call_finish(r).unpack()[0]
        except GLib.Error: self.okna = {}; self.licz_w_tle(None); return
        self.okna = {}; [self.okna.setdefault(p, []).append((i, t)) for p, i, t in o]; self.licz_w_tle({p: next((i for i, _t in w if i), '') for p, w in self.okna.items()})
    def licz_w_tle(self, okna):
        def praca():
            try: p = self.pom.procesy(); s = self.pom.system(); w = (p, s, Z.pogrupuj(p, okna, self.programy))
            except Exception as e: print('zadania:', repr(e), file=sys.stderr); w = None
            na_okno(self.mam, w)
        threading.Thread(target=praca, daemon=True).start()
    def mam(self, w):
        self.trwa = False
        if not w: return
        self.dane = w; self.licz += 1; s = w[1]
        for z in self.zasoby(s): pass
        self.pokaz()
    def pokaz(self):
        i = self.stos.get_visible_child_name(); p, s, g = self.dane
        self.stopka.set_label(_('Komputer działa od {}').format(okres(s['czas'])))
        if i == 'procesy': self.uloz(); self.odswiez_miary()
        elif i == 'wydajnosc': self.rysuj_zasoby()
    # ---------------------------------------------------------------- procesy
    def s_procesy(self):
        self.model = Gio.ListStore(item_type=Wpis); self.wyb = Gtk.SingleSelection(model=self.model, autoselect=False, can_unselect=True); self.wyb.connect('notify::selected-item', lambda *_x: self.b_kon.set_sensitive(bool(self.wybrany()))); f = Gtk.SignalListItemFactory(); f.connect('setup', lambda _f, li: li.set_child(Wiersz(self)))
        def wiaz(_f, li): w = li.get_item(); r = li.get_child(); li.set_selectable(w.rodz != 'dzial'); li.set_activatable(w.rodz != 'dzial'); li.set_focusable(w.rodz != 'dzial'); r.wez(w); self.waskie and r.kom['dysk'].set_visible(False); self.zwiaz[w] = r
        f.connect('bind', wiaz); f.connect('unbind', lambda _f, li: self.zwiaz.pop(li.get_item(), None)); self.lista = Gtk.ListView(model=self.wyb, factory=f, css_classes=['proc']); self.lista.connect('activate', lambda _l, n: self.rozwin(self.model.get_item(n)))
        m = Gtk.EventControllerMotion(); m.connect('enter', lambda *_x: setattr(self, 'nad', True)); m.connect('leave', lambda _m: setattr(self, 'nad', False)); self.lista.add_controller(m); kol = Gtk.Box(css_classes=['kolumny']); self.kol = {}; self.suma = {}; self.strzalki = {}
        for k, t in (('nazwa', _('Nazwa')), ('cpu', _('Procesor')), ('mem', _('Pamięć')), ('dysk', _('Dysk'))):
            v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, valign=Gtk.Align.END); su = Gtk.Label(xalign=1, css_classes=['suma'], visible=False); d = Gtk.Box(spacing=4, halign=Gtk.Align.START if k == 'nazwa' else Gtk.Align.END); st = Gtk.Image(icon_name='pan-down-symbolic', pixel_size=12, visible=False); d.append(st); d.append(Gtk.Label(label=t, css_classes=['nazwa'])); v.append(su); v.append(d); b = Gtk.Button(child=v, css_classes=['flat'], hexpand=k == 'nazwa', width_request=SZER.get(k, -1) + 4 if k in SZER else -1, valign=Gtk.Align.END); b.connect('clicked', lambda _b, k=k: self.sortuj(k)); kol.append(b); self.kol[k], self.suma[k], self.strzalki[k] = b, su, st
        dol = Gtk.Box(spacing=10, css_classes=['dol']); self.l_ile = Gtk.Label(hexpand=True, xalign=0, css_classes=['drobne'], ellipsize=Pango.EllipsizeMode.END); self.b_kon = Gtk.Button(label=_('Zakończ zadanie'), sensitive=False, css_classes=['suggested-action']); self.b_kon.connect('clicked', lambda _b: self.zakoncz(self.wybrany())); [dol.append(x) for x in (self.l_ile, self.b_kon)]; self.nic = Adw.StatusPage(icon_name='system-search-symbolic', title=_('Nic nie znaleziono'), css_classes=['compact'], vexpand=True, visible=False); self.przew = Gtk.ScrolledWindow(child=self.lista, vexpand=True, hscrollbar_policy=Gtk.PolicyType.NEVER)
        ram = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, css_classes=['karta', 'ramka'], overflow=Gtk.Overflow.HIDDEN); [ram.append(x) for x in (kol, self.przew, self.nic)]; v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL); [v.append(x) for x in (self.s_miary(), ram, dol)]; self.znak_sortu(); return v
    # cztery karty nad lista: wartosc teraz i wykres ostatniej minuty; klikniecie otwiera Wydajnosc
    def s_miary(self):
        g = Gtk.Box(spacing=10, homogeneous=True, css_classes=['miary']); self.miary = {}
        for k, t in (('cpu', _('Procesor')), ('mem', _('Pamięć')), ('dysk', _('Dysk')), ('siec', _('Sieć'))):
            b = Gtk.Button(css_classes=['miara']); v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=3); b.w = Gtk.Label(xalign=0, css_classes=['w'], label='–', ellipsize=Pango.EllipsizeMode.END); b.wyk = Wykres(KOL[k], 100 if k in ('cpu', 'mem') else None, True, content_height=30, hexpand=True); v.append(Gtk.Label(label=t, xalign=0, css_classes=['t'])); v.append(b.w); v.append(b.wyk); b.set_child(v); b.connect('clicked', lambda _b, k=k: self.do_zasobu(k)); g.append(b); self.miary[k] = b
        return g
    def do_zasobu(self, k): self.idz('wydajnosc'); z = next((z for z in self.zas.values() if z.rodz == k), None); z and z.wiersz and self.zl.select_row(z.wiersz)
    def odswiez_miary(self):
        p, s, _g = self.dane; m = s['mem']; dy, si = [sum(x[0] + x[1] for x in s[k].values()) for k in ('dyski', 'siec')]; W = {'cpu': f'{s["cpu"]:.0f}%', 'mem': f'{100 * s["zajete"] / m["MemTotal"]:.0f}%', 'dysk': tempo(dy), 'siec': tempo(si)}
        for k, b in self.miary.items(): z = next((z for z in self.zas.values() if z.rodz == k), None); b.w.get_label() == W[k] or b.w.set_label(W[k]); z and b.wyk.ustaw(*z.h)
    def znak_sortu(self): [(s.set_visible(k == self.sort), s.set_from_icon_name('pan-down-symbolic' if self.malej else 'pan-up-symbolic')) for k, s in self.strzalki.items()]
    def sortuj(self, k): self.malej = not self.malej if k == self.sort else k != 'nazwa'; self.sort = k; self.znak_sortu(); self.uloz(True); self.model.get_n_items() and self.lista.scroll_to(0, Gtk.ListScrollFlags.NONE, None)
    def wybrany(self): w = self.wyb.get_selected_item(); return w if w and w.rodz != 'dzial' else None
    def uloz(self, teraz=False):
        """Nowe wartosci w tych samych wierszach. Kolejnosc nie skacze, gdy kursor jest nad lista: inaczej ucieka to, w co sie celuje."""
        if not self.dane: return
        p, s, g = self.dane; nowe = {}
        for k, (dz, idp, n, pr) in g.items():
            w = self.wpisy.get(k)
            if not w:
                a = self.programy.get(idp) if idp else None; w = Wpis('grupa', k, a.get_name() if a else _(n), a and a.get_icon() or Gio.ThemedIcon.new('emblem-system-symbolic')); w.program = idp; w.cicha = not (a and a.get_icon())
            w.dzial = dz; w.policz(pr); nowe[k] = w
            if w.rozw and len(pr) < 2: w.rozw = False
            if w.rozw:
                for x in pr: kp = f'p{x.pid}.{x.start}'; d = self.wpisy.get(kp) or Wpis('proces', kp, self.opis_procesu(x)); d.dzial = dz; d.policz([x]); nowe[kp] = d
        self.wpisy = nowe; q = self.szukane; klucz = (lambda w: GLib.utf8_collate_key(w.nazwa.casefold(), -1)) if self.sort == 'nazwa' else (lambda w: (getattr(w, self.sort), w.mem)); stare = [self.model.get_item(n) for n in range(self.model.get_n_items())]; mies = {w.klucz: n for n, w in enumerate(stare)} if self.nad and not teraz else None; ul = []
        for dz, naz in self.dzialy.items():
            w = [x for x in nowe.values() if x.rodz == 'grupa' and x.dzial == dz and (not q or q in x.nazwa.casefold() or any(q in y.nazwa.casefold() or q == str(y.pid) for y in x.pr))]
            if not w: continue
            w.sort(key=klucz, reverse=self.malej)
            if mies is not None: w.sort(key=lambda x: mies.get(x.klucz, 1e9))
            naz.pr = w; ul.append(naz)
            for x in w:
                ul.append(x)
                if x.rozw: dd = sorted((nowe[f'p{y.pid}.{y.start}'] for y in x.pr), key=klucz, reverse=self.malej); ul += dd if mies is None else sorted(dd, key=lambda y: mies.get(y.klucz, 1e9))
        a = 0
        while a < len(ul) and a < len(stare) and ul[a] is stare[a]: a += 1
        b = 0
        while b < min(len(ul), len(stare)) - a and ul[-1 - b] is stare[-1 - b]: b += 1
        if a < len(ul) or a < len(stare):
            wart = self.przew.get_vadjustment().get_value(); wyb = self.wyb.get_selected_item(); self.model.splice(a, len(stare) - a - b, ul[a:len(ul) - b])
            if wyb is not None and wyb is not self.wyb.get_selected_item(): n = next((n for n, x in enumerate(ul) if x is wyb), Gtk.INVALID_LIST_POSITION); self.wyb.set_selected(n)
            if wart < 2 and ul: self.lista.scroll_to(0, Gtk.ListScrollFlags.NONE, None)   # nowy dzial nad pierwszym wierszem nie moze przewinac listy
        for r in list(self.zwiaz.values()): r.odswiez()
        m = s['mem']; dy = sum(x[0] + x[1] for x in s['dyski'].values()); self.l_ile.set_label(_('Procesy: {}').format(len(p)) + ' · ' + _('Wątki: {}').format(s['watki'])); self.nic.set_visible(not ul); self.przew.set_visible(bool(ul))
    @staticmethod
    def opis_procesu(x):
        t = next((m[1] for a in x.linia if (m := re.match(r'--type=([\w-]+)', a))), ''); n = x.nazwa
        if re.match(r'(python|bash|sh|node|perl|gjs|ruby|java)', n) and len(x.linia) > 1:   # sama nazwa interpretera nic nie mowi: pokazujemy, co uruchamia
            a = [y for y in x.linia[1:] if y and not y.startswith('-')]; a = a[1:] if a and a[0].endswith('/mistos/start.py') and len(a) > 1 else a; n = f'{n}: {os.path.basename(a[0])}' if a else n
        return f'{n}{" · " + t if t else ""}   ({x.pid})'
    def rozwin(self, w):
        if w and w.rodz == 'grupa' and len(w.pr) > 1: w.rozw = not w.rozw; self.uloz(True)
    def menu(self, przy, w, x, y):
        for n in range(self.model.get_n_items()):
            if self.model.get_item(n) is w: self.wyb.set_selected(n); break
        v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL); p = Gtk.Popover(child=v, has_arrow=False, halign=Gtk.Align.START, css_classes=['menu']); okno = next(((q.pid, t) for q in w.pr for _i, t in self.okna.get(q.pid, [])), None); pr = w.pr[0]; plik = next((q.plik for q in w.pr if q.plik), ''); moje = all(q.uid == Z.JA for q in w.pr)
        def poz(t, f, kl=None): b = Gtk.Button(css_classes=['flat'] + ([kl] if kl else [])); b.set_child(Gtk.Label(label=t, xalign=0)); b.connect('clicked', lambda _b: (p.popdown(), f())); v.append(b)
        kreska = lambda: v.append(Gtk.Separator(margin_top=4, margin_bottom=4))
        if okno: poz(_('Przejdź do okna'), lambda: self.get_application().get_dbus_connection().call('org.gnome.Shell', '/pl/mistos/Okna', 'pl.mistos.Okna', 'Pokaz', GLib.Variant('(u)', (okno[0],)), None, 0, -1, None, None))
        if w.rodz == 'grupa' and len(w.pr) > 1: poz(_('Zwiń') if w.rozw else _('Rozwiń'), lambda: self.rozwin(w))
        kreska() if v.get_first_child() else None; poz(_('Zakończ zadanie'), lambda: self.zakoncz(w)); poz(_('Wymuś zakończenie'), lambda: self.zakoncz(w, True))
        if moje and pr.nazwa not in Z.WAZNE: st = all(q.stan == 'T' for q in w.pr); poz(_('Wznów') if st else _('Wstrzymaj'), lambda: self.sygnal(w.pr, signal.SIGCONT if st else signal.SIGSTOP))
        kreska(); r = Gtk.Box(spacing=4, homogeneous=True, margin_start=8, margin_end=8, margin_top=2, margin_bottom=4); v.append(Gtk.Label(label=_('Priorytet'), xalign=0, css_classes=['drobne'], margin_start=10)); gr = None
        for t, n in ((_('Niski'), 10), (_('Normalny'), 0), (_('Wysoki'), -5)): b = Gtk.ToggleButton(label=t, active=(pr.nice > 4 and n == 10) or (-3 < pr.nice <= 4 and n == 0) or (pr.nice <= -3 and n == -5), group=gr); gr = gr or b; b.connect('clicked', lambda _b, n=n: (p.popdown(), self.priorytet(w.pr, n))); r.append(b)
        v.append(r); kreska()
        if plik: poz(_('Pokaż plik w folderze'), lambda: Gio.bus_get_sync(Gio.BusType.SESSION).call('org.freedesktop.FileManager1', '/org/freedesktop/FileManager1', 'org.freedesktop.FileManager1', 'ShowItems', GLib.Variant('(ass)', ([Gio.File.new_for_path(plik).get_uri()], '')), None, 0, -1, None, None))
        poz(_('Szukaj w internecie'), lambda: Gio.AppInfo.launch_default_for_uri('https://duckduckgo.com/?q=' + GLib.uri_escape_string(f'linux {os.path.basename(plik) or pr.nazwa}', None, False), None)); poz(_('Kopiuj numer procesu'), lambda: self.get_clipboard().set(' '.join(str(q.pid) for q in w.pr)))
        p.set_parent(przy); r = Gdk.Rectangle(); r.x, r.y, r.width, r.height = int(x), int(y), 1, 1; p.set_pointing_to(r); p.connect('closed', lambda _x: GLib.idle_add(lambda: p.unparent() and False)); p.popup()
    # ---------------------------------------------------------------- dzialania
    def sygnal(self, pr, s, po=None):
        """Wysyla sygnal; do cudzych procesow system prosi o haslo. Numer sprawdzamy ze znacznikiem startu, zeby nie trafic w nowy proces o tym samym numerze."""
        cudze = []
        for q in pr:
            t = Z.czytaj(f'/proc/{q.pid}/stat')
            if not t or int(t[t.rindex(')') + 2:].split()[19]) != q.start: continue
            try: os.kill(q.pid, s)
            except PermissionError: cudze.append(str(q.pid))
            except ProcessLookupError: pass
        if cudze: Gio.Subprocess.new(['pkexec', '/usr/bin/kill', f'-{int(s)}', *cudze], Gio.SubprocessFlags.STDERR_SILENCE).wait_async(None, lambda *_x: (self.takt(), po and po()))
        else: GLib.timeout_add(250, lambda: self.takt() and False); po and po()
    def zakoncz(self, w, sila=False, pytaj=True):
        if not w: return
        if w.klucz == 'jadro' or any(q.pid == 1 for q in w.pr): self.dymki.add_toast(Adw.Toast(title=_('Tego nie da się zakończyć: to część samego systemu.'))); return
        if pytaj and (w.dzial == 2 or any(q.nazwa in Z.WAZNE for q in w.pr)):
            d = Adw.AlertDialog(heading=_('Zakończyć „{}”?').format(w.nazwa), body=_('To część systemu. Bez niej MistOS może się wylogować albo przestać działać do ponownego uruchomienia. Niezapisana praca przepadnie.')); d.add_response('nie', _('Anuluj')); d.add_response('tak', _('Zakończ mimo to')); d.set_response_appearance('tak', Adw.ResponseAppearance.DESTRUCTIVE); d.connect('response', lambda _d, r: r == 'tak' and self.zakoncz(w, sila, False)); d.present(self); return
        pr = [q for q in w.pr if q.pid != os.getpid()] or w.pr; self.sygnal(pr, signal.SIGCONT); 
        if sila: self.sygnal(pr, signal.SIGKILL); return
        def sprawdz():
            zywe = [q for q in pr if (x := self.pom.p.get(q.pid)) and x.start == q.start and x.stan != 'Z']
            if zywe: t = Adw.Toast(title=_('„{}” nie chce się zamknąć').format(w.nazwa), button_label=_('Wymuś'), timeout=8); t.connect('button-clicked', lambda _t: self.sygnal(zywe, signal.SIGKILL)); self.dymki.add_toast(t)
            return False
        self.sygnal(pr, signal.SIGTERM, lambda: GLib.timeout_add(4200, sprawdz))
    def priorytet(self, pr, n):
        cudze = []
        for q in pr:
            try: os.setpriority(os.PRIO_PROCESS, q.pid, n)
            except PermissionError: cudze.append(str(q.pid))
            except ProcessLookupError: pass
        if cudze: Gio.Subprocess.new(['pkexec', '/usr/bin/renice', '-n', str(n), '-p', *cudze], Gio.SubprocessFlags.STDOUT_SILENCE | Gio.SubprocessFlags.STDERR_SILENCE)
    def uruchom(self):
        d = Adw.AlertDialog(heading=_('Uruchom zadanie'), body=_('Wpisz nazwę programu, polecenie, plik albo adres strony.')); e = Gtk.Entry(activates_default=True, hexpand=True); b = Gtk.Button(icon_name='folder-open-symbolic', tooltip_text=_('Przeglądaj')); r = Gtk.Box(spacing=8); r.append(e); r.append(b); d.set_extra_child(r); d.add_response('nie', _('Anuluj')); d.add_response('tak', _('Uruchom')); d.set_default_response('tak'); d.set_response_appearance('tak', Adw.ResponseAppearance.SUGGESTED)
        def mam(x, r):
            try: e.set_text(x.open_finish(r).get_path() or '')
            except GLib.Error: pass   # anulowano
        b.connect('clicked', lambda _b: Wybor(title=_('Wybierz plik')).open(self, None, mam))
        def odp(_d, r):
            t = e.get_text().strip()
            if r != 'tak' or not t: return
            try:
                a = next((a for a in self.programy.values() if a.should_show() and a.get_name().casefold() == t.casefold()), None); p = os.path.expanduser(t)
                if a: a.launch([], None)
                elif re.match(r'https?://', t): Gio.AppInfo.launch_default_for_uri(t, None)
                elif os.path.exists(p) and (os.path.isdir(p) or not os.access(p, os.X_OK)): Gio.AppInfo.launch_default_for_uri(Gio.File.new_for_path(p).get_uri(), None)
                else: subprocess.Popen([p] if os.path.exists(p) else shlex.split(t), start_new_session=True, cwd=GLib.get_home_dir(), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL)
            except FileNotFoundError: blad(self, _('Nie ma takiego programu'), t)
            except (OSError, ValueError, GLib.Error) as x: blad(self, _('Nie udało się uruchomić'), getattr(x, 'message', str(x)))
        d.connect('response', odp); d.present(self); e.grab_focus()
    # ---------------------------------------------------------------- wydajnosc
    def s_wydajnosc(self):
        self.podz = Gtk.Box(css_classes=['karta', 'ramka'], overflow=Gtk.Overflow.HIDDEN); self.zl = Gtk.ListBox(css_classes=['zasoby']); self.zl_s = Gtk.ScrolledWindow(child=self.zl, hscrollbar_policy=Gtk.PolicyType.NEVER, vexpand=True, width_request=236); self.zl.connect('row-selected', lambda _l, r: r and self.ustaw_zasob(r.z)); self.podz.append(self.zl_s); v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12, margin_start=20, margin_end=20, margin_top=16, margin_bottom=20, hexpand=True)
        g = Gtk.Box(spacing=12); self.zt = Gtk.Label(xalign=0, css_classes=['zas-tyt']); self.zm = Gtk.Label(xalign=1, hexpand=True, ellipsize=Pango.EllipsizeMode.END, css_classes=['dim-label']); g.append(self.zt); g.append(self.zm); g2 = Gtk.Box(); self.zo = Gtk.Label(xalign=0, hexpand=True, css_classes=['drobne'], ellipsize=Pango.EllipsizeMode.END); self.zs = Gtk.Label(css_classes=['drobne']); g2.append(self.zo); g2.append(self.zs); self.wyk = Gtk.Box(height_request=230, vexpand=True); self.b_rdz = Gtk.CheckButton(label=_('Pokaż każdy rdzeń osobno'), css_classes=['drobne']); self.b_rdz.connect('toggled', lambda _b: self.ustaw_zasob(self.zasob)); self.stat = Adw.WrapBox(child_spacing=30, line_spacing=14); self.czesci = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10); [v.append(x) for x in (g, g2, self.wyk, self.b_rdz, self.stat, self.czesci)]; self.podz.append(Gtk.ScrolledWindow(child=v, hexpand=True, vexpand=True, hscrollbar_policy=Gtk.PolicyType.NEVER)); self.zasob = None; self.rdz = [deque(maxlen=PUNKTY) for _x in range(Z.RDZENIE)]; return self.podz
    def zasoby(self, s):
        """Dopisuje pomiar do historii i odswieza opisy; nowy dysk albo siec dostaje wlasna karte."""
        Z_ = self.zas; m = s['mem']; r = rozmiar; swiezy = self.licz <= 2
        def daj(ident, *a, **k):
            if ident not in Z_: Z_[ident] = Zasob(ident.split(':')[0], ident, *a, **k)
            return Z_[ident]
        z = daj('cpu', _('Procesor'), self.pom.procesor, KOL['cpu'], 100); p = self.dane[0]; ghz = f'{s["mhz"] / 1000:.2f} GHz'.replace('.', PRZECINEK) if s['mhz'] else ''
        if not swiezy: z.h[0].append(s['cpu']); [h.append(x) for h, x in zip(self.rdz, s['rdzenie'])]
        z.krotko = f'{s["cpu"]:.0f}%' + (f' · {ghz}' if ghz else ''); z.staty = [(_('Użycie'), f'{s["cpu"]:.0f}%'), (_('Szybkość'), ghz), (_('Procesy'), str(len(p))), (_('Wątki'), str(s['watki'])), (_('Rdzenie'), str(Z.RDZENIE)), (_('Temperatura'), f'{s["temp"]:.0f}°C' if s['temp'] else ''), (_('Czas pracy'), okres(s['czas']))]
        z = daj('mem', _('Pamięć'), r(m['MemTotal']), KOL['mem'], 100); pr = 100 * s['zajete'] / m['MemTotal']; swiezy or z.h[0].append(pr); z.krotko = f'{r(s["zajete"])} ({pr:.0f}%)'; z.staty = [(_('W użyciu'), r(s['zajete'])), (_('Dostępna'), r(m['MemAvailable'])), (_('Pamięć podręczna'), r(m['Cached'] + m['Buffers'])), (_('Pamięć na dysku'), f'{r(m["SwapTotal"] - m["SwapFree"])} / {r(m["SwapTotal"])}' if m['SwapTotal'] else _('wyłączona'))]
        for n, (a, b, zaj) in s['dyski'].items(): mo = self.pom.model_dysku[n]; z = daj('dysk:' + n, _('Dysk') + (f' {len([k for k in Z_ if k.startswith("dysk:")]) + 1}' if len(s['dyski']) > 1 and 'dysk:' + n not in Z_ else ''), f'{mo[0]} · {r(mo[1])}', KOL['dysk'], None, serii=2); swiezy or (z.h[0].append(a), z.h[1].append(b)); z.krotko = f'{zaj:.0f}% · {tempo(a + b)}'; z.staty = [(_('Zajętość'), f'{zaj:.0f}%'), (_('Odczyt'), tempo(a)), (_('Zapis'), tempo(b)), (_('Rodzaj'), 'SSD' if mo[2] else 'HDD')]
        for n, (a, b) in s['siec'].items(): z = daj('siec:' + n, 'Wi-Fi' if n.startswith('wl') else 'VPN' if n.startswith(('tun', 'wg', 'ppp')) else _('Sieć'), n, KOL['siec'], None, serii=2); swiezy or (z.h[0].append(a), z.h[1].append(b)); ra = s['siec_razem'][n]; z.krotko = f'↓ {tempo(a)}  ↑ {tempo(b)}'; z.staty = [(_('Pobieranie'), tempo(a)), (_('Wysyłanie'), tempo(b)), (_('Pobrano razem'), r(ra[0])), (_('Wysłano razem'), r(ra[1]))]
        for i, (n, u, a, b) in enumerate(s['gpu']): z = daj(f'gpu:{i}', _('Karta graficzna'), n or 'AMD', KOL['gpu'], 100); swiezy or z.h[0].append(u); z.krotko = f'{u}%'; z.staty = [(_('Użycie'), f'{u}%'), (_('Pamięć karty'), f'{r(a)} / {r(b)}' if b else '')]
        return Z_.values()
    def rysuj_zasoby(self):
        for z in self.zas.values():
            if not z.wiersz:
                b = Gtk.Box(spacing=12); z.maly = Wykres(z.kolor, z.skala, True, content_width=72, content_height=46, valign=Gtk.Align.CENTER); v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, valign=Gtk.Align.CENTER, spacing=1); v.append(Gtk.Label(label=z.nazwa, xalign=0, css_classes=['nazwa'])); z.l = Gtk.Label(xalign=0, css_classes=['drobne'], ellipsize=Pango.EllipsizeMode.END); v.append(z.l); b.append(z.maly); b.append(v); z.wiersz = Gtk.ListBoxRow(child=b); z.wiersz.z = z; self.zl.append(z.wiersz)
            z.maly.ustaw(*z.h); z.l.get_label() == z.krotko or z.l.set_label(z.krotko)
        if not self.zasob: self.zl.select_row(self.zas['cpu'].wiersz)
        self.rysuj_zasob()
    def ustaw_zasob(self, z):
        if not z: return
        self.zasob = z; self.zt.set_label(z.nazwa); self.zm.set_label(z.model); self.b_rdz.set_visible(z.rodz == 'cpu' and Z.RDZENIE > 1); self.zo.set_label({'cpu': _('Użycie w ostatnich {} s'), 'mem': _('Zajęta pamięć w ostatnich {} s'), 'dysk': _('Odczyt (ciągła) i zapis (przerywana), ostatnie {} s'), 'siec': _('Pobieranie (ciągła) i wysyłanie (przerywana), ostatnie {} s'), 'gpu': _('Użycie w ostatnich {} s')}[z.rodz].format(PUNKTY * CO_ILE // 1000))
        for b in (self.wyk, self.stat, self.czesci):
            while (x := b.get_first_child()): b.remove(x)
        self.duzy = []; self.wart = {}
        if z.rodz == 'cpu' and self.b_rdz.get_active():
            n = Z.RDZENIE; kol = next(k for k in range(1, 9) if k * k >= n or k == 8); g = Gtk.Grid(row_spacing=8, column_spacing=8, row_homogeneous=True, column_homogeneous=True, hexpand=True, vexpand=True); self.duzy = [Wykres(z.kolor, 100, hexpand=True, vexpand=True, content_height=64) for _x in range(n)]; [g.attach(w, i % kol, i // kol, 1, 1) for i, w in enumerate(self.duzy)]; self.wyk.append(g)
        else: self.duzy = [Wykres(z.kolor, z.skala, hexpand=True, vexpand=True)]; self.wyk.append(self.duzy[0])
        for t, v in z.staty:
            if v: b = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1); b.append(Gtk.Label(label=t, xalign=0, css_classes=['drobne'])); l = Gtk.Label(xalign=0, css_classes=['wart']); b.append(l); self.stat.append(b); self.wart[t] = l
        if z.rodz == 'dysk': self.partycje(z.ident.split(':', 1)[1])
        self.rysuj_zasob()
    def rysuj_zasob(self):
        z = self.zasob
        if not z: return
        if len(self.duzy) > 1: [w.ustaw(h) for w, h in zip(self.duzy, self.rdz)]
        else: self.duzy[0].ustaw(*z.h)
        self.zs.set_label('100%' if z.skala else tempo(self.duzy[0].gora)); [self.wart[t].set_label(v) for t, v in z.staty if t in self.wart and self.wart[t].get_label() != v]
    def partycje(self, dysk):
        byly = set()
        for l in Z.czytaj('/proc/mounts').splitlines():
            d, m, *_r = l.split(); m = m.encode().decode('unicode_escape').encode('latin-1', 'replace').decode('utf-8', 'replace'); r = os.path.realpath(d); n = os.path.basename(r)
            if not d.startswith('/dev/') or n in byly: continue
            baza = os.listdir(f'/sys/class/block/{n}/slaves') if os.path.isdir(f'/sys/class/block/{n}/slaves') else []   # zaszyfrowany dysk lezy na partycji
            if not any(x.startswith(dysk) for x in (n, *baza)): continue
            try: s = os.statvfs(m)
            except OSError: continue
            byly.add(n); raz = s.f_blocks * s.f_frsize; wol = s.f_bavail * s.f_frsize; b = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=5); o = Gtk.Box(); o.append(Gtk.Label(label=_('System') if m == '/' else _('Uruchamianie systemu') if m.startswith('/boot') else os.path.basename(m), xalign=0, hexpand=True)); o.append(Gtk.Label(label=_('wolne {} z {}').format(rozmiar(wol), rozmiar(raz)), css_classes=['drobne'])); b.append(o); b.append(Gtk.ProgressBar(fraction=1 - wol / raz if raz else 0, css_classes=['cz'])); self.czesci.append(b)
    # ---------------------------------------------------------------- autostart
    def s_start(self): self.st_gr = Adw.PreferencesGroup(title=_('Uruchamiane po zalogowaniu'), description=_('Wyłącz to, czego nie potrzebujesz od razu. Komputer wystartuje szybciej.')); d = Gtk.Button(child=Adw.ButtonContent(icon_name='list-add-symbolic', label=_('Dodaj')), css_classes=['flat'], valign=Gtk.Align.START); d.connect('clicked', lambda _b: subprocess.Popen(['mistos-ustawienia', 'programy:start'], start_new_session=True)); self.st_gr.set_header_suffix(d); self.st_w = []; p = Adw.PreferencesPage(); p.add(self.st_gr); return p
    def lista_startu(self):
        [self.st_gr.remove(w) for w in self.st_w]; self.st_w = []; kat = os.path.join(GLib.get_user_config_dir(), 'autostart'); pliki = {}
        for d in [os.path.join(x, 'autostart') for x in reversed(GLib.get_system_config_dirs())] + [kat]:
            for f in sorted(os.listdir(d)) if os.path.isdir(d) else []: f.endswith('.desktop') and pliki.setdefault(f, []).append(os.path.join(d, f))
        def odczyt(p):
            k = GLib.KeyFile(); k.load_from_file(p, GLib.KeyFileFlags.KEEP_TRANSLATIONS | GLib.KeyFileFlags.KEEP_COMMENTS); return k
        def daj(k, n, d='', t=False):
            try: return k.get_locale_string('Desktop Entry', n, None) if t else k.get_string('Desktop Entry', n)
            except GLib.Error: return d
        w = []
        for f, sc in pliki.items():
            try: k = odczyt(sc[-1]); baza = odczyt(sc[0])
            except GLib.Error: continue
            if f in ('xapp-sn-watcher.desktop', 'at-spi-dbus-bus.desktop', 'geoclue-demo-agent.desktop', 'im-launch.desktop', 'mistos-powitanie.desktop'): continue   # czesci systemu, bez ktorych cos przestaje dzialac (np. ikony obok zegara)
            if daj(baza, 'NoDisplay') == 'true' or len(sc) == 1 and daj(k, 'Hidden') == 'true' and not sc[0].startswith(kat): continue
            tylko = [x for x in daj(baza, 'OnlyShowIn').split(';') if x]; nie = daj(baza, 'NotShowIn').split(';')
            if tylko and not {'GNOME', 'ubuntu', 'Unity'} & set(tylko) or {'GNOME', 'ubuntu'} & set(nie): continue
            if not daj(baza, 'Name') and not daj(baza, 'Exec'): continue
            wl = daj(k, 'Hidden') != 'true' and daj(k, 'X-GNOME-Autostart-enabled') != 'false'; w.append((daj(baza, 'Name', f, True), daj(baza, 'Comment', '', True), daj(baza, 'Icon', 'application-x-executable'), wl, f, sc))
        for n, op, ik, wl, f, sc in sorted(w, key=lambda x: x[0].casefold()):
            r = Adw.SwitchRow(title=GLib.markup_escape_text(n), subtitle=GLib.markup_escape_text(op), active=wl); r.add_prefix(Gtk.Image(gicon=Gio.FileIcon.new(Gio.File.new_for_path(ik)) if ik.startswith('/') else Gio.ThemedIcon.new(ik) if Gtk.IconTheme.get_for_display(self.get_display()).has_icon(ik) else Gio.ThemedIcon.new('application-x-executable'), pixel_size=30))
            def zmien(r, _p, f=f, sc=sc):
                cel = os.path.join(kat, f); os.makedirs(kat, exist_ok=True); k = odczyt(cel if os.path.exists(cel) else sc[0]); t = r.get_active(); k.set_boolean('Desktop Entry', 'Hidden', not t); k.set_boolean('Desktop Entry', 'X-GNOME-Autostart-enabled', t)
                try: k.save_to_file(cel)
                except GLib.Error as e: self.dymki.add_toast(Adw.Toast(title=e.message))
            r.connect('notify::active', zmien); self.st_gr.add(r); self.st_w.append(r)
        if not w: r = Adw.ActionRow(title=_('Żaden program nie włącza się sam po zalogowaniu.')); self.st_gr.add(r); self.st_w.append(r)
    # ---------------------------------------------------------------- uslugi systemu
    def s_uslugi(self):
        self.us_szu = Gtk.SearchEntry(placeholder_text=_('Szukaj usługi'), margin_start=22, margin_end=22, margin_bottom=10, margin_top=4); self.us_l = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE, css_classes=['boxed-list'], margin_start=22, margin_end=22, margin_bottom=22, valign=Gtk.Align.START); self.us_l.set_filter_func(lambda r: self.us_szu.get_text().casefold() in r.szukane); self.us_szu.connect('search-changed', lambda _e: self.us_l.invalidate_filter()); v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL); v.append(self.us_szu); v.append(Gtk.ScrolledWindow(child=self.us_l, vexpand=True, hscrollbar_policy=Gtk.PolicyType.NEVER)); return v
    def lista_uslug(self):
        def praca(): o = subprocess.run(['systemctl', 'list-units', '--type=service', '--all', '--plain', '--no-legend', '--no-pager'], capture_output=True, text=True, env={**os.environ, 'LC_ALL': 'C.UTF-8'}).stdout; na_okno(self.mam_uslugi, [l.split(None, 4) for l in o.splitlines() if len(l.split(None, 4)) == 5])
        threading.Thread(target=praca, daemon=True).start()
    def mam_uslugi(self, l):
        self.us_l.remove_all(); kol = {'failed': 0, 'active': 1}
        for n, zal, akt, _pod, op in sorted((x for x in l if x[1] == 'loaded'), key=lambda x: (kol.get(x[2], 2), x[4].casefold())):
            n = n.removesuffix('.service'); r = Adw.ActionRow(title=GLib.markup_escape_text(op), subtitle=GLib.markup_escape_text(n)); r.szukane = (op + n).casefold(); r.add_prefix(Gtk.Box(valign=Gtk.Align.CENTER, css_classes=['stan-us'] + ([] if akt == 'active' else ['blad'] if akt == 'failed' else ['stoi']))); r.add_suffix(Gtk.Label(label={'active': _('Działa'), 'failed': _('Błąd')}.get(akt, _('Zatrzymana')), css_classes=['drobne']))
            m = Gtk.Box(orientation=Gtk.Orientation.VERTICAL); p = Gtk.Popover(child=m, css_classes=['menu'])
            for t, c in ((_('Uruchom'), 'start'),) if akt != 'active' else ((_('Uruchom ponownie'), 'restart'), (_('Zatrzymaj'), 'stop')):
                b = Gtk.Button(css_classes=['flat'], child=Gtk.Label(label=t, xalign=0)); b.connect('clicked', lambda _b, c=c, n=n, p=p: (p.popdown(), self.usluga(c, n))); m.append(b)
            r.add_suffix(Gtk.MenuButton(icon_name='view-more-symbolic', popover=p, valign=Gtk.Align.CENTER, css_classes=['flat'])); self.us_l.append(r)
        self.podpis(_('Działa: {} z {}').format(sum(x[2] == 'active' for x in l), len(l))) if self.obecna == 'uslugi' else None
    def usluga(self, co, n):
        def po(p, r):
            try: ok = p.wait_check_finish(r)
            except GLib.Error: ok = False
            self.dymek(_('Gotowe') if ok else _('Nie zmieniono')); self.lista_uslug()
        Gio.Subprocess.new(['systemctl', co, n + '.service'], Gio.SubprocessFlags.STDERR_SILENCE).wait_check_async(None, po)
    def klawisz(self, _c, kod, _s, st):
        z = Gdk.keyval_name(kod) or ''
        if z == 'Delete' and self.wybrany() and self.stos.get_visible_child_name() == 'procesy': self.zakoncz(self.wybrany()); return True
        if st & Gdk.ModifierType.CONTROL_MASK and z == 'f': self.b_szu.set_active(True); return True
        if st & Gdk.ModifierType.CONTROL_MASK and z in ('1', '2', '3', '4'): self.idz(('procesy', 'wydajnosc', 'start', 'uslugi')[int(z) - 1]); return True
        return False

def main():
    a = Adw.Application(application_id='pl.mistos.zadania', flags=Gio.ApplicationFlags.HANDLES_COMMAND_LINE)
    def start(a, cl):
        o = a.get_active_window() or Okno(a); x = cl.get_arguments()[1:]; x and x[0] in o.pozycje and o.idz(x[0]); o.present(); return 0
    a.connect('startup', lambda a: styl.zaloz(a, CSS)); a.connect('command-line', start); return a.run(sys.argv)
if __name__ == '__main__': sys.exit(main())
