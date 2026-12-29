"""MistCode: edytor kodu MistOS. Kolory skladni, podpowiedzi podczas pisania, bledy, drzewo folderu, terminal i uruchamianie."""
import json, os, re, subprocess, sys, threading
import gi
for n, w in (('Gtk', '4.0'), ('Adw', '1'), ('GtkSource', '5'), ('Vte', '3.91')): gi.require_version(n, w)
from gi.repository import Adw, Gdk, Gio, GLib, Gtk, GtkSource, Pango, Vte
import kod_bajty as B
import kod_jezyki as J
import kod_kolory as K
import kod_mapa
import kod_slowa as S
import profil
import silnik_ai
import styl
import ustawienia as U
from tlumaczenia import EN, _
from wspolne import LEKKO, blad, na_okno, zapytaj_ai, Wybor

GSV = {'luau': 'lua', 'vue': 'html', 'svelte': 'html', 'dockerfile': 'docker'}
RODZAJE = {'s': ('view-list-symbolic', '#9aa3b2', 'słowo'), 'f': ('application-x-addon-symbolic', '#b48cf2', 'funkcja'), 'k': ('view-app-grid-symbolic', '#e0a11a', 'klasa'), 'w': ('emblem-system-symbolic', '#5aa3e0', 'właściwość'), 'b': ('insert-text-symbolic', '#4ec9b0', 'szablon'), 'z': ('font-x-generic-symbolic', '#8b93a1', 'w tym pliku'), 'v': ('font-x-generic-symbolic', '#8b93a1', 'zmienna'), 'm': ('package-x-generic-symbolic', '#4c9bf5', 'moduł')}
SESJA = os.path.join(GLib.get_user_data_dir(), 'mistos', 'kod', 'sesja.json'); DUZY = 3_000_000
PARY = {'(': ')', '[': ']', '{': '}', '"': '"', "'": "'", '`': '`'}
def styl_css():
    k = K.kolory(); c = K.ciemne(k); bok = K.mieszaj(k['tlo'], '#000000' if c else '#8a8d96', .22 if c else .09); lin = K.mieszaj(k['tlo'], k['tekst'], .13); return f'''
window.kod, window.kod toolbarview, window.kod .edytor {{ background: {k['tlo']}; color: {k['tekst']}; }} window.kod headerbar, window.kod .pas, window.kod tabbar .box {{ background: {bok}; color: {k['tekst']}; box-shadow: none; }}
.kod .drzewo, .kod .drzewo listview {{ background: {bok}; color: {k['tekst']}; }} .kod .drzewo row {{ padding: 3px 4px; border-radius: 7px; min-height: 26px; }} .kod .drzewo row:hover {{ background: alpha(currentColor, .07); }} .kod .drzewo row:selected {{ background: alpha(currentColor, .13); }}
.kod tabbar tab {{ border-radius: 9px; color: {k['tekst']}; }} .kod tabbar tab:selected {{ background: {k['tlo']}; }} .kod .sciezka {{ font-size: 12.5px; color: alpha({k['tekst']}, .62); padding: 5px 14px; }}
.kod .stan {{ background: {bok}; font-size: 12.5px; padding: 2px 8px; border-top: 1px solid {lin}; }} .kod .stan button {{ min-height: 22px; padding: 0 8px; font-weight: 500; font-size: 12.5px; border-radius: 7px; color: {k['tekst']}; }} .kod .stan .zle {{ color: #f0626c; }}
.kod textview {{ font-size: {K.czytaj('czcionka', 13)}pt; }} .kod textview > text {{ background: {k['tlo']}; }} .kod button.graj {{ background: #2f9e55; color: #fff; border-radius: 9px; padding: 3px 13px; font-weight: 600; }} .kod button.graj:hover {{ background: #37b263; }}
.podp {{ background: {K.mieszaj(k['tlo'], k['tekst'], .07)}; color: {k['tekst']}; border: 1px solid {lin}; border-radius: 10px; padding: 4px; {'' if LEKKO else 'box-shadow: 0 4px 14px rgba(0,0,0,.3);'} }} .podp .wiersz {{ padding: 0 9px; border-radius: 7px; min-height: 27px; }} .podp .wybrany {{ background: alpha({k['typ']}, .22); box-shadow: inset 0 0 0 1px {k['typ']}; }} .podp .rodzaj {{ font-size: 11.5px; opacity: .55; }}
.kod .szukacz {{ background: {bok}; padding: 6px 10px; border-bottom: 1px solid {lin}; }} .kod .szukacz entry {{ background: {k['tlo']}; color: {k['tekst']}; min-height: 30px; }} .kod paned > separator {{ background: {lin}; }} .kod .witaj .title {{ color: {k['tekst']}; }}
''' + ''.join(f'.rodz-{r} {{ color: {v[1]}; }}' for r, v in RODZAJE.items())

BLEDY_PL = [('invalid syntax. Perhaps you forgot a comma?', 'błąd składni, może brakuje przecinka?'), ("invalid syntax. Maybe you meant '==' or ':=' instead of '='?", 'błąd składni, może chodziło o == zamiast =?'), ('invalid syntax', 'błąd składni'), (r"'(.)' was never closed", r'nawias \1 nie został zamknięty'), (r"unmatched '(.)'", r'nawias \1 nie ma pary'), (r"expected ':'", 'brakuje dwukropka'), (r'unexpected indent', 'niepotrzebne wcięcie'), (r'expected an indented block after (.*) on line (\d+)', r'brakuje wcięcia pod wierszem \2'), (r'unindent does not match any outer indentation level', 'wcięcie nie pasuje do poprzednich'), (r'unterminated string literal.*', 'niezamknięty cudzysłów'), (r'unterminated triple-quoted string literal.*', 'niezamknięty potrójny cudzysłów'), (r'unexpected EOF while parsing', 'kod kończy się za wcześnie'),
    ("Expecting ',' delimiter", 'brakuje przecinka albo nawiasu'), ("Expecting ':' delimiter", 'brakuje dwukropka'), ('Expecting value', 'brakuje wartości'), ('Expecting property name enclosed in double quotes', 'nazwa musi być w cudzysłowie'), ('Extra data', 'niepotrzebny tekst po końcu'), ('Unterminated string starting at', 'niezamknięty cudzysłów'), ('Illegal trailing comma before end of object', 'niepotrzebny przecinek przed nawiasem'), ('Illegal trailing comma before end of array', 'niepotrzebny przecinek przed nawiasem'), ('Invalid control character at', 'niedozwolony znak w tekście'), ('Invalid \\escape', 'zły znak po ukośniku')]
def po_polsku(m):
    for a, b in BLEDY_PL if EN is None else ():
        x = re.fullmatch(a if a[0] in "'(eu" and 'syntax' not in a else re.escape(a), m)
        if x: return x.expand(b)
    return m

