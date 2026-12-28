#!/usr/bin/python3
"""Ustawienia MistOS: personalizacja | jezyk | przegladarki | sterowniki | powitanie"""
import os, re, shutil, subprocess, sys, threading, unicodedata
import gi
gi.require_version('Gtk', '4.0'); gi.require_version('Adw', '1')
from gi.repository import Adw, Gdk, Gio, GLib, Gtk
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ustawienia as U
from jezyki import JEZYKI
try: from indeks_ustawien import INDEKS
except ImportError: INDEKS = ()
import flatpaki
import ikony_flathub
import centrum_strony
import silnik_ai
import styl
import profil
from fale import FaleTlo
from tlumaczenia import _, EN
from wspolne import LEKKO, IkonaProgramu, Strona, lista, opisz, przelacznik, zapytaj_ai, blad, dociagnij_ikony, kafelek, na_okno, tekst, w_tle, Wybor

PO_POLSKU = EN is None

# ---------------------------------------------------------------- Przegladarki
PRZEGLADARKI = [
    ('org.mozilla.firefox', 'Firefox', ('Niezależna, dba o prywatność')), ('com.google.Chrome', 'Google Chrome', _('Najpopularniejsza, konto Google')),
    ('com.brave.Browser', 'Brave', _('Wbudowane blokowanie reklam')), ('com.microsoft.Edge', 'Microsoft Edge', _('Konto Microsoft')),
    ('com.opera.Opera', 'Opera', _('Panel boczny z komunikatorami')), ('com.vivaldi.Vivaldi', 'Vivaldi', _('Najwięcej ustawień')),
    ('org.chromium.Chromium', 'Chromium', _('Otwarta podstawa Chrome')), ('app.zen_browser.zen', 'Zen', _('Spokojny wygląd, karty z boku')),
]
class Przegladarki(Strona):
    def __init__(self):
        super().__init__(_('Przeglądarki'), _('Zainstaluj ulubioną i ustaw ją jako domyślną')); self.zakladka('glowna', '')
        g = Adw.PreferencesGroup(title=_('Wbudowana')); r = Adw.ActionRow(title='MistWeb', subtitle=_('Przeglądarka MistOS z blokowaniem reklam')); r.add_prefix(Gtk.Image(icon_name='mistos-web', pixel_size=38, margin_top=8, margin_bottom=8))
        r.add_suffix(self.domyslna('mistos-web')); o = Gtk.Button(label=_('Otwórz'), valign=Gtk.Align.CENTER); o.connect('clicked', lambda _x: subprocess.Popen(['mistos-web'], start_new_session=True)); r.add_suffix(o); g.add(r); self.s.add(g)
        g = Adw.PreferencesGroup(title=_('Do zainstalowania'), description=_('Pobierane z Flathub na Twoje konto, bez hasła administratora. Pierwsza instalacja trwa dłużej, bo pobiera też wspólne składniki.'))
        mam = self.zainstalowane(); self.ik = {}
        for p in PRZEGLADARKI: g.add(self.wiersz(p, p[0] in mam))
        dociagnij_ikony(self.ik)
        self.s.add(g)
    @staticmethod
    def zainstalowane(): return set(flatpaki.zainstalowane())
    def domyslna(self, ident):
        b = Gtk.Button(label=_('Ustaw jako domyślną'), valign=Gtk.Align.CENTER); b.add_css_class('flat')
        def klik(_x): w_tle([['xdg-settings', 'set', 'default-web-browser', ident + '.desktop']], lambda ok, l: self.dymki.add_toast(Adw.Toast(title=_('Ustawiono jako domyślną') if ok else _('Nie udało się zmienić domyślnej'))) and None)
        b.connect('clicked', klik); return b
    def wiersz(self, p, jest):
        ident, nazwa, opis = p
        r = Adw.ActionRow(title=nazwa, subtitle=_(opis)); self.ik[ident] = IkonaProgramu(Adw.Avatar(size=38, text=nazwa, show_initials=True), ident); r.add_prefix(self.ik[ident])
        kr = Adw.Spinner() if hasattr(Adw, 'Spinner') else Gtk.Spinner(spinning=True); kr.set_visible(False); kr.set_size_request(20, 20); kr.set_valign(Gtk.Align.CENTER)
        dom = self.domyslna(ident); b = Gtk.Button(valign=Gtk.Align.CENTER); r.jest = jest
        def stan():
            b.set_label(_('Usuń') if r.jest else _('Zainstaluj')); dom.set_visible(r.jest)
            (b.remove_css_class if r.jest else b.add_css_class)('suggested-action')
        def klik(_x):
            b.set_sensitive(False); kr.set_visible(True); cel = not r.jest
            def sluchacz(i, u, _bl):
                if i == ident and u is not None and cel: na_okno(r.set_subtitle, _('Instaluję…') + f' {int(u * 100)}%')
            def praca():
                flatpaki.sluchacze.append(sluchacz)
                try: (flatpaki.zainstaluj if cel else flatpaki.usun)(ident); log = None
                except Exception as e: log = str(e)
                flatpaki.sluchacze.remove(sluchacz); na_okno(koniec, log)
            def koniec(log):
                b.set_sensitive(True); kr.set_visible(False); r.set_subtitle(_(opis))
                if log is None: r.jest = cel; cel and ikony_flathub.skrot_na_pulpicie(ident); self.dymki.add_toast(Adw.Toast(title=f'{nazwa}: ' + (_('zainstalowano') if cel else _('usunięto'))))
                else: from sklep import wyjasnij; blad(self, nazwa + ': ' + _('nie udało się'), wyjasnij(log))
                stan()
            threading.Thread(target=praca, daemon=True).start()
        b.connect('clicked', klik); stan()
        for x in (kr, dom, b): r.add_suffix(x)
        return r

# ---------------------------------------------------------------- Jezyk
class Jezyk(Adw.NavigationPage):
    def __init__(self, naglowek=False):
        super().__init__(title=_('Język')); self.wybrany = None; self.start = naglowek
        self.szukaj = Gtk.SearchEntry(placeholder_text=_('Szukaj języka'), hexpand=True)
        lb = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE, valign=Gtk.Align.START); lb.add_css_class('boxed-list')
        obecny, pierwszy = self.obecny(), None
        for j in sorted(JEZYKI, key=lambda j: j[0] != obecny):   # obecny jezyk na gorze
            loc, flaga, wlasna, polska, _k, _m = j
            r = Adw.ActionRow(title=wlasna, subtitle=polska if PO_POLSKU else loc.replace('_', '-')); r.dane = f'{wlasna} {polska} {loc}'.casefold()
            f = Gtk.Label(label=flaga); f.add_css_class('flaga'); r.add_prefix(f)
            c = Gtk.CheckButton(valign=Gtk.Align.CENTER, active=loc == obecny)
            if pierwszy: c.set_group(pierwszy)
            else: pierwszy = c
            c.connect('toggled', lambda c, j=j: c.get_active() and self.ustaw(j)); r.add_suffix(c); r.set_activatable_widget(c); lb.append(r)
        lb.set_filter_func(lambda r: self.szukaj.get_text().strip().casefold() in r.dane); self.szukaj.connect('search-changed', lambda _w: lb.invalidate_filter())
        if naglowek:   # krok powitania: bez wlasnego paska i tytulu, samo szukanie i lista
            v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14); v.append(self.szukaj); v.append(Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER, vexpand=True, child=lb))
            self.pasek = Adw.Banner(); self.dymki = Adw.ToastOverlay(child=v); self.set_child(self.dymki); return
        v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14, margin_top=2, margin_bottom=24, margin_start=12, margin_end=12)
        g = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2); [g.append(x) for x in (Gtk.Label(label=_('Język'), xalign=0, css_classes=['strona-tytul']), Gtk.Label(label=_('Prawie 50 języków, także bez internetu'), xalign=0, css_classes=['strona-opis']))]; v.append(g)
        v.append(self.szukaj); v.append(lb)
        self.pasek = Adw.Banner(title=_('Zmiana zadziała po ponownym zalogowaniu'), button_label=_('Wyloguj'))
        self.pasek.connect('button-clicked', lambda _w: subprocess.Popen(['gnome-session-quit', '--logout']))
        self.dymki = Adw.ToastOverlay(child=Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER, child=Adw.Clamp(child=v, maximum_size=600)))
        w = Adw.ToolbarView(content=self.dymki); w.add_top_bar(Adw.HeaderBar(show_title=False)); w.add_top_bar(self.pasek); self.set_child(w)
    @staticmethod
    def obecny(): return (os.environ.get('LC_ALL') or os.environ.get('LC_MESSAGES') or os.environ.get('LANG') or 'pl_PL').split('.')[0]
    def ustaw(self, j):
        loc, _f, wlasna, _p, klaw, metoda = j; kod = loc + '.UTF-8'
        try:
            b = Gio.bus_get_sync(Gio.BusType.SYSTEM); A = 'org.freedesktop.Accounts'
            u = b.call_sync(A, '/org/freedesktop/Accounts', A, 'FindUserById', GLib.Variant('(x)', (os.getuid(),)), None, 0, -1, None).unpack()[0]
            b.call_sync(A, u, A + '.User', 'SetLanguage', GLib.Variant('(s)', (kod,)), None, 0, -1, None)
            try: b.call_sync(A, u, A + '.User', 'SetFormatsLocale', GLib.Variant('(s)', (kod,)), None, 0, -1, None)
            except GLib.Error: pass   # metoda istnieje tylko w wersji Ubuntu
        except GLib.Error as e: return blad(self, _(_('Nie udało się zmienić języka')), e.message)
        U.zapisz('org.gnome.system.locale', 'region', kod)
        zrodla = [('xkb', klaw)] + ([('ibus', metoda)] if metoda else []); K = 'org.gnome.desktop.input-sources'
        zrodla += [z for z in (U.czytaj(K, 'sources') or []) if tuple(z) not in zrodla]
        U.zapisz(K, 'sources', zrodla[:4]); self.wybrany = loc; self.pasek.set_revealed(not self.start)

