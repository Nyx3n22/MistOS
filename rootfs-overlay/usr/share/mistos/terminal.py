#!/usr/bin/python3
"""Terminal MistOS: zwykly (ograniczone sudo, proste komendy) i administratora (powloka roota po podaniu hasla)."""
import os, re, signal, subprocess, sys, time
import gi
gi.require_version('Gtk', '4.0'); gi.require_version('Adw', '1'); gi.require_version('Vte', '3.91')
from gi.repository import Adw, Gdk, Gio, GLib, Gtk, Pango, Vte
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import profil
import styl
from wspolne import Wybor
import terminal_motywy as M
import ustawienia as U
from tlumaczenia import EN, _

ADMIN = '--admin' in sys.argv
KURSORY = {'kreska': Vte.CursorShape.IBEAM, 'blok': Vte.CursorShape.BLOCK, 'podkreslenie': Vte.CursorShape.UNDERLINE}
ADRES = r'(?:https?|ftp|file)://[^\s<>"\'`\]\)}]+[^\s<>"\'`\]\)}.,;:!?]'
def k(h, a=1.0): c = Gdk.RGBA(); c.parse(h); c.alpha = a; return c
def cichy(p): return subprocess.Popen(p, start_new_session=True, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

STYL = """
window.term { background: none; }
.term headerbar { min-height: 44px; padding: 0 0 0 6px; }
.term tabbar, .term tabbar .box, .term tabbar tabbox { background: none; box-shadow: none; border: none; padding: 0; min-height: 0; }
.term tabbar tab { min-height: 32px; border-radius: 10px; margin: 5px 2px; padding: 0 4px 0 10px; transition: background 140ms; }
.term tabbar tab button { min-width: 22px; min-height: 22px; padding: 0; border-radius: 7px; }
.term .pasek-prawy button, .term .pasek-prawy menubutton > button { min-width: 34px; min-height: 34px; padding: 0; border-radius: 10px; }
.term .plakietka { font-size: 12.5px; font-weight: 700; padding: 5px 12px; border-radius: 99px; background: #c23a44; color: #fff; }
.term .szukajka { padding: 6px 8px; border-radius: 14px; box-shadow: 0 4px 18px rgba(0,0,0,.28); margin: 10px 18px; }
.term .szukajka entry { min-width: 220px; }
.term scrollbar { background: none; border: none; } .term scrollbar slider { min-width: 5px; }
.term .komendy row { border-radius: 10px; padding: 7px 10px; } .term .komendy .nazwa { font-family: monospace; font-weight: 700; } .term .komendy .opis { font-size: 12.5px; opacity: .68; }
.term .mini { border-radius: 12px; padding: 4px; } .term .mini:checked { outline: 2px solid var(--accent-bg-color); outline-offset: 1px; }
vte-terminal { padding: 14px 18px 10px 18px; background: none; }
"""
def styl_motywu(m, krycie):
    """Kolory okna dobrane do motywu Terminala: pasek tytulu troche jasniejszy albo ciemniejszy od tla."""
    _n, tlo, tekst, *_r = m; jasny = M.jasny(tlo); pas = '#5d1a22' if ADMIN else M.mieszaj(tlo, '#000000' if jasny else '#ffffff', .055); a = krycie / 100; kar = M.mieszaj(pas, tlo, .85); r = lambda h, x: 'rgba({},{},{},{:.2f})'.format(*M.rgb(h), x)
    return f"""window.mist.term toolbarview {{ background: {r(tlo, a)}; color: {tekst}; }}
window.mist.term headerbar {{ background: {r(pas, max(a, .72))}; color: {tekst}; box-shadow: none; }}
.term tabbar tab {{ color: {tekst}; background: transparent; opacity: .72; }} .term tabbar tab:hover {{ background: {r(tekst, .08)}; opacity: 1; }} .term tabbar tab:selected {{ background: {r(kar, 1)}; box-shadow: inset 0 0 0 1px {r(tekst, .09)}; opacity: 1; }}
.term .szukajka {{ background: {M.mieszaj(tlo, tekst, .1)}; color: {tekst}; }}"""

class Podglad(Gtk.DrawingArea):
    """Miniatura motywu: trzy linijki udawanego tekstu i paleta."""
    def __init__(self, m): super().__init__(width_request=108, height_request=66); self.m = m; self.set_draw_func(self.rysuj)
    def rysuj(self, _x, c, w, h):
        _n, tlo, tekst, _k, zw, _j = self.m; p = zw.split()
        def kol(x): c.set_source_rgb(*[v / 255 for v in M.rgb(x)])
        def rr(x, y, s, v, r): c.new_sub_path(); c.arc(x + s - r, y + r, r, -1.571, 0); c.arc(x + s - r, y + v - r, r, 0, 1.571); c.arc(x + r, y + v - r, r, 1.571, 3.142); c.arc(x + r, y + r, r, 3.142, 4.713); c.close_path()
        kol(tlo); rr(0, 0, w, h, 9); c.fill()
        for y, cz in ((14, ((p[4], 26), (tekst, 38))), (26, ((p[2], 9), (tekst, 50), (p[3], 14))), (38, ((p[1], 20), (p[5], 30)))):
            x = 12
            for z, s in cz: kol(z); rr(x, y - 2.5, s, 5, 2.5); c.fill(); x += s + 6
        for i in range(1, 7): kol(p[i]); c.arc(16 + (i - 1) * 12, h - 12, 3.6, 0, 6.284); c.fill()

class Wyglad(Adw.PreferencesDialog):
    """Okno wygladu: motyw, czcionka, przezroczystosc, kursor i zachowanie. Zmiany widac od razu."""
    def __init__(self, okno):
        super().__init__(title=_('Wygląd Terminala'), content_width=520, content_height=600); self.o = okno; u = okno.u; s = Adw.PreferencesPage(); self.add(s)
        if not ADMIN:
            g = Adw.PreferencesGroup(title=_('Motyw')); s.add(g); f = Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE, max_children_per_line=4, min_children_per_line=4, homogeneous=True, row_spacing=8, column_spacing=2); g.add(f); gr = None
            for i, m in M.MOTYWY.items():
                v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6, halign=Gtk.Align.CENTER); v.append(Podglad(m)); v.append(Gtk.Label(label=m[0], css_classes=['caption-heading'])); b = Gtk.ToggleButton(child=v, active=u['motyw'] == i, css_classes=['flat', 'mini'], group=gr); gr = gr or b; b.connect('toggled', lambda b, i=i: b.get_active() and self.ust(motyw=i)); f.append(b)
        g = Adw.PreferencesGroup(title=_('Tekst')); s.add(g); fam = sorted({x.get_name() for x in okno.get_pango_context().list_families() if x.is_monospace() and 'CJK' not in x.get_name() and 'Emoji' not in x.get_name()}, key=str.casefold); dom = okno.czcionka_systemu()
        naz = [_('Domyślna') + f' ({dom.get_family()})'] + fam; c = Adw.ComboRow(title=_('Czcionka'), model=Gtk.StringList.new(naz), selected=fam.index(u['czcionka']) + 1 if u['czcionka'] in fam else 0); c.connect('notify::selected', lambda *_x: self.ust(czcionka=naz[c.get_selected()] if c.get_selected() else '')); g.add(c)
        r = Adw.SpinRow.new_with_range(8, 32, 1); r.set_title(_('Wielkość')); r.set_value(u['rozmiar'] or dom.get_size() / Pango.SCALE); r.connect('notify::value', lambda *_x: self.ust(rozmiar=int(r.get_value()))); g.add(r)
        o = Adw.SpinRow(title=_('Odstęp między wierszami'), adjustment=Gtk.Adjustment(lower=1, upper=1.6, step_increment=.02, value=u['odstep']), digits=2); o.connect('notify::value', lambda *_x: self.ust(odstep=round(o.get_value(), 2))); g.add(o)
        kl = list(KURSORY); q = Adw.ComboRow(title=_('Kursor'), model=Gtk.StringList.new([_('Kreska'), _('Blok'), _('Podkreślenie')]), selected=kl.index(u['kursor']) if u['kursor'] in kl else 0); q.connect('notify::selected', lambda *_x: self.ust(kursor=kl[q.get_selected()])); g.add(q)
        g = Adw.PreferencesGroup(title=_('Okno')); s.add(g); p = Adw.ActionRow(title=_('Przezroczystość tła')); sk = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, 50, 5); sk.set_value(100 - u['krycie']); sk.set_size_request(190, -1); sk.set_valign(Gtk.Align.CENTER); sk.connect('value-changed', lambda _s: self.ust(krycie=int(100 - sk.get_value()))); p.add_suffix(sk); g.add(p)
        zn = ['pelny', 'krotki']; z = Adw.ComboRow(title=_('Znak zachęty'), subtitle=_('Od następnej karty'), model=Gtk.StringList.new([_('Dwa wiersze: folder, Git i czas'), _('Jeden krótki wiersz')]), selected=zn.index(u['znak']) if u['znak'] in zn else 0); z.connect('notify::selected', lambda *_x: self.ust(znak=zn[z.get_selected()])); g.add(z)
        for t, op, kk in ((_('Powitanie'), _('Logo i stan komputera w pierwszej karcie'), 'powitanie'), (_('Powiadom, gdy długie polecenie się skończy'), _('Gdy patrzysz na inne okno'), 'powiadomienia')): w = Adw.SwitchRow(title=t, subtitle=op, active=u[kk]); w.connect('notify::active', lambda w, _p, kk=kk: self.ust(**{kk: w.get_active()})); g.add(w)
    def ust(self, **z):
        a = self.o.get_application(); self.o.u.update(z); M.zapisz(self.o.u)
        for w in a.get_windows():
            if isinstance(w, Okno): w.u.update(self.o.u); w.przemaluj()
        if not ADMIN: a.mist_motyw = 'jasny' if M.jasny(self.o.motyw()[1]) else 'ciemny'; a.mist_odswiez()

