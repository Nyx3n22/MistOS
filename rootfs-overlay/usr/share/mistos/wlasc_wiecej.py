"""Wlasciwosci plikow i folderow, czesc druga: etykiety, ocena, podglad, blokada, szyfrowanie, prawa, dane w pliku, wyglad folderu, udostepnianie i zgodnosc."""
import json, os, re, shutil, stat, subprocess, tempfile, threading
from gi.repository import Adw, Gdk, GdkPixbuf, Gio, GLib, Gtk, Pango
import plik_dane as D
import plik_zmiany as Z
from plik import cicho, dataczas, rozmiar
from tlumaczenia import EN, _
from wspolne import blad, kafelek, na_okno, Wybor

FOLDERY = (('slate', _('Szary')), ('blue', _('Niebieski')), ('teal', _('Morski')), ('green', _('Zielony')), ('yellow', _('Żółty')), ('orange', _('Pomarańczowy')), ('red', _('Czerwony')), ('pink', _('Różowy')), ('purple', _('Fioletowy')))
KOLEJNOSC = (('', _('Jak w innych folderach'), ''), ('name', _('Nazwa'), 'name'), ('date_modified', _('Data zmiany'), 'date_modified'), ('date_created', _('Data utworzenia'), 'date_created'), ('size', _('Rozmiar'), 'size'), ('type', _('Rodzaj'), 'type'))
CSS = '.kropka { min-width: 22px; min-height: 22px; padding: 0; border-radius: 99px; border: 2px solid transparent; transition: 160ms; } .kropka:hover { transform: scale(1.12); } .kropka:checked { box-shadow: 0 0 0 2px var(--window-bg-color), 0 0 0 4px var(--window-fg-color); }' + ''.join(f' .kropka.k-{i} {{ background: {c}; }}' for i, _n, c in Z.KOLORY) + \
      ' .gwiazdka { min-width: 30px; min-height: 30px; padding: 0; color: alpha(currentColor, .45); } .gwiazdka.pelna { color: #e8b931; } .znacznik { padding: 3px 6px 3px 12px; border-radius: 99px; background: alpha(currentColor, .09); } .znacznik button { min-width: 20px; min-height: 20px; padding: 0; } .podglad-tekst { font-size: 13px; padding: 12px; } .wybor-folderu:checked { background: alpha(currentColor, .14); }'
_styl = [False]
def styl_raz(d):
    if _styl[0]: return
    _styl[0] = True; p = Gtk.CssProvider(); p.load_from_string(CSS); Gtk.StyleContext.add_provider_for_display(d, p, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION + 2)
def dawno(t):
    """Ile czasu minelo, po ludzku."""
    s = GLib.get_real_time() / 1e6 - t
    if s < 0: return ''
    for ile, n in ((60, _('przed chwilą')), (3600, _('{} min temu')), (86400, _('{} godz. temu')), (86400 * 2, _('wczoraj')), (86400 * 60, _('{} dni temu')), (86400 * 730, _('{} mies. temu')), (float('inf'), _('{} lat temu'))):
        if s < ile: d = {3600: 60, 86400: 3600, 86400 * 60: 86400, 86400 * 730: 86400 * 30.4}.get(ile, 86400 * 365.25); return n.format(int(s / d))
def zdaty(t): return (dataczas(t) + (f' · {x}' if (x := dawno(t)) else '')) if t else '–'

