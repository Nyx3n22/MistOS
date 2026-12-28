"""Wlasciwosci dysku oraz podsumowanie wielu zaznaczonych plikow."""
import json, math, os, re, shutil, stat, subprocess
import cairo
from gi.repository import Adw, Gdk, Gio, GLib, Gtk
import plik_dane as D
import plik_zmiany as Z
from plik import cicho, dataczas, rozmiar, waga_folderu
from tlumaczenia import EN, _
from wspolne import blad, kafelek
POLOZENIE = _('Położenie') if EN is None else 'Location'

class Pierscien(Gtk.DrawingArea):
    """Zajete i wolne miejsce jak w oknie dysku w Windows, tylko jako pierscien."""
    def __init__(self, czesc):
        super().__init__(width_request=150, height_request=150, halign=Gtk.Align.CENTER, margin_top=10, margin_bottom=10); self.c = czesc; self.set_draw_func(self.rysuj)
    def rysuj(self, _x, c, w, h):
        r = self.get_color(); k = (.88, .28, .30) if self.c > .9 else (.93, .55, .22) if self.c > .75 else (.24, .52, .96); c.set_line_width(15); c.set_source_rgba(r.red, r.green, r.blue, .12); c.arc(w / 2, h / 2, 64, 0, 2 * math.pi); c.stroke(); c.set_line_cap(cairo.LINE_CAP_ROUND); c.set_source_rgb(*k); c.arc(w / 2, h / 2, 64, -math.pi / 2, -math.pi / 2 + 2 * math.pi * max(.004, self.c)); c.stroke()
        t = f'{self.c * 100:.0f}%'; c.select_font_face('Inter', cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD); c.set_font_size(30); e = c.text_extents(t); c.set_source_rgba(r.red, r.green, r.blue, r.alpha); c.move_to(w / 2 - e.width / 2 - e.x_bearing, h / 2 + 10); c.show_text(t)
def montowanie(p):
    """(urzadzenie, punkt montowania, system plikow, opcje) dysku, na ktorym lezy sciezka."""
    w = ('', '/', '', '')
    for l in open('/proc/self/mounts', encoding='utf-8', errors='replace'):
        z, m, f, o = l.split()[:4]; m = m.encode().decode('unicode_escape')
        if (os.path.realpath(p) + '/').startswith(m.rstrip('/') + '/') and len(m) >= len(w[1]): w = (z, m, f, o)
    return w
def dzien(t):
    """'Sun Dec 27 22:38:47 2026' z narzedzi ext4 na date w jezyku systemu."""
    m = re.match(r'\w{3} (\w{3})\s+(\d+) (\d+):(\d+):\d+ (\d{4})', t); M = ('Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'); return GLib.DateTime.new_local(int(m[5]), M.index(m[1]) + 1, int(m[2]), int(m[3]), int(m[4]), 0).format('%-d %B %Y') if m and m[1] in M else t
def sprzet(dev):
    """Fizyczny dysk pod partycja: model, numer, rodzaj i zlacze."""
    try: d = json.loads(subprocess.run(['lsblk', '-sJb', '-o', 'NAME,PATH,TYPE,MODEL,SERIAL,ROTA,TRAN,SIZE,LABEL,UUID,PARTTYPENAME,RO,DISC-MAX,FSTYPE', dev], capture_output=True, text=True).stdout)['blockdevices'][0]
    except (ValueError, KeyError, IndexError, OSError): return {}, {}, False
    a, szyfr = d, d.get('type') == 'crypt'
    while d.get('children'): d = d['children'][0]; szyfr = szyfr or d.get('type') == 'crypt'
    return a, d, szyfr

