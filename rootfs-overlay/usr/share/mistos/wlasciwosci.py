"""Okno Wlasciwosci pliku, folderu, skrotu do strony i programu: nazwa, ikona, zabezpieczenia, szczegoly, poprzednie wersje i podpisy."""
import grp, hashlib, os, pwd, re, shutil, stat, subprocess, threading
import gi
from gi.repository import Adw, Gdk, Gio, GLib, Gtk, Pango
import kod_jezyki as J
import plik_dane as D
import podpisy
import styl
import wersje
import plik_zmiany as Z
from plik import cicho, dataczas, desktop, flatpak, info, program_binarny, rozmiar, waga_folderu
from tlumaczenia import EN, _
from wspolne import blad, kafelek, na_okno, Wybor
from wlasc_wiecej import PlikWiecej, zdaty
from wlasc_program import ProgramWiecej
from wlasc_dysk import DyskIWiele

POLOZENIE = _('Położenie') if EN is None else 'Location'
SKROTY = 'org.gnome.settings-daemon.plugins.media-keys'; SK_KAT = '/org/gnome/settings-daemon/plugins/media-keys/custom-keybindings/'
IKONY = ('folder', 'folder-documents', 'folder-pictures', 'folder-music', 'folder-videos', 'folder-download', 'text-x-generic', 'text-html', 'text-x-python', 'text-x-script', 'image-x-generic', 'audio-x-generic', 'video-x-generic', 'package-x-generic', 'x-office-document', 'x-office-spreadsheet', 'x-office-presentation', 'application-x-executable', 'web-browser', 'applications-games', 'preferences-system', 'utilities-terminal', 'mistos-kod', 'mistos-foto', 'mistos-web', 'mistos-sklep', 'mistos-ai', 'mistos-skyfold', 'starred', 'user-home')
class Skrot:
    """Klawisz skrotu systemu, ktory otwiera ten plik albo program."""
    def __init__(self, cel, nazwa, polecenie): self.s = SK_KAT + 'mistos-' + hashlib.sha1(cel.encode('utf-8', 'surrogateescape')).hexdigest()[:12] + '/'; self.g = Gio.Settings.new_with_path(SKROTY + '.custom-keybinding', self.s); self.l = Gio.Settings.new(SKROTY); self.nazwa, self.polecenie = nazwa, polecenie
    def jest(self): return self.g.get_string('binding') if self.s in self.l.get_strv('custom-keybindings') else ''
    @staticmethod
    def napis(b): ok, k, m = Gtk.accelerator_parse(b); return Gtk.accelerator_get_label(k, m) if ok and k else b
    def ustaw(self, b):
        l = [x for x in self.l.get_strv('custom-keybindings') if x != self.s]
        if b: self.g.set_string('name', self.nazwa); self.g.set_string('command', self.polecenie); self.g.set_string('binding', b); l.append(self.s)
        else: [self.g.reset(k) for k in ('name', 'command', 'binding')]
        self.l.set_strv('custom-keybindings', l)
    def zajety(self, b):
        """Kto juz uzywa takiego skrotu."""
        for s in self.l.get_strv('custom-keybindings'):
            if s != self.s and (g := Gio.Settings.new_with_path(SKROTY + '.custom-keybinding', s)).get_string('binding') == b: return g.get_string('name')
        for sch in ('org.gnome.desktop.wm.keybindings', 'org.gnome.shell.keybindings', 'org.gnome.mutter.keybindings', 'pl.mistos.pulpit', SKROTY):
            z = Gio.SettingsSchemaSource.get_default().lookup(sch, True)
            if not z: continue
            g = Gio.Settings.new(sch)
            for k in z.list_keys():
                w = g.get_value(k)
                if w.get_type_string() == 'as' and b in w.unpack(): return z.get_key(k).get_summary() or k
        return ''