class PlikWiecej:
    def przel_tlo(self, g, t, o, wart, f):
        """Przelacznik, ktory czeka na haslo albo dluzsze polecenie; przy bledzie wraca na miejsce."""
        r = Adw.SwitchRow(title=t, subtitle=o, active=wart); g.add(r); stan = [False]
        def zmiana(*_x):
            if stan[0]: return
            a = r.get_active(); r.set_sensitive(False)
            def koniec(w):
                r.set_sensitive(True)
                if isinstance(w, Exception): stan[0] = True; r.set_active(not a); stan[0] = False; self.dymek(str(w) or _('Nie udało się zmienić'))
            self.w_tle(lambda: f(a), koniec)
        r.connect('notify::active', zmiana); return r
    def rob(self, f, potem=None, ok=None):
        """Praca w tle z komunikatem o bledzie."""
        def koniec(w):
            if isinstance(w, Exception): blad(self, _('Nie udało się zmienić'), str(w)); return
            ok and self.dymek(ok); potem and potem(w)
        self.w_tle(f, koniec)
    # ---------------------------------------------------------------- etykiety i ocena
    def etykiety(self, v):
        """Kolorowe kropki i wlasne etykiety pod nazwa pliku."""
        styl_raz(self.get_display()); p = self.p; rzad = Adw.WrapBox(child_spacing=9, line_spacing=8, align=.5, halign=Gtk.Align.CENTER, margin_top=4); v.append(rzad); kol = [i for i, _n, _c in Z.KOLORY]
        def zapisz(e):
            try: Z.ustaw_etykiety(p, e); return True
            except OSError as x: self.dymek(_('Ten dysk nie obsługuje etykiet') if x.errno == 95 else str(x)); return False
        def rysuj():
            while (x := rzad.get_first_child()): rzad.remove(x)
            mam = Z.etykiety(p)
            for i, n, _c in Z.KOLORY:
                b = Gtk.ToggleButton(active=i in mam, tooltip_text=n, css_classes=['kropka', 'k-' + i], valign=Gtk.Align.CENTER); b.connect('toggled', lambda b, i=i: (zapisz([x for x in Z.etykiety(p) if x != i] + ([i] if b.get_active() else [])), pokaz())); rzad.append(b)
            for e in mam:
                if e in kol: continue
                c = Gtk.Box(spacing=4, css_classes=['znacznik'], valign=Gtk.Align.CENTER); c.append(Gtk.Label(label=e)); k = self.guzik(_('Usuń etykietę'), lambda e=e: zapisz([x for x in Z.etykiety(p) if x != e]) and rysuj(), 'window-close-symbolic'); k.add_css_class('circular'); c.append(k); rzad.append(c)
            en = Gtk.Entry(placeholder_text=_('Nowa etykieta'), width_chars=16); po = Gtk.Popover(child=en); d = Gtk.MenuButton(icon_name='list-add-symbolic', tooltip_text=_('Dodaj własną etykietę'), popover=po, css_classes=['circular', 'flat'], valign=Gtk.Align.CENTER); en.connect('activate', lambda _e: (po.popdown(), en.get_text().strip() and zapisz(Z.etykiety(p) + [en.get_text()]) and rysuj())); rzad.append(d)
            self.szuk_et = Gtk.MenuButton(icon_name='system-search-symbolic', tooltip_text=_('Pokaż inne pliki z tą etykietą'), css_classes=['circular', 'flat'], valign=Gtk.Align.CENTER); rzad.append(self.szuk_et); pokaz()
        def pokaz():
            mam = Z.etykiety(p); self.szuk_et.set_visible(bool(mam)); l = Gtk.Box(orientation=Gtk.Orientation.VERTICAL); po = Gtk.Popover(child=l); self.szuk_et.set_popover(po)
            for e in mam: b = self.guzik(next((n for i, n, _c in Z.KOLORY if i == e), e), lambda e=e: (po.popdown(), self.dymek(_('Szukam…')), self.w_tle(lambda: Z.folder_etykiety(e, Z.z_etykieta(e, lambda: self.zamkniete)), lambda k: isinstance(k, str) and Gio.AppInfo.launch_default_for_uri(GLib.filename_to_uri(k), None)))); b.add_css_class('flat'); l.append(b)
        rysuj()
    def gwiazdki(self, g):
        p = self.p; r = Adw.ActionRow(title=_('Ocena')); q = Gtk.Box(valign=Gtk.Align.CENTER); b = []
        def rys(n): [(x.set_icon_name('starred-symbolic' if i < n else 'non-starred-symbolic'), x.add_css_class('pelna') if i < n else x.remove_css_class('pelna')) for i, x in enumerate(b)]
        def ust(n):
            n = 0 if n == Z.ocena(p) else n   # drugie klikniecie tej samej gwiazdki usuwa ocene
            try: Z.ustaw_ocene(p, n); rys(n)
            except OSError: self.dymek(_('Ten dysk nie obsługuje ocen'))
        for i in range(5): x = self.guzik(_('Ocena {} z 5').format(i + 1), lambda i=i: ust(i + 1), 'non-starred-symbolic'); x.add_css_class('gwiazdka'); b.append(x); q.append(x)
        rys(Z.ocena(p)); r.add_suffix(q); g.add(r)
    # ---------------------------------------------------------------- podglad
    def podglad(self, s):
        p, typ = self.p, self.typ; e = os.path.splitext(p)[1].lower(); rodz = 'obraz' if typ.startswith('image/') else 'film' if typ.startswith('video/') else 'dzwiek' if typ.startswith('audio/') else 'pdf' if e == '.pdf' and shutil.which('pdftoppm') else 'font' if typ.startswith(('font/', 'application/x-font', 'application/vnd.ms-opentype')) or e in ('.ttf', '.otf', '.woff', '.woff2') else 'archiwum' if e in ('.zip', '.jar', '.apk', '.tar', '.gz', '.tgz', '.xz', '.txz', '.bz2') else 'tekst' if Gio.content_type_is_a(typ, 'text/plain') else ''
        if not rodz: return
        g = self.grupa(s); x = Adw.ExpanderRow(title=_('Podgląd') if EN is None else 'Preview'); g.add(x); ciemno = Adw.StyleManager.get_default().get_dark(); gotowe = [False]
        def zrob():
            if rodz == 'obraz': return GdkPixbuf.Pixbuf.new_from_file_at_scale(p, 1000, 620, True).apply_embedded_orientation()
            if rodz == 'tekst':
                with open(p, 'rb') as f: return '\n'.join(l[:400] for l in f.read(12000).decode('utf-8', 'replace').splitlines()[:60]) or _('Plik jest pusty.')
            if rodz == 'archiwum':
                import tarfile, zipfile
                n = zipfile.ZipFile(p).namelist() if zipfile.is_zipfile(p) else [m.name for m in tarfile.open(p)]; return '\n'.join(n[:80]) + (f'\n… +{len(n) - 80}' if len(n) > 80 else '')
            with tempfile.TemporaryDirectory(prefix='mistos-') as k:
                t = os.path.join(k, 'o.png')
                if rodz == 'pdf': subprocess.run(['pdftoppm', '-f', '1', '-l', '1', '-r', '90', '-png', '-singlefile', p, t[:-4]], capture_output=True)
                elif rodz == 'font':
                    from PIL import Image, ImageDraw, ImageFont
                    o = Image.new('RGBA', (1000, 330)); r = ImageDraw.Draw(o); kol = (255, 255, 255, 235) if ciemno else (0, 0, 0, 220); y = 14
                    for roz, n in ((84, 'Zażółć gęślą jaźń'), (52, 'ABCDEFGHIJKLMNOPQRSTUVW'), (52, 'abcdefghijklmnopqrstuvwxyz'), (52, '0123456789 !? & @ € %')): r.text((20, y), n, fill=kol, font=ImageFont.truetype(p, roz)); y += int(roz * 1.3)
                    o.save(t)
                else: subprocess.run(['ffmpeg', '-v', 'error', *(['-ss', '3'] if rodz == 'film' else []), '-i', 'file:' + p, '-frames:v', '1', '-vf', 'scale=1000:-2', t], capture_output=True, stdin=subprocess.DEVNULL); rodz == 'film' and not os.path.exists(t) and subprocess.run(['ffmpeg', '-v', 'error', '-i', 'file:' + p, '-frames:v', '1', '-vf', 'scale=1000:-2', t], capture_output=True, stdin=subprocess.DEVNULL)
                if rodz == 'dzwiek' and not os.path.exists(t): subprocess.run(['ffmpeg', '-v', 'error', '-i', 'file:' + p, '-filter_complex', 'aformat=channel_layouts=mono,showwavespic=s=1000x170:colors=#3b82f6', '-frames:v', '1', t], capture_output=True, stdin=subprocess.DEVNULL)   # bez okladki: wykres glosnosci
                return GdkPixbuf.Pixbuf.new_from_file(t) if os.path.exists(t) else None
        def pokaz(w):
            v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10, margin_top=12, margin_bottom=12, margin_start=12, margin_end=12)
            if isinstance(w, str): v.append(Gtk.ScrolledWindow(child=Gtk.Label(label=w, xalign=0, yalign=0, selectable=True, css_classes=['monospace', 'podglad-tekst']), min_content_height=220, max_content_height=300, propagate_natural_height=True))
            elif isinstance(w, GdkPixbuf.Pixbuf): f = Gtk.Picture(paintable=Gdk.Texture.new_for_pixbuf(w), content_fit=Gtk.ContentFit.SCALE_DOWN, can_shrink=True, height_request=min(300, w.get_height())); v.append(f)
            elif rodz != 'dzwiek': v.append(Gtk.Label(label=_('Nie da się pokazać podglądu tego pliku.'), css_classes=['pod']))
            if rodz in ('film', 'dzwiek'): b = self.guzik(_('Odtwórz'), lambda: Gio.AppInfo.launch_default_for_uri(GLib.filename_to_uri(p), None)); b.add_css_class('pill'); b.set_halign(Gtk.Align.CENTER); v.append(b)
            x.remove(cz); x.add_row(Gtk.ListBoxRow(child=v, activatable=False, selectable=False))
        cz = Gtk.ListBoxRow(child=Adw.Spinner(width_request=28, height_request=28, margin_top=18, margin_bottom=18), activatable=False); x.add_row(cz)
        def otworz(*_x):
            if x.get_expanded() and not gotowe[0]: gotowe[0] = True; self.w_tle(zrob, pokaz)
        x.connect('notify::expanded', otworz)
        if rodz in ('obraz', 'film', 'pdf', 'font') and os.path.getsize(p) < 400_000_000: x.set_expanded(True)
    # ---------------------------------------------------------------- folder: co zajmuje miejsce
    def w_folderze(self, s):
        g = self.grupa(s); p = self.p; e = Adw.ExpanderRow(title=_('Co zajmuje miejsce'), subtitle=_('Największe pliki i rodzaje plików w środku')); g.add(e); gotowe = [False]
        def licz():
            r, n = {}, []
            for k, d, f in os.walk(p):
                if self.zamkniete: return None
                for x in f:
                    c = os.path.join(k, x)
                    try: b = os.lstat(c).st_size
                    except OSError: continue
                    t = os.path.splitext(x)[1].lower() or _('bez rozszerzenia'); a = r.setdefault(t, [0, 0]); a[0] += 1; a[1] += b; n.append((b, c)); len(n) > 4000 and (n.sort(reverse=True), n.__delitem__(slice(20, None)))
            return sorted(r.items(), key=lambda i: -i[1][1])[:6], sorted(n, reverse=True)[:8]
        def pokaz(w):
            e.remove(cz)
            if not isinstance(w, tuple): return
            if w[0]: e.add_row(Adw.ActionRow(title=_('Rodzaje'), subtitle=GLib.markup_escape_text(' · '.join(f'{t} {GLib.format_size(b)} ({n})' for t, (n, b) in w[0])), css_classes=['property']))
            for b, c in w[1]: r = Adw.ActionRow(title=GLib.markup_escape_text(os.path.relpath(c, p)), subtitle=GLib.format_size(b), title_lines=1); k = self.guzik(_('Pokaż w Plikach'), lambda c=c: self.pokaz_w_plikach(c), 'folder-open-symbolic'); k.set_valign(Gtk.Align.CENTER); r.add_suffix(k); e.add_row(r)
            if not w[1]: e.add_row(Adw.ActionRow(title=_('Folder jest pusty')))
        cz = Adw.ActionRow(title=_('Liczę…')); e.add_row(cz); e.connect('notify::expanded', lambda *_x: e.get_expanded() and not gotowe[0] and (gotowe.__setitem__(0, True), self.w_tle(licz, pokaz)))
    # ---------------------------------------------------------------- blokada, szyfrowanie, dodatkowe prawa
    def ochrona_wiecej(self, g):
        p = self.p; fol = os.path.isdir(p); poch = '' if fol else D.pochodzenie(p)
        if poch:
            r = Adw.ActionRow(title=_('Pobrany z internetu'), subtitle=GLib.markup_escape_text(poch), subtitle_lines=1); r.add_prefix(kafelek('network-workgroup-symbolic', 'niebieski')); g.add(r)
            def odblokuj():
                for n in ('xdg.origin.url', 'xdg.referrer.url'): Z.ustaw_xattr(p, n, '')
                D.ustaw_meta(p, 'download-uri', None); self.dymek(_('Usunięto ślad po adresie')); self.odnow()
            b = self.guzik(_('Zapomnij adres'), odblokuj); b.set_valign(Gtk.Align.CENTER); r.add_suffix(b)
        if self.moj and p != GLib.get_home_dir():
            def dodaj(w):
                if w is None or isinstance(w, Exception): return
                x = self.przel_tlo(g, _('Zablokowany') if EN is None else 'Locked', _('Nie da się go zmienić, przenieść ani usunąć, dopóki go nie odblokujesz. Wymaga hasła.'), w, lambda a: Z.zablokuj(p, a))
            self.w_tle(lambda: Z.zablokowany(p), dodaj); sc = Z.scisniety(p)
            if sc is not None: self.przel_tlo(g, _('Ściśnij, żeby zajmował mniej miejsca'), _('Otwiera się normalnie, system rozpakowuje go w locie'), sc, lambda a: Z.scisnij(p, a))
        r = Adw.ActionRow(title=_('Zaszyfruj hasłem'), subtitle=_('Tworzy obok zamknięte archiwum ZIP (AES-256). Otworzysz je też w Windows i na Macu.'), activatable=True); r.add_prefix(kafelek('system-lock-screen-symbolic', 'fiolet')); r.add_suffix(Gtk.Image(icon_name='go-next-symbolic')); r.connect('activated', lambda _x: self.szyfruj()); g.add(r)
    def szyfruj(self):
        p = self.p; d = Adw.AlertDialog(heading=_('Zaszyfruj hasłem'), body=_('Bez hasła nikt nie odczyta zawartości, także Ty. Nazwy plików w archiwum pozostają widoczne.')); g = Adw.PreferencesGroup(); a, b = Adw.PasswordEntryRow(title=_('Hasło')), Adw.PasswordEntryRow(title=_('Powtórz hasło')); k = Adw.SwitchRow(title=_('Przenieś oryginał do kosza')); [g.add(x) for x in (a, b, k)]; d.set_extra_child(g); d.add_response('nie', _('Anuluj')); d.add_response('tak', _('Zaszyfruj')); d.set_response_appearance('tak', Adw.ResponseAppearance.SUGGESTED); d.set_response_enabled('tak', False)
        spr = lambda *_x: d.set_response_enabled('tak', len(a.get_text()) >= 4 and a.get_text() == b.get_text()); a.connect('changed', spr); b.connect('changed', spr)
        def odp(_d, r):
            if r != 'tak': return
            h, kosz = a.get_text(), k.get_active(); self.dymek(_('Szyfruję…'))
            def koniec(w):
                if isinstance(w, Exception): blad(self, _('Nie udało się zaszyfrować'), str(w)); return
                if kosz:
                    try: Gio.File.new_for_path(p).trash(None)
                    except GLib.Error as e: self.dymek(e.message)
                t = Adw.Toast(title=_('Gotowe: {}').format(os.path.basename(w)), button_label=_('Pokaż w Plikach'), timeout=8); t.connect('button-clicked', lambda _t: self.pokaz_w_plikach(w)); self.dymki.add_toast(t); kosz and self.odnow()
            self.w_tle(lambda: Z.zaszyfruj(p, h, lambda: self.zamkniete), koniec)
        d.connect('response', odp); d.present(self)
    def prawa_wiecej(self, s, kod):
        p = self.p; fol = os.path.isdir(p); st = os.stat(p); g = self.grupa(s)
        # macierz jak w systemach Unix
        e = Adw.ExpanderRow(title=_('Uprawnienia zaawansowane'), subtitle=_('Każde prawo osobno i bity specjalne')); g.add(e); q = Gtk.Grid(column_spacing=22, row_spacing=6, margin_top=12, margin_bottom=12, halign=Gtk.Align.CENTER); pola = {}; blok = [False]; en = Gtk.Entry(text=f'{stat.S_IMODE(st.st_mode):o}', max_length=4, width_chars=5, max_width_chars=5, sensitive=self.moj, tooltip_text=_('Zapis liczbowy'))
        def odczytaj():
            m = os.stat(p).st_mode; blok[0] = True; [c.set_active(bool(m & b)) for b, c in pola.items()]; en.set_text(f'{stat.S_IMODE(m):o}'); blok[0] = False; kod.set_subtitle(stat.filemode(m) + f' · {stat.S_IMODE(m):o}')
        def ustaw(m):
            try: os.chmod(p, m)
            except OSError as x: self.dymek(str(x))
            odczytaj()
        for j, t in enumerate((_('Czytanie'), _('Zmiana'), _('Wchodzenie') if fol else _('Uruchamianie'))): q.attach(Gtk.Label(label=t, css_classes=['caption-heading']), j + 1, 0, 1, 1)
        for i, (t, prz) in enumerate(((_('Właściciel'), 6), (_('Grupa'), 3), (_('Pozostali'), 0))):
            q.attach(Gtk.Label(label=t, xalign=0), 0, i + 1, 1, 1)
            for j, b in enumerate((4, 2, 1)): c = Gtk.CheckButton(halign=Gtk.Align.CENTER, sensitive=self.moj, tooltip_text=t); pola[b << prz] = c; q.attach(c, j + 1, i + 1, 1, 1)
        q.attach(Gtk.Label(label=_('Specjalne'), xalign=0), 0, 4, 1, 1)
        for j, (b, t, o) in enumerate(((0o4000, 'setuid', _('Działa z prawami właściciela pliku')), (0o2000, 'setgid', _('Nowe pliki w folderze dostają jego grupę') if fol else _('Działa z prawami grupy pliku')), (0o1000, 'sticky', _('Pliki w folderze usuwa tylko ich właściciel')))): c = Gtk.CheckButton(label=t, tooltip_text=o, sensitive=self.moj); pola[b] = c; q.attach(c, j + 1, 4, 1, 1)
        q.attach(Gtk.Label(label=_('Liczbowo'), xalign=0), 0, 5, 1, 1); q.attach(en, 1, 5, 2, 1); [c.connect('toggled', lambda c, b=b: blok[0] or ustaw(stat.S_IMODE(os.stat(p).st_mode) | b if c.get_active() else stat.S_IMODE(os.stat(p).st_mode) & ~b)) for b, c in pola.items()]
        en.connect('activate', lambda _x: ustaw(int(en.get_text(), 8)) if re.fullmatch('[0-7]{3,4}', en.get_text()) else odczytaj()); e.add_row(Gtk.ListBoxRow(child=q, activatable=False, selectable=False)); odczytaj(); self.prawa_odswiez = odczytaj
        if self.moj:
            gr = Z.moje_grupy(); ids = [i for i, _n in gr]
            if len(gr) > 1 and st.st_gid in ids:
                c = Adw.ComboRow(title=_('Grupa pliku'), subtitle=_('Osoby z tej grupy mają prawa z wiersza „Grupa”'), model=Gtk.StringList.new([n for _i, n in gr]), selected=ids.index(st.st_gid)); g.add(c)
                def grupa(*_x):
                    try: os.chown(p, -1, ids[c.get_selected()])
                    except OSError as x: self.dymek(str(x))
                c.connect('notify::selected', grupa)
            if shutil.which('setfacl'): self.osoby(g)
            if fol:
                r = Adw.ActionRow(title=_('Zastosuj do zawartości'), subtitle=_('Pliki i foldery w środku dostaną takie same prawa')); b = self.guzik(_('Zastosuj'), lambda: zast()); b.set_valign(Gtk.Align.CENTER); r.add_suffix(b); g.add(r)
                def zast():
                    d = Adw.AlertDialog(heading=_('Zmienić prawa wszystkiego w środku?'), body=_('Dotyczy to wszystkich plików i folderów, także ukrytych. Dotychczasowych praw nie da się przywrócić jednym kliknięciem.')); d.add_response('nie', _('Anuluj')); d.add_response('tak', _('Zmień')); d.set_response_appearance('tak', Adw.ResponseAppearance.DESTRUCTIVE)
                    def odp(_d, o):
                        if o == 'tak': b.set_sensitive(False); self.w_tle(lambda: Z.na_zawartosc(p, lambda: self.zamkniete), lambda w: (b.set_sensitive(True), self.dymek(str(w) if isinstance(w, Exception) else _('Zmieniono: {}').format(w[0]) + (' · ' + _('pominięto: {}').format(w[1]) if w[1] else ''))))
                    d.connect('response', odp); d.present(self)
        elif os.path.realpath(p).startswith((GLib.get_home_dir() + '/', '/media/', '/mnt/', '/run/media/')):
            r = Adw.ActionRow(title=_('Przejmij na własność'), subtitle=_('Zostaniesz właścicielem i będziesz móc zmieniać ten plik. Wymaga hasła.')); b = self.guzik(_('Przejmij'), lambda: self.rob(lambda: Z.przejmij(os.path.realpath(p)), lambda _w: self.odnow(), _('Teraz to Twój plik'))); b.set_valign(Gtk.Align.CENTER); r.add_suffix(b); g.add(r)
    def osoby(self, g):
        """Dostep dla innych kont na tym komputerze (jak lista uzytkownikow w Windows)."""
        p = self.p; e = Adw.ExpanderRow(title=_('Inne osoby na tym komputerze'), subtitle=_('Daj dostęp wybranym kontom')); g.add(e); op = [_('Nic więcej'), _('Czytać'), _('Czytać i zmieniać')]; mam = dict(Z.dodatkowe(p)); lud = [u for u in Z.ludzie() if u.pw_uid != os.getuid()]
        for u in lud:
            w = mam.get(u.pw_name, ''); c = Adw.ComboRow(title=GLib.markup_escape_text(u.pw_gecos.split(',')[0] or u.pw_name), subtitle=u.pw_name, model=Gtk.StringList.new(op), selected=2 if 'w' in w else 1 if 'r' in w else 0); e.add_row(c)
            c.connect('notify::selected', lambda c, _x, n=u.pw_name: self.rob(lambda: Z.ustaw_dodatkowe(p, n, c.get_selected()), lambda _w: self.prawa_odswiez()))
        if not lud: e.add_row(Adw.ActionRow(title=_('Nie ma innych kont'), subtitle=_('Dodasz je w Ustawienia > System')))
    # ---------------------------------------------------------------- dane w pliku
    def dane_pliku(self, s):
        p = self.p; g = self.grupa(s, _('Dane w pliku'), _('Zmiany zapisują się w samym pliku. Poprzednia wersja zostaje w zakładce Wersje.')); g.set_visible(False); mozna = self.moj and os.access(p, os.W_OK)
        def pokaz(w):
            if not isinstance(w, dict) or not w: return
            g.set_visible(True); wiersze = {}; b = self.guzik(_('Zapisz'), lambda: zapisz()); b.set_valign(Gtk.Align.CENTER); b.set_sensitive(False); b.add_css_class('suggested-action'); g.set_header_suffix(b)
            for k, (n, t) in w.items(): r = Adw.EntryRow(title=n, text=t, editable=mozna); r.connect('changed', lambda _r: b.set_sensitive(mozna and any(x.get_text() != w[i][1] for i, x in wiersze.items()))); wiersze[k] = r; g.add(r)
            def zapisz(): z = {k: r.get_text().strip() for k, r in wiersze.items() if r.get_text() != w[k][1]}; b.set_sensitive(False); self.rob(lambda: Z.zapisz_pola(p, z), lambda _w: self.odnow(), _('Zapisano'))
        self.w_tle(lambda: Z.pola(p), pokaz)
        if not mozna or os.path.splitext(p)[1].lower() not in Z.OBRAZY + Z.MEDIA + Z.BIURO: return
        g2 = self.grupa(s, _('Prywatność')); r = Adw.ActionRow(title=_('Dane osobiste'), subtitle=_('Sprawdzam…')); r.add_prefix(kafelek('avatar-default-symbolic', 'pomarancz')); g2.add(r)
        def wynik(w):
            if not isinstance(w, list) or not w: r.set_subtitle(_('Nie ma ich w tym pliku')); return
            r.set_subtitle(GLib.markup_escape_text(_('W pliku jest: {}').format(', '.join(w)))); b = self.guzik(_('Usuń'), lambda: (b.set_sensitive(False), self.rob(lambda: Z.wyczysc(p), lambda _w: self.odnow(), _('Usunięto. Stara wersja została w zakładce Wersje.')))); b.set_valign(Gtk.Align.CENTER); r.add_suffix(b)
        self.w_tle(lambda: Z.osobiste(p), wynik)
    def karta_pliku(self, s):
        """Dane zalezne od rodzaju: program Windows, pakiet, czcionka i wszystkie dane zdjecia."""
        p = self.p; e = os.path.splitext(p)[1].lower(); f, t = (Z.pe, _('Program Windows')) if e in ('.exe', '.dll', '.sys', '.ocx', '.scr') else (Z.deb, _('Pakiet')) if e == '.deb' else (Z.czcionka, _('Czcionka')) if e in ('.ttf', '.otf', '.ttc', '.woff', '.woff2') else (None, '')
        if f:
            g = self.grupa(s, t); g.set_visible(False); self.w_tle(lambda: f(p), lambda w: isinstance(w, list) and w and (g.set_visible(True), [self.w(g, n, x) for n, x in w]))
        if e in Z.OBRAZY + ('.heic', '.avif'):
            g3 = self.grupa(s); x = Adw.ExpanderRow(title=_('Wszystkie dane zdjęcia')); g3.add(x); g3.set_visible(False); self.w_tle(lambda: Z.exif(p), lambda w: isinstance(w, list) and w and (g3.set_visible(True), x.set_subtitle(_('Pozycje: {}').format(len(w))), [x.add_row(Adw.ActionRow(title=GLib.markup_escape_text(n), subtitle=GLib.markup_escape_text(t), subtitle_selectable=True, css_classes=['property'])) for n, t in w[:120]]))
    def atrybuty(self, g):
        a = Z.atrybuty(self.p)
        if a: x = Adw.ExpanderRow(title=_('Atrybuty rozszerzone'), subtitle=_('Dodatkowe dane, które system trzyma przy pliku')); g.add(x); [x.add_row(Adw.ActionRow(title=GLib.markup_escape_text(n), subtitle=GLib.markup_escape_text(t), subtitle_selectable=True, css_classes=['property'])) for n, t in a]
    # ---------------------------------------------------------------- wyglad folderu
    def dostosuj(self):
        styl_raz(self.get_display()); s = self.strona('wyglad', _('Wygląd')); p = self.p; g = self.grupa(s, _('Kolor folderu')); fl = Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE, max_children_per_line=5, min_children_per_line=5, homogeneous=True, column_spacing=4, row_spacing=4); g.add(fl); teraz = D.meta(p, 'custom-icon'); gr = None
        for k, n in FOLDERY:
            f = f'/usr/share/icons/MistOS-{k}/scalable/places/folder.svg'
            if not os.path.exists(f): continue
            b = Gtk.ToggleButton(child=Gtk.Image(gicon=Gio.FileIcon.new(Gio.File.new_for_path(f)), pixel_size=52), tooltip_text=n, css_classes=['flat', 'wybor-folderu'], active=teraz.endswith(f'MistOS-{k}/scalable/places/folder.svg')); b.connect('clicked', lambda _x, f=f: self.ikona_pliku(f)); fl.append(b)
        g = self.grupa(s, _('Obraz i ikona')); r = Adw.ActionRow(title=_('Obraz na folderze'), subtitle=_('Zdjęcie pokazane na okładce folderu'), activatable=True); r.add_prefix(kafelek('image-x-generic-symbolic', 'zielony')); r.add_suffix(Gtk.Image(icon_name='go-next-symbolic')); r.connect('activated', lambda _x: self.okladka()); g.add(r)
        r = Adw.ActionRow(title=_('Przywróć domyślny wygląd'), activatable=True, sensitive=bool(teraz or D.meta(p, 'custom-icon-name'))); r.add_prefix(kafelek('edit-undo-symbolic', 'szary')); r.connect('activated', lambda _x: self.ikona_pliku(None)); g.add(r)
        g = self.grupa(s, _('Kolejność plików'), _('Zadziała po ponownym otwarciu folderu w Plikach.')); m = D.meta(p, 'nautilus-icon-view-sort-by'); ids = [k for k, _n, _l in KOLEJNOSC]; c = Adw.ComboRow(title=_('Układaj według'), model=Gtk.StringList.new([n for _k, n, _l in KOLEJNOSC]), selected=ids.index(m) if m in ids else 0); o = Adw.SwitchRow(title=_('Odwrotnie'), subtitle=_('Od końca, najnowsze albo największe najpierw'), active=D.meta(p, 'nautilus-icon-view-sort-reversed') == 'true', sensitive=bool(m)); g.add(c); g.add(o)
        def ukl(*_x):
            k = ids[c.get_selected()]; od = ('true' if o.get_active() else 'false') if k else None; o.set_sensitive(bool(k))
            for w in ('icon-view-sort-by', 'list-view-sort-column'): D.ustaw_meta(p, 'nautilus-' + w, k or None)
            for w in ('icon-view-sort-reversed', 'list-view-sort-reversed'): D.ustaw_meta(p, 'nautilus-' + w, od)
        c.connect('notify::selected', ukl); o.connect('notify::active', ukl)
    def okladka(self):
        fi = Gtk.FileFilter(name=_('Obrazy')); fi.add_mime_type('image/*'); d = Wybor(title=_('Wybierz obraz'), default_filter=fi)
        def koniec(d, r):
            try: f = d.open_finish(r).get_path()
            except GLib.Error: return   # anulowano
            self.rob(lambda: self.zloz_okladke(f), self.ikona_pliku)
        d.open(self, None, koniec)
    def zloz_okladke(self, f):
        """Zdjecie przyciete do przodu folderu, na obrazku folderu z motywu."""
        import hashlib
        from PIL import Image, ImageDraw, ImageOps
        N = 512; kol = (re.search(r'MistOS-(\w+)/scalable', D.meta(self.p, 'custom-icon')) or [0, ''])[1]; baza = f'/usr/share/icons/MistOS-{kol}/scalable/places/folder.svg' if kol else '/usr/share/icons/MistOS-slate/scalable/places/folder.svg'; pb = GdkPixbuf.Pixbuf.new_from_file_at_size(baza, N, N); k = os.path.join(GLib.get_user_data_dir(), 'mistos', 'ikony'); os.makedirs(k, exist_ok=True); t = os.path.join(k, 'folder-' + hashlib.sha1((self.p + str(GLib.get_real_time())).encode('utf-8', 'surrogateescape')).hexdigest()[:12] + '.png')
        o = Image.frombytes('RGBA', (pb.get_width(), pb.get_height()), pb.read_pixel_bytes().get_data(), 'raw', 'RGBA', pb.get_rowstride()); a, b = int(N * .60), int(N * .40); z = ImageOps.fit(ImageOps.exif_transpose(Image.open(f)).convert('RGBA'), (a, b), Image.LANCZOS); m = Image.new('L', (a * 2, b * 2)); ImageDraw.Draw(m).rounded_rectangle((0, 0, a * 2 - 1, b * 2 - 1), 44, fill=255); ram = Image.new('RGBA', (a + 12, b + 12)); ImageDraw.Draw(ram).rounded_rectangle((0, 0, a + 11, b + 11), 27, fill=(255, 255, 255, 235)); x, y = (N - a) // 2, int(N * .415); o.alpha_composite(ram, (x - 6, y - 6)); o.paste(z, (x, y), m.resize((a, b), Image.LANCZOS)); o.save(t); return t
    # ---------------------------------------------------------------- udostepnianie
    def udostepnianie(self):
        import plik_siec as N
        s = self.strona('udostepnij', _('Udostępnianie')); p = self.p; fol = os.path.isdir(p); g = self.grupa(s, _('W sieci domowej'), _('Telefon albo inny komputer w tej samej sieci otwiera adres w przeglądarce i pobiera pliki. Nikt nie może nic zmienić ani wgrać. Działa, dopóki to okno jest otwarte.')); r = Adw.SwitchRow(title=_('Udostępnij ten folder') if fol else _('Udostępnij ten plik'), subtitle=_('Wyłączone')); r.add_prefix(kafelek('network-workgroup-symbolic', 'niebieski')); g.add(r); g2 = self.grupa(s); g2.set_visible(False); wiersze = []; blok = [False]
        def zmiana(*_x):
            if blok[0]: return
            if not r.get_active(): self.koniec_sieci(); r.set_subtitle(_('Wyłączone')); g2.set_visible(False); return
            ad = N.adresy()
            if not ad: self.dymek(_('Ten komputer nie jest teraz w żadnej sieci')); blok[0] = True; r.set_active(False); blok[0] = False; return
            r.set_sensitive(False); r.set_subtitle(_('Włączam…'))
            def start():
                x = N.Serwer(p, lambda n: na_okno(lambda: licz.set_subtitle(str(n)) and False)); self.serwer = x
                if not x.otworz_zapore(): x.koniec(); self.serwer = None; raise OSError(_('Bez hasła zapora nie przepuści innych urządzeń.'))
                return x, [x.adres(a) for a in ad], N.kod_qr(x.adres(ad[0]))
            def gotowe(w):
                r.set_sensitive(True)
                if isinstance(w, Exception): self.dymek(str(w)); blok[0] = True; r.set_active(False); blok[0] = False; r.set_subtitle(_('Wyłączone')); return
                r.set_subtitle(_('W maszynie wirtualnej: ustaw kartę sieciową jako mostkowaną, inaczej inne urządzenia nie zobaczą tego komputera') if ad[0].startswith('10.0.2.') else _('Działa')); [g2.remove(q) for q in wiersze]; wiersze.clear(); wiersze.extend([self.w(g2, _('Adres'), a, self.kopiuj(a)) for a in w[1]])
                if w[2]:
                    t = Gdk.Texture.new_for_pixbuf(GdkPixbuf.Pixbuf.new_from_stream_at_scale(Gio.MemoryInputStream.new_from_bytes(GLib.Bytes.new(w[2])), 340, 340, True, None)); q = Gtk.Picture(paintable=t, can_shrink=True, width_request=170, height_request=170, halign=Gtk.Align.CENTER, margin_top=14, margin_bottom=6); v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL); v.append(q); v.append(Gtk.Label(label=_('Zeskanuj telefonem'), css_classes=['pod'], margin_bottom=14)); x = Gtk.ListBoxRow(child=v, activatable=False); g2.add(x); wiersze.append(x)
                nonlocal licz; licz = self.w(g2, _('Pobrano'), str(w[0].ile)); wiersze.append(licz); g2.set_visible(True)
            self.w_tle(start, gotowe)
        licz = Adw.ActionRow(); r.connect('notify::active', zmiana)
        g = self.grupa(s, _('Inne sposoby')); sky = os.path.join(GLib.get_home_dir(), 'Skyfold')
        def w(t, o, ik, f, jest=True):
            if jest: x = Adw.ActionRow(title=t, subtitle=o, activatable=True); x.add_prefix(kafelek(*ik)); x.add_suffix(Gtk.Image(icon_name='go-next-symbolic')); x.connect('activated', lambda _x: f()); g.add(x)
        if os.path.realpath(p).startswith(sky + '/'): w(_('Link z Skyfold'), _('Pobierze go każdy, kto ma link'), ('mail-send-symbolic', 'morski'), lambda: cicho(['mistos-skyfold', 'link', p]))
        elif os.path.isdir(sky) and p != sky and not sky.startswith(p + '/'): w(_('Skopiuj do Skyfold'), _('Będzie na wszystkich Twoich urządzeniach'), ('folder-download-symbolic', 'morski'), lambda: self.rob(lambda: do_sky(), None, _('Skopiowano do Skyfold')))
        def do_sky(): c = Z.wolna(os.path.join(sky, os.path.basename(p))); shutil.copytree(p, c, symlinks=True) if fol else shutil.copy2(p, c)
        w(_('Wyślij e-mailem'), _('Otwiera pocztę z tym plikiem'), ('mail-unread-symbolic', 'czerwony'), lambda: cicho(['xdg-email', '--attach', p]), not fol and bool(shutil.which('xdg-email')) and bool(Gio.AppInfo.get_default_for_uri_scheme('mailto')))
        w(_('Wyślij przez Bluetooth'), _('Na telefon albo komputer obok'), ('bluetooth-active-symbolic', 'niebieski'), lambda: cicho(['bluetooth-sendto', p]), not fol and bool(shutil.which('bluetooth-sendto')))
        w(_('Skopiuj folder') if fol else _('Skopiuj plik'), _('Potem wklej go w rozmowie albo w innym folderze'), ('edit-copy-symbolic', 'szary'), lambda: (self.get_clipboard().set_content(Gdk.ContentProvider.new_for_value(Gdk.FileList.new_from_list([Gio.File.new_for_path(p)]))), self.dymek(_('Skopiowano'))))
    def koniec_sieci(self):
        if getattr(self, 'serwer', None): self.serwer.koniec(); self.serwer = None
    # ---------------------------------------------------------------- uruchamianie i zgodnosc
    def uruchamianie(self, exe):
        p = self.p; s = self.strona('start', _('Zgodność') if exe else _('Uruchamianie')); o = Z.opcje(p); mozna = self.moj
        def zapisz(**k):
            o.update(k)
            try: Z.ustaw_opcje(p, o)
            except OSError as e: self.dymek(_('Ten dysk nie zapamięta opcji') if e.errno == 95 else str(e))
        def pole(g, t, k): r = Adw.EntryRow(title=t, text=o.get(k, ''), show_apply_button=True, editable=mozna); r.connect('apply', lambda _r: (zapisz(**{k: r.get_text().strip()}), self.dymek(_('Zapisano')))); g.add(r); return r
        def wyb(g, t, op, tab, k, po=None): ids = [i for i, _n in tab]; c = Adw.ComboRow(title=t, subtitle=op, model=Gtk.StringList.new([n for _i, n in tab]), selected=ids.index(o.get(k, '')) if o.get(k, '') in ids else 0, sensitive=mozna); c.connect('notify::selected', lambda *_x: zapisz(**{k: ids[c.get_selected()]}, **(po or {}))); g.add(c)
        def tn(g, t, op, k, jest=True):
            if jest: r = self.przel(g, t, op, bool(o.get(k)), lambda a: zapisz(**{k: a})); r.set_sensitive(mozna)
        if exe:
            g = self.grupa(s, _('Zgodność z Windows'), _('Pomaga starszym programom i grom. Działa od następnego uruchomienia.')); p.lower().endswith('.exe') and wyb(g, _('Udawaj wersję Windows'), _('Tylko dla tego programu'), Z.WINDOWSY, 'windows', {'bylo': True}); wyb(g, _('Osobny pulpit w oknie'), _('Dla starych gier, które zmieniają rozdzielczość ekranu'), Z.OKNA, 'okno')
            r = Adw.ActionRow(title=_('Ustawienia Wine'), subtitle=_('Grafika, dźwięk, biblioteki i dyski wszystkich programów Windows'), activatable=True); r.add_prefix(kafelek('applications-system-symbolic', 'szary')); r.add_suffix(Gtk.Image(icon_name='go-next-symbolic')); r.connect('activated', lambda _x: cicho(['wine', 'winecfg'])); g.add(r)
        g = self.grupa(s, _('Sposób uruchamiania'), _('Działa, gdy uruchamiasz plik z menu „Uruchom” albo stąd.')); pole(g, _('Argumenty'), 'argumenty'); k = pole(g, _('Uruchom w folderze'), 'katalog')
        def wybierz():
            d = Wybor(title=_('Wybierz folder'), initial_folder=Gio.File.new_for_path(os.path.dirname(p)))
            def koniec(d, r):
                try: f = d.select_folder_finish(r).get_path()
                except GLib.Error: return   # anulowano
                k.set_text(f); zapisz(katalog=f)
            d.select_folder(self, None, koniec)
        b = self.guzik(_('Wybierz folder'), wybierz, 'folder-open-symbolic'); b.set_valign(Gtk.Align.CENTER); b.set_sensitive(mozna); k.add_suffix(b); pole(g, _('Zmienne środowiska, np. JEZYK=pl'), 'srodowisko')
        g = self.grupa(s, _('Wydajność')); tn(g, _('Tryb wydajności'), _('Procesor i karta graficzna pracują na pełnej mocy (GameMode)'), 'gamemode', bool(shutil.which('gamemoderun', path=os.environ.get('PATH', '') + ':/usr/games'))); tn(g, _('Mocniejsza karta graficzna'), _('W laptopach z dwiema kartami'), 'karta'); tn(g, _('Licznik klatek na ekranie'), 'MangoHud', 'fps', bool(shutil.which('mangohud')))
        q = self.guzik(_('Uruchom z tymi opcjami'), lambda: cicho(['mistos-plik', 'uruchom', p])); q.add_css_class('pill'); q.add_css_class('suggested-action'); q.set_halign(Gtk.Align.CENTER); self.grupa(s).add(q)