# ---------------------------------------------------------------- Sterowniki
class Sterowniki(Strona):
    """Podsumowanie sprzetu; szczegoly i instalowanie sterownikow sa w Menedzerze urzadzen."""
    def __init__(self):
        super().__init__(_('Urządzenia i sterowniki'), _('Sprzęt w tym komputerze i jego sterowniki')); self.zakladka('glowna', ''); g = Adw.PreferencesGroup(); self.st = Adw.ActionRow(title=_('Sprawdzam sprzęt…')); self.zn = kafelek('computer-symbolic', 'szary'); self.st.add_prefix(self.zn); g.add(self.st)
        o = Gtk.Button(label=_('Menedżer urządzeń'), valign=Gtk.Align.CENTER, css_classes=['suggested-action']); o.connect('clicked', lambda _x: self.menedzer()); self.st.add_suffix(o); self.s.add(g); self.g = Adw.PreferencesGroup(title=_('Twój sprzęt'), visible=False); self.s.add(self.g)
        threading.Thread(target=self.licz, daemon=True).start()
    def menedzer(self, *a): subprocess.Popen(['mistos-urzadzenia', *a], start_new_session=True)
    def licz(self):
        import urzadzenia_dane as D
        try: w = list(D.spis())
        except (OSError, ValueError): w = []
        na_okno(self.pokaz, D, w)
    def pokaz(self, D, w):
        zle = [u for u in w if u.stan == 'brak']; nv = any('nvidia' in (u.opis + u.nazwa).casefold() for u in w if u.dzial == 'grafika') and not os.path.exists('/proc/driver/nvidia/version'); ok = not zle and not nv
        self.zn.set_from_icon_name('emblem-ok-symbolic' if ok else 'dialog-warning-symbolic'); self.zn.remove_css_class('bg-szary'); self.zn.add_css_class('bg-zielony' if ok else 'bg-pomarancz')
        self.st.set_title(_('Wszystko ma sterowniki') if ok else _('Karta NVIDIA czeka na sterownik producenta') if nv else _('Bez sterownika: {}').format(len(zle))); self.st.set_subtitle(_('Sterowniki AMD, Intel i większości sprzętu są już w systemie') if ok else _('Zainstalujesz go jednym przyciskiem w Menedżerze urządzeń') if nv else GLib.markup_escape_text(', '.join(u.nazwa for u in zle[:3])))
        for k, n, ik, kol in D.DZIALY:
            u = [x for x in w if x.dzial == k]
            if not u: continue
            r = Adw.ActionRow(title=_(n), subtitle=GLib.markup_escape_text(', '.join(dict.fromkeys(x.nazwa for x in u[:3])) + (f' +{len(u) - 3}' if len(u) > 3 else '')), subtitle_lines=1, activatable=True); r.add_prefix(kafelek(ik, kol)); r.add_suffix(Gtk.Image(icon_name='go-next-symbolic')); r.connect('activated', lambda _x, k=k: self.menedzer(k)); self.g.add(r)
        self.g.set_visible(bool(w))

# ---------------------------------------------------------------- Ochrona (ClamAV)
KWARANTANNA = os.path.join(GLib.get_user_data_dir(), 'mistos', 'kwarantanna')
BAZA = '/var/lib/clamav'
class Ochrona(Strona):
    """Skanowanie na zadanie silnikiem ClamAV; baze wirusow odswieza w tle usluga clamav-freshclam."""
    def __init__(self):
        super().__init__('MistShield', _('Ochrona przed wirusami, silnik ClamAV')); self.proces = None; self.wyniki = []; self.zakladka('skan', _('Skanowanie'), 'system-search-symbolic')
        g = Adw.PreferencesGroup(); self.stan = Adw.ActionRow(title=_('Gotowy do skanowania')); self.znak = kafelek('security-high-symbolic', 'zielony'); self.stan.add_prefix(self.znak)
        self.stop = Gtk.Button(label=_('Przerwij'), valign=Gtk.Align.CENTER, visible=False); self.stop.connect('clicked', lambda _x: self.proces and self.proces.terminate()); self.stan.add_suffix(self.stop); g.add(self.stan)
        self.baza = Adw.ActionRow(title=_('Baza wirusów')); self.baza.add_prefix(kafelek('software-update-available-symbolic', 'niebieski'))
        self.akt = Gtk.Button(label=_('Aktualizuj'), valign=Gtk.Align.CENTER); self.akt.connect('clicked', self.aktualizuj); self.baza.add_suffix(self.akt); g.add(self.baza); self.s.add(g)
        g = Adw.PreferencesGroup(title=_('Skanowanie')); self.przyciski = []
        pob = GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_DOWNLOAD); pul = GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_DESKTOP); dom = GLib.get_home_dir()
        for t, o, i, k, cele in ((_('Szybkie'), _('Pobrane pliki i pulpit'), 'media-seek-forward-symbolic', 'morski', [p for p in (pob, pul) if p and p != dom] or [dom]), (_('Pełne'), _('Wszystkie Twoje pliki, może potrwać długo'), 'user-home-symbolic', 'fiolet', [dom]), (_('Wybrany folder…'), _('Na przykład pendrive'), 'folder-symbolic', 'pomarancz', None)):
            r = Adw.ActionRow(title=t, subtitle=o, activatable=True); r.add_prefix(kafelek(i, k)); r.add_suffix(Gtk.Image(icon_name='go-next-symbolic'))
            r.connect('activated', lambda _x, c=cele: self.skanuj(c) if c else self.wybierz()); g.add(r); self.przyciski.append(r)
        self.s.add(g)
        self.gw = Adw.PreferencesGroup(title=_('Znalezione zagrożenia'), visible=False); self.s.add(self.gw); self.odswiez_baze()
        self.zakladka('kwarantanna', _('Kwarantanna'), 'user-trash-symbolic', self.kwarantanna); self.zakladka('zapora', _('Zapora sieciowa'), 'network-wired-symbolic', self.zapora)
    def kwarantanna(self, s):
        g = Adw.PreferencesGroup(title=_('Zablokowane pliki'), description=_('Nie da się ich uruchomić. Przywróć tylko plik, którego jesteś pewien.')); s.add(g); pliki = sorted(os.listdir(KWARANTANNA)) if os.path.isdir(KWARANTANNA) else []
        if not pliki: r = Adw.ActionRow(title=_('Pusto'), subtitle=_('Żaden plik nie jest zablokowany')); r.add_prefix(kafelek('object-select-symbolic', 'zielony')); g.add(r)
        for f in pliki:
            p = os.path.join(KWARANTANNA, f); n = re.sub(r'^\d+-', '', f.removesuffix('.zablokowany')); r = Adw.ActionRow(title=GLib.markup_escape_text(n), subtitle=GLib.format_size(os.path.getsize(p))); r.add_prefix(kafelek('dialog-warning-symbolic', 'czerwony')); a = Gtk.Button(label=_('Przywróć'), valign=Gtk.Align.CENTER); b = Gtk.Button(label=_('Usuń na zawsze'), valign=Gtk.Align.CENTER); b.add_css_class('destructive-action')
            def przywroc(_x, p=p, n=n, r=r): cel = os.path.join(GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_DOWNLOAD) or GLib.get_home_dir(), n); os.chmod(p, 0o600); shutil.move(p, cel if not os.path.exists(cel) else cel + '.przywrocony'); g.remove(r); self.dymek(_('Plik jest w folderze Pobrane'))
            def usun(_x, p=p, n=n, r=r):
                d = Adw.AlertDialog(heading=_('Usunąć {}?').format(n), body=_('Tego nie da się cofnąć.')); d.add_response('nie', _('Anuluj')); d.add_response('tak', _('Usuń')); d.set_response_appearance('tak', Adw.ResponseAppearance.DESTRUCTIVE); d.connect('response', lambda _d, o: o == 'tak' and (os.chmod(p, 0o600), os.remove(p), g.remove(r))); d.present(self)
            a.connect('clicked', przywroc); b.connect('clicked', usun); r.add_suffix(a); r.add_suffix(b); g.add(r)
    def zapora(self, s):
        def wl():
            try: return 'ENABLED=yes' in open('/etc/ufw/ufw.conf', encoding='utf-8').read()
            except OSError: return False
        g = Adw.PreferencesGroup(description=_('Zapora blokuje połączenia przychodzące z sieci. Przeglądarka, gry i komunikatory działają normalnie.')); s.add(g); r = przelacznik(_('Zapora sieciowa'), _('Przydatna w kawiarni, szkole i hotelu'), wl(), lambda a: zmien(a), ik=('security-high-symbolic', 'zielony')); g.add(r); r.set_sensitive(os.path.exists('/usr/sbin/ufw'))
        def zmien(a):
            if a == wl(): return
            r.set_sensitive(False); w_tle([['pkexec', '/usr/lib/mistos/ochrona-root', 'zapora-wlacz' if a else 'zapora-wylacz']], lambda ok, _l: (r.set_sensitive(True), r.set_active(wl()), self.dymek((_('Zapora włączona') if wl() else _('Zapora wyłączona')) if ok else _('Nie zmieniono'))) and None)
    def plik_bazy(self):
        try: return max((os.path.getmtime(os.path.join(BAZA, f)) for f in os.listdir(BAZA) if f.startswith(('main.', 'daily.'))), default=None)
        except OSError: return None
    def odswiez_baze(self):
        t = self.plik_bazy(); self.baza.set_subtitle(_('Aktualna z dnia') + ' ' + GLib.DateTime.new_from_unix_local(int(t)).format('%x %H:%M') if t else _('Jeszcze nie pobrana. Połącz się z internetem i wybierz Aktualizuj.'))
        for p in self.przyciski: p.set_sensitive(bool(t) and self.proces is None)
    def aktualizuj(self, _x):
        self.akt.set_sensitive(False); self.baza.set_subtitle(_('Pobieram bazę wirusów…'))
        def koniec(ok, log):
            self.akt.set_sensitive(True); self.odswiez_baze()
            if ok: self.dymki.add_toast(Adw.Toast(title=_('Baza jest aktualna')))
            else: blad(self, _('Nie udało się zaktualizować bazy'), log)
        w_tle([['pkexec', '/usr/sbin/mistos-antywirus-baza']], koniec)
    def wybierz(self):
        def gotowe(d, r):
            try: p = d.select_folder_finish(r).get_path()
            except GLib.Error: return   # zamknieto okno wyboru
            if p: self.skanuj([p])
        Wybor(title=_('Wybierz folder do sprawdzenia')).select_folder(self.get_root(), None, gotowe)
    def pokaz(self, tytul, opis, ikona, kolor, praca=False):
        self.stan.set_title(tytul); self.stan.set_subtitle(GLib.markup_escape_text(opis)); self.znak.set_from_icon_name(ikona); self.znak.set_css_classes(['kafelek', 'bg-' + kolor] + (['skanuje'] if praca else [])); self.stop.set_visible(praca)
    def skanuj(self, cele):
        for r in self.wyniki: self.gw.remove(r)
        self.wyniki = []; self.gw.set_visible(False); self.pokaz(_('Wczytuję bazę wirusów…'), ', '.join(cele), 'system-search-symbolic', 'niebieski', True)
        try: self.proces = subprocess.Popen(['clamscan', '-r', '--no-summary', '--stdout', '--exclude-dir=' + '^' + GLib.Regex.escape_string(KWARANTANNA, -1), '--'] + cele, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, errors='replace', env={**os.environ, 'LC_ALL': 'C.UTF-8'})
        except OSError as e: self.proces = None; return blad(self, _('Nie udało się uruchomić skanera'), str(e))
        self.odswiez_baze(); p = self.proces
        def czytaj():
            n, zle = 0, []
            for l in p.stdout:
                l = l.rstrip('\n')
                if l.endswith(' FOUND'): zle.append(l[:-6].rsplit(': ', 1))
                elif l.endswith((': OK', ': Empty file')): n += 1
                if n % 25 == 1: na_okno(self.pokaz, _('Skanuję…') + f' {n}', l.rsplit(': ', 1)[0][-70:], 'system-search-symbolic', 'niebieski', True)
            na_okno(self.koniec, p.wait(), n + len(zle), zle)
        threading.Thread(target=czytaj, daemon=True).start()
    def koniec(self, kod, n, zle):
        self.proces = None; self.odswiez_baze(); kod >= 0 and profil.dodaj('skany')
        if zle: self.pokaz(_('Znaleziono zagrożenia') + f': {len(zle)}', _('Przenieś je do kwarantanny, żeby nie dało się ich uruchomić.'), 'dialog-warning-symbolic', 'czerwony')
        elif kod == 0: self.pokaz(_('Nie znaleziono zagrożeń'), _('Sprawdzone pliki') + f': {n}', 'security-high-symbolic', 'zielony')
        elif kod < 0: self.pokaz(_('Skanowanie przerwane'), _('Sprawdzone pliki') + f': {n}', 'process-stop-symbolic', 'szary')
        else: self.pokaz(_('Skanowanie niepełne'), _('Części plików nie dało się odczytać. Sprawdzone pliki') + f': {n}', 'dialog-warning-symbolic', 'zolty')
        for plik, nazwa in (z for z in zle if len(z) == 2):
            r = Adw.ActionRow(title=GLib.markup_escape_text(os.path.basename(plik)), subtitle=GLib.markup_escape_text(f'{nazwa}\n{plik}')); r.add_prefix(kafelek('dialog-warning-symbolic', 'czerwony'))
            b = Gtk.Button(label=_('Do kwarantanny'), valign=Gtk.Align.CENTER); b.add_css_class('destructive-action'); b.connect('clicked', self.izoluj, r, plik); r.add_suffix(b); self.gw.add(r); self.wyniki.append(r)
        self.gw.set_visible(bool(self.wyniki))
    def izoluj(self, b, r, plik):
        try:
            os.makedirs(KWARANTANNA, mode=0o700, exist_ok=True); cel = os.path.join(KWARANTANNA, f'{GLib.get_real_time()}-{os.path.basename(plik)}.zablokowany')
            shutil.move(plik, cel); os.chmod(cel, 0o000)
        except OSError as e: return blad(self, _('Nie udało się przenieść pliku'), str(e))
        b.set_sensitive(False); b.set_label(_('Zablokowany')); r.add_css_class('dim-label')