class Wlasciwosci(PlikWiecej, ProgramWiecej, DyskIWiele, Adw.ApplicationWindow):
    """cel: sciezka, 'app:ID.desktop', 'dysk:SCIEZKA' albo lista sciezek."""
    def __init__(self, app, cel):
        super().__init__(application=app, title=_('Właściwości')); styl.rozmiar_okna(self, 620, 760); self.add_css_class('mist'); self.add_css_class('plik'); self.zamkniete = False; self.connect('close-request', lambda _x: (setattr(self, 'zamkniete', True), self.koniec_sieci()) and False); self.cel = cel
        self.gora = Adw.HeaderBar(); self.dymki = Adw.ToastOverlay(); self.w_ = Adw.ToolbarView(content=self.dymki); self.w_.add_top_bar(self.gora); self.set_content(self.w_); self.prz = None; self.buduj()
        k = Gtk.EventControllerKey(); k.connect('key-pressed', lambda _c, x, *_a: x == Gdk.KEY_Escape and (self.close() or True)); self.add_controller(k)
    def buduj(self, otworz=None):
        cel = self.cel; self.koniec_sieci(); self.stos = Adw.ViewStack(); wiele = isinstance(cel, list); dysk = not wiele and cel.startswith('dysk:'); self.a = None if wiele or dysk else info(cel[4:]) if cel.startswith('app:') else desktop(cel); self.p = None if wiele or dysk or cel.startswith('app:') else os.path.abspath(cel)
        if wiele: self.wiele(cel)
        elif dysk: self.dysk(cel[5:])
        elif self.a: self.program()
        elif self.p and os.path.lexists(self.p):
            self.ogolne()
            if self.uruch: self.uruchamianie(self.p.lower().endswith(('.exe', '.msi')))
            self.zabezpieczenia(); self.szczegoly()
            if os.path.isdir(self.p): self.moj and self.dostosuj()
            else: self.poprzednie()
            self.udostepnianie()
            if os.path.isfile(self.p) and podpisy.moze(self.p): self.podpisy_()
        else: self.stos.add_titled(Adw.StatusPage(icon_name='dialog-question-symbolic', title=_('Tego pliku już nie ma')), 'x', '')
        self.dymki.set_child(self.stos); self.prz and self.w_.remove(self.prz); self.prz = None
        n = self.stos.get_pages().get_n_items(); n > 5 and self.get_default_size()[0] < 760 and self.set_default_size(760, self.get_default_size()[1])
        if n > 1: self.prz = Adw.InlineViewSwitcher(stack=self.stos, halign=Gtk.Align.CENTER, margin_bottom=10) if hasattr(Adw, 'InlineViewSwitcher') else Adw.ViewSwitcher(stack=self.stos); self.w_.add_top_bar(self.prz)
        if otworz and self.stos.get_child_by_name(otworz): self.stos.set_visible_child_name(otworz)
    def odnow(self): self.buduj(self.stos.get_visible_child_name())
    def dymek(self, t): self.dymki.add_toast(Adw.Toast(title=t, timeout=3))
    def strona(self, ident, tytul): s = Adw.PreferencesPage(); self.stos.add_titled(s, ident, tytul); return s
    def grupa(self, s, tytul='', opis=None): g = Adw.PreferencesGroup(title=tytul, description=opis); s.add(g); return g
    def w(self, g, t, o, *konc, wybor=True):
        r = Adw.ActionRow(title=t, subtitle=GLib.markup_escape_text(str(o)), subtitle_selectable=wybor, css_classes=['property']); [k.set_valign(Gtk.Align.CENTER) or r.add_suffix(k) for k in konc if k]; g.add(r); return r
    def guzik(self, t, f, ikona=None): b = Gtk.Button(icon_name=ikona, tooltip_text=t) if ikona else Gtk.Button(label=t); ikona and b.add_css_class('flat'); b.connect('clicked', lambda _x: f()); return b
    def kopiuj(self, t): return self.guzik(_('Kopiuj'), lambda: (self.get_clipboard().set(t), self.dymek(_('Skopiowano'))), 'edit-copy-symbolic')
    def przel(self, g, t, o, wart, f):
        r = Adw.SwitchRow(title=t, subtitle=o, active=wart); g.add(r); stan = [False]
        def zmiana(*_x):
            if stan[0]: return
            try: f(r.get_active())
            except (OSError, GLib.Error) as e: stan[0] = True; r.set_active(not r.get_active()); stan[0] = False; blad(self, _('Nie udało się zmienić'), str(e))
        r.connect('notify::active', zmiana); return r
    def w_tle(self, f, potem):
        def praca():
            try: w = f()
            except Exception as e: w = e   # zepsuty plik nie moze zamknac okna: wiersz pokaze, czego nie udalo sie odczytac
            self.zamkniete or na_okno(lambda: potem(w) and False)
        threading.Thread(target=praca, daemon=True).start()
    def polecenie(self, p, koniec, *dane):
        """Polecenie w tle; koniec(ok, tekst)."""
        self.w_tle(lambda: subprocess.run(p, capture_output=True, text=True, errors='replace'), lambda r: koniec(isinstance(r, subprocess.CompletedProcess) and r.returncode == 0, (r.stdout + r.stderr).strip() if isinstance(r, subprocess.CompletedProcess) else str(r)))
    # ---------------------------------------------------------------- nazwa i ikona
    def glowka(self, s, gicon, nazwa, pod, zmien_nazwe=None, zmien_ikone=None):
        g = self.grupa(s); v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6); o = Gtk.Overlay(child=Gtk.Image(gicon=gicon, pixel_size=88), halign=Gtk.Align.CENTER)
        if zmien_ikone: b = Gtk.MenuButton(icon_name='document-edit-symbolic', tooltip_text=_('Zmień ikonę'), halign=Gtk.Align.END, valign=Gtk.Align.END, css_classes=['circular', 'olowek'], popover=self.wybor_ikony(zmien_ikone)); o.add_overlay(b)
        v.append(o)
        if zmien_nazwe:
            n = Gtk.Box(spacing=4, halign=Gtk.Align.CENTER); l = Gtk.Label(label=nazwa, css_classes=['duza-nazwa'], wrap=True, wrap_mode=Pango.WrapMode.WORD_CHAR, justify=Gtk.Justification.CENTER, max_width_chars=34); b = self.guzik(_('Zmień nazwę'), lambda: self.pytaj_nazwe(nazwa, zmien_nazwe), 'document-edit-symbolic'); b.set_valign(Gtk.Align.CENTER); n.append(l); n.append(b); v.append(n)
        else: v.append(Gtk.Label(label=nazwa, css_classes=['duza-nazwa'], wrap=True, wrap_mode=Pango.WrapMode.WORD_CHAR, justify=Gtk.Justification.CENTER))
        v.append(Gtk.Label(label=pod, css_classes=['pod'], wrap=True, justify=Gtk.Justification.CENTER)); g.add(v)
        if zmien_ikone:   # obraz przeciagniety na ikone zostaje ikona, jak na Macu
            d = Gtk.DropTarget.new(Gio.File, Gdk.DragAction.COPY); d.connect('drop', lambda _d, f, _x, _y: bool(f.get_path()) and Gio.content_type_is_a(Gio.content_type_guess(f.get_path(), None)[0], 'image/*') and (zmien_ikone(f.get_path()) or True)); o.add_controller(d)
        return v
    def pytaj_nazwe(self, nazwa, f):
        d = Adw.AlertDialog(heading=_('Zmień nazwę')); e = Gtk.Entry(text=nazwa, activates_default=True, width_chars=32); d.set_extra_child(e); d.add_response('nie', _('Anuluj')); d.add_response('tak', _('Zmień')); d.set_response_appearance('tak', Adw.ResponseAppearance.SUGGESTED); d.set_default_response('tak'); e.connect('changed', lambda _e: d.set_response_enabled('tak', bool(e.get_text().strip()) and '/' not in e.get_text()))
        def odp(_d, r):
            n = e.get_text().strip()
            if r != 'tak' or not n or n == nazwa: return
            try: f(n)
            except (OSError, GLib.Error) as x: blad(self, _('Nie udało się zmienić nazwy'), str(x))
        d.connect('response', odp); d.present(self); e.grab_focus(); k = nazwa.rfind('.'); e.select_region(0, k if k > 0 and self.p and os.path.isfile(self.p) else -1)
    def nowa_nazwa(self, n):
        c = os.path.join(os.path.dirname(self.p), n)
        if os.path.lexists(c): raise OSError(_('Taki plik już tu jest: {}').format(n))
        a = self.p; f = Gio.File.new_for_path(a).set_display_name(n, None); self.p = self.cel = f.get_path(); os.path.isfile(self.p) and wersje.przenies(a, self.p); self.odnow()
    def wybor_ikony(self, f):
        p = Gtk.Popover(); v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8, margin_top=6, margin_bottom=6, margin_start=6, margin_end=6); fl = Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE, max_children_per_line=6, min_children_per_line=6, homogeneous=True); th = Gtk.IconTheme.get_for_display(self.get_display())
        for n in IKONY:
            if th.has_icon(n): b = Gtk.Button(child=Gtk.Image(icon_name=n, pixel_size=36), css_classes=['flat'], tooltip_text=n); b.connect('clicked', lambda _x, n=n: (p.popdown(), f(n))); fl.append(b)
        v.append(fl)
        def z_pliku():
            p.popdown(); fi = Gtk.FileFilter(name=_('Obrazy')); fi.add_mime_type('image/*'); d = Wybor(title=_('Wybierz obraz'), default_filter=fi)
            def koniec(d, r):
                try: f(d.open_finish(r).get_path())
                except GLib.Error: pass   # anulowano
            d.open(self, None, koniec)
        r = Gtk.Box(spacing=8, homogeneous=True); r.append(self.guzik(_('Własny obraz…'), z_pliku)); r.append(self.guzik(_('Przywróć domyślną'), lambda: (p.popdown(), f(None)))); v.append(r); p.set_child(v); return p
    def ikona_pliku(self, n):
        D.ustaw_meta(self.p, 'custom-icon', Gio.File.new_for_path(n).get_uri() if n and n.startswith('/') else None); D.ustaw_meta(self.p, 'custom-icon-name', n if n and not n.startswith('/') else None)
        try: os.utime(os.path.dirname(self.p))   # Pliki i pulpit odswiezaja widok
        except OSError: pass
        self.odnow()
    # ---------------------------------------------------------------- klawisz skrotu
    def wiersz_skrotu(self, g, sk):
        r = self.w(g, _('Klawisz skrótu'), sk.napis(sk.jest()) or _('Brak'), wybor=False)
        def pokaz(): j = sk.jest(); r.set_subtitle(GLib.markup_escape_text(sk.napis(j)) if j else _('Brak')); us.set_visible(bool(j)); b.set_label(_('Zmień') if j else _('Ustaw'))
        def lap():
            d = Adw.AlertDialog(heading=_('Naciśnij klawisze'), body=_('Na przykład Ctrl + Alt + 1. Esc anuluje.')); l = Gtk.Label(label='…', css_classes=['title-1']); d.set_extra_child(l); d.add_response('nie', _('Anuluj')); d.add_response('tak', _('Zapisz')); d.set_response_enabled('tak', False); d.set_response_appearance('tak', Adw.ResponseAppearance.SUGGESTED); wyb = ['']; k = Gtk.EventControllerKey(propagation_phase=Gtk.PropagationPhase.CAPTURE)
            def klawisz(_k, kv, _kod, m):
                m &= Gtk.accelerator_get_default_mod_mask()
                if kv == Gdk.KEY_Escape and not m: d.close(); return True
                if not Gtk.accelerator_valid(kv, m): l.set_label(Gtk.accelerator_get_label(0, m) + '…' if m else '…'); return True
                if not m & (Gdk.ModifierType.CONTROL_MASK | Gdk.ModifierType.ALT_MASK | Gdk.ModifierType.SUPER_MASK) and not Gdk.KEY_F1 <= kv <= Gdk.KEY_F12: d.set_body(_('Dodaj Ctrl, Alt albo Windows, żeby nie przeszkadzać w pisaniu.')); return True
                wyb[0] = Gtk.accelerator_name(Gdk.keyval_to_lower(kv), m); z = sk.zajety(wyb[0]); l.set_label(sk.napis(wyb[0])); d.set_body(_('Ten skrót ma już: {}').format(z) if z else _('Ten skrót jest wolny.')); d.set_response_enabled('tak', not z); return True
            k.connect('key-pressed', klawisz); d.add_controller(k)
            if (pow := self.get_surface()) and hasattr(pow, 'inhibit_system_shortcuts'): pow.inhibit_system_shortcuts(None); d.connect('closed', lambda _d: pow.restore_system_shortcuts())
            d.connect('response', lambda _d, o: o == 'tak' and wyb[0] and (sk.ustaw(wyb[0]), pokaz())); d.present(self)
        b = self.guzik('', lap); us = self.guzik(_('Usuń skrót'), lambda: (sk.ustaw(''), pokaz()), 'edit-clear-symbolic'); [x.set_valign(Gtk.Align.CENTER) or r.add_suffix(x) for x in (us, b)]; pokaz()
    def pokaz_w_plikach(self, p): Gtk.FileLauncher(file=Gio.File.new_for_path(p)).open_containing_folder(self, None, None)
    def wykonywalny(self, a): m = os.stat(self.p).st_mode; os.chmod(self.p, m | 0o111 if a else m & ~0o111)
    # ---------------------------------------------------------------- ogolne
    def ogolne(self):
        s = self.strona('ogolne', _('Ogólne')); p = self.p; st = os.stat(p) if os.path.exists(p) else os.lstat(p); fol = os.path.isdir(p); i = Gio.File.new_for_path(p).query_info('standard::*,time::*,thumbnail::path,metadata::*', 0, None); typ = i.get_content_type() or ''; mini = i.get_attribute_byte_string('thumbnail::path'); self.moj = moj = st.st_uid == os.getuid(); url = '' if fol else D.adres(p)
        if typ == 'application/x-zerosize': typ = Gio.content_type_guess(p, None)[0]
        self.typ = typ; wi, wn = i.get_attribute_as_string('metadata::custom-icon'), i.get_attribute_as_string('metadata::custom-icon-name'); ik = Gio.FileIcon.new(Gio.File.new_for_uri(wi)) if wi else Gio.ThemedIcon.new(wn) if wn else Gio.FileIcon.new(Gio.File.new_for_path(mini)) if mini else Gio.FileIcon.new(Gio.File.new_for_path(p)) if typ in ('image/png', 'image/jpeg', 'image/webp', 'image/svg+xml') and st.st_size < 4_000_000 else Gio.content_type_get_icon(typ) if not fol else i.get_icon()
        mozna = moj and os.access(os.path.dirname(p), os.W_OK) and p != GLib.get_home_dir(); self.uruch = not fol and not url and (J.uruchamialny(p) or program_binarny(p) or bool(st.st_mode & 0o111) or os.access(p, os.R_OK) and stat.S_ISREG(st.st_mode) and open(p, 'rb').read(2) == b'#!'); v = self.glowka(s, ik, os.path.basename(p) or p, _('Skrót do strony internetowej') if url else _('Program Windows') if p.lower().endswith(('.exe', '.msi')) else J.nazwa(J.jezyk(p)) or Gio.content_type_get_description(typ), self.nowa_nazwa if mozna else None, self.ikona_pliku if moj else None); moj and self.etykiety(v)
        if url:
            g = self.grupa(s); r = Adw.EntryRow(title=_('Adres URL'), text=url, show_apply_button=True, editable=moj)
            def zmien(_r):
                try: D.zmien_adres(p, r.get_text().strip()); self.dymek(_('Zapisano')); self.odnow()
                except OSError as e: blad(self, _('Nie udało się zapisać'), str(e))
            r.connect('apply', zmien); r.add_suffix(self.kopiuj(url)); g.add(r); n, o = D.wizyty(url); self.w(g, _('Liczba wizyt'), (_('{} razy w MistWeb').format(n) + (f' · {_("ostatnio")} {dataczas(o)}' if o else '')) if n else _('Jeszcze nie otwierany w MistWeb'), self.guzik(_('Otwórz stronę'), lambda: Gio.AppInfo.launch_default_for_uri(url, None), 'mistos-web-symbolic' if Gtk.IconTheme.get_for_display(self.get_display()).has_icon('mistos-web-symbolic') else 'web-browser-symbolic'))
        g = self.grupa(s)
        if os.path.islink(p): cel = os.path.realpath(p); self.w(g, _('Element docelowy'), cel if os.path.exists(cel) else cel + ' · ' + _('już nie istnieje'), self.guzik(_('Pokaż w Plikach'), lambda: self.pokaz_w_plikach(cel), 'folder-open-symbolic') if os.path.exists(cel) else None)
        self.w(g, POLOZENIE, os.path.dirname(p) or '/', self.guzik(_('Pokaż w Plikach'), lambda: self.pokaz_w_plikach(p), 'folder-open-symbolic')); roz = self.w(g, _('Rozmiar'), _('Liczę…') if fol else rozmiar(st.st_size) + ' · ' + _('na dysku {}').format(GLib.format_size(st.st_blocks * 512)))
        if fol:
            zaw = self.w(g, _('Zawartość'), '…'); self.w_tle(lambda: waga_folderu(p, lambda: self.zamkniete), lambda x: isinstance(x, tuple) and (roz.set_subtitle(GLib.markup_escape_text(rozmiar(x[0]))), zaw.set_subtitle(_('Pliki: {} · Foldery: {}').format(x[1], x[2]))))
        poch = '' if fol else D.pochodzenie(p)
        if poch: self.w(g, _('Pobrano z'), poch, self.kopiuj(poch))
        g = self.grupa(s); self.w(g, _('Utworzono'), zdaty(i.get_attribute_uint64('time::created'))); self.w(g, _('Zmieniono'), zdaty(st.st_mtime)); self.w(g, _('Odczytano'), zdaty(st.st_atime)); ile, ost, prog = D.otwarcia(p)
        self.w(g, _('Otwierano'), (_('{} razy').format(ile) + f' · {_("ostatnio")} {dataczas(ost)}' if ost else _('{} razy').format(ile)) if ile else _('Jeszcze nie z tego konta'))
        if prog: self.w(g, _('Otwierały go programy'), ', '.join(prog[:6]))
        g = self.grupa(s)
        if not fol and not url: a = Gio.AppInfo.get_default_for_type(typ, False); self.w(g, _('Otwiera się w'), a.get_name() if a else _('Nie wybrano'), self.guzik(_('Zmień'), lambda: cicho(['mistos-plik', 'zapomoca', p])), wybor=False)
        self.wiersz_skrotu(g, Skrot(p, os.path.basename(p), f'gio open {GLib.shell_quote(p)}'))
        if moj:
            k = Adw.EntryRow(title=_('Notatka'), text=D.meta(p, 'annotation'), show_apply_button=True)
            def notatka(_r):
                try: D.ustaw_meta(p, 'annotation', k.get_text().strip() or None); self.dymek(_('Zapisano'))
                except GLib.Error as e: blad(self, _('Nie udało się zapisać'), e.message)
            k.connect('apply', notatka); g.add(k); self.gwiazdki(g); szab = os.path.join(GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_TEMPLATES) or os.path.expanduser('~/Szablony'), os.path.basename(p))
            if not fol and not url and os.path.dirname(p) != os.path.dirname(szab):
                def szablon(a):
                    if a: os.makedirs(os.path.dirname(szab), exist_ok=True); shutil.copy2(p, szab); self.dymek(_('W Plikach: prawy przycisk > Nowy dokument'))
                    elif os.path.exists(szab): os.remove(szab)
                self.przel(g, _('Szablon'), _('Nowe pliki możesz zaczynać od kopii tego'), os.path.exists(szab), szablon)
        if fol: self.w_folderze(s)
        elif not url: self.podglad(s)
        if self.uruch:
            b = self.grupa(s); q = Gtk.Box(spacing=8, homogeneous=True); b.add(q)
            for t, c in ((_('Uruchom'), 'uruchom'), (_('Jako administrator'), 'admin')): x = self.guzik(t, lambda c=c: cicho(['mistos-plik', c, p])); x.add_css_class('pill'); q.append(x)
    # ---------------------------------------------------------------- zabezpieczenia
    def zabezpieczenia(self):
        s = self.strona('prawa', _('Zabezpieczenia')); p = self.p; st = os.stat(p) if os.path.exists(p) else os.lstat(p); fol = os.path.isdir(p); moj = self.moj
        def nazwa(f, i):
            try: return f(i)[0]
            except KeyError: return str(i)
        g = self.grupa(s, _('Ochrona'), None if moj else _('Ten plik należy do kogoś innego. Zmiany wymagają uprawnień administratora.'))
        r = Adw.ActionRow(title=_('Sprawdź w MistShield'), subtitle=_('Szuka wirusów w tym folderze') if fol else _('Szuka wirusów w tym pliku')); r.add_prefix(kafelek('security-high-symbolic', 'zielony')); g.add(r)
        def skanuj():
            b.set_sensitive(False); r.set_subtitle(_('Skanuję…'))
            def koniec(ok, t): b.set_sensitive(True); zle = [x for x in t.splitlines() if x.endswith(' FOUND')]; r.set_subtitle(GLib.markup_escape_text(_('Znaleziono: {}').format(zle[0].rsplit(': ', 1)[-1][:-6]) if zle else _('Nie znaleziono zagrożeń') if ok else _('Nie udało się sprawdzić. Baza wirusów może się jeszcze pobierać.')))
            self.polecenie(['clamscan', '-r', '--no-summary', '-i', '--', p], koniec)
        b = self.guzik(_('Sprawdź'), skanuj); b.set_valign(Gtk.Align.CENTER); r.add_suffix(b); r.set_visible(bool(shutil.which('clamscan')))
        if not fol:
            x = self.przel(g, _('Tylko do odczytu'), _('Chroni przed przypadkową zmianą'), not st.st_mode & 0o200, lambda a: os.chmod(p, os.stat(p).st_mode & ~0o222 if a else os.stat(p).st_mode | 0o200)); x.set_sensitive(moj)
            if J.uruchamialny(p) or program_binarny(p) or st.st_mode & 0o111 or os.access(p, os.R_OK) and open(p, 'rb').read(2) == b'#!': x = self.przel(g, _('Można uruchamiać jak program'), _('Włącz tylko dla plików, którym ufasz'), bool(st.st_mode & 0o100), self.wykonywalny); x.set_sensitive(moj)
        n = os.path.basename(p)
        if moj and p != GLib.get_home_dir(): self.przel(g, _('Ukryty'), _('Nie widać go w Plikach ani na pulpicie'), n.startswith('.'), lambda a: self.nowa_nazwa('.' + n if a else n.lstrip('.')))
        self.ochrona_wiecej(g); g = self.grupa(s, _('Kto co może')); op = [_('Nic'), _('Czytać'), _('Czytać i zmieniać')]
        for t, prz in ((_('Właściciel') + ': ' + nazwa(pwd.getpwuid, st.st_uid), 6), (_('Grupa') + ': ' + nazwa(grp.getgrgid, st.st_gid), 3), (_('Pozostali'), 0)):
            m = st.st_mode >> prz & 7; c = Adw.ComboRow(title=t, model=Gtk.StringList.new(op), selected=2 if m & 6 == 6 else 1 if m & 4 else 0, sensitive=moj); g.add(c)
            def zmien(c, _x, prz=prz):
                m = os.stat(p).st_mode; n = (0, 4, 6)[c.get_selected()]; x = (m >> prz & 1) if not fol else 1 if n else 0
                try: os.chmod(p, stat.S_IMODE(m) & ~(7 << prz) | (n | x) << prz); kod.set_subtitle(stat.filemode(os.stat(p).st_mode) + f' · {stat.S_IMODE(os.stat(p).st_mode):o}')
                except OSError as e: blad(self, _('Nie udało się zmienić'), str(e))
            c.connect('notify::selected', zmien)
        kod = self.w(g, _('Zapis techniczny'), stat.filemode(st.st_mode) + f' · {stat.S_IMODE(st.st_mode):o}'); os.path.exists(p) and self.prawa_wiecej(s, kod)
        if not moj: g = self.grupa(s); x = self.guzik(_('Otwórz jako administrator'), lambda: cicho(['mistos-plik', 'admin', p if fol else os.path.dirname(p)])); x.add_css_class('pill'); x.set_halign(Gtk.Align.CENTER); g.add(x)
        if not fol:
            g = self.grupa(s, _('Suma kontrolna'), _('Pozwala sprawdzić, czy plik pobrał się bez błędów i nikt go nie podmienił.')); e = Adw.EntryRow(title=_('Wklej sumę do porównania')); wyn = Gtk.Image(visible=False); e.add_suffix(wyn); sumy = {}; wier = {a: self.w(g, a.upper().replace('SHA', 'SHA-'), '…') for a in ('sha256', 'sha512', 'sha1', 'md5')}; g.add(e)
            def porownaj(*_x): t = re.sub(r'\s', '', e.get_text()).lower(); wyn.set_visible(len(t) >= 8 and bool(sumy)); ok = t in sumy.values(); wyn.set_from_icon_name('object-select-symbolic' if ok else 'window-close-symbolic'); wyn.set_css_classes(['success' if ok else 'error']); wyn.set_tooltip_text(_('Zgadza się') if ok else _('Nie zgadza się'))
            def licz():
                h = {a: hashlib.new(a) for a in wier}
                with open(p, 'rb') as f:
                    while (b := f.read(1 << 20)) and not self.zamkniete: [x.update(b) for x in h.values()]
                return {a: x.hexdigest() for a, x in h.items()}
            def pokaz(w):
                if not isinstance(w, dict): [r.set_subtitle(GLib.markup_escape_text(str(w))) for r in wier.values()]; return
                sumy.update(w); porownaj()
                for a, r in wier.items(): r.set_subtitle(w[a]); k = self.kopiuj(w[a]); k.set_valign(Gtk.Align.CENTER); r.add_suffix(k)
            def start():
                if st.st_size > 300_000_000: b2.set_visible(False)
                self.w_tle(licz, pokaz)
            e.connect('changed', porownaj); b2 = self.guzik(_('Policz'), start); b2.set_halign(Gtk.Align.CENTER)
            if st.st_size > 300_000_000: [r.set_subtitle(_('Duży plik, policzę na życzenie')) for r in wier.values()]; g2 = self.grupa(s); g2.add(b2)
            else: start()
    # ---------------------------------------------------------------- szczegoly
    def szczegoly(self):
        s = self.strona('szczegoly', _('Szczegóły')); p = self.p; st = os.stat(p) if os.path.exists(p) else os.lstat(p); fol = os.path.isdir(p)
        if not fol:
            g1 = self.grupa(s, _('Zawartość')); g1.set_visible(False)
            def dodaj(w):
                if not isinstance(w, list) or not w: return
                g1.set_visible(True)
                for n, t in w: self.w(g1, n, t, self.guzik(_('Pokaż na mapie'), lambda t=t: Gio.AppInfo.launch_default_for_uri('https://www.openstreetmap.org/?mlat={}&mlon={}#map=15/{}/{}'.format(*(t.split(', ') * 2)), None), 'mark-location-symbolic') if n == _('Miejsce zrobienia') else None)
            self.w_tle(lambda: D.srodek(p, self.typ), dodaj); self.karta_pliku(s); self.dane_pliku(s)
        g = self.grupa(s, _('Plik') if not fol else _('Folder')); self.w(g, _('Pełna ścieżka'), p, self.kopiuj(p)); self.w(g, _('Typ'), self.typ)
        if not fol: r = self.w(g, _('Rozpoznany jako'), '…'); self.w_tle(lambda: D.rozpoznany(p), lambda t: r.set_subtitle(GLib.markup_escape_text(str(t)) or '–'))
        self.w(g, _('Dysk'), D.dysk(p) or '–', self.guzik(_('Właściwości dysku'), lambda: cicho(['mistos-plik', 'wlasciwosci', 'dysk:' + p]), 'drive-harddisk-symbolic')); u = self.w(g, _('Używany teraz przez'), '…'); self.w_tle(lambda: D.uzywaja(p), lambda w: u.set_subtitle(GLib.markup_escape_text(', '.join(w) if isinstance(w, list) and w else _('Żaden program'))))
        self.w(g, _('Numer na dysku'), f'i-node {st.st_ino}' + (f' · {_("nazwy tego pliku")}: {st.st_nlink}' if st.st_nlink > 1 and not fol else '')); self.w(g, _('Zmieniono właściwości'), zdaty(st.st_ctime)); self.atrybuty(g)
    # ---------------------------------------------------------------- poprzednie wersje
    def poprzednie(self):
        s = self.strona('wersje', _('Wersje')); p = self.p; w = wersje.lista(p); g = self.grupa(s, _('Poprzednie wersje'), _('MistCode i MistFoto odkładają kopię przed każdym zapisem. Zostaje 20 ostatnich.'))
        b = self.guzik(_('Zachowaj obecną'), lambda: (self.dymek(_('Zachowano') if wersje.zachowaj(p) else _('Ta wersja już tu jest')), self.odnow())); b.set_valign(Gtk.Align.CENTER); g.set_header_suffix(b)
        if not w: g.add(Adw.ActionRow(title=_('Nie ma jeszcze żadnej'), subtitle=_('Pierwsza pojawi się po zapisaniu zmian albo po kliknięciu „Zachowaj obecną”.')))
        for t, x, skad in w[:40]:
            r = Adw.ActionRow(title=dataczas(t), subtitle=GLib.format_size(os.path.getsize(x)) + (' · Skyfold' if skad == 'skyfold' else '')); r.add_prefix(kafelek('document-open-recent-symbolic', 'niebieski' if skad == 'skyfold' else 'morski'))
            def zajrzyj(x=x, t=t):
                b, e = os.path.splitext(os.path.basename(p)); k = os.path.join(GLib.get_user_cache_dir(), 'mistos', 'podglad'); os.makedirs(k, exist_ok=True); c = os.path.join(k, f'{b} ({GLib.DateTime.new_from_unix_local(int(t)).format("%Y-%m-%d %H.%M")}){e}')
                if os.path.exists(c): os.chmod(c, 0o600)
                shutil.copyfile(x, c); os.chmod(c, 0o400); Gio.AppInfo.launch_default_for_uri(GLib.filename_to_uri(c), None)
            def wroc(x=x):
                try: wersje.przywroc(p, x); self.dymek(_('Przywrócono. Poprzednia treść też została zachowana.')); self.odnow()
                except OSError as e: blad(self, _('Nie udało się przywrócić'), str(e))
            for i, n, f in (('view-reveal-symbolic', _('Podgląd'), zajrzyj), ('edit-undo-symbolic', _('Przywróć'), wroc), ('user-trash-symbolic', _('Usuń'), lambda x=x: (wersje.usun(x), self.odnow()))): k = self.guzik(n, f, i); k.set_valign(Gtk.Align.CENTER); r.add_suffix(k)
            g.add(r)
        if shutil.which('timeshift-launcher'): g = self.grupa(s); r = Adw.ActionRow(title=_('Kopie całego systemu'), subtitle=_('Cofają nieudaną aktualizację, nie zmieniają Twoich plików'), activatable=True); r.add_prefix(kafelek('drive-harddisk-symbolic', 'szary')); r.add_suffix(Gtk.Image(icon_name='go-next-symbolic')); r.connect('activated', lambda _x: cicho(['timeshift-launcher'])); g.add(r)
    # ---------------------------------------------------------------- podpisy cyfrowe
    def podpisy_(self):
        s = self.strona('podpisy', _('Podpisy')); g = self.grupa(s, _('Podpisy cyfrowe')); cz = Adw.ActionRow(title=_('Sprawdzam…')); g.add(cz)
        def pokaz(w):
            if not isinstance(w, list) or not w: cz.set_title(_('Ten plik nie ma podpisu')); cz.set_subtitle(_('Nie wiadomo, kto go zrobił. Pobieraj takie pliki tylko ze stron, którym ufasz.')); cz.add_prefix(kafelek('dialog-question-symbolic', 'szary')); return
            g.remove(cz)
            for x in w:
                e = Adw.ExpanderRow(title=GLib.markup_escape_text(x['kto']), subtitle={True: _('Zawartość zgadza się z podpisem'), False: _('Uwaga: zawartość zmieniono po podpisaniu'), None: _('Podpis odczytany, zgodności nie sprawdzono')}[x['calosc']], expanded=len(w) == 1); e.add_prefix(kafelek(*{True: ('object-select-symbolic', 'zielony'), False: ('dialog-warning-symbolic', 'czerwony'), None: ('dialog-question-symbolic', 'zolty')}[x['calosc']]))
                for t, o in ((_('Wystawca certyfikatu'), x['wystawca'] + (' · ' + _('wystawiony samemu sobie, każdy może taki zrobić') if x.get('sam') else '')), (_('Ważny'), f'{dataczas(x["od"])} – {dataczas(x["do"])}' if x['od'] else ''), (_('Podpisano'), dataczas(x['kiedy']) if x['kiedy'] else ''), (_('Uwaga'), x.get('uwaga'))):
                    if o: e.add_row(Adw.ActionRow(title=t, subtitle=GLib.markup_escape_text(o), subtitle_selectable=True, css_classes=['property']))
                g.add(e)
            g.set_description(_('Nazwa pochodzi z certyfikatu w pliku. MistOS sprawdza, czy pliku nie zmieniono, ale nie sprawdza, czy wystawca jest na liście zaufanych.'))
        self.w_tle(lambda: podpisy.czytaj(self.p), pokaz)
    # ---------------------------------------------------------------- program
    def program(self):
        a = self.a; id_ = a.get_id() or os.path.basename(self.p or ''); fl = flatpak(a); s = self.strona('ogolne', _('Ogólne')); self.plik_d = plik_d = a.get_filename() or ''; self.id_ = id_
        self.glowka(s, a.get_icon() or Gio.ThemedIcon.new('application-x-executable'), a.get_name(), a.get_description() or '', (lambda n: self.zmien_program({'Name': n})) if plik_d else None, (lambda n: self.zmien_program({'Icon': n})) if plik_d else None); g = Adw.PreferencesGroup(); s.add(g); d = Adw.PreferencesGroup(); s.add(d)
        zr = self.w(g, _('Skąd jest'), 'MistStore (Flatpak)' if fl else 'Steam' if 'steam://' in (a.get_string('X-MistOS-Exec') or a.get_commandline() or '') else _('System MistOS')); wer, roz = self.w(g, _('Wersja'), '…'), self.w(g, _('Rozmiar'), '…'); g.add(self.wiersz_czasu(fl or id_.removesuffix('.desktop'))); st_ = 'steam://' in (a.get_string('X-MistOS-Exec') or a.get_commandline() or ''); [x.set_visible(not st_) for x in (wer, roz)]   # wersje i rozmiar gry pokazuje zakladka Steam
        def praca():
            v = r = ''; pak = ''
            if fl:
                import flatpaki; x = flatpaki.zainstalowane().get(fl); v, r = (x[1], GLib.format_size(x[2])) if x else ('', '')
            elif plik_d.startswith('/usr/share'):
                pak = subprocess.run(['dpkg-query', '-S', plik_d], capture_output=True, text=True).stdout.split(':')[0]
                if pak: v, r = (subprocess.run(['dpkg-query', '-W', '-f', '${Version}\t${Installed-Size}', pak], capture_output=True, text=True).stdout + '\t').split('\t')[:2]; r = GLib.format_size(int(r) * 1024) if r.isdigit() else ''
            na_okno(wer.set_subtitle, GLib.markup_escape_text(v or '–')); na_okno(roz.set_subtitle, r or '–'); pak and na_okno(zr.set_subtitle, _('System MistOS') + f' ({pak})')
        threading.Thread(target=praca, daemon=True).start(); self.uzycie(g, a, fl, id_); self.wiersz_skrotu(d, Skrot('app:' + id_, a.get_name(), f'gtk-launch {GLib.shell_quote(id_)}' if not self.p else f'gio launch {GLib.shell_quote(self.p)}'))
        auto = os.path.join(GLib.get_user_config_dir(), 'autostart', id_)
        def autostart(w):
            if w: os.makedirs(os.path.dirname(auto), exist_ok=True); import shutil; shutil.copy(plik_d, auto)
            elif os.path.exists(auto): os.remove(auto)
        pulpit = os.path.join(GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_DESKTOP) or os.path.expanduser('~/Pulpit'), id_)
        def na_pulpicie(w):
            if w: import shutil; shutil.copy(plik_d, pulpit); os.chmod(pulpit, 0o755); Gio.File.new_for_path(pulpit).set_attribute_string('metadata::trusted', 'true', 0, None)
            elif os.path.exists(pulpit): os.remove(pulpit)
        if plik_d: self.przel(d, _('Uruchamiaj po zalogowaniu'), '', os.path.exists(auto), autostart); self.przel(d, _('Ikona na pulpicie'), '', os.path.exists(pulpit), na_pulpicie)
        self.zachowanie(d, fl)
        b = Adw.PreferencesGroup(); s.add(b); q = Adw.WrapBox(child_spacing=8, line_spacing=8, align=.5); b.add(q); guz = [(_('Otwórz'), lambda: a.launch([], self.get_display().get_app_launch_context()))]
        if fl: guz += [(_('Pokaż w MistStore'), lambda: cicho(['mistos-ustawienia', 'sklep', fl]))]
        elif not st_: guz += [(_('Jako administrator'), lambda: cicho(['mistos-plik', 'admin', 'app:' + id_]))]
        for t, f in guz: x = self.guzik(t, f); x.add_css_class('pill'); q.append(x)
        if m := re.search(r'steam://rungameid/(\d+)', a.get_string('X-MistOS-Exec') or a.get_commandline() or ''): self.steam(m[1])
        elif plik_d: self.start_programu()
        if fl: self.izolacja(fl)
        s = self.strona('szczegoly', _('Szczegóły')); g = Adw.PreferencesGroup(); s.add(g); self.w(g, _('Identyfikator'), id_); self.w(g, _('Polecenie'), a.get_commandline() or '–', self.guzik(_('Kopiuj'), lambda: self.get_clipboard().set(a.get_commandline() or ''), 'edit-copy-symbolic')); plik_d and self.w(g, _('Plik programu'), plik_d, self.guzik(_('Pokaż w Plikach'), lambda: self.pokaz_w_plikach(plik_d), 'folder-open-symbolic')); kat = [k for k in (a.get_categories() or '').split(';') if k]; kat and self.w(g, _('Kategorie'), ', '.join(kat))
        typy = [Gio.content_type_get_description(t) for t in a.get_supported_types() or [] if '/' in t and not t.startswith('x-scheme')]; typy and self.w(g, _('Otwiera pliki'), ', '.join(dict.fromkeys(typy[:14])) + ('…' if len(typy) > 14 else ''))
    # zmiany nazwy i ikony trafiaja do kopii skrotu uzytkownika, wiec aktualizacja programu ich nie kasuje
    def zmien_program(self, pola, odswiez=True):
        wl = os.path.join(GLib.get_user_data_dir(), 'applications', self.id_); c = self.p or wl; f = GLib.KeyFile(); znak = 'X-MistOS-Zmiana'; G = 'Desktop Entry'
        f.load_from_file(c if os.path.exists(c) else self.plik_d, GLib.KeyFileFlags.KEEP_COMMENTS | GLib.KeyFileFlags.KEEP_TRANSLATIONS); oryg = next((k for k in (os.path.join(d, 'applications', self.id_) for d in GLib.get_system_data_dirs()) if os.path.exists(k)), None)
        def mam(k):
            try: return f.get_string(G, k)
            except GLib.Error: return None
        for k, w in pola.items():
            stare = 'X-MistOS-' + k
            if w is None and k in ('Name', 'Icon'):   # domyslna nazwa albo ikona
                if oryg: o = GLib.KeyFile(); o.load_from_file(oryg, 0); w = o.get_string(G, k)
                else: w = mam(stare)
                if w is None: continue
            elif w is None:   # pole wraca do tego, co bylo na poczatku
                b = mam(stare)
                if b: f.set_string(G, k, b)
                elif (b == '' or k.startswith('X-')) and mam(k) is not None: f.remove_key(G, k)
                continue
            elif not k.startswith('X-') and mam(stare) is None: f.set_string(G, stare, mam(k) or '')
            f.set_boolean(G, k, w) if isinstance(w, bool) else f.set_string(G, k, w)
            if k in ('Name', 'Comment'): [f.set_locale_string(G, k, l, w) for l in GLib.get_language_names() if l != 'C' and '.' not in l]
        f.set_boolean(G, znak, True); os.makedirs(os.path.dirname(c), exist_ok=True); f.save_to_file(c)
        if self.p: os.chmod(c, 0o755); Gio.File.new_for_path(c).set_attribute_string('metadata::trusted', 'true', 0, None)
        else: self.cel = c if not info(self.id_) else self.cel
        if odswiez: GLib.timeout_add(700, lambda: self.zamkniete or self.odnow())   # system chwile czyta nowy skrot
    def uzycie(self, g, a, fl, id_):
        """Ile razy uruchamiany, ile pamieci zajmuje teraz i ile miejsca maja jego dane."""
        import profil; p = profil.aktywny(); c = profil.stan(p['id'])['czas'].get(fl or id_.removesuffix('.desktop')) if p else None
        if c and c.get('u'): self.w(g, _('Uruchamiano'), _('{} razy').format(c['u']) + (f' · {_("ostatnio")} {dataczas(c["o"])}' if c.get('o') else ''))
        r = self.w(g, _('Działa teraz'), '…'); pol = os.path.basename(((a.get_string('X-MistOS-Exec') or '').split(' ')[0].strip('"') or a.get_executable() or '').strip())
        def pamiec():
            n = b = 0; st = os.sysconf('SC_PAGE_SIZE')
            for i in os.listdir('/proc'):
                if not i.isdigit(): continue
                try:
                    if fl and f'app-flatpak-{fl}' in open(f'/proc/{i}/cgroup').read() or not fl and pol and os.path.basename(open(f'/proc/{i}/cmdline', 'rb').read().split(b'\0')[0].decode('utf-8', 'replace')) == pol and pol not in ('sh', 'env', 'python3', 'flatpak'): n += 1; b += int(open(f'/proc/{i}/statm').read().split()[2]) * st
                except OSError: pass
            return n, b
        self.w_tle(pamiec, lambda w: r.set_subtitle(_('Tak · pamięć {}').format(GLib.format_size(w[1])) if isinstance(w, tuple) and w[0] else _('Nie')))
        kat = os.path.expanduser('~/.var/app/' + fl) if fl else ''
        if kat and os.path.isdir(kat):
            x = self.w(g, _('Dane programu'), _('Liczę…'), self.guzik(_('Wyczyść'), lambda: czysc()))
            def ile(): self.w_tle(lambda: waga_folderu(kat, lambda: self.zamkniete), lambda w: isinstance(w, tuple) and x.set_subtitle(GLib.format_size(w[0])))
            def czysc():
                d = Adw.AlertDialog(heading=_('Wyczyścić dane programu?'), body=_('Program zapomni ustawienia i zaloguje Cię od nowa. Tego nie da się cofnąć.')); d.add_response('nie', _('Anuluj')); d.add_response('tak', _('Wyczyść')); d.set_response_appearance('tak', Adw.ResponseAppearance.DESTRUCTIVE)
                d.connect('response', lambda _d, o: o == 'tak' and (subprocess.run(['flatpak', 'kill', fl], capture_output=True), shutil.rmtree(kat, ignore_errors=True), self.odnow())); d.present(self)
            ile()
    def izolacja(self, fl):
        """Do czego program z MistStore ma dostep; wylaczenie dziala od nastepnego uruchomienia."""
        s = self.strona('prawa', _('Zabezpieczenia')); g = self.grupa(s, _('Dostęp programu'), _('Zmiana działa po ponownym uruchomieniu programu. Gdy coś przestanie działać, włącz dostęp z powrotem.'))
        def pokaz(t):
            t = t if isinstance(t, str) else ''; pola = {k: v.split(';') for k, v in re.findall(r'(?m)^(\w[\w-]*)=(.*)$', t)}
            for n, o, ik, k, w, tak, nie in ((_('Internet'), _('Łączenie się z siecią'), ('network-wireless-symbolic', 'niebieski'), 'shared', 'network', '--share=network', '--unshare=network'), (_('Mikrofon i dźwięk'), _('Odtwarzanie i nagrywanie'), ('audio-input-microphone-symbolic', 'zielony'), 'sockets', 'pulseaudio', '--socket=pulseaudio', '--nosocket=pulseaudio'),
                                         (_('Kamera, pady i urządzenia'), _('Wszystkie podłączone urządzenia'), ('camera-web-symbolic', 'fiolet'), 'devices', 'all', '--device=all', '--nodevice=all'), (_('Pliki w katalogu domowym'), _('Dokumenty, zdjęcia, pobrane'), ('folder-symbolic', 'pomarancz'), 'filesystems', 'home', '--filesystem=home', '--nofilesystem=home'), (_('Wszystkie pliki'), _('Cały komputer oprócz plików systemu'), ('drive-harddisk-symbolic', 'czerwony'), 'filesystems', 'host', '--filesystem=host', '--nofilesystem=host')):
                r = self.przel(g, n, o, w in [x.split(':')[0] for x in pola.get(k, [])], lambda a, tak=tak, nie=nie: subprocess.run(['flatpak', 'override', '--user', tak if a else nie, fl], capture_output=True, check=False)); r.add_prefix(kafelek(*ik))
            x = self.guzik(_('Przywróć domyślne'), lambda: (subprocess.run(['flatpak', 'override', '--user', '--reset', fl], capture_output=True), self.odnow())); x.set_halign(Gtk.Align.CENTER); x.add_css_class('pill'); self.grupa(s).add(x)
        self.w_tle(lambda: subprocess.run(['flatpak', 'info', '--show-permissions', fl], capture_output=True, text=True).stdout, pokaz)
    def wiersz_czasu(self, i):
        import profil; p = profil.aktywny(); c = profil.stan(p['id'])['czas'].get(i) if p else None; r = Adw.ActionRow(title=_('Czas używania'), subtitle=profil.godziny(c['s']) if c else '–', css_classes=['property']); r.set_visible(bool(c)); return r