class Okno(Adw.ApplicationWindow):
    def __init__(self, app, katalog, polecenie=None):
        self.tytul = _('Terminal (Administrator)') if ADMIN else 'Terminal'; super().__init__(application=app, title=self.tytul); styl.rozmiar_okna(self, 940, 600); self.add_css_class('mist'); self.add_css_class('term'); self.skala = 1.0; self.u = M.wczytaj(); self.zamykam = False
        self.karty = Adw.TabView(); self.karty.connect('close-page', self.zamknij); self.karty.connect('notify::selected-page', lambda *_x: self.zmiana_karty()); pas = Adw.TabBar(view=self.karty, autohide=False, expand_tabs=False, inverted=False, halign=Gtk.Align.START); h = Adw.HeaderBar(centering_policy=Adw.CenteringPolicy.LOOSE)
        n = Gtk.Button(icon_name='tab-new-symbolic', tooltip_text=_('Nowa karta') + ' (Ctrl+Shift+T)', css_classes=['flat']); n.connect('clicked', lambda _x: self.nowa()); pas.set_end_action_widget(n); h.set_title_widget(Gtk.Box()); h.pack_start(pas); self.pas = pas; [self.karty.connect(s, lambda *_x: self.szerokosc()) for s in ('page-attached', 'page-detached')]; self.connect('notify::default-width', lambda *_x: self.szerokosc())
        p = Gtk.Box(spacing=2, css_classes=['pasek-prawy'], margin_end=4); h.pack_end(p)
        if ADMIN: p.append(Gtk.Label(label='Administrator', css_classes=['plakietka'], valign=Gtk.Align.CENTER, tooltip_text=_('Ten Terminal ma pełne uprawnienia')))
        self.kom = Gtk.MenuButton(icon_name='view-list-bullet-symbolic', tooltip_text=_('Gotowe komendy'), css_classes=['flat'], popover=self.komendy()); p.append(self.kom); sz = Gtk.Button(icon_name='system-search-symbolic', tooltip_text=_('Szukaj') + ' (Ctrl+Shift+F)', css_classes=['flat']); sz.connect('clicked', lambda _x: self.pokaz_szukanie()); p.append(sz)
        m = Gio.Menu(); a = Gio.Menu(); a.append(_('Nowa karta'), 'win.karta'); a.append(_('Nowe okno'), 'win.okno')
        if not ADMIN: a.append('Terminal (Administrator)', 'win.admin')
        b = Gio.Menu(); b.append(_('Większy tekst'), 'win.wiekszy'); b.append(_('Mniejszy tekst'), 'win.mniejszy'); b.append(_('Wygląd Terminala'), 'win.wyglad'); d = Gio.Menu(); d.append(_('Wyczyść'), 'win.wyczysc'); d.append(_('Zapisz zawartość do pliku'), 'win.zapisz'); d.append(_('Otwórz folder w Plikach'), 'win.folder'); [m.append_section(None, x) for x in (a, d, b)]
        mb = Gtk.MenuButton(icon_name='open-menu-symbolic', tooltip_text=_('Menu'), css_classes=['flat'], menu_model=m); mb.get_popover().connect('closed', lambda _p: self.do_tekstu()); p.append(mb); self.dymki = Adw.ToastOverlay(child=self.karty, css_classes=['tresc']); nak = Gtk.Overlay(child=self.dymki); nak.add_overlay(self.szukajka())
        w = Adw.ToolbarView(content=nak); w.add_top_bar(h); self.set_content(w); kl = Gtk.EventControllerKey(propagation_phase=Gtk.PropagationPhase.CAPTURE); kl.connect('key-pressed', self.klawisz); self.add_controller(kl)
        self.css = Gtk.CssProvider(); Gtk.StyleContext.add_provider_for_display(self.get_display(), self.css, Gtk.STYLE_PROVIDER_PRIORITY_USER + 2)
        for n, f in (('kopiuj', self.kopiuj), ('wklej', self.wklej), ('karta', self.nowa), ('okno', lambda: Okno(self.get_application(), self.katalog()).present()), ('wyczysc', lambda: self.term().feed_child(b'\x0c')), ('wszystko', lambda: self.term().select_all()), ('admin', lambda: cichy(['mistos-terminal', '--admin'])), ('wiekszy', lambda: self.powieksz(1.1)), ('mniejszy', lambda: self.powieksz(1 / 1.1)), ('wyglad', self.pokaz_wyglad), ('zapisz', self.zapisz), ('folder', lambda: cichy(['nautilus', self.katalog() or GLib.get_home_dir()])), ('link', lambda: self.link and self.otworz_link(self.link)), ('kopiujlink', lambda: self.link and self.get_clipboard().set(self.link))):
            x = Gio.SimpleAction.new(n, None); x.connect('activate', lambda _a, _p, f=f: f()); self.add_action(x)
        self.link = None; self.connect('close-request', self.pytaj_o_zamkniecie); self.nowa(katalog, polecenie); self.przemaluj()
    # ---------------------------------------------------------------- wyglad
    def czcionka_systemu(self): return Pango.FontDescription(str(U.czytaj(U.IFACE, 'monospace-font-name', 'Ubuntu Sans Mono 13')))
    def motyw(self): return M.ADMIN if ADMIN else M.MOTYWY.get(self.u['motyw'], M.MOTYWY['mist'])
    def pokaz_wyglad(self): d = Wyglad(self); d.connect('closed', lambda _d: self.do_tekstu()); d.present(self)
    def do_tekstu(self): t = self.term(); t and GLib.idle_add(lambda: t.grab_focus() and False)
    def przemaluj(self):
        m = self.motyw(); self.css.load_from_string(styl_motywu(m, self.u['krycie'])); [self.maluj(self.karty.get_nth_page(i).get_child().get_child()) for i in range(self.karty.get_n_pages())]
    def maluj(self, t):
        _n, _tlo, tekst, kur, zw, ja = self.motyw(); f = self.czcionka_systemu(); self.u['czcionka'] and f.set_family(self.u['czcionka']); self.u['rozmiar'] and f.set_size(self.u['rozmiar'] * Pango.SCALE)
        t.set_colors(k(tekst), k(_tlo, 0), [k(x) for x in (zw + ' ' + ja).split()]); t.set_color_cursor(k(kur)); t.set_color_cursor_foreground(k(_tlo)); t.set_color_highlight(k(M.mieszaj(_tlo, zw.split()[4], .42))); t.set_font(f); t.set_cell_height_scale(self.u['odstep']); t.set_cursor_shape(KURSORY.get(self.u['kursor'], Vte.CursorShape.IBEAM)); t.set_clear_background(False)
    # ---------------------------------------------------------------- karty
    def szerokosc(self): self.pas.set_size_request(max(220, min(self.karty.get_n_pages() * 206 + 44, (self.get_width() or 940) - (420 if ADMIN else 300))), -1)   # karty od lewej, przycisk + zaraz za ostatnia
    def term(self): p = self.karty.get_selected_page(); return p.get_child().get_child() if p else None
    def katalog(self):
        t = self.term(); u = t and t.get_current_directory_uri(); return GLib.filename_from_uri(u)[0] if u else None
    def nowa(self, katalog=None, polecenie=None):
        t = Vte.Terminal(scrollback_lines=20000, cursor_blink_mode=Vte.CursorBlinkMode.ON, hexpand=True, vexpand=True, allow_hyperlink=True, font_scale=self.skala, scroll_on_keystroke=True, scroll_on_output=False, bold_is_bright=False); self.maluj(t); katalog = katalog or self.katalog(); pierwsza = not self.karty.get_n_pages()
        pol = ['pkexec', '--keep-cwd', '/usr/lib/mistos/terminal-root', *(polecenie or [])] if ADMIN else polecenie or ['bash', '--rcfile', '/usr/share/mistos/terminal.bash', '-i']
        env = {**os.environ, 'MISTOS_TERMINAL': 'admin' if ADMIN else 'zwykly', 'COLORTERM': 'truecolor', 'MIST_ZNAK': self.u['znak'], 'MIST_POWITANIE': '1' if pierwsza and self.u['powitanie'] else '0'}
        t.pid = 0; t.start = 0; t.spawn_async(Vte.PtyFlags.DEFAULT, katalog or GLib.get_home_dir(), pol, [f'{a}={b}' for a, b in env.items()], GLib.SpawnFlags.SEARCH_PATH, None, None, -1, None, lambda t, pid, _b, *_a: setattr(t, 'pid', pid))
        s = Gtk.ScrolledWindow(child=t, hscrollbar_policy=Gtk.PolicyType.NEVER); p = self.karty.append(s); p.set_title(self.tytul); p.set_icon(self.ikona()); t.connect('window-title-changed', lambda t: self.tytul_karty(p, t)); t.connect('child-exited', lambda _t, _k: (setattr(t, 'pid', 0), self.karty.close_page(p))); t.connect('termprop-changed', lambda t, n: self.wlasnosc(p, t, n))
        try: t.match_set_cursor_name(t.match_add_regex(Vte.Regex.new_for_match(ADRES, -1, 0x00000400 | 0x00080000), 0), 'pointer')   # PCRE2_MULTILINE | UTF
        except GLib.Error: pass   # bez rozpoznawania adresow
        t.set_context_menu_model(self.menu_karty()); t.connect('setup-context-menu', self.przed_menu); kl = Gtk.GestureClick(button=1, propagation_phase=Gtk.PropagationPhase.CAPTURE); kl.connect('pressed', self.klik, t); t.add_controller(kl)
        d = Gtk.DropTarget.new(Gdk.FileList, Gdk.DragAction.COPY); d.connect('drop', lambda _d, f, _x, _y: (t.feed_child((' '.join(GLib.shell_quote(x.get_path() or x.get_uri()) for x in f.get_files()) + ' ').encode()), t.grab_focus(), True)[-1]); t.add_controller(d); self.karty.set_selected_page(p); t.grab_focus()
    def ikona(self): return Gio.ThemedIcon.new('security-high-symbolic' if ADMIN else 'utilities-terminal-symbolic')
    def tytul_karty(self, p, t): p.set_title(t.get_window_title() or self.tytul); p.get_selected() and self.set_title(p.get_title())
    def zmiana_karty(self):
        p = self.karty.get_selected_page()
        if p: p.set_needs_attention(False); p.set_icon(self.ikona()); self.set_title(p.get_title()); p.get_child().get_child().grab_focus(); self.szuk.get_reveal_child() and self.szukaj(0)
    def wlasnosc(self, p, t, n):
        """Powloka mowi, kiedy polecenie rusza i kiedy sie konczy: karta pokazuje kolko, a dlugie polecenie wysyla powiadomienie."""
        if n == 'vte.shell.preexec': t.start = time.monotonic(); GLib.timeout_add(700, lambda s=t.start: t.start == s and (p.set_loading(True), False)[1])
        elif n == 'vte.shell.precmd': p.set_loading(False); t.wynik = (time.monotonic() - t.start if t.start else 0, getattr(t, 'kod', 0)); t.start = 0; self.koniec(p, t)
        elif n == 'vte.shell.postexec': ok, w = t.get_termprop_uint(n); t.kod = w if ok else 0
        elif n == 'vte.progress.value': pass
    def koniec(self, p, t):
        ile, kod = t.wynik
        if ile < 3 or self.is_active() and p.get_selected(): return
        p.set_icon(Gio.ThemedIcon.new('window-close-symbolic' if kod else 'object-select-symbolic')); p.set_needs_attention(True)
        if ile > 10 and self.u['powiadomienia'] and not self.is_active(): n = Gio.Notification.new(_('Polecenie zakończone') if not kod else _('Polecenie zakończone z błędem')); n.set_body(f'{p.get_title()} · {int(ile // 60)} min {int(ile % 60)} s' if ile >= 60 else f'{p.get_title()} · {int(ile)} s'); self.get_application().send_notification('koniec', n)
    def dziala(self, p):
        """Nazwa programu, ktory teraz pracuje w karcie, albo pusty tekst."""
        t = p.get_child().get_child()
        if not t.pid or not t.get_pty(): return ''
        try: g = os.tcgetpgrp(t.get_pty().get_fd()); return open(f'/proc/{g}/comm').read().strip() if g > 0 and g != t.pid and os.getpgid(t.pid) != g else ''
        except OSError: return ''
    def pytaj(self, naz, f):
        d = Adw.AlertDialog(heading=_('Zamknąć mimo to?'), body=_('Nadal działa: {}. Zamknięcie przerwie pracę.').format(', '.join(naz))); d.add_response('nie', _('Anuluj')); d.add_response('tak', _('Zamknij')); d.set_response_appearance('tak', Adw.ResponseAppearance.DESTRUCTIVE); d.connect('response', lambda _d, r: r == 'tak' and f()); d.present(self)
    def pytaj_o_zamkniecie(self, _w):
        naz = [] if self.zamykam or ADMIN else [n for i in range(self.karty.get_n_pages()) if (n := self.dziala(self.karty.get_nth_page(i)))]
        if naz: self.pytaj(naz, lambda: (setattr(self, 'zamykam', True), self.close())); return True
        Gtk.StyleContext.remove_provider_for_display(self.get_display(), self.css); return False
    def zamknij(self, w, p):
        n = '' if self.zamykam or ADMIN else self.dziala(p)
        def dalej(): w.close_page_finish(p, True); w.get_n_pages() or (setattr(self, 'zamykam', True), self.close())
        if n: w.close_page_finish(p, False); self.pytaj([n], lambda: (self.ubij(p), None)); return True
        dalej(); return True
    def ubij(self, p):
        try: os.killpg(p.get_child().get_child().pid, signal.SIGHUP)   # powloka konczy sie razem z programem, a karta zamyka sie sama
        except OSError: pass
    # ---------------------------------------------------------------- kopiowanie, wklejanie, linki
    def menu_karty(self, link=False):
        m = Gio.Menu(); a = Gio.Menu(); b = Gio.Menu()
        if link: l = Gio.Menu(); l.append(_('Otwórz link'), 'win.link'); l.append(_('Kopiuj link'), 'win.kopiujlink'); m.append_section(None, l)
        a.append(_('Kopiuj'), 'win.kopiuj'); a.append(_('Wklej'), 'win.wklej'); a.append(_('Zaznacz wszystko'), 'win.wszystko'); b.append(_('Nowa karta'), 'win.karta'); b.append(_('Otwórz folder w Plikach'), 'win.folder'); b.append(_('Wyczyść'), 'win.wyczysc'); m.append_section(None, a); m.append_section(None, b); return m
    def pod_kursorem(self, t, x, y): return t.check_hyperlink_at(x, y) or (t.check_match_at(x, y) or (None,))[0]
    def przed_menu(self, t, c):
        if c is None: return
        ok, x, y = c.get_coordinates() if hasattr(c, 'get_coordinates') else (False, 0, 0); self.link = self.pod_kursorem(t, x, y) if ok else None; t.set_context_menu_model(self.menu_karty(bool(self.link)))
    def klik(self, g, _n, x, y, t):
        if g.get_current_event_state() & Gdk.ModifierType.CONTROL_MASK and (l := self.pod_kursorem(t, x, y)): g.set_state(Gtk.EventSequenceState.CLAIMED); self.otworz_link(l)
    def otworz_link(self, l):
        try: Gio.AppInfo.launch_default_for_uri(l, None)
        except GLib.Error as e: self.dymek(e.message)
    def dymek(self, t): self.dymki.add_toast(Adw.Toast(title=t, timeout=2))
    def kopiuj(self):
        t = self.term()
        if t.get_has_selection(): t.copy_clipboard_format(Vte.Format.TEXT); self.dymek(_('Skopiowano'))
    def wklej(self):
        """Kilka wierszy albo sudo w Terminalu administratora: najpierw pokaz, co zostanie wykonane."""
        t = self.term()
        def got(c, r):
            try: x = c.read_text_finish(r)
            except GLib.Error: x = None
            if not x: t.paste_clipboard(); return
            w = x.strip('\n').splitlines()
            if len(w) < 2 or t.start: t.paste_text(x if len(w) > 1 else x.rstrip('\n')); return   # w dzialajacym programie (edytorze) bez pytania
            d = Adw.AlertDialog(heading=_('Wkleić kilka wierszy naraz?'), body=_('Każdy wiersz może od razu się wykonać. Wklejaj tylko polecenia, które rozumiesz.')); l = Gtk.Label(label='\n'.join(w[:14]) + (f'\n… +{len(w) - 14}' if len(w) > 14 else ''), xalign=0, selectable=True, css_classes=['monospace'], wrap=True, wrap_mode=Pango.WrapMode.WORD_CHAR); d.set_extra_child(Gtk.ScrolledWindow(child=l, max_content_height=220, propagate_natural_height=True, hscrollbar_policy=Gtk.PolicyType.NEVER)); d.add_response('nie', _('Anuluj')); d.add_response('tak', _('Wklej')); d.set_response_appearance('tak', Adw.ResponseAppearance.DESTRUCTIVE if ADMIN else Adw.ResponseAppearance.SUGGESTED); d.connect('response', lambda _d, o: (o == 'tak' and t.paste_text(x), t.grab_focus())); d.present(self)
        self.get_clipboard().read_text_async(None, got)
    def zapisz(self):
        t = self.term(); d = Wybor(title=_('Zapisz zawartość do pliku'), initial_name='terminal.txt')
        def koniec(d, r):
            try: f = d.save_finish(r); s = f.replace(None, False, 0, None); t.write_contents_sync(s, Vte.WriteFlags.DEFAULT, None); s.close(None); self.dymek(_('Zapisano'))
            except GLib.Error as e: e.matches(Gtk.dialog_error_quark(), Gtk.DialogError.DISMISSED) or self.dymek(e.message)
        d.save(self, None, koniec)
    # ---------------------------------------------------------------- szukanie w tekscie
    def szukajka(self):
        b = Gtk.Box(spacing=4, css_classes=['szukajka']); self.pole = Gtk.SearchEntry(placeholder_text=_('Szukaj w tym oknie')); self.pole.connect('search-changed', lambda _e: self.szukaj(0)); self.pole.connect('activate', lambda _e: self.szukaj(-1)); self.pole.connect('stop-search', lambda _e: self.pokaz_szukanie(False)); b.append(self.pole)
        for i, t, k_ in (('go-up-symbolic', _('Wcześniej'), -1), ('go-down-symbolic', _('Później'), 1)): x = Gtk.Button(icon_name=i, tooltip_text=t, css_classes=['flat']); x.connect('clicked', lambda _x, k_=k_: self.szukaj(k_)); b.append(x)
        z = Gtk.Button(icon_name='window-close-symbolic', tooltip_text=_('Zamknij'), css_classes=['flat']); z.connect('clicked', lambda _x: self.pokaz_szukanie(False)); b.append(z); self.szuk = Gtk.Revealer(child=b, halign=Gtk.Align.END, valign=Gtk.Align.START, transition_type=Gtk.RevealerTransitionType.SLIDE_DOWN, transition_duration=170); return self.szuk
    def pokaz_szukanie(self, tak=True):
        self.szuk.set_reveal_child(tak)
        if tak: self.pole.grab_focus()
        else: t = self.term(); t.search_set_regex(None, 0); t.unselect_all(); t.grab_focus()
    def szukaj(self, kier):
        t, q = self.term(), self.pole.get_text()
        try: t.search_set_regex(Vte.Regex.new_for_search(re.escape(q), -1, 0x00000400 | 0x00000008 | 0x00080000) if q else None, 0)   # bez rozrozniania wielkosci liter
        except GLib.Error: return
        t.search_set_wrap_around(True)
        if q: jest = t.search_find_next() if kier == 1 else t.search_find_previous(); self.pole.remove_css_class('error') if jest else self.pole.add_css_class('error')
    # ---------------------------------------------------------------- gotowe komendy
    def komendy(self):
        """Lista prostych komend z opisem; klikniecie wpisuje komende, ale jej nie uruchamia."""
        v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8, margin_top=6, margin_bottom=6, margin_start=6, margin_end=6); e = Gtk.SearchEntry(placeholder_text=_('Co chcesz zrobić?')); l = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE, css_classes=['komendy', 'navigation-sidebar']); po = Gtk.Popover(child=v, width_request=400); v.append(e); v.append(Gtk.ScrolledWindow(child=l, min_content_height=340, max_content_height=340, hscrollbar_policy=Gtk.PolicyType.NEVER)); gotowe = [False]
        def zbuduj():
            if gotowe[0]: return
            gotowe[0] = True
            for w in subprocess.run(['mist', '--komendy'], capture_output=True, text=True).stdout.splitlines():
                n, _t, o = w.partition('\t'); b = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1); b.append(Gtk.Label(label=n, xalign=0, css_classes=['nazwa'])); b.append(Gtk.Label(label=o, xalign=0, wrap=True, css_classes=['opis'])); r = Gtk.ListBoxRow(child=b); r.n, r.o = n, o; l.append(r)
        po.connect('show', lambda _p: (zbuduj(), e.grab_focus())); po.connect('closed', lambda _p: self.do_tekstu()); l.set_filter_func(lambda r: e.get_text().casefold() in (r.n + ' ' + r.o).casefold()); e.connect('search-changed', lambda _e: l.invalidate_filter())
        def wpisz(_l, r): po.popdown(); t = self.term(); n = 'new project' if r.n.startswith('new project') else r.n.split(' ')[0]; t.feed_child((n + (' ' if ' ' in r.n else '')).encode()); t.grab_focus()
        l.connect('row-activated', wpisz); return po
    # ---------------------------------------------------------------- klawisze
    def powieksz(self, ile):
        self.skala = 1.0 if not ile else max(.5, min(3, self.skala * ile)); [self.karty.get_nth_page(i).get_child().get_child().set_font_scale(self.skala) for i in range(self.karty.get_n_pages())]; self.dymek(f'{round(self.skala * 100)}%')
    def klawisz(self, _c, kod, _s, stan):
        ctrl, shift, alt = stan & Gdk.ModifierType.CONTROL_MASK, stan & Gdk.ModifierType.SHIFT_MASK, stan & Gdk.ModifierType.ALT_MASK; z = Gdk.keyval_name(Gdk.keyval_to_lower(kod)); t = self.term()
        if not t or isinstance(self.get_focus(), Gtk.Text): return False   # pisanie w wyszukiwarce
        if alt and not ctrl and z and len(z) == 1 and z in '123456789' and int(z) <= self.karty.get_n_pages(): self.karty.set_selected_page(self.karty.get_nth_page(int(z) - 1)); return True
        if not ctrl: return False
        if z == 'c' and (shift or t.get_has_selection()): self.kopiuj(); t.unselect_all(); return True   # samo Ctrl+C bez zaznaczenia nadal przerywa program
        if z == 'v': self.wklej(); return True
        if shift and z in ('t', 'w', 'f', 'n', 'p'): {'t': self.nowa, 'w': lambda: self.karty.close_page(self.karty.get_selected_page()), 'f': self.pokaz_szukanie, 'n': lambda: self.activate_action('win.okno', None), 'p': self.kom.popup}[z](); return True
        if z in ('plus', 'equal', 'minus', '0'): self.powieksz(0 if z == '0' else 1 / 1.1 if z == 'minus' else 1.1); return True
        return False
def main():
    app = Adw.Application(application_id='pl.mistos.terminal' + ('.admin' if ADMIN else ''), flags=Gio.ApplicationFlags.HANDLES_COMMAND_LINE)
    def start(a, cl):
        styl.zaloz(a, STYL, 'jasny' if not ADMIN and M.jasny(M.MOTYWY.get(M.wczytaj()['motyw'], M.MOTYWY['mist'])[1]) else 'ciemny')
        arg = cl.get_arguments()[1:]; pol = arg[arg.index('-e') + 1:] if '-e' in arg else None; arg = arg[:arg.index('-e')] if pol else arg
        k_ = next((x for x in arg if os.path.isdir(x)), cl.get_cwd() if cl.get_cwd() != '/' else None); Okno(a, k_, pol).present(); profil.dodaj('terminal'); return 0
    app.connect('command-line', start); sys.exit(app.run(sys.argv))
if __name__ == '__main__': main()