# ---------------------------------------------------------------- MistUpdate
class Aktualizacje(Strona):
    """Aktualizacje MistOS (kanal wydawcy), Ubuntu i przegladarek z Flathub w jednym miejscu."""
    POMOCNIK = '/usr/sbin/mistos-aktualizuj'
    def __init__(self):
        super().__init__('MistUpdate', _('Nowe wersje MistOS, poprawki systemu i programów')); self.wiersze = []; self.flat = False; self.live = os.path.exists('/cdrom/casper'); self.zakladka('stan', _('Aktualizacje'))
        # stan i glowny przycisk
        g = Adw.PreferencesGroup(); b = Gtk.Box(spacing=18, css_classes=['karta-stanu']); self.znak = Gtk.Image(icon_name='emblem-synchronizing-symbolic', pixel_size=44, css_classes=['znak-stanu']); v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=3, hexpand=True, valign=Gtk.Align.CENTER)
        self.stan = Gtk.Label(xalign=0, wrap=True, css_classes=['title-3']); self.podpis = Gtk.Label(xalign=0, wrap=True, css_classes=['dim-label']); v.append(self.stan); v.append(self.podpis); self.b = Gtk.Button(valign=Gtk.Align.CENTER, css_classes=['suggested-action', 'pill']); self.b.connect('clicked', lambda _x: self.akcja())
        for x in (self.znak, v, self.b): b.append(x)
        g.add(b); self.pasek = Gtk.ProgressBar(margin_top=14, visible=False); g.add(self.pasek); self.s.add(g)
        self.gn = Adw.PreferencesGroup(title=_('Co nowego w MistOS'), visible=False); self.nowosci = Gtk.Label(xalign=0, wrap=True, selectable=True, margin_top=14, margin_bottom=14, margin_start=16, margin_end=16); self.gn.add(Adw.PreferencesRow(activatable=False, child=self.nowosci)); self.s.add(self.gn)
        self.gl = Adw.PreferencesGroup(title=_('Dostępne aktualizacje'), visible=False); self.s.add(self.gl)
        # wiecej opcji
        g = Adw.PreferencesGroup(title=_('Więcej opcji')); self.s.add(g); self.wcz = opisz(przelacznik(_('Dostawaj nowości od razu'), '', os.path.exists(self.WCZESNIEJ), lambda a: self.root(self.wcz, 'wczesniej-wlacz' if a else 'wczesniej-wylacz', lambda: os.path.exists(self.WCZESNIEJ), a), ik=('mistos-megafon-symbolic', 'niebieski')), _('Instaluj same wszystkie poprawki i ulepszenia, a nie tylko bezpieczeństwo')); g.add(self.wcz)
        self.wst = Adw.ActionRow(title=_('Wstrzymaj aktualizacje')); self.wst.add_prefix(kafelek('media-playback-pause-symbolic', 'zolty')); self.wstb = Gtk.MenuButton(valign=Gtk.Align.CENTER, popover=self.wybor_daty(), child=Adw.ButtonContent(icon_name='x-office-calendar-symbolic', label=_('Wybierz datę'))); self.wznow = Gtk.Button(label=_('Wznów'), valign=Gtk.Align.CENTER); self.wznow.connect('clicked', lambda _x: self.wstrzymaj(None)); self.wst.add_suffix(self.wstb); self.wst.add_suffix(self.wznow); g.add(self.wst); self.pokaz_wstrzymanie()
        g.add(self.podstrona('historia', _('Historia aktualizacji'), _('Co i kiedy zmieniło się w systemie'), ('document-open-recent-symbolic', 'morski'), self.historia))
        g.add(self.podstrona('opcje', _('Opcje zaawansowane'), _('Pora instalowania, powiadomienia, automatyczne poprawki'), ('emblem-system-symbolic', 'szary'), self.opcje))
        g = Adw.PreferencesGroup(title=_('Pomoc')); self.s.add(g); e = opisz(Adw.ExpanderRow(title=_('Coś nie działa po aktualizacji?')), _('Cofanie, naprawa i zwalnianie miejsca')); e.add_prefix(kafelek('dialog-question-symbolic', 'fiolet')); g.add(e)
        for w in self.pomoc(): e.add_row(w)
        g = Adw.PreferencesGroup(title=_('O systemie')); r = self.oswoim = opisz(Adw.ActionRow(title='MistOS ' + self.wersja()), _('Poprawki bezpieczeństwa instalują się też same w tle')); r.add_prefix(kafelek('emblem-system-symbolic', 'morski')); g.add(r); self.s.add(g)
        # na samym dole i zwiniete: przydaje sie tylko bez internetu, a przyjmuje wylacznie pliki podpisane przez MistOS
        g = Adw.PreferencesGroup(); e = Adw.ExpanderRow(title=_('Dodatkowe opcje aktualizacji')); g.add(e); self.s.add(g); w = Adw.ActionRow(title=_('Aktualizuj z pliku MistOS'), subtitle=_('Tylko oryginalny plik .mistos z naszym podpisem. Innych plików system nie przyjmie.')); c = Gtk.Button(label=_('Wybierz plik'), valign=Gtk.Align.CENTER, sensitive=not self.live); w.add_suffix(c); e.add_row(w)
        def wybrano(o, r):
            try: self.instaluj(o.open_finish(r).get_path())
            except GLib.Error: pass   # anulowano
        def wybierz(_x): f = Gtk.FileFilter(name=_('Aktualizacja MistOS')); f.add_suffix('mistos'); Wybor(title=_('Wybierz plik'), default_filter=f).open(self.get_root(), None, wybrano)
        c.connect('clicked', wybierz)
        if (d := self.wstrzymane()): self.pokaz(_('Aktualizacje wstrzymane'), _('Do {}. Możesz je wznowić w każdej chwili.').format(self.data(d)), 'media-playback-pause-symbolic', 'zolty', _('Sprawdź teraz'), self.sprawdz)
        else: self.sprawdz()
    # ------------------------------------------------ ustawienia trzymane w apt (zmienia je pomocnik po podaniu hasla)
    WCZESNIEJ, WSTRZYMANE, PORA = '/etc/apt/apt.conf.d/55mistos-wczesniej', '/etc/apt/apt.conf.d/56mistos-wstrzymane', '/etc/systemd/system/apt-daily-upgrade.timer.d/mistos.conf'
    @staticmethod
    def data(d): return d.format('%-d %B') or ''
    @classmethod
    def wstrzymane(cls):
        """Data, do ktorej aktualizacje czekaja, albo None."""
        try: m = re.search(r'do (\d{4})-(\d\d)-(\d\d)', open(cls.WSTRZYMANE, encoding='utf-8').read())
        except OSError: return None
        d = m and GLib.DateTime.new_local(int(m[1]), int(m[2]), int(m[3]), 23, 59, 0); return d if d and d.compare(GLib.DateTime.new_now_local()) > 0 else None
    def root(self, w, co, stan, chcialem):
        """Zmiana wymagajaca hasla; gdy ktos ja anuluje, przelacznik wraca na swoje miejsce."""
        if chcialem == stan(): return
        w_tle([['pkexec', '/usr/lib/mistos/ochrona-root', *co.split()]], lambda _ok, _l: w.set_active(stan()))
    def pokaz_wstrzymanie(self): d = self.wstrzymane(); self.wst.set_subtitle(_('Wstrzymane do {}').format(self.data(d)) if d else _('Wybierz, do kiedy mają poczekać')); self.wstb.set_visible(not d); self.wznow.set_visible(bool(d))
    def wstrzymaj(self, d):
        def po(ok, _l):
            self.pokaz_wstrzymanie()
            if ok and d: self.pokaz(_('Aktualizacje wstrzymane'), _('Do {}. Możesz je wznowić w każdej chwili.').format(self.data(d)), 'media-playback-pause-symbolic', 'zolty', _('Sprawdź teraz'), self.sprawdz)
            elif ok: self.sprawdz()
        w_tle([['pkexec', '/usr/lib/mistos/ochrona-root', 'wstrzymaj' if d else 'wznow'] + ([d.format('%Y-%m-%d')] if d else [])], po)
    def wybor_daty(self):
        p = Gtk.Popover(); v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2, width_request=230); dzis = GLib.DateTime.new_now_local()
        for n in range(1, 6):
            d = dzis.add_weeks(n); b = Gtk.Button(css_classes=['flat']); r = Gtk.Box(spacing=16); r.append(Gtk.Label(label=_('Na tydzień') if n == 1 else _('Na {} tygodnie').format(n) if n < 5 else _('Na {} tygodni').format(n), xalign=0, hexpand=True)); r.append(Gtk.Label(label=_('do {}').format(self.data(d)), css_classes=['dim-label'])); b.set_child(r); b.connect('clicked', lambda _x, d=d: (p.popdown(), self.wstrzymaj(d))); v.append(b)
        p.set_child(v); return p
    def pomoc(self):
        def w(t, o, ik, napis, f):
            r = Adw.ActionRow(title=t, subtitle=o); r.add_prefix(kafelek(*ik)); b = Gtk.Button(label=napis, valign=Gtk.Align.CENTER, sensitive=not self.live); b.connect('clicked', lambda _x: f(r, b)); r.add_suffix(b); return r
        def zrob(co, trwa, gotowe):
            def f(r, b): b.set_sensitive(False); r.set_subtitle(trwa); w_tle([['pkexec', '/usr/lib/mistos/mist-root', co]], lambda ok, l: (b.set_sensitive(True), r.set_subtitle(gotowe if ok else _('Nie udało się')), None if ok or not l else blad(self, _('Nie udało się'), l)) and None)
            return f
        if shutil.which('timeshift-launcher'): yield w(_('Cofnij aktualizację'), _('Przywraca system z kopii zrobionej wcześniej. Twoje pliki zostają.'), ('edit-undo-symbolic', 'pomarancz'), _('Kopie'), lambda _r, _b: subprocess.Popen(['timeshift-launcher'], start_new_session=True))
        yield w(_('Napraw przerwane instalacje'), _('Gdy aktualizacja zatrzymała się w połowie'), ('applications-utilities-symbolic', 'niebieski'), _('Napraw'), zrob('fix', _('Naprawiam…'), _('Naprawione')))
        yield w(_('Usuń pobrane paczki'), _('Zwalnia miejsce po starych aktualizacjach'), ('user-trash-symbolic', 'szary'), _('Usuń'), zrob('clean', _('Sprzątam…'), _('Usunięte')))
    def historia(self, s):
        import gzip; zap = []
        for f in ('/var/log/apt/history.log.1.gz', '/var/log/apt/history.log'):
            try: t = (gzip.open(f, 'rt', encoding='utf-8', errors='replace') if f.endswith('.gz') else open(f, encoding='utf-8', errors='replace')).read()
            except OSError: continue
            for b in t.split('\n\n'):
                d = re.search(r'^Start-Date: (\S+) +(\S+)', b, re.M); ile = {k: len(re.findall(r'\([^)]*\)', m[1])) for k in ('Install', 'Upgrade', 'Remove') if (m := re.search(rf'^{k}: (.*)$', b, re.M))}; naz = re.findall(r'(\S+?):\w+ \(', b)
                if d and ile: zap.append((d[1] + ' ' + d[2][:5], ile, naz))
        g = Adw.PreferencesGroup(title=_('Ostatnie zmiany w systemie')); s.add(g); NAZ = {'Install': _('zainstalowano'), 'Upgrade': _('zaktualizowano'), 'Remove': _('usunięto')}
        if not zap: g.add(Adw.ActionRow(title=_('Jeszcze nic się nie zmieniło')))
        for d, ile, naz in zap[::-1][:40]: r = Adw.ActionRow(title=', '.join(f'{NAZ[k]}: {n}' for k, n in ile.items()).capitalize(), subtitle=GLib.markup_escape_text(d + ' · ' + ', '.join(naz[:4]) + ('…' if len(naz) > 4 else ''))); r.add_prefix(kafelek('mistos' if 'mistos-system' in naz else 'package-x-generic-symbolic', 'szary')); g.add(r)
    def opcje(self, s):
        def wl():
            try: return '"0"' not in open('/etc/apt/apt.conf.d/53mistos-auto', encoding='utf-8').read()
            except OSError: return True
        g = Adw.PreferencesGroup(title=_('Automatycznie')); s.add(g); r = przelacznik(_('Poprawki bezpieczeństwa'), _('Instalują się same w tle, bez pytania'), wl(), lambda a: self.root(r, 'auto-wlacz' if a else 'auto-wylacz', wl, a), ik=('security-high-symbolic', 'zielony')); g.add(r)
        try: pora = int(re.search(r'OnCalendar=\*-\*-\* (\d+):', open(self.PORA, encoding='utf-8').read())[1])
        except (OSError, TypeError): pora = 6
        g.add(lista(_('Pora instalowania'), [(6, _('Rano, około 6')), (12, _('W południe')), (17, _('Po południu, około 17')), (22, _('Wieczorem, około 22'))], pora, lambda h: w_tle([['pkexec', '/usr/lib/mistos/ochrona-root', 'pora', str(h)]], lambda ok, _l: ok or self.dymek(_('Nie zmieniono'))), ik=('preferences-system-time-symbolic', 'niebieski')))
        bez = os.path.join(GLib.get_user_config_dir(), 'mistos', 'bez-powiadomien-o-aktualizacjach')
        def powiadom(a):
            os.makedirs(os.path.dirname(bez), exist_ok=True)
            if a and os.path.exists(bez): os.remove(bez)
            elif not a: open(bez, 'w').close()
        g = Adw.PreferencesGroup(title=_('Na tej stronie')); s.add(g); g.add(przelacznik(_('Powiadamiaj o nowych aktualizacjach'), _('Raz dziennie, gdy coś czeka'), not os.path.exists(bez), powiadom, ik=('preferences-system-notifications-symbolic', 'czerwony')))
        if U.ustawienie(U.PULPIT, 'opisy'): g.add(przelacznik(_('Opisy pod nazwami'), _('Szary tekst z wyjaśnieniem na listach w Ustawieniach'), U.czytaj(U.PULPIT, 'opisy'), lambda a: U.zapisz(U.PULPIT, 'opisy', a), ik=('format-justify-left-symbolic', 'niebieski')))
    @staticmethod
    def wersja():
        try: return open('/usr/share/mistos/wersja', encoding='utf-8').read().strip()
        except OSError: return ''
    def pokaz(self, t, o, ikona, kolor, przycisk=None, akcja=None, praca=False):
        self.stan.set_label(t); self.podpis.set_label(o); self.znak.set_from_icon_name(ikona); self.znak.set_css_classes(['znak-stanu', 'fg-' + kolor] + (['skanuje'] if praca else []))
        self.b.set_visible(bool(przycisk)); self.b.set_label(przycisk or ''); self.akcja = akcja; self.pasek.set_visible(praca)
    def puls(self):
        if not self.pasek.get_visible() or self.pasek.get_fraction() > 0: return False
        self.pasek.pulse(); return True
    def sprawdz(self):
        self.pokaz(_('Sprawdzam aktualizacje…'), _('Pytam serwery o nowe wersje'), 'emblem-synchronizing-symbolic', 'niebieski', praca=True); self.pasek.set_fraction(0); GLib.timeout_add(110, self.puls)
        def praca():
            try: siec = subprocess.run(['pkexec', self.POMOCNIK, 'sprawdz'], capture_output=True, text=True).returncode == 0
            except OSError: siec = False
            env = {**os.environ, 'LC_ALL': 'C'}
            lista = re.findall(r'^Inst (\S+)(?: \[([^\]]*)\])? \((\S+) ([^)]*)\)', subprocess.run(['apt-get', '-s', '-o', 'Debug::NoLocking=1', 'dist-upgrade'], capture_output=True, text=True, env=env).stdout, re.M)
            now = ''
            if any(p[0] == 'mistos-system' for p in lista):
                m = re.search(r'^Mistos-Nowosci: (.*)$', subprocess.run(['apt-cache', 'show', '--no-all-versions', 'mistos-system'], capture_output=True, text=True, env=env).stdout, re.M); now = m[1].replace('|', '\n') if m else ''
            try: flat = [l.split('\t') for l in subprocess.run(['flatpak', 'remote-ls', '--user', '--updates', '--app', '--columns=application,name,version'], capture_output=True, text=True, timeout=60).stdout.splitlines() if l.strip()]
            except (OSError, subprocess.TimeoutExpired): flat = []
            na_okno(self.wynik, siec, lista, flat, now)
        threading.Thread(target=praca, daemon=True).start()
    def wynik(self, siec, lista, flat, now):
        self.wyczysc(); n = len(lista) + len(flat)
        if not n and siec: self.pokaz(_('System jest aktualny'), _('Ostatnie sprawdzenie: przed chwilą'), 'object-select-symbolic', 'zielony', _('Sprawdź ponownie'), self.sprawdz)
        elif not n: self.pokaz(_('Nie udało się sprawdzić'), _('Sprawdź połączenie z internetem i spróbuj ponownie.'), 'network-offline-symbolic', 'szary', _('Spróbuj ponownie'), self.sprawdz)
        else: self.pokaz(_('Dostępne aktualizacje') + f': {n}', _('Najpierw zainstaluj MistOS na dysku') if self.live else _('Możesz dalej korzystać z komputera'), 'software-update-available-symbolic', 'pomarancz', None if self.live else _('Zainstaluj wszystko'), self.zaznaczone)
        self.flat = bool(flat); self.gn.set_visible(bool(now)); self.nowosci.set_label(now)
        grupa = lambda p: 0 if p[0] == 'mistos-system' else 1 if '-security' in p[3] else 2; bz = [p for p in lista if grupa(p) == 1]; sk = [p for p in lista if grupa(p) == 2]; ile_w = lambda k: _('Pozycje: {}').format(k)
        for p in lista:
            if grupa(p) == 0: self.pozycja('p', p[0], 'MistOS ' + p[2], _('Nowa wersja systemu'), Gtk.Image(icon_name='mistos', pixel_size=36))
        for f in flat: im = IkonaProgramu(kafelek('application-x-executable-symbolic', 'fiolet'), f[0], 34); self.pozycja('f', f[0], (f + [''])[1] or f[0], _('Program') + (f' · {f[2]}' if len(f) > 2 and f[2] else ''), im)
        for pl, n_, o, ik in ((bz, _('Poprawki bezpieczeństwa'), _('Najlepiej instalować od razu'), ('security-high-symbolic', 'zielony')), (sk, _('Składniki systemu'), _('Poprawki i ulepszenia Ubuntu'), ('package-x-generic-symbolic', 'niebieski'))):
            if not pl: continue
            e = Adw.ExpanderRow(title=n_, subtitle=f'{ile_w(len(pl))} · {o}'); c = Gtk.CheckButton(active=True, valign=Gtk.Align.CENTER, tooltip_text=_('Zaznacz albo odznacz wszystkie')); e.add_prefix(c); e.add_prefix(kafelek(*ik)); self.gl.add(e); self.wiersze.append(e); dzieci = []
            for p in pl: dzieci.append(self.pozycja('p', p[0], p[0], f'{p[1] or "–"} → {p[2]}', None, e))
            c.connect('toggled', lambda c, d=dzieci: [x.set_active(c.get_active()) for x in d])
        self.gl.set_visible(bool(self.wiersze)); self.policz()
    wybor = ()
    def wyczysc(self):
        for r in self.wiersze: self.gl.remove(r)
        self.wiersze = []; self.wybor = []
    def pozycja(self, rodz, ident, nazwa, opis, ikona, rodzic=None):
        """Jedna aktualizacja: mozna ja odznaczyc albo zainstalowac od razu, bez pozostalych."""
        r = Adw.ActionRow(title=GLib.markup_escape_text(nazwa), subtitle=GLib.markup_escape_text(opis)); ikona and r.add_prefix(ikona); c = Gtk.CheckButton(active=True, valign=Gtk.Align.CENTER); r.add_prefix(c); r.set_activatable_widget(c); b = Gtk.Button(label=_('Aktualizuj'), valign=Gtk.Align.CENTER, sensitive=not self.live, css_classes=['flat'] if rodzic else []); b.connect('clicked', lambda _x: self.instaluj(tylko=[(rodz, ident)])); r.add_suffix(b); c.connect('toggled', lambda _c: self.policz()); self.wybor.append((rodz, ident, c))
        if rodzic: rodzic.add_row(r)
        else: self.gl.add(r); self.wiersze.append(r)
        return c
    def policz(self):
        n = sum(c.get_active() for _r, _i, c in self.wybor); wsz = n == len(self.wybor)
        if self.wybor and not self.live: self.b.set_label(_('Zainstaluj wszystko') if wsz else _('Zainstaluj zaznaczone: {}').format(n)); self.b.set_sensitive(n > 0)
    def zaznaczone(self): w = [(r, i) for r, i, c in self.wybor if c.get_active()]; self.instaluj(tylko=None if len(w) == len(self.wybor) else w)
    def instaluj(self, plik=None, tylko=None):
        """plik: podpisany .mistos; tylko: [(rodzaj, nazwa)] zamiast wszystkiego."""
        paczki = [i for r, i in tylko or () if r == 'p']; flaty = [i for r, i in tylko or () if r == 'f']; self.gl.set_sensitive(False); self.b.set_sensitive(True); self.pokaz(_('Instaluję aktualizacje…'), _('Nie wyłączaj komputera'), 'folder-download-symbolic', 'niebieski', praca=True); self.pasek.set_fraction(0); GLib.timeout_add(110, self.puls)
        def postep(l):
            c = l.split(':', 3)
            if len(c) == 4 and c[0] in ('dlstatus', 'pmstatus'):
                try: u = float(c[2].replace(',', '.')) / 100
                except ValueError: return
                self.pasek.set_fraction(max(.01, u / 2 if c[0] == 'dlstatus' else .5 + u / 2)); self.podpis.set_label((_('Pobieram') if c[0] == 'dlstatus' else _('Instaluję')) + f' {int(u * 100)}%')
        def praca():
            log = []
            try:
                if tylko and not paczki: kod = 0; raise StopIteration   # same programy z Flathub: bez hasla
                p = subprocess.Popen(['pkexec', self.POMOCNIK] + (['plik', plik] if plik else ['instaluj', *paczki]), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors='replace')
                for l in p.stdout:
                    l = l.strip(); log.append(l) if not l.startswith(('dlstatus:', 'pmstatus:')) else na_okno(postep, l)
                kod = p.wait()
            except StopIteration: pass
            except OSError as e: kod, log = 1, [str(e)]
            if kod == 0 and not plik and (flaty if tylko else self.flat):
                na_okno(self.podpis.set_label, _('Aktualizuję programy…')); r = subprocess.run(['flatpak', 'update', '--user', '-y', '--noninteractive', *flaty], capture_output=True, text=True)
                if r.returncode and tylko: kod, log = 1, [(r.stderr or r.stdout).strip()]
            na_okno(koniec, kod, '\n'.join(log[-8:]))
        def koniec(kod, log):
            self.pasek.set_visible(False); self.gl.set_sensitive(True)
            if kod in (126, 127): return self.sprawdz()   # anulowano podanie hasla
            if kod: self.pokaz(_('Aktualizacja nie powiodła się'), _('Nic straconego, możesz spróbować ponownie.'), 'dialog-warning-symbolic', 'czerwony', _('Spróbuj ponownie'), lambda: self.instaluj(plik, tylko)); return blad(self, _('Aktualizacja nie powiodła się'), log)
            profil.dodaj('aktualizacje')
            self.wyczysc(); self.gl.set_visible(False); self.oswoim.set_title('MistOS ' + self.wersja())
            if tylko and not os.path.exists('/run/reboot-required'): self.dymek(_('Zainstalowano')); return self.sprawdz()   # reszta listy czeka dalej
            if os.path.exists('/run/reboot-required'): self.pokaz(_('Zainstalowano'), _('Uruchom komputer ponownie, żeby dokończyć'), 'system-reboot-symbolic', 'fiolet', _('Uruchom ponownie'), lambda: subprocess.Popen(['gnome-session-quit', '--reboot']))
            else: self.pokaz(_('Zainstalowano'), _('System jest aktualny'), 'object-select-symbolic', 'zielony', _('Sprawdź ponownie'), self.sprawdz)
        threading.Thread(target=praca, daemon=True).start()