class DyskIWiele:
    # ---------------------------------------------------------------- dysk
    def dysk(self, sciezka):
        dev, m, fs, opc = montowanie(sciezka); s = self.strona('ogolne', _('Ogólne')); st = os.statvfs(m); calosc, wolne = st.f_blocks * st.f_frsize, st.f_bavail * st.f_frsize; zaj = (st.f_blocks - st.f_bfree) * st.f_frsize; a, d, szyfr = sprzet(dev); self.set_title(_('Właściwości dysku'))
        sys_ = m == '/'; naz = a.get('label') or (_('Dysk systemowy') if sys_ else os.path.basename(m)); self.glowka(s, Gio.ThemedIcon.new_from_names(['drive-harddisk-system' if sys_ else 'drive-removable-media' if d.get('tran') == 'usb' else 'drive-harddisk', 'drive-harddisk']), naz, _('Zajęte {} z {}').format(GLib.format_size(zaj), GLib.format_size(calosc)))
        g = self.grupa(s); v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL); v.append(Pierscien(zaj / calosc if calosc else 0)); g.add(Gtk.ListBoxRow(child=v, activatable=False, selectable=False)); self.w(g, _('Zajęte'), rozmiar(zaj)); self.w(g, _('Wolne'), rozmiar(wolne)); self.w(g, _('Pojemność'), rozmiar(calosc))
        g = self.grupa(s); self.w(g, _('System plików'), fs + (' · ' + _('tylko do odczytu') if 'ro' in opc.split(',') else '')); self.w(g, POLOZENIE, m, self.guzik(_('Pokaż w Plikach'), lambda: Gio.AppInfo.launch_default_for_uri(GLib.filename_to_uri(m), None), 'folder-open-symbolic')); self.w(g, _('Szyfrowanie'), _('Włączone: bez hasła nikt nie odczyta dysku') if szyfr else _('Wyłączone')); st.f_files and self.w(g, _('Liczba plików'), f'{st.f_files - st.f_ffree:,}'.replace(',', ' ') + ' · ' + _('najwięcej {}').format(f'{st.f_files:,}'.replace(',', ' ')))
        s = self.strona('narzedzia', _('Narzędzia')); g = self.grupa(s)
        def akcja(t, o, ik, n, f): r = Adw.ActionRow(title=t, subtitle=o); r.add_prefix(kafelek(*ik)); b = self.guzik(n, lambda: f(r, b)); b.set_valign(Gtk.Align.CENTER); r.add_suffix(b); g.add(r); return r
        akcja(_('Oczyszczanie dysku'), _('Kosz, stare pliki i pamięć podręczna'), ('user-trash-symbolic', 'zielony'), _('Otwórz'), lambda r, b: cicho(['mistos-ustawienia', 'system']))
        def trim(r, b):
            b.set_sensitive(False); r.set_subtitle(_('Pracuję…')); self.polecenie(['pkexec', '/usr/sbin/fstrim', '-v', m], lambda ok, t: (b.set_sensitive(True), r.set_subtitle(GLib.markup_escape_text(_('Gotowe: {}').format(re.sub(r'^.*?: ', '', t).split('(')[0].strip()) if ok else _('Ten dysk tego nie obsługuje')))))
        if d.get('disc-max') and str(d['disc-max']) not in ('0', '0B'): akcja(_('Optymalizacja'), _('Mówi dyskowi SSD, które miejsca są wolne. System robi to też sam co tydzień.'), ('power-profile-performance-symbolic', 'pomarancz'), _('Optymalizuj'), trim)
        def bledy(r, b):
            b.set_sensitive(False); r.set_subtitle(_('Pracuję…'))
            def koniec(ok, t):
                b.set_sensitive(True)
                if not ok: r.set_subtitle(GLib.markup_escape_text(t.splitlines()[-1] if t else _('Nie udało się sprawdzić'))); return
                n = re.search(r'FS Error count:\s+(\d+)', t); st_ = re.search(r'Filesystem state:\s+(.+)', t); k = re.search(r'Last checked:\s+(.+)', t); kd = k and dzien(k[1]); r.set_subtitle(GLib.markup_escape_text((_('Nie znaleziono błędów') if (not n or n[1] == '0') and (not st_ or st_[1].strip() == 'clean') else _('Dysk zapisał błędy: {}. Uruchom komputer ponownie, system naprawi je przy starcie.').format(n[1] if n else st_[1].strip())) + (f' · {_("pełne sprawdzenie")}: {kd}' if kd else '')))
            self.polecenie(['pkexec', '/usr/sbin/dumpe2fs', '-h', dev], koniec)
        if fs in ('ext2', 'ext3', 'ext4'): akcja(_('Sprawdzanie błędów'), _('Czyta stan dysku bez zmieniania czegokolwiek'), ('object-select-symbolic', 'niebieski'), _('Sprawdź'), bledy)
        if GLib.find_program_in_path('timeshift-launcher'): akcja(_('Kopie systemu'), _('Cofają nieudaną aktualizację'), ('document-open-recent-symbolic', 'fiolet'), _('Otwórz'), lambda r, b: cicho(['timeshift-launcher']))
        s = self.strona('sprzet', _('Sprzęt')); g = self.grupa(s); T = {'usb': 'USB', 'sata': 'SATA', 'nvme': 'NVMe', 'ata': 'ATA', 'mmc': _('karta pamięci')}
        for t, o in ((_('Model'), (d.get('model') or '').strip()), (_('Numer seryjny'), d.get('serial')), (_('Rodzaj'), (_('Dysk talerzowy (HDD)') if d.get('rota') else 'SSD') + (' · ' + T.get(d['tran'], d['tran']) if d.get('tran') else '')), (_('Pojemność całego dysku'), GLib.format_size(int(d['size'])) if d.get('size') else ''), (_('Urządzenie'), ' ← '.join(dict.fromkeys(x for x in (dev, d.get('path')) if x))), ('UUID', a.get('uuid')), (_('Rodzaj partycji'), a.get('parttypename'))):
            if o: self.w(g, t, o, self.kopiuj(str(o)) if t in ('UUID', _('Numer seryjny')) else None)
    # ---------------------------------------------------------------- wiele plikow
    def wiele(self, pliki):
        from wlasc_wiecej import styl_raz
        styl_raz(self.get_display()); s = self.strona('ogolne', _('Ogólne')); p = [os.path.abspath(x) for x in pliki if os.path.lexists(x)]; fo = [x for x in p if os.path.isdir(x)]; pl = [x for x in p if x not in fo]; moje = [x for x in p if os.lstat(x).st_uid == os.getuid() and not os.path.islink(x)]; self.set_title(_('Właściwości'))
        self.glowka(s, Gio.ThemedIcon.new_from_names(['edit-copy', 'folder-documents', 'text-x-generic']), _('Zaznaczone: {}').format(len(p)), _('Pliki: {} · Foldery: {}').format(len(pl), len(fo)))
        g = self.grupa(s); roz = self.w(g, _('Łączny rozmiar'), _('Liczę…')); kat = {os.path.dirname(x) for x in p}; self.w(g, POLOZENIE, next(iter(kat)) if len(kat) == 1 else _('Różne foldery')); typy = {}
        for x in p: t = _('Folder') if x in fo else Gio.content_type_get_description(Gio.content_type_guess(x, None)[0]); typy[t] = typy.get(t, 0) + 1
        self.w(g, _('Rodzaje'), ', '.join(f'{t} ({n})' for t, n in sorted(typy.items(), key=lambda i: -i[1])[:8])); c = sorted(os.lstat(x).st_mtime for x in p); self.w(g, _('Zmieniono'), dataczas(c[0]) if dataczas(c[0]) == dataczas(c[-1]) else f'{dataczas(c[0])} – {dataczas(c[-1])}')
        def licz():
            b = n = 0
            for x in p:
                if x in fo: w = waga_folderu(x, lambda: self.zamkniete) or (0, 0, 0); b += w[0]; n += w[1]
                else: b += os.lstat(x).st_size; n += 1
            return b, n
        self.w_tle(licz, lambda w: isinstance(w, tuple) and roz.set_subtitle(GLib.markup_escape_text(rozmiar(w[0]) + ' · ' + _('Pliki: {}').format(w[1]))))
        e = Adw.ExpanderRow(title=_('Lista'), subtitle=_('Każdy plik osobno')); g.add(e)
        for x in p[:200]: r = Adw.ActionRow(title=GLib.markup_escape_text(os.path.basename(x)), subtitle='' if x in fo else GLib.format_size(os.lstat(x).st_size), activatable=True); r.add_suffix(Gtk.Image(icon_name='go-next-symbolic')); r.connect('activated', lambda _r, x=x: cicho(['mistos-plik', 'wlasciwosci', x])); e.add_row(r)
        def dla(f, t):
            zle = 0
            for x in moje:
                try: f(x)
                except (OSError, GLib.Error): zle += 1
            self.dymek(t if not zle else t + ' · ' + _('pominięto: {}').format(zle))
        g = self.grupa(s, _('Ustaw dla wszystkich'), None if len(moje) == len(p) else _('Zmiany obejmą tylko Twoje pliki.')); r = Adw.ActionRow(title=_('Etykieta')); q = Gtk.Box(spacing=9, valign=Gtk.Align.CENTER); r.add_suffix(q); g.add(r)
        for i, n, _c in Z.KOLORY: b = Gtk.ToggleButton(active=all(i in Z.etykiety(x) for x in p), tooltip_text=n, css_classes=['kropka', 'k-' + i]); b.connect('toggled', lambda b, i=i: dla(lambda x: Z.ustaw_etykiety(x, [k for k in Z.etykiety(x) if k != i] + ([i] if b.get_active() else [])), _('Zapisano'))); q.append(b)
        r = Adw.ActionRow(title=_('Ocena')); q = Gtk.Box(valign=Gtk.Align.CENTER); oc = {Z.ocena(x) for x in p}; gw = []
        def rys(n): [(x.set_icon_name('starred-symbolic' if i < n else 'non-starred-symbolic'), x.add_css_class('pelna') if i < n else x.remove_css_class('pelna')) for i, x in enumerate(gw)]
        for i in range(5): x = self.guzik(_('Ocena {} z 5').format(i + 1), lambda i=i: (dla(lambda z: Z.ustaw_ocene(z, i + 1), _('Zapisano')), rys(i + 1)), 'non-starred-symbolic'); x.add_css_class('gwiazdka'); gw.append(x); q.append(x)
        rys(oc.pop() if len(oc) == 1 else 0); r.add_suffix(q); g.add(r)
        if pl and moje: self.przel(g, _('Tylko do odczytu'), _('Chroni przed przypadkową zmianą'), all(not os.stat(x).st_mode & 0o200 for x in pl if os.path.exists(x)), lambda a: dla(lambda x: x in fo or os.chmod(x, os.stat(x).st_mode & ~0o222 if a else os.stat(x).st_mode | 0o200), _('Zapisano')))
        def ukryj(a):
            for n, x in enumerate(p):
                b = os.path.basename(x); c = os.path.join(os.path.dirname(x), '.' + b if a and not b.startswith('.') else b if a else b.lstrip('.'))
                if c != x and x in moje and not os.path.lexists(c): os.rename(x, c); p[n] = c; moje[moje.index(x)] = c; x in fo and fo.__setitem__(fo.index(x), c); x in pl and pl.__setitem__(pl.index(x), c)
        moje and self.przel(g, _('Ukryty'), _('Nie widać go w Plikach ani na pulpicie'), all(os.path.basename(x).startswith('.') for x in p), ukryj)