class Podpowiedzi(Gtk.Box):
    """Lista podpowiedzi pod kursorem, jak w VS Code: strzalki wybieraja, Enter albo Tab wstawia, Esc zamyka.
    Lezy w oknie edytora i ma stale osiem wierszy, w ktorych zmienia sie tylko tekst. Osobne okienko budowane od nowa przy kazdej literze zacinalo pisanie."""
    ILE, WYS = 8, 27
    def __init__(self, karta):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, halign=Gtk.Align.START, valign=Gtk.Align.START, visible=False, can_focus=False, focusable=False, width_request=360, css_classes=['podp']); self.karta = karta; self.poz = []; self.q = ''; self.nr = self.od = 0; self.w = []
        for n in range(self.ILE):
            b = Gtk.Box(spacing=9, css_classes=['wiersz']); i = Gtk.Image(pixel_size=15); l = Gtk.Label(xalign=0, hexpand=True, ellipsize=Pango.EllipsizeMode.END, width_chars=20, max_width_chars=20); r = Gtk.Label(xalign=1, css_classes=['rodzaj']); [b.append(x) for x in (i, l, r)]; g = Gtk.GestureClick(); g.connect('pressed', lambda _g, _n, _x, _y, n=n: self.wstaw(self.od + n)); b.add_controller(g); self.append(b); self.w.append([b, i, l, r, None, None, None])
        s = Gtk.EventControllerScroll(flags=Gtk.EventControllerScrollFlags.VERTICAL); s.connect('scroll', lambda _s, _x, y: (self.przesun(1 if y > 0 else -1, False), True)[1]); self.add_controller(s)
    def popdown(self): self.get_visible() and self.set_visible(False)
    def pokaz(self, q, poz):
        if poz == self.poz and q == self.q and self.get_visible(): return
        zost = self.poz[self.nr][0] if self.get_visible() and self.nr and self.nr < len(self.poz) else None; self.q, self.poz = q, poz
        if not poz: self.popdown(); return
        self.nr = next((n for n, x in enumerate(poz) if x[0] == zost), 0) if zost else 0; self.od = max(0, min(self.nr - self.ILE + 1, len(poz) - self.ILE)) if self.nr >= self.ILE else 0; self.rysuj(); self.ustaw()
    def ustaw(self):
        """Miejsce: pod slowem, a gdy brakuje go na dole, nad wierszem."""
        bu, p, sc = self.karta.buf, self.karta.pole, self.karta.sc; it = bu.get_iter_at_mark(bu.get_insert()); it.backward_chars(len(self.q)); r = p.get_iter_location(it); x, y = p.buffer_to_window_coords(Gtk.TextWindowType.WIDGET, r.x, r.y); h = min(self.ILE, len(self.poz)) * self.WYS + 10; x = max(4, min(x - 12, sc.get_width() - 380)); y = y + r.height + 3 if y + r.height + 3 + h < sc.get_height() or y < h else y - h - 3
        if (x, y) != (self.get_margin_start(), self.get_margin_top()): self.set_margin_start(max(0, x)); self.set_margin_top(max(0, y))
        self.get_visible() or self.set_visible(True)
    def rysuj(self):
        for n, w in enumerate(self.w):
            m = self.od + n; b, i, l, r = w[:4]; jest = m < len(self.poz); b.get_visible() == jest or b.set_visible(jest)
            if not jest: continue
            t, rodz, lit = self.poz[m]; kl = (t, tuple(lit))
            if w[4] != kl: w[4] = kl; lit = set(lit); l.set_markup(''.join(f'<span foreground="#4fb3ff" weight="bold">{GLib.markup_escape_text(z)}</span>' if k in lit else GLib.markup_escape_text(z) for k, z in enumerate(t)))
            if w[5] != rodz: w[5] and i.remove_css_class('rodz-' + w[5]); w[5] = rodz; i.set_from_icon_name(RODZAJE[rodz][0]); i.add_css_class('rodz-' + rodz); r.set_label(_(RODZAJE[rodz][2]))
            if w[6] != (m == self.nr): w[6] = m == self.nr; (b.add_css_class if w[6] else b.remove_css_class)('wybrany')
    def przesun(self, o, dookola=True):
        self.nr = (self.nr + o) % len(self.poz) if dookola else max(0, min(len(self.poz) - 1, self.nr + o)); self.od = max(min(self.od, self.nr), self.nr - self.ILE + 1); self.rysuj()
    def wstaw(self, n=None):
        n = self.nr if n is None else n
        if n < len(self.poz): t, r, _l = self.poz[n]; self.popdown(); self.karta.wstaw(len(self.q), t, r)