# ---------------------------------------------------------------- Programy do wyboru
PROGRAMY = [  # (id Flathub, nazwa, opis, ikona symboliczna, kolor)
    ('org.mozilla.firefox', 'Firefox', 'Przeglądarka internetowa', 'web-browser-symbolic', 'pomarancz'), ('com.google.Chrome', 'Google Chrome', 'Przeglądarka internetowa', 'web-browser-symbolic', 'zolty'),
    ('com.discordapp.Discord', 'Discord', 'Rozmowy i serwery', 'user-available-symbolic', 'fiolet'), ('org.telegram.desktop', 'Telegram', 'Komunikator', 'mail-send-symbolic', 'niebieski'),
    ('com.spotify.Client', 'Spotify', 'Muzyka i podcasty', 'audio-x-generic-symbolic', 'zielony'), ('com.obsproject.Studio', 'OBS Studio', 'Nagrywanie i streaming', 'camera-video-symbolic', 'szary'),
    ('org.vinegarhq.Sober', 'Roblox (Sober)', 'Gry Roblox', 'applications-games-symbolic', 'czerwony'), ('org.prismlauncher.PrismLauncher', 'Prism Launcher', 'Minecraft', 'applications-games-symbolic', 'zielony'),
    ('com.heroicgameslauncher.hgl', 'Heroic', 'Gry z Epic, GOG i Amazon', 'applications-games-symbolic', 'niebieski'), ('net.lutris.Lutris', 'Lutris', 'Gry z wielu źródeł', 'applications-games-symbolic', 'pomarancz'),
    ('org.gimp.GIMP', 'GIMP', 'Obróbka zdjęć', 'applications-graphics-symbolic', 'szary'), ('org.inkscape.Inkscape', 'Inkscape', 'Grafika wektorowa', 'applications-graphics-symbolic', 'morski'),
    ('org.blender.Blender', 'Blender', 'Modelowanie i animacja 3D', 'applications-graphics-symbolic', 'pomarancz'), ('org.kde.kdenlive', 'Kdenlive', 'Montaż filmów', 'camera-video-symbolic', 'niebieski'),
    ('org.audacityteam.Audacity', 'Audacity', 'Nagrywanie i obróbka dźwięku', 'audio-input-microphone-symbolic', 'roz'), ('com.visualstudio.code', 'VS Code', 'Programowanie', 'utilities-terminal-symbolic', 'niebieski'),
]
class Programy(Gtk.Box):
    """Lista programow z Flathub do zaznaczenia i zainstalowania jednym przyciskiem; na gorze lokalny asystent MistAI."""
    def __init__(self):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=14); self.zajete = False; self.po = None; mam = Przegladarki.zainstalowane(); self.w = []; self.ik = {}
        g = Adw.PreferencesGroup(); self.ai = self.wiersz('mistai', 'MistAI', _('Asystent działający na Twoim komputerze, bez wysyłania rozmów do sieci') + f' · {silnik_ai.zalecany().rozmiar()}', None, None, silnik_ai.gotowy()); g.add(self.ai); self.append(g)
        g = Adw.PreferencesGroup()
        for p in PROGRAMY: g.add(self.wiersz(p[0], p[1], _(p[2]), p[3], p[4], p[0] in mam))
        self.append(g); dociagnij_ikony(self.ik)
    def wiersz(self, ident, nazwa, opis, ikona, kolor, jest):
        r = Adw.ActionRow(title=nazwa, subtitle=opis); r.ident, r.nazwa, r.jest = ident, nazwa, jest
        if ikona: self.ik[ident] = IkonaProgramu(kafelek(ikona, kolor), ident); r.add_prefix(self.ik[ident])
        else: r.add_prefix(Gtk.Image(icon_name='mistos-ai', pixel_size=40))
        r.kr = Adw.Spinner(visible=False, valign=Gtk.Align.CENTER); r.kr.set_size_request(20, 20); r.ok = Gtk.Image(icon_name='object-select-symbolic', visible=jest); r.ok.add_css_class('dobrze')
        r.c = Gtk.CheckButton(valign=Gtk.Align.CENTER, visible=not jest); r.c.connect('toggled', lambda _x: self.po and self.po())
        for x in (r.kr, r.ok, r.c): r.add_suffix(x)
        r.set_activatable_widget(r.c); self.w.append(r); return r
    def wybrane(self): return [r for r in self.w if r.c.get_active() and not r.jest]
    def instaluj(self, koniec=None):
        lista = self.wybrane()
        if self.zajete or not lista: return
        self.zajete = True
        for r in lista: r.c.set_visible(False); r.kr.set_visible(True)
        def stan(r, ok, opis=None):
            r.kr.set_visible(False); r.ok.set_visible(ok); r.jest = ok; r.c.set_visible(not ok)
            if ok and r.ident != 'mistai': r.set_subtitle(_('Zainstalowany'))
            if not ok: r.c.set_active(False); r.set_subtitle(GLib.markup_escape_text(_('Nie udało się pobrać. Sprawdź połączenie z internetem i spróbuj ponownie.') + (f' ({opis})' if opis else '')))
        def praca():
            udane = 0
            for r in lista:
                try:
                    if r.ident == 'mistai': silnik_ai.pobierz(lambda u, r=r: na_okno(r.set_subtitle, _('Pobieram model') + f' {int(u * 100)}%')); ok, op = True, None
                    else:
                        s = lambda i, u, _b, r=r: i == r.ident and u is not None and na_okno(r.set_subtitle, _('Instaluję…') + f' {int(u * 100)}%'); flatpaki.sluchacze.append(s)
                        try: flatpaki.zainstaluj(r.ident); ok, op = True, None
                        finally: flatpaki.sluchacze.remove(s)
                except Exception as e: ok, op = False, str(e)[:120]   # siec, brak miejsca, zla suma kontrolna: pokazujemy w wierszu
                udane += ok; na_okno(stan, r, ok, op)
                if ok and r.ident != 'mistai': ikony_flathub.skrot_na_pulpicie(r.ident)
                if ok and r.ident == 'mistai': na_okno(r.set_subtitle, _('Gotowy. Znajdziesz go na pasku i na liście programów.'))
            na_okno(gotowe, udane)
        def gotowe(udane):
            self.zajete = False
            if self.po: self.po()
            if koniec: koniec(udane, len(lista))
        threading.Thread(target=praca, daemon=True).start()

