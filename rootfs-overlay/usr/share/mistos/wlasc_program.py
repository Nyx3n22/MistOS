"""Wlasciwosci programow, czesc druga: sposob uruchamiania, powiadomienia, aktualizacje i gry ze Steam."""
import json, os, re, shlex, shutil, subprocess
from gi.repository import Adw, Gio, GLib, Gtk
from plik import cicho, dataczas, waga_folderu
from tlumaczenia import _
from wspolne import kafelek, Wybor

G = 'Desktop Entry'; OKNO = (('', _('Zwykłe')), ('max', _('Na cały ekran')), ('min', _('Schowane na pasku')))
STEAM = tuple(os.path.expanduser(k) for k in ('~/.local/share/Steam', '~/.steam/steam', '~/.steam/debian-installation', '~/.var/app/com.valvesoftware.Steam/.local/share/Steam', '~/snap/steam/common/.local/share/Steam'))
def czytaj_vdf(t):
    """Format tekstowy Valve na zagniezdzone slowniki."""
    w = [{}]; k = None
    for a, b in re.findall(r'"((?:\\.|[^"\\])*)"|([{}])', t):
        if b == '{': n = {}; w[-1][k] = n; w.append(n); k = None
        elif b == '}': len(w) > 1 and w.pop(); k = None
        elif k is None: k = a
        else: w[-1][k] = a.replace('\\\\', '\\').replace('\\"', '"'); k = None
    return w[0]
def _plik(p):
    try: return czytaj_vdf(open(p, encoding='utf-8', errors='replace').read())
    except OSError: return {}
def gra_steam(id_):
    """Wszystko, co wiadomo o grze z plikow Steam; None, gdy nie jest zainstalowana."""
    for s in dict.fromkeys(os.path.realpath(x) for x in STEAM if os.path.isdir(x)):
        for b in dict.fromkeys([s] + [v.get('path', '') for v in (_plik(os.path.join(s, 'steamapps', 'libraryfolders.vdf')).get('libraryfolders') or {}).values() if isinstance(v, dict)]):
            m = os.path.join(b, 'steamapps', f'appmanifest_{id_}.acf'); a = _plik(m).get('AppState')
            if not a: continue
            pr = os.path.join(b, 'steamapps', 'compatdata', id_); w = {'nazwa': a.get('name', ''), 'folder': os.path.join(b, 'steamapps', 'common', a.get('installdir', '')), 'rozmiar': int(a.get('SizeOnDisk') or 0), 'zmiana': int(a.get('LastUpdated') or 0), 'grana': int(a.get('LastPlayed') or 0), 'budowa': a.get('buildid', ''), 'auto': a.get('AutoUpdateBehavior', '0'), 'tlo': a.get('AllowOtherDownloadsWhileRunning', '0'), 'beta': (a.get('UserConfig') or {}).get('BetaKey', ''), 'jezyk': (a.get('UserConfig') or {}).get('language', ''), 'dlc': len({d.get('dlcappid') for d in (a.get('InstalledDepots') or {}).values() if isinstance(d, dict)} - {None}), 'biblioteka': b, 'proton': '', 'zapisy': pr if os.path.isdir(pr) else '', 'opcje': '', 'minuty': 0}
            try: w['proton'] = open(os.path.join(pr, 'version')).read().strip()
            except OSError: pass   # gra dla Linuksa
            for u in os.listdir(os.path.join(s, 'userdata')) if os.path.isdir(os.path.join(s, 'userdata')) else []:
                k = _plik(os.path.join(s, 'userdata', u, 'config', 'localconfig.vdf'))
                for x in ('UserLocalConfigStore', 'Software', 'Valve', 'Steam', 'apps', id_): k = next((v for n, v in k.items() if n.lower() == x.lower()), {}) if isinstance(k, dict) else {}
                if isinstance(k, dict) and k: w['opcje'] = w['opcje'] or k.get('LaunchOptions', ''); w['minuty'] = max(w['minuty'], int(k.get('Playtime') or 0))
            return w
    return None