class Karta(Gtk.Box):
    """Jeden otwarty plik."""
    def __init__(self, okno, plik=None, tresc=''):
        super().__init__(orientation=Gtk.Orientation.VERTICAL); self.okno, self.plik = okno, plik; self.buf = GtkSource.Buffer(); self.zrodlo = GtkSource.File(location=plik) if plik else GtkSource.File(); self.jez = None; self.bledy = []; self.nr = 0; self.licznik = 0; self.wczytany = plik is None; self.cicho = False
        self.pole = p = GtkSource.View(buffer=self.buf, monospace=True, auto_indent=True, highlight_current_line=True, smart_backspace=True, smart_home_end=GtkSource.SmartHomeEndType.BEFORE, left_margin=8, right_margin=12, top_margin=6, bottom_margin=160, hexpand=True, vexpand=True, tab_width=4); p.set_show_line_marks(False)
        self.t_blad = self.buf.create_tag('blad', underline=Pango.Underline.ERROR, underline_rgba=self.rgba('#f0626c')); self.t_fun = self.buf.create_tag('mfun'); self.t_naw = [self.buf.create_tag(f'mnaw{i}') for i in range(3)]
        self.sc = Gtk.ScrolledWindow(child=p); self.mapa = kod_mapa.Mapa(self); self.pod = Podpowiedzi(self); nak = Gtk.Overlay(child=self.sc, hexpand=True); nak.add_overlay(self.pod); nak.set_clip_overlay(self.pod, True); b = Gtk.Box(); b.append(nak); b.append(self.mapa); self.sciezka = Gtk.Label(xalign=0, ellipsize=Pango.EllipsizeMode.START); self.sciezka.add_css_class('sciezka'); self.append(self.sciezka); self.append(b); self.slowa = {}; self.sl_nr = -1; self.pid = 0; self.koszt = 0; self.szuk = GtkSource.SearchContext(buffer=self.buf, settings=GtkSource.SearchSettings(wrap_around=True))
        k = Gtk.EventControllerKey(propagation_phase=Gtk.PropagationPhase.CAPTURE); k.connect('key-pressed', self.klawisz); p.add_controller(k); f = Gtk.EventControllerFocus(); f.connect('leave', lambda _x: self.pod.popdown()); f.connect('enter', lambda _x: self.sprawdz_dysk()); p.add_controller(f)
        self.buf.connect('changed', self.zmiana); self.buf.connect('modified-changed', lambda _x: okno.tytuly(self)); self.buf.connect('notify::cursor-position', lambda *_x: (okno.stan_pozniej(self), self.pod.get_visible() and not self.pisze and self.pod.popdown())); self.sc.get_vadjustment().connect('value-changed', lambda _x: (self.pod.popdown(), self.maluj_pozniej())); self.pisze = False; self.mid = 0
        self.odswiez()
        if plik: self.wczytaj()
        else: self.buf.set_text(tresc); self.buf.set_modified(False)
    def rgba(self, h): c = Gdk.RGBA(); c.parse(h); return c
    @property
    def nazwa(self): return self.plik.get_basename() if self.plik else _('Nowy plik')
    @property
    def lokalna(self):
        """Sciezka na dysku; admin:///etc/x wskazuje ten sam plik co /etc/x."""
        return self.plik and (self.plik.get_path() if not self.plik.has_uri_scheme('admin') else GLib.Uri.parse(self.plik.get_uri(), 0).get_path())
    # ------------------------------------------------ wyglad
    def odswiez(self):
        g = K.czytaj; p = self.pole; p.set_show_line_numbers(g('numery', True)); p.set_insert_spaces_instead_of_tabs(g('spacje', True) and self.jez not in ('go', 'makefile')); p.set_tab_width(g('wciecie', 4)); p.set_wrap_mode(Gtk.WrapMode.WORD_CHAR if g('zawijaj') else Gtk.WrapMode.NONE); self.mapa.set_visible(bool(g('minimapa', True)) and not self.okno.waskie)
        kat, ident = K.schemat(); m = GtkSource.StyleSchemeManager.get_default(); kat in (m.get_search_path() or []) or m.prepend_search_path(kat); s = m.get_scheme(ident)
        if not s: m.force_rescan(); s = m.get_scheme(ident)
        self.buf.set_style_scheme(s); k = K.kolory(); self.t_fun.set_property('foreground', k['funkcja'])
        for t, c in zip(self.t_naw, (k['nawias'], K.mieszaj(k['nawias'], '#d670d6', .75), K.mieszaj(k['nawias'], '#179fff', .8))): t.set_property('foreground', c)
        self.mapa.nowe_kolory(); self.maluj_pozniej()
    def ustaw_jezyk(self, j):
        self.jez = j; l = j and GtkSource.LanguageManager.get_default().get_language(GSV.get(j, j)); self.buf.set_language(l or None); self.buf.set_highlight_syntax(self.buf.get_char_count() < DUZY); self.stale = S.baza(j) if j else []; self.sl_jez = set(S.SLOWA.get(j, '').split()) | {'if', 'for', 'while', 'switch', 'return', 'and', 'or', 'not', 'in', 'def', 'class', 'print' if j == 'st' else ''}; self.mapa.pozniej(30); j == 'python3' and self.okno.pomoc('rozgrzej', {}, None); self.pole.set_insert_spaces_instead_of_tabs(K.czytaj('spacje', True) and j not in ('go', 'makefile')); self.okno.stan(self); self.maluj_pozniej()
    # ------------------------------------------------ plik
    def wczytaj(self, po=None):
        l = GtkSource.FileLoader.new(self.buf, self.zrodlo); self.cicho = True
        def koniec(l, r):
            self.cicho = False
            try: l.load_finish(r)
            except GLib.Error as e:
                if e.matches(Gio.io_error_quark(), Gio.IOErrorEnum.NOT_FOUND): pass   # nowy plik podany w poleceniu
                else: blad(self.okno, _('Nie udało się otworzyć {}').format(self.nazwa), e.message); self.okno.zamknij_karte(self); return
            self.wczytany = True; self.buf.set_modified(False); self.czas = self.mtime(); j = J.jezyk(self.nazwa); t = self.buf.get_text(self.buf.get_start_iter(), self.pierwszy_wiersz(), False)
            if not j and t.startswith('#!'): j = 'python3' if 'python' in t else 'sh' if 'sh' in t else 'js' if 'node' in t else None
            self.ustaw_jezyk(j); self.buf.place_cursor(self.buf.get_start_iter()); self.okno.tytuly(self); self.zmiana(self.buf); po and po()
        l.load_async(GLib.PRIORITY_DEFAULT, None, None, None, koniec)
    def pierwszy_wiersz(self): i = self.buf.get_start_iter(); i.forward_to_line_end(); return i
    def mtime(self):
        try: return self.plik.query_info('time::modified', 0, None).get_attribute_uint64('time::modified') if self.plik else 0
        except GLib.Error: return 0
    def sprawdz_dysk(self):
        """Plik zmieniony przez inny program: bez wlasnych zmian wczytuje sie sam, inaczej pyta."""
        if not self.plik or not self.wczytany or self.cicho: return
        m = self.mtime()
        if not m or m == getattr(self, 'czas', m): return
        self.czas = m
        if not self.buf.get_modified(): self.wczytaj(); return
        d = Adw.AlertDialog(heading=_('Plik zmienił się na dysku'), body=_('Inny program zmienił {}. Wczytać nową wersję? Twoje niezapisane zmiany przepadną.').format(self.nazwa)); d.add_response('nie', _('Zostaw moje')); d.add_response('tak', _('Wczytaj')); d.set_response_appearance('tak', Adw.ResponseAppearance.DESTRUCTIVE); d.connect('response', lambda _d, r: r == 'tak' and self.wczytaj()); d.present(self.okno)
    def zapisz(self, po=None, jako=None):
        if not self.plik and not jako: self.zapisz_jako(po); return
        if jako: self.plik = jako; self.zrodlo.set_location(jako)
        if self.plik.get_path(): import wersje; wersje.zachowaj(self.plik.get_path())   # poprzednia tresc: Wlasciwosci > Wersje
        s = GtkSource.FileSaver.new(self.buf, self.zrodlo); s.set_flags(GtkSource.FileSaverFlags.IGNORE_MODIFICATION_TIME)
        def koniec(s, r):
            try: s.save_finish(r)
            except GLib.Error as e: blad(self.okno, _('Nie udało się zapisać {}').format(self.nazwa), e.message); return
            self.buf.set_modified(False); self.czas = self.mtime(); self.okno.tytuly(self); j = J.jezyk(self.nazwa)
            if jako and j != self.jez: self.ustaw_jezyk(j)
            if self.jez and self.jez not in ('ini', 'json', 'markdown') and not getattr(self, 'liczony', False): self.liczony = True; profil.dodaj('kod')
            po and po()
        s.save_async(GLib.PRIORITY_DEFAULT, None, None, None, koniec)
    def zapisz_jako(self, po=None):
        d = Wybor(title=_('Zapisz jako'), initial_name=self.plik.get_basename() if self.plik else 'nowy.py')
        if self.okno.folder: d.set_initial_folder(self.okno.folder)
        def koniec(d, r):
            try: self.zapisz(po, d.save_finish(r))
            except GLib.Error: pass   # anulowano
        d.save(self.okno, None, koniec)
    # ------------------------------------------------ pisanie
    def zmiana(self, _b):
        if self.cicho: return
        self.nr += 1; n = self.nr; self.maluj_pozniej(); GLib.timeout_add(700, lambda: n == self.nr and (self.zbierz_slowa(), self.szukaj_bledow()) and False)
        if K.czytaj('autozapis') and self.plik and self.wczytany: GLib.timeout_add(1000, lambda: n == self.nr and self.buf.get_modified() and self.zapisz() and False)
    def slowo(self):
        """Poczatek slowa przed kursorem i to, co stoi przed nim."""
        i = self.buf.get_iter_at_mark(self.buf.get_insert()); a = i.copy(); a.set_line_offset(0); t = self.buf.get_text(a, i, False); m = re.search(r'[A-Za-z_$][\w$-]*$' if self.jez in ('css', 'scss') else r'[A-Za-z_$][\w$]*$', t); return m[0] if m else '', t[:m.start()] if m else t
    def klawisz(self, _c, kod, _s, st):
        ctrl, alt = st & Gdk.ModifierType.CONTROL_MASK, st & Gdk.ModifierType.ALT_MASK; n = Gdk.keyval_name(kod) or ''; z = chr(Gdk.keyval_to_unicode(kod)) if Gdk.keyval_to_unicode(kod) else ''; b = self.buf
        if self.pid and n in ('Return', 'Tab', 'KP_Enter', 'Down', 'Up'): GLib.source_remove(self.pid); self.po_literze()   # lista musi pasowac do tego, co juz napisane
        if self.pod.get_visible():
            if n in ('Down', 'Up'): self.pod.przesun(1 if n == 'Down' else -1); return True
            if n in ('Return', 'Tab', 'KP_Enter') and not ctrl: self.pod.wstaw(); return True
            if n == 'Escape': self.pod.popdown(); return True
        if ctrl and n == 'space': self.podpowiadaj(True); return True
        if ctrl or alt: return False
        i = b.get_iter_at_mark(b.get_insert()); dalej = i.get_char() if not i.is_end() else ''
        if n in ('Return', 'KP_Enter') and not b.get_has_selection(): return self.enter(i)
        if n == 'BackSpace' and not b.get_has_selection() and K.czytaj('domykaj', True):
            a = i.copy()
            if a.backward_char() and PARY.get(a.get_char()) == dalej and dalej: e = i.copy(); e.forward_char(); b.begin_user_action(); b.delete(a, e); b.end_user_action(); return True
        if z and K.czytaj('domykaj', True):
            if z in ')]}"\'`' and dalej == z: i.forward_char(); b.place_cursor(i); return True
            if z in PARY and not (z in '"\'`' and (self.w_napisie(i) or self.slowo()[0])) and (not dalej or not (dalej.isalnum() or dalej == '_')):
                if b.get_has_selection(): x, y = b.get_selection_bounds(); t = b.get_text(x, y, False); b.begin_user_action(); b.delete(x, y); b.insert_at_cursor(z + t + PARY[z]); b.end_user_action(); return True
                b.begin_user_action(); b.insert_at_cursor(z + PARY[z]); i = b.get_iter_at_mark(b.get_insert()); i.backward_char(); b.place_cursor(i); b.end_user_action(); return True
        if (z and (z.isalnum() or z in '_.$-') or n == 'BackSpace' and self.pod.get_visible()) and K.czytaj('podpowiedzi', True): self.pisze = True; self.pid and GLib.source_remove(self.pid); self.pid = GLib.timeout_add(int(max(25, min(260, self.koszt * 5))), self.po_literze)
        elif self.pod.get_visible() and z: self.pod.popdown()
        return False
    def po_literze(self): self.pid = 0; self.pisze = False; a = GLib.get_monotonic_time(); self.podpowiadaj(); self.koszt += .4 * ((GLib.get_monotonic_time() - a) / 1000 - self.koszt); return False
    def zbierz_slowa(self):
        """Nazwy z pliku do podpowiedzi. Caly tekst czytany jest tylko w przerwie w pisaniu."""
        if self.sl_nr == self.nr or self.buf.get_char_count() > 600_000: return
        t = self.buf.get_text(self.buf.get_start_iter(), self.buf.get_end_iter(), False); q = self.slowo()[0]; self.slowa = S.z_tekstu(t, q if q and len(re.findall(r'\b' + re.escape(q) + r'\b', t)) < 2 else ''); self.sl_nr = self.nr
    def enter(self, i):
        """Wciecie jak w poprzednim wierszu, glebsze po dwukropku albo otwartym nawiasie."""
        a = i.copy(); a.set_line_offset(0); t = self.buf.get_text(a, i, False); w = re.match(r'[ \t]*', t)[0]; k = t.rstrip()[-1:]; dalej = i.get_char() if not i.is_end() else ''; j = ' ' * self.pole.get_tab_width() if self.pole.get_insert_spaces_instead_of_tabs() else '\t'; glebiej = k in '([{' and k or k == ':' and self.jez in ('python3', 'gdscript', 'yaml') or self.jez in ('lua', 'luau', 'ruby') and re.search(r'\b(then|do|function\b.*\)|else)\s*$', t) or self.jez == 'st' and re.search(r'\b(THEN|DO|VAR\w*|ELSE)\s*$', t)
        b = self.buf; b.begin_user_action(); b.insert_at_cursor('\n' + w + (j if glebiej else ''))
        if glebiej and dalej and PARY.get(k) == dalej: b.insert_at_cursor('\n' + w); x = b.get_iter_at_mark(b.get_insert()); x.backward_line(); x.forward_to_line_end(); b.place_cursor(x)
        b.end_user_action(); self.pole.scroll_mark_onscreen(b.get_insert()); return True
    def w_napisie(self, i): return self.buf.iter_has_context_class(i, 'string') or self.buf.iter_has_context_class(i, 'comment')
    def podpowiadaj(self, wymus=False):
        q, przed = self.slowo(); kropka = przed.endswith(('.', '->', '::')); i = self.buf.get_iter_at_mark(self.buf.get_insert()); a = i.copy(); a.backward_char()
        if self.buf.get_char_count() > DUZY or not self.jez or not wymus and (len(q) < 1 and not kropka or self.w_napisie(a) or q[:1].isdigit()): self.pod.popdown(); return
        self.licznik += 1; n = self.licznik; jedi = self.jez == 'python3'
        if not kropka or not jedi: self.pokaz_pod(q, przed, [])
        if jedi: t = self.buf.get_text(self.buf.get_start_iter(), self.buf.get_end_iter(), False); self.okno.pomoc('podp', {'t': t, 'w': i.get_line() + 1, 'k': i.get_line_offset(), 's': self.lokalna}, lambda w: w and n == self.licznik and not self.pid and self.slowo()[0] == q and self.pokaz_pod(q, przed, w))
    def pokaz_pod(self, q, przed, wiecej):
        naz = {}; kropka = przed.endswith(('.', '->', '::'))
        if not kropka or not wiecej:
            self.sl_nr < 0 and self.zbierz_slowa()
            for k, r in self.slowa.items(): naz.setdefault((k, r), 0)
            pelne = (przed.rsplit(None, 1)[-1:] or [''])[0]; pelne = re.split(r'[^\w.:]', pelne)[-1]
            for k, r in self.stale:
                if kropka:
                    if k.startswith(pelne): naz.setdefault((k[len(pelne):], r), 8)
                else: naz.setdefault((k, r), 7 if r in 'bs' else 1)
        for k, r in wiecej: naz[(k, r)] = 6 if kropka else 2
        w = {}
        for (k, r), dod in naz.items():
            m = S.pasuje(q, k) if q else (50, ())
            if m and k != q and (k not in w or w[k][0] < m[0] + dod): w[k] = (m[0] + dod, k, r, m[1])
        if q and any(k == q and r == 'b' for k, r in naz): w[q] = (130, q, 'b', range(len(q)))
        self.pod.pokaz(q, [(k, r, l) for _p, k, r, l in sorted(w.values(), key=lambda x: (-x[0], x[1].lower()))[:40]])
    def wstaw(self, ile, t, r):
        b = self.buf; b.begin_user_action(); i = b.get_iter_at_mark(b.get_insert()); a = i.copy(); a.backward_chars(ile); b.delete(a, i)
        if r == 'b':
            wc = re.match(r'[ \t]*', self.slowo()[1])[0]; j = ' ' * self.pole.get_tab_width() if self.pole.get_insert_spaces_instead_of_tabs() else '\t'; s = S.SZABLONY[self.jez][t].replace('\t', j).replace('\n', '\n' + wc); x, _s, y = s.partition('|'); b.insert_at_cursor(x); m = b.create_mark(None, b.get_iter_at_mark(b.get_insert()), True); b.insert_at_cursor(y); b.place_cursor(b.get_iter_at_mark(m)); b.delete_mark(m)
        else: b.insert_at_cursor(t)
        b.end_user_action()
    # ------------------------------------------------ dodatkowe kolory: nazwy funkcji i nawiasy parami, tylko w widocznej czesci
    def maluj_pozniej(self):
        if not self.mid: self.mid = GLib.timeout_add(110, self.maluj)
    def maluj(self):
        self.mid = 0; b = self.buf; r = self.pole.get_visible_rect(); a = self.pole.get_iter_at_location(r.x, r.y)[1]; e = self.pole.get_iter_at_location(r.x, r.y + r.height)[1]; a.set_line_offset(0); a.backward_lines(30); e.forward_lines(6)
        TG = (self.t_fun, *self.t_naw); chce = [[], [], [], []]; od = a.get_offset(); kon = e.get_offset()
        if self.jez and self.jez not in ('markdown', 'diff', 'ini', 'latex') and b.get_char_count() <= DUZY:
            t = b.get_text(a, e, True); gl = 0; SL = self.sl_jez
            for m in re.finditer(r'([A-Za-z_]\w*!?)(?=\s?\()|[()\[\]{}]', t):
                if m[1] and (m[1] in SL or self.jez in ('html', 'xml', 'css', 'json')) or self.w_napisie(b.get_iter_at_offset(od + m.start())): continue
                n = 0
                if not m[1]: gl -= m[0] in ')]}' and gl > 0; n = gl % 3 + 1; gl += m[0] in '([{'
                w = chce[n]; x, y = od + m.start(), od + m.end()
                if w and w[-1][1] == x: w[-1] = (w[-1][0], y)
                else: w.append((x, y))
        # zmieniane sa tylko kawalki, ktore naprawde maja inny kolor: kazda zmiana kaze edytorowi ulozyc wiersz od nowa
        for tg, w in zip(TG, chce):
            jest = []; i = a.copy(); x = od if i.has_tag(tg) else None
            while i.forward_to_tag_toggle(tg) and i.get_offset() <= kon:
                if x is None: x = i.get_offset()
                else: jest.append((x, i.get_offset())); x = None
            if x is not None and x < kon: jest.append((x, kon))
            if jest == w: continue
            J_, W_ = set(jest), set(w); P = b.get_iter_at_offset
            for p, q in J_ - W_: b.remove_tag(tg, P(p), P(q))
            for p, q in W_ - J_: b.apply_tag(tg, P(p), P(q))
        return False
    # ------------------------------------------------ bledy
    def szukaj_bledow(self):
        b = self.buf; n = self.nr
        if K.czytaj('bledy', True) and self.jez in ('python3', 'json') and b.get_char_count() < 1_000_000: self.okno.pomoc('bledy', {'t': b.get_text(b.get_start_iter(), b.get_end_iter(), False), 'j': self.jez}, lambda w: n == self.nr and self.pokaz_blad(w))
        else: self.pokaz_blad(None)
        return True
    def pokaz_blad(self, w):
        b = self.buf; w = w and (w[0], w[1], po_polsku(w[2])); nowe = [w] if w else []
        if nowe == self.bledy and not w: return
        self.bledy and b.remove_tag(self.t_blad, b.get_start_iter(), b.get_end_iter()); self.bledy = nowe
        if w:
            ok, a = b.get_iter_at_line(max(0, min(w[0], b.get_line_count()) - 1)); e = a.copy(); e.ends_line() or e.forward_to_line_end()
            while not a.equal(e) and a.get_char() in ' \t': a.forward_char()
            b.apply_tag(self.t_blad, a, e)
        self.okno.tytuly(self); self.okno.stan(self)
    def idz(self, w, k=1): _ok, i = self.buf.get_iter_at_line(max(0, min(w, self.buf.get_line_count()) - 1)); i.forward_chars(max(0, min(k - 1, i.get_chars_in_line() - 1))); self.buf.place_cursor(i); self.pole.scroll_to_iter(i, .2, True, 0, .4); self.pole.grab_focus()
    def komentarz(self):
        z = J.komentarz(self.jez); b = self.buf
        if not z: return
        a, e = b.get_selection_bounds() if b.get_has_selection() else (b.get_iter_at_mark(b.get_insert()),) * 2; x, y = a.get_line(), e.get_line() - (1 if e.get_line() > a.get_line() and e.starts_line() else 0); wie = []
        for n in range(x, y + 1): _ok, i = b.get_iter_at_line(n); k = i.copy(); k.ends_line() or k.forward_to_line_end(); wie.append(b.get_text(i, k, False))
        zdejmij = all(not w.strip() or w.lstrip().startswith(z) for w in wie); wc = min((len(w) - len(w.lstrip()) for w in wie if w.strip()), default=0); b.begin_user_action()
        for n, w in zip(range(x, y + 1), wie):
            if not w.strip(): continue
            _ok, i = b.get_iter_at_line(n)
            if zdejmij: p = len(w) - len(w.lstrip()); i.forward_chars(p); k = i.copy(); k.forward_chars(len(z) + (w[p + len(z):p + len(z) + 1] == ' ')); b.delete(i, k)
            else: i.forward_chars(wc); b.insert(i, z + ' ')
        b.end_user_action()