# ---------------------------------------------------------------- Ustawienia
# nazwy sa w centrum_strony; modul strony wczytuje sie dopiero, gdy ktos ja otworzy, wiec Ustawienia otwieraja sie szybciej
def _panel(k): return lambda: __import__('panele_wiecej').STRONY[k]()
WLASNE = {'konto': ('mistos-konto', lambda: __import__('konto').Konto()), 'skyfold': ('mistos-skyfold', lambda: __import__('konto').Skyfold()), 'personalizacja': ('mistos-personalizacja', lambda: __import__('personalizacja').Personalizacja()), 'jezyk': ('preferences-desktop-locale', lambda: Jezyk()), 'przegladarki': ('mistos-przegladarki', lambda: Przegladarki()), 'aktualizacje': ('mistos-aktualizacje', lambda: Aktualizacje()), 'ochrona': ('mistos-ochrona', lambda: Ochrona()), 'sterowniki': ('mistos-urzadzenia', lambda: Sterowniki())}
IKONY = {'siec': 'preferences-system-network', 'system': 'org.gnome.Settings', 'programy': 'mistos-sklep', 'wydajnosc': 'mistos-nakladka', 'programista': 'mistos-kod', 'prywatnosc': 'mistos-ochrona'}
STRONY = {k: (n, *(WLASNE[k] if k in WLASNE else (IKONY.get(k, 'mistos-' + k), _panel(k)))) for k, n in centrum_strony.STRONY.items()}
DZIALY = (('Konto', ('konto', 'skyfold', 'konta')), ('Wygląd', ('personalizacja', 'ekran', 'dzwiek', 'powiadomienia')), ('Połączenia', ('siec', 'bluetooth', 'usb', 'drukarki')), ('Programy', ('programy', 'przegladarki', 'aktualizacje', 'ai', 'programista')), ('Urządzenia', ('wydajnosc', 'mysz', 'klawiatura', 'zasilanie', 'sterowniki')), ('System', ('czas', 'jezyk', 'zrzuty', 'prywatnosc', 'ochrona', 'ulatwienia', 'system')))
def uprosc(t): return ''.join(c for c in unicodedata.normalize('NFD', t.casefold()) if not unicodedata.combining(c)).replace('ł', 'l')
class Ustawienia(Adw.ApplicationWindow):
    """Z lewej dzialy i wyszukiwarka wszystkich opcji, z prawej strona z zakladkami."""
    def __init__(self, app, strona='personalizacja'):
        super().__init__(application=app, title=_('Ustawienia'), width_request=360, height_request=420); styl.rozmiar_okna(self, 1060, 760); self.add_css_class('mist'); self.gotowe = {}
        self.lista = Gtk.ListBox(); self.lista.add_css_class('navigation-sidebar'); self.szukaj = Gtk.SearchEntry(placeholder_text=_('Szukaj w ustawieniach'), margin_start=12, margin_end=12, margin_bottom=8); dzial = {}
        for d, klucze in DZIALY:
            for k in klucze: dzial[k] = d; self.lista.append(self.wiersz(k, _(STRONY[k][0]), STRONY[k][1]))
        def naglowek(r, p):
            if p and dzial[p.klucz] == dzial[r.klucz]: r.set_header(None)
            else: l = Gtk.Label(label=_(dzial[r.klucz]), xalign=0); l.add_css_class('dzial-boczny'); r.set_header(l)
        self.lista.set_header_func(naglowek); self.lista.connect('row-activated', lambda _x, r: self.otworz(r.klucz)); self.wyn = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE); self.wyn.add_css_class('navigation-sidebar'); self.wyn.add_css_class('wynik-szukania'); self.wyn.connect('row-activated', lambda _x, r: self.idz(r.dokad))
        self.pudlo = Gtk.Stack(vhomogeneous=False); self.pudlo.add_named(self.lista, 'lista'); self.pudlo.add_named(self.wyn, 'wyn'); self.szukaj.connect('search-changed', lambda _x: self.wyniki()); self.szukaj.connect('activate', lambda _x: (r := self.wyn.get_row_at_index(0)) and hasattr(r, 'dokad') and self.idz(r.dokad))
        self.bez_konta = Gtk.Label(label=_('Bez konta ustawienia zostają tylko na tym komputerze.'), wrap=True, xalign=0, margin_start=16, margin_end=14, margin_bottom=10, css_classes=['caption', 'dim-label']); kto = self.kto = Gtk.Button(css_classes=['konto-boczne']); kto.connect('clicked', lambda _x: self.otworz('konto')); self.pokaz_kto()
        w = Adw.ToolbarView(content=Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER, child=self.pudlo)); w.add_top_bar(Adw.HeaderBar(show_title=False)); w.add_top_bar(kto); w.add_top_bar(self.bez_konta); w.add_top_bar(self.szukaj)
        self.podzial = Adw.NavigationSplitView(sidebar=Adw.NavigationPage(title=_('Ustawienia'), child=w), min_sidebar_width=244, max_sidebar_width=270); self.set_content(self.podzial)
        p = Adw.Breakpoint.new(Adw.BreakpointCondition.parse('max-width: 680sp')); p.add_setter(self.podzial, 'collapsed', True); self.add_breakpoint(p); self.szukaj.set_key_capture_widget(self); self.otworz(strona)
    def pokaz_kto(self):
        """Zdjecie i nazwa na gorze: MistAccount albo zaproszenie do zalogowania."""
        import sklep_profil as P; p = profil.aktywny(); b = Gtk.Box(spacing=11); b.append(P.awatar(p, 38) if p else Adw.Avatar(size=38, icon_name='avatar-default-symbolic', css_classes=['aw-szary'])); v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, valign=Gtk.Align.CENTER)
        for x, k in ((p['nick'] if p else _('Zaloguj się'), 'heading'), ('MistAccount' if p else _('Załóż MistAccount'), 'caption')): l = Gtk.Label(label=x, xalign=0, ellipsize=3); l.add_css_class(k); k == 'caption' and l.add_css_class('dim-label'); v.append(l)
        b.append(v); self.kto.set_child(b); self.bez_konta.set_visible(not p)
    def wiersz(self, klucz, nazwa, ikona):
        b = Gtk.Box(spacing=11); b.append(Gtk.Image(icon_name=ikona, pixel_size=24)); b.append(Gtk.Label(label=nazwa, xalign=0, hexpand=True, ellipsize=3)); r = Gtk.ListBoxRow(child=b); r.klucz, r.nazwa = klucz, nazwa; return r
    def wyniki(self):
        """Przeszukuje nazwy stron, zakladek i pojedynczych opcji."""
        q = uprosc(self.szukaj.get_text().strip()).split(); self.wyn.remove_all(); self.pudlo.set_visible_child_name('wyn' if q else 'lista')
        if not q: return
        poz = [((k, None), _(n), '') for k, (n, _i, _x) in STRONY.items()] + [((s, z), _(o), ' › '.join(x for x in (_(STRONY[s][0]), _(zn) if zn else '') if x)) for s, z, zn, o in INDEKS if s in STRONY]; tr = []
        for cel, n, gdzie in poz:
            nn, gg = uprosc(n), uprosc(gdzie)
            if all(x in nn or x in gg for x in q): tr.append((not nn.startswith(q[0]), not any(x in nn for x in q), gdzie.count('›') + bool(gdzie), n, gdzie, cel))
        widziane = set()
        for _a, _b, _c, n, gdzie, cel in sorted(tr, key=lambda x: x[:4]):
            if (n, gdzie) in widziane or len(widziane) >= 30: continue
            widziane.add((n, gdzie)); b = Gtk.Box(spacing=11, margin_top=5, margin_bottom=5); b.append(Gtk.Image(icon_name=STRONY[cel[0]][1], pixel_size=24)); v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL); a = Gtk.Label(label=n, xalign=0, ellipsize=3); v.append(a)
            if gdzie: c = Gtk.Label(label=gdzie, xalign=0, ellipsize=3); c.add_css_class('subtitle'); c.add_css_class('dim-label'); v.append(c)
            b.append(v); r = Gtk.ListBoxRow(child=b); r.dokad = cel; self.wyn.append(r)
        if not widziane:
            v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12, margin_top=26, margin_bottom=20); v.append(tekst(_('Nic nie znaleziono'), 'dim-label'))
            if silnik_ai.gotowy(): y = Gtk.Button(label=_('Zapytaj MistAI'), halign=Gtk.Align.CENTER); y.add_css_class('pill'); y.connect('clicked', lambda _x: zapytaj_ai(_('Gdzie w ustawieniach MistOS znajdę: {}?').format(self.szukaj.get_text()))); v.append(y)
            self.wyn.append(Gtk.ListBoxRow(child=v, activatable=False, selectable=False))
    def idz(self, cel): self.otworz(cel[0], cel[1])
    def widac(self, r):
        """Otwarta strona ma byc widoczna na liscie takze wtedy, gdy otworzyl ja skrot, a nie klikniecie."""
        w = r.get_ancestor(Gtk.Viewport)
        if w and r.is_selected(): w.scroll_to(r, None)
        return False
    def otworz(self, klucz, zakladka=None):
        klucz, _k, z = klucz.partition(':'); zakladka = zakladka or z or None
        if klucz not in self.gotowe: self.gotowe[klucz] = STRONY[klucz][2]()
        self.obecna = klucz; self.podzial.set_content(self.gotowe[klucz]); self.podzial.set_show_content(True); zakladka and hasattr(self.gotowe[klucz], 'zak') and self.gotowe[klucz].na_zakladke(zakladka); i = 0
        while r := self.lista.get_row_at_index(i):
            if r.klucz == klucz: self.lista.select_row(r); GLib.timeout_add(120, self.widac, r)
            i += 1