class ProgramWiecej:
    def start_programu(self):
        """Zakladka Uruchamianie: jak karta Skrot w Windows i opcje uruchamiania w Steam. Zmiany trafiaja do kopii skrotu uzytkownika."""
        s = self.strona('start', _('Uruchamianie')); a = self.a
        try: o = json.loads(a.get_string('X-MistOS-Start') or '{}')
        except ValueError: o = {}
        self.orig = a.get_string('X-MistOS-Exec') or a.get_string('Exec') or a.get_commandline() or ''
        def zapisz(**k):
            o.update(k)
            try: self.ustaw_start({x: v for x, v in o.items() if v}); self.dymek(_('Zapisano. Zadziała przy następnym uruchomieniu.'))
            except (OSError, GLib.Error) as e: self.dymek(str(e))
        def pole(g, t, k): r = Adw.EntryRow(title=t, text=o.get(k, ''), show_apply_button=True); r.connect('apply', lambda _r: zapisz(**{k: r.get_text().strip()})); g.add(r); return r
        g = self.grupa(s, _('Skrót')); self.w(g, _('Element docelowy'), self.orig, self.kopiuj(self.orig)); pole(g, _('Argumenty (opcje uruchamiania)'), 'argumenty'); k = pole(g, _('Rozpocznij w folderze'), 'katalog')
        def wybierz():
            d = Wybor(title=_('Wybierz folder'))
            def koniec(d, r):
                try: f = d.select_folder_finish(r).get_path()
                except GLib.Error: return   # anulowano
                k.set_text(f); zapisz(katalog=f)
            d.select_folder(self, None, koniec)
        b = self.guzik(_('Wybierz folder'), wybierz, 'folder-open-symbolic'); b.set_valign(Gtk.Align.CENTER); k.add_suffix(b); ids = [i for i, _n in OKNO]; c = Adw.ComboRow(title=_('Okno po uruchomieniu'), model=Gtk.StringList.new([n for _i, n in OKNO]), selected=ids.index(o.get('okno', '')) if o.get('okno', '') in ids else 0); c.connect('notify::selected', lambda *_x: zapisz(okno=ids[c.get_selected()])); g.add(c)
        op = Adw.EntryRow(title=_('Komentarz'), text=a.get_description() or '', show_apply_button=True); op.connect('apply', lambda _r: (self.zmien_program({'Comment': op.get_text().strip()}), self.dymek(_('Zapisano')))); g.add(op)
        g = self.grupa(s, _('Zaawansowane')); tn = lambda t, op, k, jest=True: jest and self.przel(g, t, op, bool(o.get(k)), lambda a: zapisz(**{k: a}))
        tn(_('Uruchom w Terminalu'), _('Pokazuje komunikaty programu, na przykład gdy się nie otwiera'), 'terminal'); tn(_('Mocniejsza karta graficzna'), _('W laptopach z dwiema kartami'), 'karta'); tn(_('Tryb wydajności'), _('Procesor i karta graficzna pracują na pełnej mocy (GameMode)'), 'gamemode', bool(shutil.which('gamemoderun', path=os.environ.get('PATH', '') + ':/usr/games'))); tn(_('Licznik klatek na ekranie'), 'MangoHud', 'fps', bool(shutil.which('mangohud'))); pole(g, _('Zmienne środowiska, np. JEZYK=pl'), 'srodowisko')
        if o: x = self.guzik(_('Przywróć domyślne'), lambda: (self.ustaw_start({}), GLib.timeout_add(700, lambda: self.zamkniete or self.odnow()))); x.add_css_class('pill'); x.set_halign(Gtk.Align.CENTER); self.grupa(s).add(x)
    def ustaw_start(self, o):
        """Sklada nowy wiersz Exec z oryginalnego: przedrostki, zmienne, polecenie i argumenty przed miejscem na plik (%u)."""
        e = self.orig; arg = o.get('argumenty', '').replace('%', '%%')
        if arg: m = re.search(r'\s%[a-zA-Z]', e); e = e[:m.start()] + ' ' + arg + e[m.start():] if m else e + ' ' + arg
        import plik_zmiany as Z
        zm = ' '.join(f'{k}={shlex.quote(v)}'.replace('%', '%%') for k, v in Z.srodowisko(o.get('srodowisko', '')).items()); prz = [*(['gamemoderun'] if o.get('gamemode') else []), *(['mangohud'] if o.get('fps') else []), *(['env ' + zm] if zm else [])]; e = ' '.join([*prz, e]); r = bool(o)
        self.zmien_program({'Exec': e, 'Path': o.get('katalog', '') or None, 'Terminal': bool(o.get('terminal')), 'PrefersNonDefaultGPU': bool(o.get('karta')), 'X-MistOS-Okno': o.get('okno', '') or None, 'X-MistOS-Start': json.dumps(o, ensure_ascii=False) if r else None, **({'DBusActivatable': False if r else None} if self.a.get_boolean('DBusActivatable') or self.a.get_string('X-MistOS-DBusActivatable') else {})}, odswiez=False)
    # ---------------------------------------------------------------- powiadomienia, aktualizacje, ukrywanie
    def zachowanie(self, d, fl):
        i = re.sub('-+', '-', re.sub(r'[^a-z0-9-]', '-', self.id_.removesuffix('.desktop').lower())); z = Gio.SettingsSchemaSource.get_default().lookup('org.gnome.desktop.notifications.application', True)
        if z:
            n = Gio.Settings.new_with_path('org.gnome.desktop.notifications.application', f'/org/gnome/desktop/notifications/application/{i}/')
            def powiadom(a):
                l = Gio.Settings.new('org.gnome.desktop.notifications'); t = l.get_strv('application-children'); n.set_string('application-id', self.id_); n.set_boolean('enable', a); i in t or l.set_strv('application-children', t + [i])
            self.przel(d, _('Powiadomienia'), '', n.get_boolean('enable'), powiadom)
        if fl:
            r = Adw.SwitchRow(title=_('Aktualizuj automatycznie'), subtitle=_('Wyłącz, żeby zostać przy tej wersji'), active=True, sensitive=False); d.add(r)
            def stan(w):
                if not isinstance(w, str): return
                r.set_active(fl not in w.split()); r.set_sensitive(True); r.connect('notify::active', lambda *_x: subprocess.run(['flatpak', 'mask', '--user', *(['--remove'] if r.get_active() else []), fl], capture_output=True))
            self.w_tle(lambda: subprocess.run(['flatpak', 'mask', '--user'], capture_output=True, text=True).stdout, stan)
        if self.plik_d and not self.p: self.przel(d, _('Ukryj w Starcie'), _('Wróci z Ustawienia > Personalizacja > Start'), self.a.get_nodisplay(), lambda a: self.zmien_program({'NoDisplay': a}, odswiez=False))
    # ---------------------------------------------------------------- gra ze Steam
    def steam(self, i):
        s = self.strona('steam', 'Steam'); idz = lambda c: Gio.AppInfo.launch_default_for_uri('steam://' + c, None); w = gra_steam(i)
        def akcja(g, t, o, ik, c): r = Adw.ActionRow(title=t, subtitle=o, activatable=True); r.add_prefix(kafelek(*ik)); r.add_suffix(Gtk.Image(icon_name='go-next-symbolic')); r.connect('activated', lambda _x: idz(c) if isinstance(c, str) else c()); g.add(r)
        if w:
            g = self.grupa(s, _('Pliki gry')); self.w(g, _('Folder instalacji'), w['folder'], self.guzik(_('Przeglądaj pliki'), lambda: Gio.AppInfo.launch_default_for_uri(GLib.filename_to_uri(w['folder']), None), 'folder-open-symbolic')); self.w(g, _('Rozmiar'), GLib.format_size(w['rozmiar'])); w['dlc'] and self.w(g, _('Zainstalowane dodatki (DLC)'), w['dlc'])
            if w['zapisy']: self.w(g, _('Dane i zapisy (Proton)'), w['zapisy'], self.guzik(_('Pokaż w Plikach'), lambda: Gio.AppInfo.launch_default_for_uri(GLib.filename_to_uri(w['zapisy']), None), 'folder-open-symbolic'))
            g = self.grupa(s, _('Gra')); w['minuty'] and self.w(g, _('Czas gry w Steam'), _('{} godz.').format(f'{w["minuty"] / 60:.1f}'.replace('.', ','))); w['grana'] and self.w(g, _('Ostatnio grana'), dataczas(w['grana'])); w['zmiana'] and self.w(g, _('Ostatnia aktualizacja'), dataczas(w['zmiana']) + (f' · {_("budowa")} {w["budowa"]}' if w['budowa'] else '')); self.w(g, _('Zgodność'), 'Proton ' + w['proton'] if w['proton'] else _('Wersja dla Linuksa')); self.w(g, _('Aktualizacje'), {'0': _('Zawsze aktualna'), '1': _('Dopiero przy uruchomieniu'), '2': _('Przed innymi grami')}.get(w['auto'], '–')); w['beta'] and self.w(g, _('Wersja beta'), w['beta']); w['jezyk'] and self.w(g, _('Język'), w['jezyk']); w['opcje'] and self.w(g, _('Opcje uruchamiania'), w['opcje'])
        else: g = self.grupa(s); g.add(Adw.ActionRow(title=_('Gra nie jest zainstalowana'), subtitle=_('Zainstalujesz ją w Steam')))
        g = self.grupa(s, _('Zrób w Steam')); akcja(g, _('Właściwości w Steam'), _('Zgodność, aktualizacje, bety, kontroler, DLC, Warsztat i prywatność'), ('applications-system-symbolic', 'szary'), f'gameproperties/{i}')
        if w: akcja(g, _('Sprawdź spójność plików'), _('Steam pobierze od nowa to, co uszkodzone'), ('object-select-symbolic', 'zielony'), f'validate/{i}'); akcja(g, _('Kopia zapasowa plików gry'), '', ('drive-harddisk-symbolic', 'niebieski'), f'backup/{i}')
        akcja(g, _('Osiągnięcia'), '', ('starred-symbolic', 'zolty'), f'url/SteamIDAchievementsPage/{i}'); akcja(g, _('Strona w sklepie'), '', ('emblem-shared-symbolic', 'morski'), f'store/{i}')
        if w: akcja(g, _('Odinstaluj'), _('Steam zapyta o potwierdzenie'), ('user-trash-symbolic', 'czerwony'), f'uninstall/{i}')