class Wezel(__import__('gi').repository.GObject.Object):
    """Plik albo folder w drzewie."""
    def __init__(self, f, nazwa, kat, ikona): super().__init__(); self.f, self.nazwa, self.kat, self.ikona = f, nazwa, kat, ikona
UKRYJ = {'node_modules', '__pycache__', '.git', '.venv', 'venv', '.idea', '.vscode', 'target', 'dist', '.mypy_cache'}
def zawartosc(f):
    m = Gio.ListStore(item_type=Wezel); w = []
    try:
        for i in f.enumerate_children('standard::name,standard::display-name,standard::type,standard::icon,standard::is-hidden', 0, None):
            k = i.get_file_type() == Gio.FileType.DIRECTORY
            if i.get_name() not in UKRYJ and not (i.get_is_hidden() and k): w.append(Wezel(f.get_child(i.get_name()), i.get_display_name(), k, i.get_icon()))
    except GLib.Error: pass   # brak dostepu do folderu
    for x in sorted(w, key=lambda x: (not x.kat, x.nazwa.casefold()))[:2000]: m.append(x)
    return m

class Okno(Adw.ApplicationWindow):
    def __init__(self, app):
        super().__init__(application=app, title='MistCode', width_request=360, height_request=320); styl.rozmiar_okna(self, 1180, 800); self.add_css_class('mist'); self.add_css_class('kod'); self.folder = None; self.waskie = False; self._pom = self._czeka = None; self._pyt = {}; self._sid = 0; self.zam = False
        self.karty = Adw.TabView(); self.karty.connect('close-page', self.zamykanie_karty); self.karty.connect('notify::selected-page', lambda *_x: self.zmiana_karty()); pas = Adw.TabBar(view=self.karty, autohide=False, expand_tabs=False); pas.add_css_class('pas')
        g = Adw.HeaderBar(); self.bok = Gtk.ToggleButton(icon_name='sidebar-show-symbolic', tooltip_text=_('Pliki folderu (Ctrl+B)')); g.pack_start(self.bok); n = Gtk.Button(icon_name='document-new-symbolic', tooltip_text=_('Nowy plik (Ctrl+N)'), action_name='win.nowy'); o = Gtk.Button(icon_name='document-open-symbolic', tooltip_text=_('Otwórz (Ctrl+O)'), action_name='win.otworz'); g.pack_start(n); g.pack_start(o)
        self.tyt = Adw.WindowTitle(title='MistCode'); g.set_title_widget(self.tyt); m = Gio.Menu(); a = Gio.Menu(); [a.append(t, d) for t, d in ((_('Otwórz folder'), 'win.folder'), (_('Zapisz'), 'win.zapisz'), (_('Zapisz jako'), 'win.zapiszjako'))]; b = Gio.Menu(); [b.append(t, d) for t, d in ((_('Znajdź i zamień'), 'win.zamien'), (_('Idź do wiersza'), 'win.wiersz'), (_('Komentarz'), 'win.komentarz'), (_('Terminal'), 'win.terminal'))]; c = Gio.Menu(); silnik_ai.gotowy() and c.append(_('Zapytaj MistAI o zaznaczenie'), 'win.ai'); c.append(_('Kolory i ustawienia'), 'win.ustawienia'); [m.append_section(None, x) for x in (a, b, c)]; g.pack_end(Gtk.MenuButton(icon_name='open-menu-symbolic', menu_model=m, tooltip_text=_('Menu')))
        u = Gio.Menu(); [u.append(t, d) for t, d in ((_('Uruchom'), 'win.uruchom'), (_('Uruchom jako administrator'), 'win.admin'), (_('Uruchom za pomocą…'), 'win.zapomoca'), (_('Zamień na .exe, .dll i inne…'), 'win.format'))]; self.graj = Adw.SplitButton(menu_model=u, tooltip_text=_('Uruchom (F5)'), visible=False); z = Gtk.Box(spacing=6); z.append(Gtk.Image(icon_name='media-playback-start-symbolic')); self.graj_t = Gtk.Label(label=_('Uruchom')); z.append(self.graj_t); self.graj.set_child(z); self.graj.connect('clicked', lambda _x: self.uruchom()); g.pack_end(self.graj)
        self.szukacz(); self.stos = Gtk.Stack(); self.stos.add_named(self.karty, 'karty'); self.stos.add_named(self.powitanie(), 'pusto'); self.term = None; self.dol = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, visible=False, height_request=130); self.pion = Gtk.Paned(orientation=Gtk.Orientation.VERTICAL, start_child=self.stos, end_child=self.dol, resize_end_child=False, shrink_end_child=False, shrink_start_child=False, vexpand=True)
        self.st = Gtk.Box(spacing=2); self.st.add_css_class('stan'); self.s_bl = Gtk.Button(css_classes=['flat']); self.s_bl.connect('clicked', lambda _x: self.karta() and self.karta().bledy and self.karta().idz(*self.karta().bledy[0][:2])); self.s_poz = Gtk.Button(css_classes=['flat'], action_name='win.wiersz'); self.s_jez = Gtk.MenuButton(css_classes=['flat'], direction=Gtk.ArrowType.UP); s_kol = Gtk.Button(css_classes=['flat'], label=_('Kolory'), action_name='win.ustawienia'); s_ter = Gtk.Button(css_classes=['flat'], label=_('Terminal'), action_name='win.terminal'); [self.st.append(x) for x in (s_ter, self.s_bl, Gtk.Box(hexpand=True), self.s_poz, self.s_jez, s_kol)]; self.s_jez.set_popover(self.lista_jezykow())
        p = Adw.ToolbarView(content=self.pion); p.add_top_bar(pas); p.add_top_bar(self.szu); p.add_bottom_bar(self.st); self.podzial = Adw.OverlaySplitView(content=p, sidebar=self.drzewo_bok(), show_sidebar=False, min_sidebar_width=210, max_sidebar_width=320, sidebar_width_fraction=.24); self.bok.bind_property('active', self.podzial, 'show-sidebar', 1 | 2); self.dymki = Adw.ToastOverlay(child=self.podzial); w = Adw.ToolbarView(content=self.dymki); w.add_top_bar(g); self.set_content(w)
        b = Adw.Breakpoint.new(Adw.BreakpointCondition.parse('max-width: 700sp')); b.add_setter(self.podzial, 'collapsed', True); b.add_setter(self.graj_t, 'visible', False); b.connect('apply', lambda _x: self.szer(True)); b.connect('unapply', lambda _x: self.szer(False)); self.add_breakpoint(b)
        for n, f, sk in (('nowy', lambda: self.dodaj(), 'n'), ('otworz', self.otworz_okno, 'o'), ('folder', self.wybierz_folder, '<Shift>o'), ('zapisz', lambda: self.karta() and self.karta().zapisz(), 's'), ('zapiszjako', lambda: self.karta() and self.karta().zapisz_jako(), '<Shift>s'), ('zamknij', lambda: self.karty.get_selected_page() and self.karty.close_page(self.karty.get_selected_page()), 'w'), ('szukaj', lambda: self.pokaz_szukacz(False), 'f'), ('zamien', lambda: self.pokaz_szukacz(True), 'h'), ('wiersz', self.do_wiersza, 'g'), ('komentarz', lambda: self.karta() and self.karta().komentarz(), 'slash'), ('terminal', self.przelacz_terminal, 'grave'), ('bok', lambda: self.bok.set_active(not self.bok.get_active()), 'b'), ('ustawienia', self.ustawienia, 'comma'), ('ai', self.do_ai, 'i'), ('uruchom', self.uruchom, 'Return'), ('admin', lambda: self.uruchom('admin'), None), ('zapomoca', lambda: self.uruchom('zapomoca'), None), ('format', lambda: self.uruchom('zamien'), None), ('wieksza', lambda: self.czcionka(1), 'plus'), ('mniejsza', lambda: self.czcionka(-1), 'minus')):
            a = Gio.SimpleAction.new(n, None); a.connect('activate', lambda _a, _p, f=f: f()); self.add_action(a); sk and app.set_accels_for_action('win.' + n, ['<Control>' + sk] + (['F5'] if n == 'uruchom' else ['<Control>equal'] if n == 'wieksza' else []))
        self.connect('close-request', self.zamykanie); cel = Gtk.DropTarget.new(Gdk.FileList, Gdk.DragAction.COPY); cel.connect('drop', lambda _c, v, *_a: ([self.otworz(f) for f in v.get_files()], True)[1]); self.add_controller(cel); self.gs = K.gs(); self.gs and self.gs.connect('changed', lambda *_x: self.odswiez()); self.zmiana_karty()
    def szer(self, w): self.waskie = w; [k.odswiez() for k in self.wszystkie()]
    def wszystkie(self): return [self.karty.get_nth_page(i).get_child() for i in range(self.karty.get_n_pages())]
    def karta(self): p = self.karty.get_selected_page(); return p.get_child() if p else None
    def odswiez(self): self.get_application().mist_przebuduj(); [k.odswiez() for k in self.wszystkie()]; self.term and self.kolory_terminala()
    def powitanie(self):
        s = Adw.StatusPage(icon_name='mistos-kod', title='MistCode', description=_('Otwórz plik albo folder i zacznij pisać.')); s.add_css_class('witaj'); b = Adw.WrapBox(child_spacing=8, line_spacing=8, align=.5)
        for t, a in ((_('Nowy plik'), 'win.nowy'), (_('Otwórz plik'), 'win.otworz'), (_('Otwórz folder'), 'win.folder')): b.append(Gtk.Button(label=t, action_name=a, css_classes=['pill']))
        s.set_child(b); return s
    # ------------------------------------------------ karty i pliki
    def dodaj(self, plik=None, tresc=''):
        k = B.Bajty(self, plik) if plik and B.binarny(plik) else Karta(self, plik, tresc); p = self.karty.append(k); k.strona = p; self.karty.set_selected_page(p); self.tytuly(k); plik or k.ustaw_jezyk(None); GLib.idle_add(lambda: k.pole.grab_focus() and False); return k
    def otworz(self, f, wiersz=None):
        if f.query_file_type(0, None) == Gio.FileType.DIRECTORY: self.ustaw_folder(f); return
        for k in self.wszystkie():
            if k.plik and k.plik.equal(f): self.karty.set_selected_page(k.strona); wiersz and k.idz(wiersz); return
        k = self.dodaj(f); wiersz and GLib.timeout_add(300, lambda: k.idz(wiersz) and False)
        if not self.folder and f.get_parent() and f.get_path(): self.ustaw_folder(f.get_parent(), False)
    def tytuly(self, k):
        s = getattr(k, 'strona', None)
        klucz = (k.nazwa, len(k.bledy), k.buf.get_modified(), k.lokalna)
        if not s: return
        if getattr(k, 'opisane', None) == klucz: self.karty.get_selected_page() == s and self.zmiana_karty(False); return
        k.opisane = klucz; s.set_title(k.nazwa + (f' ({len(k.bledy)})' if k.bledy else '')); s.set_needs_attention(False); s.set_indicator_icon(Gio.ThemedIcon.new('media-record-symbolic') if k.buf.get_modified() else None); typ = Gio.content_type_guess(k.nazwa, None)[0]; s.set_icon(Gio.content_type_get_icon(typ if k.plik else 'text/plain')); s.set_tooltip(GLib.markup_escape_text(k.lokalna or k.nazwa)); d = GLib.get_home_dir(); p = k.lokalna or ''; k.sciezka.set_label('  ›  '.join(((_('Folder domowy') + p[len(d):]) if p.startswith(d) else p).strip('/').split('/')) if p else _('Niezapisany plik')); self.karty.get_selected_page() == s and self.zmiana_karty(False)
    def zmiana_karty(self, fokus=True):
        k = self.karta(); self.stos.set_visible_child_name('karty' if k else 'pusto'); self.st.set_visible(bool(k)); self.graj.set_visible(bool(k and (k.jez and J.uruchamialny('x' + next(iter([r for r, j in J.ROZ.items() if j == k.jez]), ''))))); self.tyt.set_title(k.nazwa if k else 'MistCode'); self.tyt.set_subtitle(_('Administrator') if k and k.plik and k.plik.has_uri_scheme('admin') else ''); k and self.stan(k)
    def stan_pozniej(self, k):
        if not self._sid: self._sid = GLib.timeout_add(60, lambda: (setattr(self, '_sid', 0), self.stan(k)) and False)
    def stan(self, k):
        if k is not self.karta(): return
        self.s_jez.set_visible(not isinstance(k, B.Bajty))
        if isinstance(k, B.Bajty): self.s_bl.set_visible(False); self.s_poz.set_label(k.opis_stanu()); return
        i = k.buf.get_iter_at_mark(k.buf.get_insert()); self.s_poz.set_label(_('Wiersz {}, kolumna {}').format(i.get_line() + 1, i.get_line_offset() + 1)); self.s_jez.set_label(J.nazwa(k.jez) or _('Zwykły tekst')); self.s_bl.set_visible(bool(k.bledy) or k.jez in ('python3', 'json')); self.s_bl.set_label(_('Wiersz {}: {}').format(k.bledy[0][0], k.bledy[0][2])[:70] if k.bledy else _('Brak błędów')); self.s_bl.has_css_class('zle') == bool(k.bledy) or (self.s_bl.add_css_class if k.bledy else self.s_bl.remove_css_class)('zle')
    def zamknij_karte(self, k): k.buf.set_modified(False); self.karty.close_page(k.strona)
    def zamykanie_karty(self, w, p):
        k = p.get_child()
        if not k.buf.get_modified() or (not k.plik and not k.buf.get_char_count()): w.close_page_finish(p, True); return True
        def po(r):
            if r == 'zapisz': k.zapisz(lambda: w.close_page_finish(p, True)); not k.plik and w.close_page_finish(p, False)
            else: w.close_page_finish(p, r == 'nie')
        self.pytaj_zapis([k], po); return True
    def pytaj_zapis(self, ks, po):
        d = Adw.AlertDialog(heading=_('Zapisać zmiany?'), body=_('Niezapisane pliki: {}').format(', '.join(k.nazwa for k in ks))); [d.add_response(i, t) for i, t in (('wroc', _('Anuluj')), ('nie', _('Nie zapisuj')), ('zapisz', _('Zapisz')))]; d.set_response_appearance('nie', Adw.ResponseAppearance.DESTRUCTIVE); d.set_response_appearance('zapisz', Adw.ResponseAppearance.SUGGESTED); d.set_close_response('wroc'); d.set_default_response('zapisz'); d.connect('response', lambda _d, r: po(r)); d.present(self)
    def zamykanie(self, _x):
        nz = [k for k in self.wszystkie() if k.buf.get_modified() and (k.plik or k.buf.get_char_count())]
        if nz and not self.zam:
            def po(r):
                if r == 'nie': self.zam = True; self.close()
                elif r == 'zapisz':
                    ile = [len(nz)]
                    def zapisany(): ile[0] -= 1; ile[0] or (setattr(self, 'zam', True), self.close())
                    [k.zapisz(zapisany) for k in nz]
            self.pytaj_zapis(nz, po); return True
        os.makedirs(os.path.dirname(SESJA), exist_ok=True)
        with open(SESJA, 'w', encoding='utf-8') as f: json.dump({'pliki': [k.plik.get_uri() for k in self.wszystkie() if k.plik and k.plik.get_path()], 'folder': self.folder.get_uri() if self.folder else None, 'bok': self.bok.get_active()}, f)
        return False
    def otworz_okno(self):
        d = Wybor(title=_('Otwórz')); self.folder and d.set_initial_folder(self.folder)
        def koniec(d, r):
            try: [self.otworz(f) for f in d.open_multiple_finish(r)]
            except GLib.Error: pass   # anulowano
        d.open_multiple(self, None, koniec)
    # ------------------------------------------------ drzewo
    def drzewo_bok(self):
        self.d_tyt = Gtk.Label(xalign=0, css_classes=['heading'], hexpand=True, ellipsize=Pango.EllipsizeMode.END); h = Gtk.Box(spacing=4, margin_start=14, margin_end=6, margin_top=8, margin_bottom=4); h.append(self.d_tyt); [h.append(Gtk.Button(icon_name=i, action_name=a, tooltip_text=t, css_classes=['flat'])) for i, a, t in (('folder-open-symbolic', 'win.folder', _('Otwórz folder')),)]; o = Gtk.Button(icon_name='view-refresh-symbolic', css_classes=['flat'], tooltip_text=_('Odśwież')); o.connect('clicked', lambda _x: self.folder and self.ustaw_folder(self.folder)); h.append(o)
        f = Gtk.SignalListItemFactory()
        def zaloz(_f, li): b = Gtk.Box(spacing=7); e = Gtk.TreeExpander(child=b); b.append(Gtk.Image(pixel_size=18)); b.append(Gtk.Label(xalign=0, ellipsize=Pango.EllipsizeMode.MIDDLE)); li.set_child(e); pr = Gtk.GestureClick(button=3); pr.connect('pressed', lambda _g, _n, x, y: self.menu_pliku(e, li.get_item().get_item(), x, y)); e.add_controller(pr)
        def wiaz(_f, li): r = li.get_item(); w = r.get_item(); e = li.get_child(); e.set_list_row(r); b = e.get_child(); b.get_first_child().set_from_gicon(Gio.content_type_get_icon(Gio.content_type_guess(w.nazwa, None)[0]) if not w.kat else w.ikona); b.get_last_child().set_label(w.nazwa)
        f.connect('setup', zaloz); f.connect('bind', wiaz); self.drz = Gtk.ListView(factory=f, single_click_activate=True); self.drz.connect('activate', self.z_drzewa); b = Gtk.Box(orientation=Gtk.Orientation.VERTICAL); b.add_css_class('drzewo'); b.append(h); b.append(Gtk.ScrolledWindow(child=self.drz, vexpand=True)); return b
    def ustaw_folder(self, f, pokaz=True): self.folder = f; self.d_tyt.set_label(f.get_basename() or '/'); m = Gtk.TreeListModel.new(zawartosc(f), False, False, lambda w: zawartosc(w.f) if w.kat else None); self.drz.set_model(Gtk.SingleSelection(model=m, autoselect=False)); pokaz and not self.waskie and self.bok.set_active(True)
    def z_drzewa(self, l, n):
        r = l.get_model().get_item(n); w = r.get_item()
        if w.kat: r.set_expanded(not r.get_expanded())
        else: self.otworz(w.f); self.waskie and self.bok.set_active(False)
    def menu_pliku(self, przy, w, x, y):
        p = Gtk.Popover(has_arrow=False); b = Gtk.Box(orientation=Gtk.Orientation.VERTICAL); s = w.f.get_path(); C = lambda c: lambda: subprocess.Popen(['mistos-plik', c, s], start_new_session=True)
        def usun():
            try: w.f.trash(None); self.ustaw_folder(self.folder)
            except GLib.Error as e: blad(self, _('Nie udało się usunąć'), e.message)
        def nazwij():
            pole = Adw.EntryRow(title=_('Nazwa'), text=w.nazwa); g = Adw.PreferencesGroup(); g.add(pole); d = Adw.AlertDialog(heading=_('Zmień nazwę'), extra_child=g); d.add_response('nie', _('Anuluj')); d.add_response('tak', _('Zmień'))
            def po(_d, r):
                if r == 'tak' and pole.get_text().strip():
                    try:
                        nowy = w.f.set_display_name(pole.get_text().strip().replace('/', '-'), None)
                        for k in self.wszystkie():
                            if k.plik and k.plik.equal(w.f): k.plik = nowy; k.zrodlo.set_location(nowy); k.ustaw_jezyk(J.jezyk(k.nazwa)); self.tytuly(k)
                        self.ustaw_folder(self.folder)
                    except GLib.Error as e: blad(self, _('Nie udało się zmienić nazwy'), e.message)
            d.connect('response', po); d.present(self)
        for t, f in ([(_('Uruchom'), C('uruchom')), (_('Uruchom jako administrator'), C('admin'))] if not w.kat and J.uruchamialny(w.nazwa) else []) + [(_('Pokaż w Plikach'), lambda: Gtk.FileLauncher(file=w.f).open_containing_folder(self, None, None)), (_('Zmień nazwę'), nazwij), (_('Przenieś do kosza'), usun), (_('Właściwości'), C('wlasciwosci'))]: g = Gtk.Button(child=Gtk.Label(label=t, xalign=0), css_classes=['flat']); g.connect('clicked', lambda _x, f=f: (p.popdown(), f())); b.append(g)
        p.set_child(b); p.set_parent(przy); r = Gdk.Rectangle(); r.x, r.y, r.width, r.height = int(x), int(y), 1, 1; p.set_pointing_to(r); p.connect('closed', lambda _x: GLib.idle_add(lambda: p.unparent() and False)); p.popup()
    def wybierz_folder(self):
        def koniec(d, r):
            try: self.ustaw_folder(d.select_folder_finish(r))
            except GLib.Error: pass   # anulowano
        Wybor(title=_('Otwórz folder')).select_folder(self, None, koniec)
    # ------------------------------------------------ szukanie
    def szukacz(self):
        self.szu = Gtk.Revealer(transition_duration=120); v = Adw.WrapBox(child_spacing=6, line_spacing=6); v.add_css_class('szukacz'); self.sz = Gtk.SearchEntry(placeholder_text=_('Znajdź'), width_chars=22); self.za = Gtk.Entry(placeholder_text=_('Zamień na'), width_chars=20); self.ile = Gtk.Label(css_classes=['dim-label'], width_chars=8); self.wlk = Gtk.ToggleButton(label='Aa', tooltip_text=_('Rozróżniaj wielkie litery'), css_classes=['flat']); self.reg = Gtk.ToggleButton(label='.*', tooltip_text=_('Wyrażenie regularne'), css_classes=['flat'])
        P = lambda i, t, f: (lambda b: (b.connect('clicked', lambda _x: f()), b)[1])(Gtk.Button(icon_name=i, tooltip_text=t, css_classes=['flat'])); self.zam_b = [self.za] + [(lambda b, f: (b.connect('clicked', lambda _x: f()), b)[1])(Gtk.Button(label=t), f) for t, f in ((_('Zamień'), lambda: self.zamien(False)), (_('Wszystkie'), lambda: self.zamien(True)))]
        for x in (self.sz, self.wlk, self.reg, self.ile, P('go-up-symbolic', _('Poprzedni'), lambda: self.nastepny(True)), P('go-down-symbolic', _('Następny'), lambda: self.nastepny(False)), *self.zam_b, P('window-close-symbolic', _('Zamknij'), self.schowaj_szukacz)): v.append(x)
        self.szu.set_child(v); self.sz.connect('search-changed', lambda _x: self.szukaj()); self.sz.connect('activate', lambda _x: self.nastepny(False)); self.sz.connect('stop-search', lambda _x: self.schowaj_szukacz()); self.wlk.connect('toggled', lambda _x: self.szukaj()); self.reg.connect('toggled', lambda _x: self.szukaj()); self.za.connect('activate', lambda _x: self.zamien(False))
    def pokaz_szukacz(self, zam):
        k = self.karta()
        if not k: return
        if isinstance(k, B.Bajty): k.szukaj_okno(); return
        [x.set_visible(zam) for x in self.zam_b]; self.szu.set_reveal_child(True); b = k.buf
        if b.get_has_selection(): t = b.get_text(*b.get_selection_bounds(), False); '\n' in t or self.sz.set_text(t)
        self.sz.grab_focus(); self.szukaj()
    def schowaj_szukacz(self): self.szu.set_reveal_child(False); [k.szuk.get_settings().set_search_text(None) for k in self.wszystkie()]; self.karta() and self.karta().pole.grab_focus()
    def szukaj(self):
        k = self.karta()
        if not k: return
        s = k.szuk.get_settings(); s.set_regex_enabled(self.reg.get_active()); s.set_case_sensitive(self.wlk.get_active()); s.set_search_text(self.sz.get_text() or None); GLib.timeout_add(160, lambda: self.ile.set_label('' if not self.sz.get_text() else _('Brak') if k.szuk.get_occurrences_count() == 0 else str(max(0, k.szuk.get_occurrences_count()))) and False)
    def nastepny(self, wstecz):
        k = self.karta()
        if not k or not self.sz.get_text(): return None
        b = k.buf; a, e = b.get_selection_bounds() if b.get_has_selection() else (b.get_iter_at_mark(b.get_insert()),) * 2; ok, x, y, _z = k.szuk.backward(a) if wstecz else k.szuk.forward(e)
        if ok: b.select_range(x, y); k.pole.scroll_to_iter(x, .2, False, 0, 0)
        return ok
    def zamien(self, wsz):
        k = self.karta()
        if not k or not self.sz.get_text(): return
        try:
            if wsz: n = k.szuk.replace_all(self.za.get_text(), -1); self.dymki.add_toast(Adw.Toast(title=_('Zamieniono: {}').format(n))); self.szukaj(); return
            if k.buf.get_has_selection(): k.szuk.replace(*k.buf.get_selection_bounds(), self.za.get_text(), -1)
        except GLib.Error as e: self.dymki.add_toast(Adw.Toast(title=e.message[:120])); return
        self.nastepny(False); self.szukaj()
    def do_wiersza(self):
        k = self.karta()
        if not k: return
        if isinstance(k, B.Bajty): k.do_miejsca(); return
        p = Adw.EntryRow(title=_('Numer wiersza (1–{})').format(k.buf.get_line_count()), input_purpose=Gtk.InputPurpose.DIGITS); g = Adw.PreferencesGroup(); g.add(p); d = Adw.AlertDialog(heading=_('Idź do wiersza'), extra_child=g); d.add_response('nie', _('Anuluj')); d.add_response('tak', _('Idź')); d.set_default_response('tak'); idz = lambda: p.get_text().strip().isdigit() and k.idz(int(p.get_text())); d.connect('response', lambda _d, r: r == 'tak' and idz()); p.connect('entry-activated', lambda _x: (d.force_close(), idz())); d.present(self)
    # ------------------------------------------------ jezyki, kolory, MistAI
    def lista_jezykow(self):
        p = Gtk.Popover(); l = Gtk.ListBox(css_classes=['navigation-sidebar']); sz = Gtk.SearchEntry(); jj = [(None, _('Zwykły tekst'))] + sorted(((k, n) for k, n in J.wszystkie() if k not in ('chdr', 'cpphdr')), key=lambda x: x[1].casefold())
        for _k, n in jj: l.append(Gtk.Label(label=n, xalign=0))
        l.set_filter_func(lambda r: sz.get_text().casefold() in jj[r.get_index()][1].casefold()); sz.connect('search-changed', lambda _x: l.invalidate_filter()); l.connect('row-activated', lambda _l, r: (p.popdown(), self.karta().ustaw_jezyk(jj[r.get_index()][0]), self.zmiana_karty())); v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6); v.append(sz); v.append(Gtk.ScrolledWindow(child=l, min_content_height=300, min_content_width=220, hscrollbar_policy=Gtk.PolicyType.NEVER)); p.set_child(v); return p
    def ustawienia(self, pierwszy=False):
        d = Adw.Dialog(title=_('Jakie kolory?') if pierwszy else _('Kolory i ustawienia'), content_width=620, content_height=640); v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=22, margin_start=18, margin_end=18, margin_top=6, margin_bottom=20)
        if pierwszy: v.append(Gtk.Label(label=_('Wybierz kolory kodu. Potem zmienisz je przyciskiem „Kolory” na dole albo w Ustawieniach, w Opcjach programisty.'), wrap=True, justify=Gtk.Justification.CENTER, css_classes=['dim-label']))
        v.append(K.wybor_zestawu()); pierwszy or [v.append(g) for g in (K.wiersze_kolorow(), *K.wiersze_edytora())]
        if pierwszy: b = Gtk.Button(label=_('Gotowe'), halign=Gtk.Align.CENTER, css_classes=['pill', 'suggested-action']); b.connect('clicked', lambda _x: d.close()); v.append(b); self.gs and self.gs.set_boolean('pytano', True)
        w = Adw.ToolbarView(content=Gtk.ScrolledWindow(child=v, hscrollbar_policy=Gtk.PolicyType.NEVER)); w.add_top_bar(Adw.HeaderBar()); d.set_child(w); d.present(self)
    def czcionka(self, o): self.gs and self.gs.set_int('czcionka', max(8, min(40, self.gs.get_int('czcionka') + o)))
    def do_ai(self):
        k = self.karta()
        if not k or not silnik_ai.gotowy(): return
        b = k.buf; t = b.get_text(*(b.get_selection_bounds() if b.get_has_selection() else (b.get_start_iter(), b.get_end_iter())), False); zapytaj_ai(None, f'{J.nazwa(k.jez)}:\n{t}')
    def pomoc(self, co, dane, koniec):
        """Pytanie do pomocnika (kod_pomoc.py) w osobnym procesie. Z kazdego rodzaju liczy sie tylko najnowsze; odpowiedz idzie do koniec(wynik)."""
        self._pyt[co] = (dane, koniec); self._slij()
    def _slij(self):
        if self._czeka or not self._pyt: return
        if not self._pom:
            try: self._pom = Gio.Subprocess.new(['python3', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'kod_pomoc.py')], Gio.SubprocessFlags.STDIN_PIPE | Gio.SubprocessFlags.STDOUT_PIPE | Gio.SubprocessFlags.STDERR_SILENCE)
            except GLib.Error: self._pyt.clear(); return
            self._wej = Gio.DataInputStream.new(self._pom.get_stdout_pipe())
        co = next(k for k in ('podp', 'bledy', 'rozgrzej') if k in self._pyt); d, kon = self._pyt.pop(co); self._czeka = kon or True; pom = self._pom
        def padl(): self._pom = None; self._czeka = None
        def odp(s, r):
            try: l = s.read_line_finish_utf8(r)[0]
            except GLib.Error: l = None
            if pom is not self._pom: return
            if l is None: padl(); return   # pomocnik padl: nastepne pytanie uruchomi nowy
            k, self._czeka = self._czeka, None
            if callable(k): k(json.loads(l)['w'])
            self._slij()
        def wyslane(s, r):
            try: s.write_all_finish(r)
            except GLib.Error: pom is self._pom and padl()
        self._pom.get_stdin_pipe().write_all_async((json.dumps({'id': 0, 'co': co, **d}) + '\n').encode(), GLib.PRIORITY_DEFAULT, None, wyslane); self._wej.read_line_async(GLib.PRIORITY_DEFAULT, None, odp)
    # ------------------------------------------------ terminal i uruchamianie
    def kolory_terminala(self): k = K.kolory(); c = lambda h: (lambda x: (x.parse(h), x)[1])(Gdk.RGBA()); self.term.set_colors(c(k['tekst']), c(k['tlo']), [c(x) for x in ('#2a2a2e', '#e5646e', '#4fb06d', '#c79a2b', '#4c8fe0', '#a678e0', '#35a9a0', '#c9ccd3', '#7b7d85', '#ff8088', '#6fcf8c', '#e8bd55', '#73aef5', '#c09bff', '#5fd0c6', '#f5f5f7')]); self.term.set_font(Pango.FontDescription(str(U.czytaj(U.IFACE, 'monospace-font-name', 'Ubuntu Sans Mono 12'))))
    def pokaz_terminal(self):
        if not self.term:
            t = self.term = Vte.Terminal(scrollback_lines=10000, vexpand=True, hexpand=True); self.kolory_terminala(); t.set_font_scale(.92); h = Gtk.Box(margin_start=12, margin_end=6, margin_top=3); h.append(Gtk.Label(label=_('Terminal'), xalign=0, hexpand=True, css_classes=['heading'])); x = Gtk.Button(icon_name='window-close-symbolic', css_classes=['flat'], tooltip_text=_('Zamknij')); x.connect('clicked', lambda _x: self.przelacz_terminal()); h.append(x); self.dol.append(h); self.dol.append(Gtk.ScrolledWindow(child=t, margin_start=10))
            kat = self.folder.get_path() if self.folder else GLib.get_home_dir(); self.gotowy = False; t.spawn_async(Vte.PtyFlags.DEFAULT, kat or GLib.get_home_dir(), ['bash', '--rcfile', '/usr/share/mistos/terminal.bash', '-i'], [f'{a}={b}' for a, b in {**os.environ, 'MISTOS_TERMINAL': 'kod', 'MIST_ZNAK': 'krotki', 'COLORTERM': 'truecolor'}.items()], GLib.SpawnFlags.SEARCH_PATH, None, None, -1, None, None)
            t.connect('child-exited', lambda _t, _k: self.usun_terminal())
        self.dol.set_visible(True); self.pion.get_position() > self.get_height() - 160 and self.pion.set_position(self.get_height() - 330)
    def usun_terminal(self):
        while self.dol.get_first_child(): self.dol.remove(self.dol.get_first_child())
        self.term = None; self.dol.set_visible(False)
    def przelacz_terminal(self):
        if self.dol.get_visible(): self.dol.set_visible(False); self.karta() and self.karta().pole.grab_focus()
        else: self.pion.set_position(max(120, self.get_height() - 330)); self.pokaz_terminal(); self.term.grab_focus()
    def uruchom(self, jak=None):
        k = self.karta()
        if not k: return
        def start():
            profil.dodaj('uruchomienia_kodu'); p = k.lokalna
            if jak: subprocess.Popen(['mistos-plik', jak, p], start_new_session=True); return
            if k.jez == 'html': Gtk.FileLauncher(file=k.plik).launch(self, None, None); return
            nowy = not self.term; self.dol.get_visible() or self.pion.set_position(max(120, self.get_height() - 330)); self.pokaz_terminal(); GLib.timeout_add(700 if nowy else 10, lambda: self.term and self.term.feed_child(f'\x15mist run {GLib.shell_quote(p)}\n'.encode()) and False)
        k.zapisz(start) if k.buf.get_modified() or not k.plik else start()