# ---------------------------------------------------------------- Powitanie
class Powitanie(Adw.ApplicationWindow):
    """Pierwsze uruchomienie: powitanie -> (jezyk) -> wyglad -> skroty, na tle ruchomego krajobrazu."""
    HEJ = ('Witaj', 'Hello', 'Привіт', 'Hallo', 'Bonjour', 'Ciao', 'Прывітанне', 'Привет', '你好', '您好', 'Hola', 'Olá', 'Ahoj', 'Živjo', 'Kia ora', 'こんにちは', 'Merhaba')
    def __init__(self, app):
        super().__init__(application=app, title=_('Witaj w MistOS')); styl.rozmiar_okna(self, 960, 720); self.add_css_class('mist'); self.add_css_class('scena')
        self.live = os.path.exists('/cdrom/casper'); self.znacznik = os.path.join(GLib.get_user_config_dir(), 'mistos'); os.makedirs(self.znacznik, exist_ok=True)
        try: wybrany = 'locale=' in open('/proc/cmdline', encoding='utf-8').read() or os.path.exists(os.path.join(self.znacznik, 'jezyk'))   # jezyk mogl zostac wybrany juz w menu startowym
        except OSError: wybrany = True
        self.stos = Gtk.Stack(transition_type=Gtk.StackTransitionType.NONE if LEKKO else Gtk.StackTransitionType.SLIDE_LEFT_RIGHT, transition_duration=420, vexpand=True)
        self.kroki = ([] if wybrany else [self.jezyk()]) + [self.wybor()] if self.live else [self.hej(), self.wyglad(), self.programy(), self.skroty()]
        for i, k in enumerate(self.kroki): self.stos.add_named(k, str(i))
        self.kropki = Gtk.Box(spacing=8, halign=Gtk.Align.CENTER)
        for _k in self.kroki: d = Gtk.Box(valign=Gtk.Align.CENTER); d.add_css_class('kropka'); self.kropki.append(d)
        self.wst = Gtk.Button(label=_('Wstecz')); self.wst.add_css_class('wstecz'); self.wst.connect('clicked', lambda _x: self.idz(self.nr - 1))
        self.dal = Gtk.Button(); self.dal.add_css_class('dalej'); self.dal.connect('clicked', self.dalej)
        dol = Gtk.CenterBox(start_widget=self.wst, center_widget=self.kropki, end_widget=self.dal, margin_start=34, margin_end=34, margin_bottom=26, margin_top=8)
        v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL); v.append(Adw.HeaderBar(show_title=False)); v.append(self.stos); v.append(dol)
        self.nr = 0; o = Gtk.Overlay(child=FaleTlo()); o.add_overlay(v); self.set_content(o); self.idz(0)
        if '--krok' in sys.argv: self.idz(int(sys.argv[sys.argv.index('--krok') + 1]))
    def zapamietaj(self, co): open(os.path.join(self.znacznik, co), 'w').close()
    def idz(self, nr):
        self.nr = max(0, min(nr, len(self.kroki) - 1)); self.stos.set_visible_child_name(str(self.nr)); self.wst.set_opacity(1 if self.nr else 0); self.wst.set_sensitive(self.nr > 0)
        self.opisz(); self.dal.set_visible(self.kroki[self.nr] is not getattr(self, 'krok_wyboru', None)); self.kropki.set_visible(len(self.kroki) > 1)
        d = self.kropki.get_first_child(); i = 0
        while d: (d.add_css_class if i == self.nr else d.remove_css_class)('tu'); d = d.get_next_sibling(); i += 1
    def opisz(self):
        ile = len(self.prog.wybrane()) if getattr(self, 'krok_programow', None) is self.kroki[self.nr] and not self.prog.zajete else 0
        self.dal.set_label(_('Zainstaluj wybrane') + f' ({ile})' if ile else _('Zaczynamy') if self.nr == 0 and not self.live else _('Gotowe') if self.nr == len(self.kroki) - 1 else _('Dalej'))
    def programy(self):
        v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16, margin_bottom=8); self.naglowek(v, _('Wybierz programy'), _('Zaznacz, co chcesz mieć. Instalacja trwa w tle, możesz iść dalej.'))
        self.prog = Programy(); self.prog.po = self.opisz; k = Gtk.Box(orientation=Gtk.Orientation.VERTICAL); k.add_css_class('szklo'); k.append(self.prog); v.append(k)
        self.krok_programow = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER, child=Adw.Clamp(child=v, maximum_size=680)); return self.krok_programow
    def zainstalowano(self, udane, razem):
        n = Gio.Notification.new(_('Programy gotowe') if udane == razem else _('Część programów się nie zainstalowała')); n.set_body(f'{udane}/{razem}'); self.get_application().send_notification('programy', n)
        if not self.get_visible(): self.get_application().quit()
    def do_close_request(self):
        if getattr(self, 'prog', None) and self.prog.zajete: self.set_visible(False); return True   # instalacja konczy sie w tle
        return False
    def dalej(self, _x):
        k = self.kroki[self.nr]
        if getattr(k, 'jezyki', None):
            self.zapamietaj('jezyk')
            if k.jezyki.wybrany and k.jezyki.wybrany != k.jezyki.obecny(): self.dal.set_sensitive(False); subprocess.Popen(['sudo', '-n', 'systemctl', 'restart', 'gdm']); return   # konto live: ponowne zalogowanie w nowym jezyku
        if k is getattr(self, 'krok_programow', None) and self.prog.wybrane() and not self.prog.zajete: self.prog.instaluj(self.zainstalowano); self.opisz(); return
        if self.nr == len(self.kroki) - 1: self.zapamietaj('powitanie'); self.close()
        else: self.idz(self.nr + 1)
    def wybor(self):
        """System uruchomiony z pendrive'a: instalacja albo wyprobowanie."""
        v = self.hej(96, _('Wypróbuj MistOS bez zmieniania czegokolwiek w komputerze albo od razu go zainstaluj.')); v.set_spacing(14); k = Gtk.Box(spacing=16, homogeneous=True, halign=Gtk.Align.CENTER, margin_top=16); v.append(k); self.krok_wyboru = v
        for ik, t, o, f in (('mistos-instalator', _('Zainstaluj MistOS'), _('Na całym dysku albo obok Windowsa'), self.instalator), ('mistos-ekran', _('Wypróbuj'), _('Bez instalowania. Po wyłączeniu nic nie zostaje'), None)):
            w = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=5, margin_top=18, margin_bottom=18, margin_start=18, margin_end=18); w.append(Gtk.Image(icon_name=ik, pixel_size=52, margin_bottom=7)); w.append(tekst(t, 'heading')); w.op = tekst(o, 'podpis-maly'); w.append(w.op)
            b = Gtk.Button(child=w, css_classes=['karta-wyboru'], width_request=250); b.connect('clicked', lambda _b, f=f, w=w: (self.zapamietaj('powitanie'), f(w.op) if f else self.close())); k.append(b)
        return v
    def instalator(self, op):
        """Z pendrive'a instalator wczytuje sie dluzej, wiec okno czeka na niego i mowi, co sie dzieje."""
        op.set_label(_('Otwieram instalator…')); self.krok_wyboru.set_sensitive(False); subprocess.Popen(['mistos-instalator'], start_new_session=True)
        zamknij = lambda: self.close() and False
        Gio.bus_watch_name(Gio.BusType.SESSION, 'pl.mistos.instalator', Gio.BusNameWatcherFlags.NONE, lambda *_x: GLib.timeout_add(2500, zamknij), None); GLib.timeout_add_seconds(90, zamknij)
    def hej(self, znak=124, opis=None):
        v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16, valign=Gtk.Align.CENTER, halign=Gtk.Align.CENTER)
        lo = Gtk.Image(icon_name='mistos', pixel_size=znak); lo.add_css_class('wskok'); v.append(lo)
        s = Gtk.Stack(transition_type=Gtk.StackTransitionType.NONE if LEKKO else Gtk.StackTransitionType.SLIDE_UP_DOWN, transition_duration=480, hhomogeneous=True)
        slowa = list(self.HEJ) if PO_POLSKU else ['Hello'] + [x for x in self.HEJ if x != 'Hello']
        for i, h in enumerate(slowa): l = Gtk.Label(label=h); l.add_css_class('hej'); s.add_named(l, str(i))
        self.ktore = 0
        def nastepne():
            if not self.get_mapped() and self.ktore: return False
            self.ktore = (self.ktore + 1) % len(slowa); s.set_visible_child_name(str(self.ktore)); return True
        GLib.timeout_add(2300, nastepne); v.append(s); v.append(tekst(opis or _('To jest MistOS. Ustawimy go po Twojemu w minutę.'), 'podpis')); return v
    def naglowek(self, v, t, o):
        for x, k in ((t, 'naglowek'), (o, 'podpis')): v.append(tekst(x, k))
    def jezyk(self):
        v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14, margin_bottom=6); self.naglowek(v, 'Choose your language', 'Wybierz język · Оберіть мову · Sprache wählen')
        j = Jezyk(naglowek=True); j.set_vexpand(True); j.add_css_class('szklo'); v.append(j); c = Adw.Clamp(child=v, maximum_size=600); c.jezyki = j; return c
    def wyglad(self):
        v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16, valign=Gtk.Align.CENTER); self.naglowek(v, _('Jak ma wyglądać Twój pulpit?'), _('Zmiany widać od razu. Wszystko zmienisz później w Ustawieniach.'))
        k = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=20); k.add_css_class('szklo'); k.append(__import__('personalizacja').karty_ukladow())
        g = Adw.PreferencesGroup(); g.add(przelacznik(_('Ciemny motyw'), '', U.ciemny(), lambda c: U.ustaw_wyglad(czy_ciemny=c), ik=('weather-clear-night-symbolic', 'fiolet'))); k.append(g); ko = __import__('personalizacja').kolory(); ko.set_halign(Gtk.Align.CENTER); k.append(ko); v.append(k)
        return Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER, child=Adw.Clamp(child=v, maximum_size=680))
    def skroty(self):
        v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16, valign=Gtk.Align.CENTER, margin_bottom=8); self.naglowek(v, _('Co dalej?'), _('Wybierz, od czego chcesz zacząć'))
        g = Adw.PreferencesGroup(); live = self.live
        for pozycja in (
            ('mistos-instalator', _('Zainstaluj MistOS na dysku'), _('Teraz system działa z nośnika i niczego nie zapisuje'), ['mistos-instalator']) if live else None,
            ('mistos-aktualizacje', _('Sprawdź aktualizacje'), 'MistUpdate', ['mistos-ustawienia', 'aktualizacje']) if not live else None,
            ('mistos-sklep', _('Otwórz MistStore'), _('Programy i gry jednym kliknięciem'), ['mistos-ustawienia', 'sklep']),
            ('mistos-web', _('Otwórz MistWeb'), _('Własna przeglądarka, bez reklam'), ['mistos-web']),
            ('mistos-ai', _('Zapytaj MistAI'), _('Prywatny asystent na Twoim komputerze'), ['mistos-ai']) if not live else None,
            ('steam', _('Uruchom Steam'), _('Za pierwszym razem pobierze klienta'), ['steam']),
            ('mistos-sterowniki', _('Sprawdź sterowniki'), _('Dla kart graficznych NVIDIA'), ['mistos-ustawienia', 'sterowniki']),
            ('timeshift', _('Ustaw kopie systemu'), _('Pozwalają cofnąć nieudaną aktualizację'), ['timeshift-launcher']) if shutil.which('timeshift-launcher') and not live else None,
            ('org.gnome.Settings', _('Otwórz Ustawienia'), _('Personalizacja, język i reszta systemu'), ['mistos-ustawienia']),
        ):
            if not pozycja: continue
            ikona, t, o, pol = pozycja; im = Gtk.Image(icon_name=ikona, pixel_size=38)
            if ikona == 'steam': im = IkonaProgramu(im, ikony_flathub.STEAM); dociagnij_ikony({ikony_flathub.STEAM: im}); ikony_flathub.ikona_steam()
            r = Adw.ActionRow(title=t, subtitle=o, activatable=True); r.add_prefix(im); r.add_suffix(Gtk.Image(icon_name='go-next-symbolic'))
            r.connect('activated', lambda _x, p=pol: (self.zapamietaj('powitanie'), subprocess.Popen(p, start_new_session=True))); g.add(r)
        k = Gtk.Box(orientation=Gtk.Orientation.VERTICAL); k.add_css_class('szklo'); k.append(g); v.append(k)
        return Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER, child=Adw.Clamp(child=v, maximum_size=620))

OKNA = {'powitanie': Powitanie, 'sklep': lambda a: __import__('sklep').Sklep(a, a.arg), 'plik': lambda a: __import__('sklep').OknoPliku(a, a.plik)}
def main():
    co = sys.argv[1] if len(sys.argv) > 1 else 'personalizacja'
    if co == 'asystent': os.execvp('mistos-ai', ['mistos-ai'] + sys.argv[2:])
    if co not in OKNA and co.partition(':')[0] not in STRONY: sys.exit('Uzycie: mistos-ustawienia ' + '|'.join(list(STRONY) + ['powitanie', 'sklep', 'plik SCIEZKA']))
    if '--raz' in sys.argv and os.path.exists(os.path.join(GLib.get_user_config_dir(), 'mistos', 'powitanie')): return
    osobno = co in ('powitanie', 'sklep', 'plik')
    app = Adw.Application(application_id='pl.mistos.' + (co if osobno else 'ustawienia'), flags=Gio.ApplicationFlags.HANDLES_COMMAND_LINE | (Gio.ApplicationFlags.NON_UNIQUE if co == 'plik' else 0)); app.plik = sys.argv[-1]; app.arg = sys.argv[2] if co == 'sklep' and len(sys.argv) > 2 else None
    def start(a, cl):
        styl.zaloz(a, __import__('sklep').STYL if co in ('sklep', 'plik') else '' if co == 'powitanie' else __import__('konto').STYL, 'ciemny' if co == 'powitanie' else 'system')
        okno = a.get_active_window(); arg = cl.get_arguments()[1:]; strona = arg[0] if arg else 'personalizacja'
        if okno is None: okno = OKNA[co](a) if osobno else Ustawienia(a, strona)
        elif isinstance(okno, Ustawienia) and strona.partition(':')[0] in STRONY: okno.otworz(strona)
        elif co == 'sklep' and len(arg) > 1: okno.otworz(arg[1])
        okno.present()
        return 0
    app.connect('command-line', start); sys.exit(app.run([sys.argv[0], co] + ([app.arg] if app.arg else [])))
if __name__ == '__main__': main()