def main():
    app = Adw.Application(application_id='pl.mistos.kod', flags=Gio.ApplicationFlags.HANDLES_COMMAND_LINE)
    def przebuduj(): s = app.mist_styl; s and s.load_from_string(styl.css() + styl_css()); app.mist_motyw = 'ciemny' if K.ciemne(K.kolory()) else 'jasny'; app.mist_odswiez()
    app.mist_przebuduj = przebuduj
    def start(a, cl):
        styl.zaloz(a, styl_css, 'ciemny' if K.ciemne(K.kolory()) else 'jasny'); o = a.get_active_window(); nowe = o is None or not isinstance(o, Okno); o = Okno(a) if nowe else o; arg = cl.get_arguments()[1:]; w = None
        for x in arg:
            if re.fullmatch(r'\+\d+', x): w = int(x[1:])
            else: o.otworz(cl.create_file_for_arg(x), w)
        if nowe and not arg:
            try: s = json.load(open(SESJA, encoding='utf-8'))
            except (OSError, ValueError): s = {}
            for u in s.get('pliki', [])[:12]: f = Gio.File.new_for_uri(u); f.query_exists(None) and o.otworz(f)
            if s.get('folder') and Gio.File.new_for_uri(s['folder']).query_exists(None): o.ustaw_folder(Gio.File.new_for_uri(s['folder']), s.get('bok', True))
        o.present()
        if K.gs() and not K.czytaj('pytano'): GLib.timeout_add(500, lambda: o.ustawienia(True) and False)
        return 0
    app.connect('command-line', start); sys.exit(app.run(sys.argv))
if __name__ == '__main__': main()
