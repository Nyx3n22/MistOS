"""Strony ustawien systemu w tym samym oknie co Personalizacja: siec, Bluetooth, ekran, dzwiek, zasilanie i reszta."""
import json, os, platform, re, shutil, subprocess, threading
import gi
gi.require_version('Gtk', '4.0'); gi.require_version('Adw', '1')
from gi.repository import Adw, Gio, GLib, Gtk
import klawisze
import ustawienia as U
from tlumaczenia import _
from wspolne import Strona, blad, kafelek, lista, na_okno, przelacznik, suwak, w_tle

def gs(schemat, klucz): return U.czytaj(schemat, klucz)
def pisz(schemat, klucz): return lambda w: U.zapisz(schemat, klucz, w)
def tak_nie(tytul, podpis, schemat, klucz, ik, odwrotnie=False):
    """Przelacznik wprost na kluczu ustawien systemu."""
    return przelacznik(tytul, podpis, bool(gs(schemat, klucz)) != odwrotnie, lambda a: U.zapisz(schemat, klucz, a != odwrotnie), ik=ik)
def gnome(panel, *arg): subprocess.Popen(['gnome-control-center', panel, *arg], start_new_session=True)
def wiersz(tytul, opis='', ik=None, akcja=None, znak='go-next-symbolic'):
    r = Adw.ActionRow(title=GLib.markup_escape_text(tytul), subtitle=GLib.markup_escape_text(opis), activatable=bool(akcja))
    if ik: r.add_prefix(kafelek(*ik))
    if akcja: r.add_suffix(Gtk.Image(icon_name=znak)); r.connect('activated', lambda _x: akcja())
    return r
def wywolaj(magistrala, nazwa, sciezka, interfejs, metoda, arg=None, limit=4000):
    b = Gio.bus_get_sync(Gio.BusType.SYSTEM if magistrala == 'system' else Gio.BusType.SESSION, None)
    return b.call_sync(nazwa, sciezka, interfejs, metoda, arg, None, Gio.DBusCallFlags.NONE, limit, None).unpack()
def wynik(*p):
    try: return subprocess.run(p, capture_output=True, text=True, timeout=8, env={**os.environ, 'LC_ALL': 'C.UTF-8'}).stdout
    except (OSError, subprocess.TimeoutExpired): return ''

class Panel(Strona):
    """Wspolny szkielet stron systemu: tytul, zakladki i grupy; tytul pochodzi z TYTUL."""
    TYTUL = OPIS = ''; IKONA = 'org.gnome.Settings'
    def __init__(self): super().__init__(_(self.TYTUL), _(self.OPIS)); self.grupy = {}; self.buduj()
    def dolacz(self, g):
        if self.s is None: self.zakladka('glowna', _('Ogólne'))
        self.s.add(g)
    def grupa(self, tytul='', opis='', *wiersze):
        g = Adw.PreferencesGroup(title=tytul, description=opis or None)
        for w in wiersze:
            if w: g.add(w)
        self.dolacz(g); return g
    def podmien(self, klucz, tytul, wiersze, opis='', przycisk=None):
        """Grupa odswiezana w miejscu (listy sieci, urzadzen)."""
        g = self.grupy.get(klucz)
        if g is None: g = self.grupy[klucz] = Adw.PreferencesGroup(title=tytul); g.w = []; self.dolacz(g)
        for w in g.w: g.remove(w)
        g.w = wiersze; g.set_description(opis or None); g.set_visible(bool(wiersze) or bool(opis))
        if przycisk: g.set_header_suffix(przycisk)
        for w in wiersze: g.add(w)
        return g
    def info(self, t): self.dymki.add_toast(Adw.Toast(title=t))
    def zywy(self): return self.get_root() is not None
    def pozniej(self, f, potem):
        """f liczy sie w tle, a potem(wynik) w oknie. Usluga, ktora milczy, nie zatrzymuje wtedy Ustawien."""
        def praca():
            try: w = f()
            except (GLib.Error, OSError, ValueError): w = None
            na_okno(lambda: potem(w) and False)
        threading.Thread(target=praca, daemon=True).start()
    def co(self, ms, f):
        """Powtarzaj, dopoki strona jest widoczna w oknie."""
        def krok():
            if self.zywy() and self.get_mapped(): f()
            return True
        GLib.timeout_add(ms, krok)

# ---------------------------------------------------------------- Siec
class Siec(Panel):
    TYTUL, OPIS, IKONA = 'Sieć i Wi-Fi', 'Połączenie z internetem', 'preferences-system-network'
    def buduj(self):
        self.zakladka('siec', _('Połączenie'), 'network-wireless-symbolic')
        gi.require_version('NM', '1.0'); from gi.repository import NM
        self.NM = NM; self.podpis = None
        try: self.k = NM.Client.new(None)
        except GLib.Error as e: self.grupa(_('Usługa sieci nie odpowiada'), e.message); return
        self.wlacz = przelacznik('Wi-Fi', '', self.k.wireless_get_enabled(), lambda a: a == self.k.wireless_get_enabled() or self.k.dbus_set_property(NM.DBUS_PATH, NM.DBUS_INTERFACE, 'WirelessEnabled', GLib.Variant('b', a), -1, None, None), ik=('network-wireless-symbolic', 'niebieski'))
        self.stan = wiersz(_('Połączenie'), '', ('network-wired-symbolic', 'zielony')); self.grupa('', '', self.stan, self.wlacz)
        self.odswiez(); self.co(2500, self.odswiez)
        self.zakladka('wiecej', _('Zaawansowane'), 'network-vpn-symbolic'); self.adresy()
        self.grupa(_('Więcej'), '', wiersz(_('Sieć przewodowa, VPN i serwer proxy'), _('Zaawansowane, w osobnym oknie'), ('network-vpn-symbolic', 'fiolet'), lambda: gnome('network')), wiersz(_('Hotspot i ukryte sieci'), _('Zaawansowane, w osobnym oknie'), ('network-wireless-hotspot-symbolic', 'pomarancz'), lambda: gnome('wifi')))
    DNS = (('', 'Automatyczny'), ('1.1.1.1 1.0.0.1', 'Cloudflare (1.1.1.1)'), ('8.8.8.8 8.8.4.4', 'Google (8.8.8.8)'), ('9.9.9.9 149.112.112.112', 'Quad9 (9.9.9.9)'))
    def adresy(self):
        a = next((a for a in self.k.get_active_connections() if a.get_connection_type() in ('802-3-ethernet', '802-11-wireless')), None); c = a.get_ip4_config() if a else None
        if not c: return
        n = a.get_id(); ob = wynik('nmcli', '-g', 'ipv4.dns', 'connection', 'show', n).strip().replace(',', ' ').replace('\\', ''); d = next(iter(a.get_devices()), None)
        def dns(w): w_tle([['nmcli', 'connection', 'modify', n, 'ipv4.dns', w, 'ipv4.ignore-auto-dns', 'yes' if w else 'no'], ['nmcli', 'connection', 'up', n]], lambda ok, l: self.info(_('DNS zmieniony')) if ok else blad(self, _('Nie udało się'), l))
        self.grupa(_('Adresy'), '', wiersz(_('Adres IP'), next((x.get_address() for x in c.get_addresses()), '–'), ('network-wired-symbolic', 'niebieski')), wiersz(_('Brama'), c.get_gateway() or '–', ('go-up-symbolic', 'morski')), wiersz(_('Adres karty (MAC)'), (d.get_hw_address() if d else '') or '–', ('media-flash-symbolic', 'szary')), lista(_('Serwer DNS'), [(k, _(v)) for k, v in self.DNS] + ([(ob, ob)] if ob and ob not in dict(self.DNS) else []), ob, dns, ik=('network-server-symbolic', 'fiolet')))
    def odswiez(self):
        NM = self.NM; wifi = [d for d in self.k.get_devices() if d.get_device_type() == NM.DeviceType.WIFI]; self.wlacz.set_visible(bool(wifi))
        if self.wlacz.get_active() != self.k.wireless_get_enabled(): self.wlacz.set_active(self.k.wireless_get_enabled())
        akt = [a for a in self.k.get_active_connections() if a.get_connection_type() in ('802-3-ethernet', '802-11-wireless', 'gsm', 'vpn', 'wireguard')]; ip = lambda a: next((x.get_address() for x in (a.get_ip4_config().get_addresses() if a.get_ip4_config() else [])), '')
        self.stan.set_subtitle(GLib.markup_escape_text('\n'.join(f'{a.get_id()} · {ip(a) or "…"}' for a in akt) or _('Brak połączenia')))
        sieci = {}
        for d in wifi:
            ob = d.get_active_access_point(); ob = ob.get_bssid() if ob else None
            for p in d.get_access_points():
                if not p.get_ssid(): continue
                n = NM.utils_ssid_to_utf8(p.get_ssid().get_data()); moc = p.get_strength(); jest = p.get_bssid() == ob
                if n not in sieci or jest or (moc > sieci[n][0] and not sieci[n][3]): sieci[n] = (moc, p, d, jest)
        lista_ = sorted(sieci.items(), key=lambda x: (not x[1][3], -x[1][0]))[:30]; podpis = [(n, s[0] // 20, s[3]) for n, s in lista_]
        if podpis == self.podpis: return   # bez zmian: nie migamy lista
        self.podpis = podpis; znane = {c.get_id() for c in self.k.get_connections()}; w = []
        for n, (moc, p, d, jest) in lista_:
            chron = p.get_flags() & getattr(NM, '80211ApFlags').PRIVACY or p.get_rsn_flags() or p.get_wpa_flags(); poz = 'excellent' if moc > 75 else 'good' if moc > 50 else 'ok' if moc > 25 else 'weak'
            r = wiersz(n, _('Połączono') if jest else _('Zapisana') if n in znane else '', (f'network-wireless-signal-{poz}-symbolic', 'zielony' if jest else 'niebieski'), lambda n=n, p=p, d=d, j=jest: self.klik(n, p, d, j), 'channel-secure-symbolic' if chron else 'go-next-symbolic'); r.chron = bool(chron); w.append(r)
        self.podmien('wifi', _('Dostępne sieci'), w)
    def klik(self, n, p, d, jest):
        pol = next((c for c in self.k.get_connections() if c.get_id() == n), None)
        if jest or pol:
            m = Adw.AlertDialog(heading=n, body=_('Połączono') if jest else _('Ta sieć jest zapisana.')); m.add_response('nie', _('Anuluj')); m.add_response('zapomnij', _('Zapomnij')); m.set_response_appearance('zapomnij', Adw.ResponseAppearance.DESTRUCTIVE); m.add_response('ok', _('Rozłącz') if jest else _('Połącz')); m.set_response_appearance('ok', Adw.ResponseAppearance.SUGGESTED)
            def odp(_m, r):
                if r == 'zapomnij' and pol: pol.delete_async(None, lambda *_a: None)
                elif r == 'ok' and jest: d.disconnect_async(None, lambda *_a: None)
                elif r == 'ok': self.k.activate_connection_async(pol, d, p.get_path(), None, self.gotowe(n))
                self.podpis = None
            m.connect('response', odp); m.present(self); return
        if not (p.get_rsn_flags() or p.get_wpa_flags() or p.get_flags() & getattr(self.NM, '80211ApFlags').PRIVACY): self.polacz(n, p, d, None); return
        h = Adw.PasswordEntryRow(title=_('Hasło')); g = Adw.PreferencesGroup(); g.add(h); m = Adw.AlertDialog(heading=n, body=_('Podaj hasło do tej sieci.'), extra_child=g); m.add_response('nie', _('Anuluj')); m.add_response('ok', _('Połącz')); m.set_response_appearance('ok', Adw.ResponseAppearance.SUGGESTED); m.set_default_response('ok')
        m.connect('response', lambda _m, r: r == 'ok' and self.polacz(n, p, d, h.get_text())); m.present(self); h.grab_focus()
    def polacz(self, n, p, d, haslo):
        c = None
        if haslo is not None:
            c = self.NM.SimpleConnection.new(); s = self.NM.SettingWirelessSecurity.new(); K = getattr(self.NM, '80211ApSecurityFlags')
            s.props.key_mgmt = 'sae' if p.get_rsn_flags() & K.KEY_MGMT_SAE and not p.get_rsn_flags() & K.KEY_MGMT_PSK else 'wpa-psk'; s.props.psk = haslo; c.add_setting(s)
        self.k.add_and_activate_connection_async(c, d, p.get_path(), None, self.gotowe(n, True)); self.info(_('Łączę: {}').format(n)); self.podpis = None
    def gotowe(self, n, nowe=False):
        def f(k, r):
            try: (k.add_and_activate_connection_finish if nowe else k.activate_connection_finish)(r)
            except GLib.Error as e: blad(self, _('Nie udało się połączyć: {}').format(n), e.message)
        return f

# ---------------------------------------------------------------- Bluetooth
class Bluetooth(Panel):
    TYTUL, OPIS, IKONA = 'Bluetooth', 'Słuchawki, pady, telefony', 'mistos-bluetooth'
    RF = ('sesja', 'org.gnome.SettingsDaemon.Rfkill', '/org/gnome/SettingsDaemon/Rfkill', 'org.freedesktop.DBus.Properties')
    def buduj(self):
        self.wl = przelacznik('Bluetooth', '', False, self.wlacz, ik=('bluetooth-active-symbolic', 'niebieski')); self.grupa('', '', self.wl); self.podpis = None
        self.odswiez(); self.co(3000, self.odswiez)
        self.grupa('', '', wiersz(_('Dodaj urządzenie'), _('Parowanie otworzy się w osobnym oknie'), ('list-add-symbolic', 'zielony'), lambda: gnome('bluetooth')))
    def wlacz(self, a):
        self.pozniej(lambda: wywolaj(*self.RF, 'Set', GLib.Variant('(ssv)', (self.RF[1], 'BluetoothAirplaneMode', GLib.Variant('b', not a)))), lambda _w: None)
    pyta = False
    @staticmethod
    def pobierz():
        # bez nadajnika usluga bluetooth nie wstaje, a pytanie do niej czekaloby na odpowiedz do konca limitu
        if not os.path.isdir('/sys/class/bluetooth') or not os.listdir('/sys/class/bluetooth'): return {}
        return wywolaj('system', 'org.bluez', '/', 'org.freedesktop.DBus.ObjectManager', 'GetManagedObjects')[0]
    def odswiez(self):
        if self.pyta: return
        self.pyta = True; self.pozniej(self.pobierz, self.pokaz)
    def pokaz(self, ob):
        self.pyta = False; ob = ob or {}
        ad = [o['org.bluez.Adapter1'] for o in ob.values() if 'org.bluez.Adapter1' in o]; self.wl.set_sensitive(bool(ad)); self.wl.set_subtitle('' if ad else _('Ten komputer nie ma Bluetooth')); wl = any(a.get('Powered') for a in ad)
        if ad and self.wl.get_active() != wl: self.wl.set_active(wl)
        ur = [(s, o['org.bluez.Device1'], o.get('org.bluez.Battery1', {})) for s, o in ob.items() if 'org.bluez.Device1' in o and o['org.bluez.Device1'].get('Paired')]; podpis = [(s, u.get('Connected'), b.get('Percentage')) for s, u, b in ur]
        if podpis == self.podpis: return
        self.podpis = podpis; w = []
        for s, u, b in ur:
            pol = u.get('Connected'); bat = f' · {b["Percentage"]}%' if 'Percentage' in b else ''; r = wiersz(u.get('Alias') or '?', (_('Połączono') if pol else _('Rozłączono')) + bat, ((u.get('Icon') or 'bluetooth') + '-symbolic', 'niebieski' if pol else 'szary'))
            g = Gtk.Button(label=_('Rozłącz') if pol else _('Połącz'), valign=Gtk.Align.CENTER); g.connect('clicked', lambda g, s=s, p=pol: (g.set_sensitive(False), self.akcja(s, 'Disconnect' if p else 'Connect'))); us = Gtk.Button(icon_name='user-trash-symbolic', tooltip_text=_('Usuń'), valign=Gtk.Align.CENTER); us.add_css_class('flat'); us.connect('clicked', lambda _x, s=s: self.usun(s)); r.add_suffix(us); r.add_suffix(g); w.append(r)
        self.podmien('ur', _('Twoje urządzenia'), w)
    def akcja(self, s, m):
        def praca():
            try: wywolaj('system', 'org.bluez', s, 'org.bluez.Device1', m, limit=25000); e = None
            except GLib.Error as x: e = x.message
            na_okno(lambda: (setattr(self, 'podpis', None), self.odswiez(), e and blad(self, _('Nie udało się'), e)) and False)
        threading.Thread(target=praca, daemon=True).start()
    def usun(self, s):
        def praca():
            try: wywolaj('system', 'org.bluez', s.rsplit('/', 1)[0], 'org.bluez.Adapter1', 'RemoveDevice', GLib.Variant('(o)', (s,)))
            except GLib.Error as e: return e.message
        self.pozniej(praca, lambda e: (e and blad(self, _('Nie udało się'), e), self.odswiez()))

# ---------------------------------------------------------------- Ekran
class Ekran(Panel):
    TYTUL, OPIS, IKONA = 'Ekran', 'Rozdzielczość, skala i nocne światło', 'mistos-ekran'
    D = ('sesja', 'org.gnome.Mutter.DisplayConfig', '/org/gnome/Mutter/DisplayConfig', 'org.gnome.Mutter.DisplayConfig'); OBROT = ((0, 'Zwykły'), (1, 'W prawo'), (2, 'Do góry nogami'), (3, 'W lewo'))
    def buduj(self):
        self.zakladka('ekran', _('Ekran'), 'video-display-symbolic'); self.box = None; self.wczytaj(); N = 'org.gnome.settings-daemon.plugins.color'
        self.zakladka('kolory', _('Nocne światło'), 'night-light-symbolic')
        self.grupa(_('Kolory'), '', tak_nie(_('Nocne światło'), _('Cieplejsze kolory wieczorem, mniej męczy oczy'), N, 'night-light-enabled', ('night-light-symbolic', 'pomarancz')),
            suwak(_('Ciepło kolorów'), '', 1700, 4700, 100, 6400 - (gs(N, 'night-light-temperature') or 2700), lambda v: U.zapisz(N, 'night-light-temperature', int(6400 - v)), format=lambda v: f'{int((v - 1700) / 30)}%', ik=('display-brightness-symbolic', 'czerwony')))
        self.zakladka('wygaszanie', _('Wygaszanie'), 'weather-clear-night-symbolic')
        S = 'org.gnome.desktop.session'; self.grupa(_('Wygaszanie'), '', lista(_('Wygaś ekran po'), [(60, '1 min'), (120, '2 min'), (300, '5 min'), (600, '10 min'), (900, '15 min'), (1800, '30 min'), (0, _('Nigdy'))], gs(S, 'idle-delay'), pisz(S, 'idle-delay'), ik=('video-display-symbolic', 'szary')))
    def wczytaj(self):
        try: self.nr, self.mon, self.log, _p = wywolaj(*self.D, 'GetCurrentState')
        except GLib.Error as e: self.podmien('ekran', _('Ekran'), [], e.message); return
        w = []
        for m in self.mon:
            (zl, prod, model, _sn), tryby, wl = m; obecny = next((t for t in tryby if t[6].get('is-current')), None); lg = next((l for l in self.log if any(x[0] == zl for x in l[5])), None)
            nazwa = wl.get('display-name') or f'{prod} {model}'
            if not lg or not obecny: w.append(wiersz(nazwa, _('Wyłączony'), ('video-display-symbolic', 'szary'))); continue
            roz = {}
            for t in sorted(tryby, key=lambda t: (-t[1] * t[2], -t[3])): roz.setdefault((t[1], t[2]), []).append(t)
            w.append(lista(f'{nazwa}: ' + _('rozdzielczość'), [(r, f'{r[0]} × {r[1]}') for r in roz], (obecny[1], obecny[2]), lambda r, zl=zl, roz=roz: self.zmien(zl, tryb=roz[r][0]), ik=('video-display-symbolic', 'fiolet')))
            od = roz[(obecny[1], obecny[2])]
            if len(od) > 1: w.append(lista(_('Odświeżanie'), [(t[0], f'{t[3]:.0f} Hz') for t in od], obecny[0], lambda i, zl=zl, od=od: self.zmien(zl, tryb=next(t for t in od if t[0] == i)), ik=('view-refresh-symbolic', 'zielony')))
            sk = obecny[5]; ob = min(sk, key=lambda s: abs(s - lg[2])) if sk else lg[2]
            if len(sk) > 1: w.append(lista(_('Skala'), [(s, f'{s * 100:.0f}%') for s in sk], ob, lambda s, zl=zl: self.zmien(zl, skala=s), ik=('zoom-in-symbolic', 'niebieski')))
            w.append(lista(_('Obrót'), [(o, _(n)) for o, n in self.OBROT], lg[3], lambda o, zl=zl: self.zmien(zl, obrot=o), ik=('object-rotate-right-symbolic', 'pomarancz')))
        if len(self.mon) > 1: w.append(wiersz(_('Układ kilku ekranów'), _('Zaawansowane, w osobnym oknie'), ('view-dual-symbolic', 'morski'), lambda: gnome('display')))
        self.podmien('ekran', _('Ekran'), w)
    def uloz(self, zl=None, tryb=None, skala=None, obrot=None):
        w = []
        for x, y, s, o, gl, mm, _p in self.log:
            nasz = any(m[0] == zl for m in mm); tr = []
            for m in mm:
                t = tryb if nasz and tryb and m[0] == zl else next(t for q in self.mon if q[0][0] == m[0] for t in q[1] if t[6].get('is-current')); tr.append((m[0], t[0], {}))
                if nasz and tryb and skala is None and tryb[5]: s = tryb[4] if s not in tryb[5] else s
            w.append((x, y, skala if nasz and skala else s, obrot if nasz and obrot is not None else o, gl, tr))
        return w
    def zastosuj(self, uklad, metoda): wywolaj(*self.D, 'ApplyMonitorsConfig', GLib.Variant('(uua(iiduba(ssa{sv}))a{sv})', (self.nr, metoda, uklad, {})), limit=9000)
    def zmien(self, zl, **k):
        stary = self.uloz(); nowy = self.uloz(zl, **k)
        try: self.zastosuj(nowy, 1)
        except GLib.Error as e: blad(self, _('Tego ustawienia nie da się użyć'), e.message); na_okno(lambda: self.wczytaj() and False); return
        d = Adw.AlertDialog(heading=_('Zostawić te ustawienia?')); d.add_response('nie', _('Cofnij')); d.add_response('tak', _('Zostaw')); d.set_response_appearance('tak', Adw.ResponseAppearance.SUGGESTED); czas = [15]
        def tyka():
            if czas[0] <= 0: return False
            czas[0] -= 1; d.set_body(_('Bez odpowiedzi wrócą poprzednie za {} s.').format(czas[0]))
            if not czas[0]: d.force_close(); return False
            return True
        def odp(_d, r):
            czas[0] = 0
            try: self.nr = wywolaj(*self.D, 'GetCurrentState')[0]; self.zastosuj(nowy if r == 'tak' else stary, 2 if r == 'tak' else 1)
            except GLib.Error as e: blad(self, _('Nie udało się'), e.message)
            GLib.timeout_add(500, lambda: self.wczytaj() and False)
        d.set_close_response('nie'); d.connect('response', odp); tyka(); GLib.timeout_add(1000, tyka); d.present(self)

# ---------------------------------------------------------------- Dzwiek
class Dzwiek(Panel):
    TYTUL, OPIS, IKONA = 'Dźwięk', 'Głośność, głośniki i mikrofon', 'mistos-dzwiek'
    def buduj(self):
        self.podpis = None; self.moje = False; self.strony = {'wyj': self.zakladka('wyj', _('Głośniki'), 'audio-speakers-symbolic'), 'wej': self.zakladka('wej', _('Mikrofon'), 'audio-input-microphone-symbolic')}; self.odswiez(); self.co(2500, self.odswiez); self.zakladka('system', _('Dźwięki systemu'), 'preferences-system-notifications-symbolic')
        Z = 'org.gnome.desktop.sound'; self.grupa(_('Dźwięki systemu'), '', tak_nie(_('Dźwięki powiadomień'), '', Z, 'event-sounds', ('preferences-system-notifications-symbolic', 'zolty')), tak_nie(_('Głośniej niż 100%'), _('Może zniekształcać dźwięk'), Z, 'allow-volume-above-100-percent', ('audio-volume-overamplified-symbolic', 'czerwony')))
    def odswiez(self):
        def praca():
            d = {}
            for t in ('sinks', 'sources'):
                try: d[t] = [x for x in json.loads(wynik('pactl', '-f', 'json', 'list', t) or '[]') if x.get('monitor_source') != '' or t == 'sinks']
                except ValueError: d[t] = []
            d['sources'] = [x for x in d['sources'] if not x.get('name', '').endswith('.monitor')]; na_okno(self.pokaz, d, wynik('pactl', 'get-default-sink').strip(), wynik('pactl', 'get-default-source').strip())
        threading.Thread(target=praca, daemon=True).start()
    def pokaz(self, d, wy, we):
        glos = lambda x: max((int(re.sub(r'\D', '', k.get('value_percent', '0')) or 0) for k in (x.get('volume') or {}).values()), default=0)
        podpis = [(x['name'], glos(x), x.get('mute')) for t in d.values() for x in t] + [wy, we]
        if podpis == self.podpis: return
        self.podpis = podpis
        for klucz, tyt, lst, dom, cel, nazwy in (('wyj', _('Odtwarzanie'), d['sinks'], wy, 'sink', (_('Głośność'), _('Urządzenie'), _('Wycisz'), 'audio-speakers-symbolic')), ('wej', _('Mikrofon'), d['sources'], we, 'source', (_('Czułość'), _('Urządzenie'), _('Wycisz'), 'audio-input-microphone-symbolic'))):
            self.s = self.strony[klucz]; x = next((x for x in lst if x['name'] == dom), lst[0] if lst else None)
            if not x: self.podmien(klucz, tyt, [], _('Nie wykryto urządzenia.')); continue
            def ustaw(v, n=x['name'], cel=cel): subprocess.Popen(['pactl', f'set-{cel}-volume', n, f'{int(v)}%'])
            w = [suwak(nazwy[0], '', 0, 150 if gs('org.gnome.desktop.sound', 'allow-volume-above-100-percent') and cel == 'sink' else 100, 1, glos(x), ustaw, (100,), lambda v: f'{int(v)}%', ik=(nazwy[3], 'zielony' if cel == 'sink' else 'roz')), przelacznik(nazwy[2], '', x.get('mute'), lambda a, n=x['name'], cel=cel: subprocess.Popen(['pactl', f'set-{cel}-mute', n, '1' if a else '0']), ik=('audio-volume-muted-symbolic', 'szary'))]
            if len(lst) > 1: w.insert(1, lista(nazwy[1], [(y['name'], y.get('description') or y['name']) for y in lst], x['name'], lambda n, cel=cel: subprocess.Popen(['pactl', f'set-default-{cel}', n]), ik=('audio-card-symbolic', 'niebieski')))
            else: w.insert(1, wiersz(nazwy[1], x.get('description') or x['name'], ('audio-card-symbolic', 'niebieski')))
            self.podmien(klucz, tyt, w)

# ---------------------------------------------------------------- Zasilanie
class Zasilanie(Panel):
    TYTUL, OPIS, IKONA = 'Zasilanie', 'Bateria, wydajność i usypianie', 'mistos-zasilanie'
    def buduj(self):
        self.zakladka('tryb', _('Bateria i tryb'), 'battery-symbolic'); self.jest_bat = any(n.startswith('BAT') for n in os.listdir('/sys/class/power_supply')) if os.path.isdir('/sys/class/power_supply') else False; self.podmien('bat', _('Bateria'), [wiersz(_('Sprawdzam…'), '', ('battery-symbolic', 'zielony'))]); self.podmien('tryb', _('Tryb pracy'), []); self.bateria(); self.co(20000, self.bateria); N = {'performance': _('Wydajność'), 'balanced': _('Zrównoważony'), 'power-saver': _('Oszczędzanie')}
        def tryby(w):
            tr, ob_ = w or ([], '')
            if tr: self.podmien('tryb', _('Tryb pracy'), [lista(_('Tryb'), [(t, N.get(t, t)) for t in tr], ob_, lambda t: subprocess.Popen(['powerprofilesctl', 'set', t]), ik=('power-profile-performance-symbolic', 'czerwony'))])
        self.pozniej(lambda: (re.findall(r'^\*? *([a-z-]+):$', wynik('powerprofilesctl', 'list'), re.M), wynik('powerprofilesctl', 'get').strip()), tryby)
        P, S = 'org.gnome.settings-daemon.plugins.power', 'org.gnome.desktop.session'; CZ = [(900, '15 min'), (1200, '20 min'), (1800, '30 min'), (3600, '1 h'), (7200, '2 h'), (0, _('Nigdy'))]
        def usyp(rodzaj): return lambda s: (U.zapisz(P, f'sleep-inactive-{rodzaj}-type', 'suspend' if s else 'nothing'), s and U.zapisz(P, f'sleep-inactive-{rodzaj}-timeout', s))
        def ob(rodzaj): v = gs(P, f'sleep-inactive-{rodzaj}-timeout') if gs(P, f'sleep-inactive-{rodzaj}-type') != 'nothing' else 0; return min((c for c, _n in CZ), key=lambda c: abs(c - v)) if v else 0
        self.zakladka('usypianie', _('Usypianie i przyciski'), 'weather-clear-night-symbolic')
        self.grupa(_('Oszczędzanie energii'), '', lista(_('Wygaś ekran po'), [(60, '1 min'), (120, '2 min'), (300, '5 min'), (600, '10 min'), (900, '15 min'), (1800, '30 min'), (0, _('Nigdy'))], gs(S, 'idle-delay'), pisz(S, 'idle-delay'), ik=('video-display-symbolic', 'fiolet')), lista(_('Uśpij komputer po'), CZ, ob('ac'), usyp('ac'), ik=('weather-clear-night-symbolic', 'niebieski')), lista(_('Uśpij na baterii po'), CZ, ob('battery'), usyp('battery'), ik=('battery-symbolic', 'zielony')) if self.jest_bat else None,
            lista(_('Przycisk zasilania'), [('interactive', _('Pyta, co zrobić')), ('suspend', _('Usypia')), ('nothing', _('Nic nie robi'))], gs(P, 'power-button-action'), pisz(P, 'power-button-action'), ik=('system-shutdown-symbolic', 'czerwony')), tak_nie(_('Przyciemniaj, gdy nieużywany'), '', P, 'idle-dim', ('display-brightness-symbolic', 'zolty')))
        if self.jest_bat: self.grupa('', '', tak_nie(_('Procent baterii na górnym pasku'), '', U.IFACE, 'show-battery-percentage', ('battery-symbolic', 'zielony')))
    def bateria(self): self.pozniej(lambda: [wynik('upower', '-i', s) for s in wynik('upower', '-e').split() if '/battery_' in s], self.pokaz_baterie)
    def pokaz_baterie(self, lb):
        w = []
        for t in lb or []:
            p = re.search(r'percentage:\s+(\d+)', t)
            if not p: continue
            proc = int(p[1]); lad = 'state:               charging' in t; czas = re.search(r'time to (?:empty|full):\s+(.+)', t); r = wiersz(_('Bateria'), f'{proc}% · ' + (_('ładuje się') if lad else _('praca na baterii')) + (f' · {czas[1]}' if czas else ''), ('battery-symbolic', 'zielony' if proc > 20 else 'czerwony')); r.add_suffix(Gtk.LevelBar(max_value=100, value=proc, width_request=130, valign=Gtk.Align.CENTER)); w.append(r)
        self.podmien('bat', _('Bateria'), w or [wiersz(_('Zasilanie z gniazdka'), _('Ten komputer nie ma baterii'), ('ac-adapter-symbolic', 'zielony'))])

# ---------------------------------------------------------------- Powiadomienia
class Powiadomienia(Panel):
    TYTUL, OPIS, IKONA = 'Powiadomienia', 'Co i kiedy może Ci przerwać', 'mistos-powiadomienia'
    def buduj(self):
        N = 'org.gnome.desktop.notifications'; self.zakladka('ogolne', _('Ogólne'), 'preferences-system-notifications-symbolic'); self.grupa('', '', tak_nie(_('Nie przeszkadzać'), _('Powiadomienia czekają po cichu w kalendarzu'), N, 'show-banners', ('notifications-disabled-symbolic', 'fiolet'), True), tak_nie(_('Pokazuj na ekranie blokady'), '', N, 'show-in-lock-screen', ('system-lock-screen-symbolic', 'niebieski')), tak_nie(_('Dźwięki powiadomień'), '', 'org.gnome.desktop.sound', 'event-sounds', ('audio-speakers-symbolic', 'zielony')))
        self.zakladka('programy', _('Programy'), 'view-app-grid-symbolic'); w = []
        for i in gs(N, 'application-children') or []:
            sc = f'{N}.application'; u = Gio.Settings.new_with_path(sc, f'/org/gnome/desktop/notifications/application/{i}/'); a = next((x for x in Gio.AppInfo.get_all() if x.get_id() == u.get_string('application-id')), None)
            if not a: continue
            r = Adw.SwitchRow(title=GLib.markup_escape_text(a.get_name()), active=u.get_boolean('enable')); r.add_prefix(Gtk.Image(gicon=a.get_icon(), pixel_size=30)); r.connect('notify::active', lambda r, _p, u=u: u.set_boolean('enable', r.get_active())); w.append(r)
        self.podmien('prog', _('Programy'), sorted(w, key=lambda r: r.get_title().casefold()), '' if w else _('Programy pojawią się tu po wysłaniu pierwszego powiadomienia.'))

# ---------------------------------------------------------------- Programy
class ProgramyDomyslne(Panel):
    TYTUL, OPIS, IKONA = 'Programy', 'Domyślne, uruchamiane przy starcie i zainstalowane', 'mistos-sklep'
    TYPY = (('Przeglądarka', 'web-browser-symbolic', 'niebieski', ('x-scheme-handler/https', 'x-scheme-handler/http', 'text/html')), ('Poczta', 'mail-unread-symbolic', 'czerwony', ('x-scheme-handler/mailto',)), ('Muzyka', 'audio-x-generic-symbolic', 'zielony', ('audio/mpeg', 'audio/flac', 'audio/x-vorbis+ogg', 'audio/x-wav')), ('Filmy', 'video-x-generic-symbolic', 'fiolet', ('video/mp4', 'video/x-matroska', 'video/webm', 'video/quicktime')), ('Zdjęcia', 'image-x-generic-symbolic', 'roz', ('image/jpeg', 'image/png', 'image/webp', 'image/gif')), ('PDF', 'x-office-document-symbolic', 'pomarancz', ('application/pdf',)), ('Tekst', 'text-x-generic-symbolic', 'szary', ('text/plain',)))
    def buduj(self):
        self.zakladka('domyslne', _('Domyślne'), 'starred-symbolic'); w = []
        for n, i, k, typy in self.TYPY:
            pr = Gio.AppInfo.get_recommended_for_type(typy[0]) or Gio.AppInfo.get_all_for_type(typy[0]); d = Gio.AppInfo.get_default_for_type(typy[0], False)
            if not pr: continue
            def ustaw(ident, typy=typy, pr=pr):
                a = next(x for x in pr if x.get_id() == ident)
                for t in typy:
                    try: a.set_as_default_for_type(t)
                    except GLib.Error: pass
            w.append(lista(_(n), [(x.get_id(), x.get_name()) for x in pr], d.get_id() if d else None, ustaw, ik=(i, k)))
        self.podmien('dom', _('Programy domyślne'), w); self.zakladka('start', _('Przy starcie'), 'media-playback-start-symbolic'); self.auto(); self.zakladka('lista', _('Zainstalowane'), 'view-list-symbolic')
        self.grupa(_('Zainstalowane'), '', wiersz(_('Instaluj i usuwaj programy'), 'MistStore', ('list-add-symbolic', 'zielony'), lambda: subprocess.Popen(['mistos-ustawienia', 'sklep'], start_new_session=True)))
    def auto(self):
        kat = os.path.join(GLib.get_user_config_dir(), 'autostart'); w = []; plus = Gtk.Button(icon_name='list-add-symbolic', tooltip_text=_('Dodaj'), valign=Gtk.Align.CENTER); plus.add_css_class('flat'); plus.connect('clicked', lambda _x: self.dodaj(kat))
        for f in sorted(os.listdir(kat)) if os.path.isdir(kat) else []:
            t = open(os.path.join(kat, f), encoding='utf-8', errors='replace').read() if f.endswith('.desktop') else ''
            if not t or re.search(r'^(Hidden|NoDisplay)=true', t, re.M): continue
            n = re.search(r'^Name=(.*)$', t, re.M); r = wiersz(n[1] if n else f, '', ('media-playback-start-symbolic', 'morski')); u = Gtk.Button(icon_name='user-trash-symbolic', tooltip_text=_('Usuń'), valign=Gtk.Align.CENTER); u.add_css_class('flat'); u.connect('clicked', lambda _x, p=os.path.join(kat, f): (os.remove(p), self.auto())); r.add_suffix(u); w.append(r)
        self.podmien('auto', _('Uruchamiane przy starcie'), w, '' if w else _('Żaden program nie włącza się sam po zalogowaniu.'), plus)
    def dodaj(self, kat):
        pr = sorted((a for a in Gio.AppInfo.get_all() if a.should_show() and a.get_id()), key=lambda a: a.get_name().casefold()); sz = Gtk.SearchEntry(placeholder_text=_('Szukaj')); lb = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE); lb.add_css_class('boxed-list'); d = Adw.Dialog(title=_('Uruchamiaj przy starcie'), content_width=430, content_height=520)
        def wybierz(a): zr = getattr(a, 'get_filename', lambda: None)(); os.makedirs(kat, exist_ok=True); zr and shutil.copy(zr, os.path.join(kat, a.get_id())); d.close(); self.auto()
        for a in pr: r = Adw.ActionRow(title=GLib.markup_escape_text(a.get_name()), activatable=True); r.add_prefix(Gtk.Image(gicon=a.get_icon(), pixel_size=30)); r.connect('activated', lambda _x, a=a: wybierz(a)); lb.append(r)
        lb.set_filter_func(lambda r: sz.get_text().casefold() in r.get_title().casefold()); sz.connect('search-changed', lambda _x: lb.invalidate_filter()); v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12, margin_start=14, margin_end=14, margin_bottom=14); v.append(sz); v.append(Gtk.ScrolledWindow(child=lb, vexpand=True, hscrollbar_policy=Gtk.PolicyType.NEVER)); w = Adw.ToolbarView(content=v); w.add_top_bar(Adw.HeaderBar()); d.set_child(w); d.present(self)

# ---------------------------------------------------------------- Mysz i klawiatura
class Mysz(Panel):
    TYTUL, OPIS, IKONA = 'Mysz i płytka dotykowa', 'Szybkość, przyciski i przewijanie', 'mistos-mysz'
    def buduj(self):
        M, T = 'org.gnome.desktop.peripherals.mouse', 'org.gnome.desktop.peripherals.touchpad'; proc = lambda v: f'{int((v + 1) * 50)}%'
        self.zakladka('mysz', _('Mysz'), 'input-mouse-symbolic')
        self.grupa(_('Mysz'), '', suwak(_('Szybkość kursora'), '', -1, 1, .05, gs(M, 'speed') or 0, pisz(M, 'speed'), (0,), proc, ik=('input-mouse-symbolic', 'niebieski')), przelacznik(_('Przyspieszenie'), _('Wyłącz do gier: ruch jest wtedy zawsze taki sam'), gs(M, 'accel-profile') != 'flat', lambda a: U.zapisz(M, 'accel-profile', 'default' if a else 'flat'), ik=('media-seek-forward-symbolic', 'pomarancz')), lista(_('Główny przycisk'), [(False, _('Lewy')), (True, _('Prawy'))], gs(M, 'left-handed'), pisz(M, 'left-handed'), ik=('input-mouse-symbolic', 'zielony')), lista(_('Kierunek przewijania'), [(False, _('W dół przewija w dół')), (True, _('Odwrotnie, jak na telefonie'))], gs(M, 'natural-scroll'), lambda v: (U.zapisz(M, 'natural-scroll', v), U.zapisz(T, 'natural-scroll', v)), ik=('view-sort-ascending-symbolic', 'roz')), suwak(_('Czas podwójnego kliknięcia'), '', 100, 1000, 50, gs(M, 'double-click') or 400, lambda v: U.zapisz(M, 'double-click', int(v)), (400,), lambda v: f'{int(v)} ms', ik=('preferences-system-time-symbolic', 'zolty')))
        self.zakladka('plytka', _('Płytka dotykowa'), 'input-touchpad-symbolic')
        self.grupa(_('Płytka dotykowa'), _('Tylko w laptopach'), suwak(_('Szybkość kursora'), '', -1, 1, .05, gs(T, 'speed') or 0, pisz(T, 'speed'), (0,), proc, ik=('input-touchpad-symbolic', 'niebieski')), tak_nie(_('Klikanie stuknięciem'), '', T, 'tap-to-click', ('input-touchpad-symbolic', 'zielony')), tak_nie(_('Odwrócone przewijanie'), _('Jak na telefonie'), T, 'natural-scroll', ('view-sort-ascending-symbolic', 'roz')), tak_nie(_('Wyłączaj podczas pisania'), '', T, 'disable-while-typing', ('input-keyboard-symbolic', 'szary')))
class Klawiatura(Panel):
    TYTUL, OPIS, IKONA = 'Klawiatura', 'Układy, powtarzanie i skróty', 'mistos-klawiatura'
    ZR = 'org.gnome.desktop.input-sources'
    def buduj(self):
        self.zakladka('uklady', _('Układy'), 'input-keyboard-symbolic'); self.uklady(); K = 'org.gnome.desktop.peripherals.keyboard'
        self.zakladka('pisanie', _('Pisanie'), 'format-text-bold-symbolic')
        self.grupa(_('Pisanie'), '', tak_nie(_('Powtarzaj wciśnięty klawisz'), '', K, 'repeat', ('input-keyboard-symbolic', 'niebieski')), suwak(_('Opóźnienie powtarzania'), '', 150, 1000, 50, gs(K, 'delay') or 500, lambda v: U.zapisz(K, 'delay', int(v)), format=lambda v: f'{int(v)} ms', ik=('preferences-system-time-symbolic', 'zolty')))
        self.zakladka('skroty', _('Skróty'), 'preferences-desktop-keyboard-shortcuts-symbolic')
        self.grupa(_('Skróty MistOS'), '', *(wiersz(n, k, (i, c)) for n, k, i, c in ((_('Menu Start'), 'Windows (Super)', 'view-app-grid-symbolic', 'morski'), ('MistAI', 'Super + I', 'mistos-ai-symbolic', 'fiolet'), (_('Przełączanie okien'), 'Alt + Tab', 'focus-windows-symbolic', 'niebieski'), (_('Zamknij okno'), 'Alt + F4', 'window-close-symbolic', 'czerwony'), (_('Zrzut ekranu'), 'Print Screen', 'camera-photo-symbolic', 'roz'), (_('Zmień układ klawiatury'), 'Super + ' + _('spacja'), 'input-keyboard-symbolic', 'zielony'))), wiersz(_('Wszystkie skróty'), _('Zaawansowane, w osobnym oknie'), ('preferences-desktop-keyboard-shortcuts-symbolic', 'szary'), lambda: gnome('keyboard')))
    def uklady(self):
        gi.require_version('GnomeDesktop', '4.0'); from gi.repository import GnomeDesktop
        self.x = getattr(self, 'x', None) or GnomeDesktop.XkbInfo(); ob = [tuple(z) for z in gs(self.ZR, 'sources') or []]; w = []
        def nazwa(z): return (self.x.get_layout_info(z[1])[1] if z[0] == 'xkb' else z[1]) or z[1]
        def zapisz(l): U.zapisz(self.ZR, 'sources', l); self.uklady()
        for i, z in enumerate(ob):
            r = wiersz(nazwa(z), _('Domyślny') if i == 0 else '', ('input-keyboard-symbolic', 'morski' if i == 0 else 'szary'))
            if i: g = Gtk.Button(icon_name='go-top-symbolic', tooltip_text=_('Ustaw jako domyślny'), valign=Gtk.Align.CENTER); g.add_css_class('flat'); g.connect('clicked', lambda _x, z=z: zapisz([z] + [y for y in ob if y != z])); r.add_suffix(g)
            if len(ob) > 1: u = Gtk.Button(icon_name='user-trash-symbolic', tooltip_text=_('Usuń'), valign=Gtk.Align.CENTER); u.add_css_class('flat'); u.connect('clicked', lambda _x, z=z: zapisz([y for y in ob if y != z])); r.add_suffix(u)
            w.append(r)
        plus = Gtk.Button(icon_name='list-add-symbolic', tooltip_text=_('Dodaj'), valign=Gtk.Align.CENTER); plus.add_css_class('flat'); plus.connect('clicked', lambda _x: self.dodaj(ob, zapisz)); self.podmien('ukl', _('Układy klawiatury'), w, '', plus)
    def dodaj(self, ob, zapisz):
        wsz = sorted(((self.x.get_layout_info(i)[1] or i, i) for i in self.x.get_all_layouts()), key=lambda x: x[0].casefold()); sz = Gtk.SearchEntry(placeholder_text=_('Szukaj')); lb = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE); lb.add_css_class('boxed-list'); d = Adw.Dialog(title=_('Dodaj układ klawiatury'), content_width=430, content_height=540)
        for n, i in wsz:
            if ('xkb', i) in ob: continue
            r = Adw.ActionRow(title=GLib.markup_escape_text(n), activatable=True); r.connect('activated', lambda _x, i=i: (d.close(), zapisz(ob + [('xkb', i)]))); lb.append(r)
        lb.set_filter_func(lambda r: sz.get_text().casefold() in r.get_title().casefold()); sz.connect('search-changed', lambda _x: lb.invalidate_filter()); v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12, margin_start=14, margin_end=14, margin_bottom=14); v.append(sz); v.append(Gtk.ScrolledWindow(child=lb, vexpand=True, hscrollbar_policy=Gtk.PolicyType.NEVER)); w = Adw.ToolbarView(content=v); w.add_top_bar(Adw.HeaderBar()); d.set_child(w); d.present(self)

# ---------------------------------------------------------------- Prywatnosc, ulatwienia, drukarki
class Prywatnosc(Panel):
    TYTUL, OPIS, IKONA = 'Prywatność', 'Blokada, kamera, lokalizacja i historia', 'mistos-ochrona'
    def buduj(self):
        L, P = 'org.gnome.desktop.screensaver', 'org.gnome.desktop.privacy'
        self.zakladka('blokada', _('Blokada'), 'system-lock-screen-symbolic')
        self.grupa(_('Blokada ekranu'), '', tak_nie(_('Blokuj po wygaszeniu'), _('Powrót wymaga hasła'), L, 'lock-enabled', ('system-lock-screen-symbolic', 'niebieski')), lista(_('Zablokuj po'), [(0, _('Od razu')), (30, '30 s'), (60, '1 min'), (300, '5 min'), (1800, '30 min'), (3600, '1 h')], gs(L, 'lock-delay'), pisz(L, 'lock-delay'), ik=('preferences-system-time-symbolic', 'zolty')))
        self.zakladka('dostep', _('Kamera i mikrofon'), 'camera-web-symbolic')
        self.grupa(_('Dostęp programów'), '', tak_nie(_('Kamera'), '', P, 'disable-camera', ('camera-web-symbolic', 'roz'), True), tak_nie(_('Mikrofon'), '', P, 'disable-microphone', ('audio-input-microphone-symbolic', 'czerwony'), True), tak_nie(_('Lokalizacja'), _('Na przykład do pogody i strefy czasowej'), 'org.gnome.system.location', 'enabled', ('find-location-symbolic', 'zielony')))
        self.zakladka('historia', _('Historia i pliki'), 'document-open-recent-symbolic')
        self.grupa(_('Historia i porządki'), '', tak_nie(_('Pamiętaj ostatnie pliki'), '', P, 'remember-recent-files', ('document-open-recent-symbolic', 'fiolet')), tak_nie(_('Opróżniaj kosz automatycznie'), _('Pliki starsze niż 30 dni'), P, 'remove-old-trash-files', ('user-trash-symbolic', 'szary')), tak_nie(_('Usuwaj pliki tymczasowe'), '', P, 'remove-old-temp-files', ('edit-clear-all-symbolic', 'morski')))
        self.grupa(_('Pendrive i płyty'), '', tak_nie(_('Otwieraj po włożeniu'), '', 'org.gnome.desktop.media-handling', 'automount-open', ('drive-removable-media-symbolic', 'pomarancz')))
class Ulatwienia(Panel):
    TYTUL, OPIS, IKONA = 'Ułatwienia dostępu', 'Wzrok, słuch i pisanie', 'mistos-ulatwienia'
    def buduj(self):
        A, K, W = 'org.gnome.desktop.a11y.applications', 'org.gnome.desktop.a11y.keyboard', 'org.gnome.desktop.wm.preferences'
        self.zakladka('wzrok', _('Wzrok'), 'view-reveal-symbolic')
        self.grupa(_('Wzrok'), '', tak_nie(_('Wysoki kontrast'), '', 'org.gnome.desktop.a11y.interface', 'high-contrast', ('display-brightness-symbolic', 'szary')), suwak(_('Wielkość tekstu'), '', 80, 200, 5, 100 * (gs(U.IFACE, 'text-scaling-factor') or 1), lambda v: U.zapisz(U.IFACE, 'text-scaling-factor', v / 100), (100,), lambda v: f'{int(v)}%', ik=('format-text-bold-symbolic', 'niebieski')), tak_nie(_('Lupa'), _('Powiększa fragment ekranu'), A, 'screen-magnifier-enabled', ('zoom-in-symbolic', 'zielony')), tak_nie(_('Czytnik ekranu'), _('Czyta na głos to, co jest na ekranie'), A, 'screen-reader-enabled', ('audio-speakers-symbolic', 'fiolet')) if shutil.which('orca') else None, tak_nie(_('Animacje'), '', U.IFACE, 'enable-animations', ('media-playback-start-symbolic', 'pomarancz')))
        self.zakladka('sluch', _('Słuch'), 'audio-speakers-symbolic')
        self.grupa(_('Słuch'), '', tak_nie(_('Miganie zamiast dźwięku'), _('Ekran mignie przy ostrzeżeniu'), W, 'visual-bell', ('dialog-warning-symbolic', 'zolty')), tak_nie(_('Głośniej niż 100%'), '', 'org.gnome.desktop.sound', 'allow-volume-above-100-percent', ('audio-volume-overamplified-symbolic', 'czerwony')))
        self.zakladka('pisanie', _('Pisanie i klikanie'), 'input-keyboard-symbolic')
        self.grupa(_('Pisanie i klikanie'), '', tak_nie(_('Klawiatura ekranowa'), '', A, 'screen-keyboard-enabled', ('input-keyboard-symbolic', 'morski')), tak_nie(_('Klawisze trwałe'), _('Skróty po jednym klawiszu, bez trzymania'), K, 'stickykeys-enable', ('input-keyboard-symbolic', 'niebieski')), tak_nie(_('Powolne klawisze'), _('Klawisz działa dopiero po chwili trzymania'), K, 'slowkeys-enable', ('preferences-system-time-symbolic', 'roz')), tak_nie(_('Kursor z klawiatury numerycznej'), '', K, 'mousekeys-enable', ('input-mouse-symbolic', 'szary')))
class Drukarki(Panel):
    TYTUL, OPIS, IKONA = 'Drukarki', 'Większość drukarek sieciowych wykrywa się sama', 'mistos-drukarki'
    def buduj(self):
        def praca():
            try: import cups; c = cups.Connection(); d, dom = c.getPrinters(), c.getDefault()
            except Exception: d, dom = {}, None   # usluga druku wylaczona albo niezainstalowana
            na_okno(self.pokaz, d, dom)
        threading.Thread(target=praca, daemon=True).start(); self.pokaz({}, None); self.grupa('', '', wiersz(_('Dodaj drukarkę'), _('Zaawansowane, w osobnym oknie'), ('list-add-symbolic', 'zielony'), lambda: gnome('printers')))
    def pokaz(self, d, dom): self.podmien('druk', _('Twoje drukarki'), [wiersz(x.get('printer-info') or n, (_('Domyślna') + ' · ' if n == dom else '') + (x.get('printer-make-and-model') or ''), ('printer-symbolic', 'zielony' if n == dom else 'niebieski')) for n, x in d.items()], '' if d else _('Nie znaleziono drukarki.'))

# ---------------------------------------------------------------- System
class System(Panel):
    TYTUL, OPIS, IKONA = 'System', 'Komputer, data, konto i kopie', 'org.gnome.Settings'
    def buduj(self):
        wer = next((l.split('=', 1)[1].strip('"\n') for l in open('/usr/lib/os-release', encoding='utf-8') if l.startswith('PRETTY_NAME=')), 'MistOS'); cpu = re.search(r'model name\s*:\s*(.+)', open('/proc/cpuinfo', encoding='utf-8').read()); ram = int(re.search(r'MemTotal:\s+(\d+)', open('/proc/meminfo', encoding='ascii').read())[1]) / 1048576; d = shutil.disk_usage('/')
        gr = wiersz(_('Grafika'), '…', ('video-display-symbolic', 'fiolet'))
        def grafika(w): gpu, virt = w or ('', ''); gr.set_subtitle(GLib.markup_escape_text((gpu or '–') + (f'\n{_("Maszyna wirtualna")}: {virt}' if virt and virt != 'none' else '')))
        self.pozniej(lambda: ('\n'.join(l.split(': ', 1)[1] for l in wynik('lspci').splitlines() if any(k in l for k in ('VGA compatible', '3D controller', 'Display controller')) and ': ' in l), wynik('systemd-detect-virt', '--vm').strip()), grafika)
        n = Adw.EntryRow(title=_('Nazwa komputera'), text=platform.node(), show_apply_button=True); n.add_prefix(kafelek('computer-symbolic', 'niebieski')); n.connect('apply', lambda e: w_tle([['hostnamectl', 'set-hostname', e.get_text().strip()]], lambda ok, l: ok or blad(self, _('Nie udało się'), l)))
        self.zakladka('komputer', _('Ten komputer'), 'computer-symbolic')
        self.grupa(_('Ten komputer'), '', n, wiersz(_('Wersja'), f'{wer} · Linux {platform.release()}', ('emblem-system-symbolic', 'morski')), wiersz(_('Procesor'), f'{cpu[1] if cpu else platform.machine()} · {os.cpu_count()} ' + _('wątków'), ('power-profile-performance-symbolic', 'czerwony')), wiersz(_('Pamięć'), f'{ram:.1f} GB', ('media-flash-symbolic', 'zielony')), gr, wiersz(_('Dysk'), _('{} wolne z {}').format(GLib.format_size(d.free), GLib.format_size(d.total)), ('drive-harddisk-symbolic', 'pomarancz')))
        self.zakladka('dysk', _('Miejsce na dysku'), 'drive-harddisk-symbolic'); self.dysk()
        self.zakladka('czas', _('Data i godzina'), 'preferences-system-time-symbolic'); self.podmien('czas', _('Data i godzina'), [wiersz(_('Sprawdzam…'), '', ('preferences-system-time-symbolic', 'niebieski'))])
        self.pozniej(lambda: (wynik('timedatectl', 'show'), wynik('timedatectl', 'list-timezones').split()), self.czas)
        self.zakladka('konta', _('Konta i kopie'), 'system-users-symbolic')
        self.grupa(_('Konta'), '', wiersz(_('Hasło, zdjęcie i inni użytkownicy'), GLib.get_real_name() if GLib.get_real_name() not in ('Unknown', '') else GLib.get_user_name(), ('system-users-symbolic', 'fiolet'), lambda: gnome('system', 'users')), wiersz(_('Konta internetowe'), _('Google, Microsoft i kalendarze'), ('emblem-shared-symbolic', 'roz'), lambda: gnome('online-accounts')))
        self.grupa(_('Bezpieczeństwo'), '', wiersz(_('Kopie systemu'), _('Pozwalają cofnąć nieudaną aktualizację'), ('document-revert-symbolic', 'morski'), lambda: subprocess.Popen(['timeshift-launcher'], start_new_session=True)) if shutil.which('timeshift-launcher') and not os.path.exists('/cdrom/casper') else None, wiersz(_('Uruchom ponownie'), '', ('system-reboot-symbolic', 'czerwony'), lambda: subprocess.Popen(['gnome-session-quit', '--reboot'])))
    def czas(self, w):
        T, strefy = w or ('', []); auto = 'NTP=yes' in T; strefa = (re.search(r'^Timezone=(.+)$', T, re.M) or ['', ''])[1]; strefy = strefy or [strefa]
        ls = lista(_('Strefa czasowa'), [(s, s.replace('_', ' ')) for s in strefy], strefa, lambda s: subprocess.Popen(['timedatectl', 'set-timezone', s]), ik=('mark-location-symbolic', 'zielony')); ls.set_enable_search(True); ls.set_expression(Gtk.PropertyExpression.new(Gtk.StringObject, None, 'string'))
        self.podmien('czas', _('Data i godzina'), [przelacznik(_('Ustawiaj z internetu'), '', auto, lambda a: subprocess.Popen(['timedatectl', 'set-ntp', 'true' if a else 'false']), ik=('preferences-system-time-symbolic', 'niebieski')), ls, lista(_('Format godziny'), [('24h', '24 h'), ('12h', '12 h (AM/PM)')], gs(U.IFACE, 'clock-format'), pisz(U.IFACE, 'clock-format'), ik=('preferences-system-time-symbolic', 'zolty')), wiersz(_('Ustaw datę ręcznie'), _('Zaawansowane, w osobnym oknie'), ('x-office-calendar-symbolic', 'szary'), lambda: gnome('system', 'datetime'))])
    def dysk(self):
        d = shutil.disk_usage('/'); u = d.used / d.total; r = Adw.PreferencesRow(activatable=False); v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10, margin_top=16, margin_bottom=16, margin_start=16, margin_end=16); n = Gtk.Label(label=_('{} wolne z {}').format(GLib.format_size(d.free), GLib.format_size(d.total)), xalign=0); n.add_css_class('karta-tytul'); v.append(n); v.append(Gtk.ProgressBar(fraction=u)); r.set_child(v); self.grupa('', '', r, wiersz(_('Właściwości dysku'), _('Pojemność, sprawdzanie błędów, optymalizacja i sprzęt'), ('drive-harddisk-symbolic', 'szary'), lambda: subprocess.Popen(['mistos-plik', 'wlasciwosci', 'dysk:/'])))
        dom = GLib.get_home_dir(); kosz = os.path.join(GLib.get_user_data_dir(), 'Trash'); K = GLib.UserDirectory; poz = [(_('Pobrane pliki'), GLib.get_user_special_dir(K.DIRECTORY_DOWNLOAD), 'folder-download-symbolic', 'niebieski'), (_('Obrazy'), GLib.get_user_special_dir(K.DIRECTORY_PICTURES), 'folder-pictures-symbolic', 'roz'), (_('Filmy'), GLib.get_user_special_dir(K.DIRECTORY_VIDEOS), 'folder-videos-symbolic', 'fiolet'), (_('Muzyka'), GLib.get_user_special_dir(K.DIRECTORY_MUSIC), 'folder-music-symbolic', 'zielony'), (_('Programy z MistStore'), os.path.join(GLib.get_user_data_dir(), 'flatpak'), 'view-app-grid-symbolic', 'morski'), (_('Modele MistAI'), os.path.join(GLib.get_user_data_dir(), 'mistos', 'ai'), 'mistos-ai-symbolic', 'fiolet'), (_('Gry ze Steam'), os.path.join(GLib.get_user_data_dir(), 'Steam'), 'input-gaming-symbolic', 'szary'), (_('Kosz'), kosz, 'user-trash-symbolic', 'czerwony')]
        poz = [p for p in poz if p[1] and p[1] != dom and os.path.isdir(p[1])]; w = {p[1]: wiersz(p[0], _('Liczę…'), (p[2], p[3]), None if p[1] == kosz else lambda s=p[1]: subprocess.Popen(['xdg-open', s])) for p in poz}; self.grupa(_('Co zajmuje miejsce'), '', *w.values())
        if kosz in w:
            b = Gtk.Button(label=_('Opróżnij'), valign=Gtk.Align.CENTER); b.connect('clicked', lambda b: (b.set_sensitive(False), w_tle([['gio', 'trash', '--empty']], lambda ok, l: (w[kosz].set_subtitle(_('Pusty') if ok else l), self.info(_('Kosz opróżniony')) if ok else None)))); w[kosz].add_suffix(b)
        def licz():
            for s in w:
                try: o = subprocess.run(['du', '-sb', s], capture_output=True, text=True, timeout=120).stdout.split('\t')[0]
                except (OSError, subprocess.TimeoutExpired): o = ''
                na_okno(w[s].set_subtitle, GLib.format_size(int(o)) if o.isdigit() else '–')
        threading.Thread(target=licz, daemon=True).start(); s = wiersz(_('Niepotrzebne pliki systemu'), _('Stare paczki instalacyjne i nieużywane składniki'), ('edit-clear-all-symbolic', 'zolty')); c = Gtk.Button(label=_('Posprzątaj'), valign=Gtk.Align.CENTER); s.add_suffix(c)
        def sprzataj(_x):
            c.set_sensitive(False); s.set_subtitle(_('Sprzątam…')); przed = shutil.disk_usage('/').free
            def po(ok, l): c.set_sensitive(True); s.set_subtitle(_('Odzyskano {}').format(GLib.format_size(max(0, shutil.disk_usage('/').free - przed))) if ok else _('Nie posprzątano'))
            w_tle([['pkexec', '/usr/lib/mistos/mist-root', 'clean'], ['flatpak', 'uninstall', '--user', '--unused', '-y', '--noninteractive']], po)
        c.connect('clicked', sprzataj); self.grupa(_('Porządki'), '', s)

# ---------------------------------------------------------------- Wydajnosc i gry
KOMUNIKATORY = ('com.discordapp.Discord', 'com.discordapp.DiscordCanary', 'dev.vencord.Vesktop', 'com.teamspeak.TeamSpeak3', 'com.teamspeak.TeamSpeak', 'info.mumble.Mumble', 'org.telegram.desktop', 'org.signal.Signal', 'com.rtosta.zapzap', 'im.riot.Riot', 'com.slack.Slack', 'us.zoom.Zoom', 'com.github.IsmaelMartinez.teams_for_linux', 'com.viber.Viber', 'com.sindresorhus.Caprine')
class Wydajnosc(Panel):
    TYTUL, OPIS, IKONA = 'Wydajność i gry', 'Nakładka do gier, tryb lekki i pamięć', 'mistos-nakladka'
    def buduj(self):
        P = U.PULPIT; self.zakladka('gry', _('Gry'), 'input-gaming-symbolic')
        self.grupa(_('Nakładka do gier'), _('Rozmowy, przeglądarka, dźwięk, nagrywanie i wyszukiwarka nad każdą grą.'), wiersz(_('Otwórz nakładkę'), klawisze.napis(gs(P, 'nakladka')[0]) if gs(P, 'nakladka') else '', ('input-gaming-symbolic', 'fiolet'), lambda: subprocess.Popen(['mistos-nakladka'])),
            self.podstrona('nadgra', _('Programy nad grą'), _('Przeglądarka i komunikator bez wychodzenia z gry'), ('web-browser-symbolic', 'niebieski'), self.nadgra), self.podstrona('rozmowy', _('Rozmowy i Discord'), _('Kto mówi, odbieranie i rozłączanie'), ('call-start-symbolic', 'zielony'), self.rozmowy), self.podstrona('skrotygra', _('Skróty w grze'), _('Klawisze, które działają nad grą'), ('input-keyboard-symbolic', 'szary'), self.skrotygra))
        self.grupa(_('W czasie gry'), '', tak_nie(_('Tryb gry'), _('Więcej mocy i ekran, który nie gaśnie. Po grze wszystko wraca'), P, 'tryb-gry', ('power-profile-performance-symbolic', 'pomarancz')), tak_nie(_('Licznik nad grą'), _('FPS, procesor, karta i pamięć w rogu ekranu'), P, 'nakladka-licznik', ('utilities-system-monitor-symbolic', 'czerwony')))
        self.grupa(_('Osiągnięcia'), '', tak_nie(_('Pokazuj zdobyte osiągnięcia'), _('Dymek w rogu ekranu, także nad grą'), P, 'osiagniecia', ('trophy-symbolic', 'zolty')), wiersz(_('Mój profil i osiągnięcia'), _('W MistStore, na dole z lewej'), ('avatar-default-symbolic', 'zielony'), lambda: subprocess.Popen(['mistos-ustawienia', 'sklep', '@profil'])))
        self.grupa('Steam', '', tak_nie(_('Znaczek Steam obok baterii'), '', P, 'steam-znaczek', ('input-gaming-symbolic', 'niebieski')), wiersz(_('Steam na cały ekran'), _('Wyloguj się i wybierz „Tryb gier” pod kołem zębatym obok hasła'), ('view-fullscreen-symbolic', 'szary')))
        self.zakladka('lekki', _('Tryb lekki'), 'power-profile-power-saver-symbolic'); tr = (wynik('/usr/lib/mistos/wydajnosc', 'stan') + ' ').split(); d = dict(x.split('=') for x in tr if '=' in x); dziala = os.environ.get('MISTOS_LEKKO') == '1'
        def zmien(t): w_tle([['pkexec', '/usr/lib/mistos/wydajnosc-root', t]], lambda ok, _l: self.info(_('Zmiana zadziała po ponownym uruchomieniu komputera') if ok else _('Nie zmieniono')) and None)
        self.grupa(_('Tryb lekki'), _('Mniej usług w tle, bez indeksowania plików i kalendarza, prostsze efekty. Włącza się sam na komputerze z jednym rdzeniem albo z mniej niż 3 GB pamięci.'), lista(_('Tryb lekki'), [('auto', _('Sam zdecyduj')), ('tak', _('Zawsze')), ('nie', _('Nigdy'))], d.get('tryb', 'auto'), zmien, ik=('power-profile-power-saver-symbolic', 'zielony')), wiersz(_('Teraz'), _('Włączony') if dziala else _('Wyłączony'), ('emblem-ok-symbolic' if dziala else 'content-loading-symbolic', 'niebieski')))
        self.zakladka('pamiec', _('Pamięć'), 'media-flash-symbolic'); self.pamiec(); self.co(3000, self.pamiec)
    # ------------------------------------------------ podstrony nakladki
    def nadgra(self, _s):
        P = U.PULPIT; web = sorted({a.get_id(): a.get_name() for a in Gio.AppInfo.get_all_for_type('x-scheme-handler/https') if a.should_show() and a.get_id()}.items(), key=lambda x: x[1].casefold()); kom = [(i + '.desktop', a.get_name()) for i in KOMUNIKATORY if (a := next((x for x in Gio.AppInfo.get_all() if x.get_id() == i + '.desktop'), None))]
        self.grupa(_('Co otwierać'), _('Program staje nad grą. Ten sam klawisz albo kliknięcie w grę chowa go z powrotem.'), lista(_('Przeglądarka'), [('', _('Domyślna'))] + web, gs(P, 'nakladka-przegladarka'), pisz(P, 'nakladka-przegladarka'), ik=('web-browser-symbolic', 'niebieski')), lista(_('Komunikator'), [('', _('Pierwszy zainstalowany'))] + kom, gs(P, 'nakladka-komunikator'), pisz(P, 'nakladka-komunikator'), ik=('user-available-symbolic', 'fiolet')) if kom else wiersz(_('Komunikator'), _('Nie masz żadnego. Zainstaluj na przykład Discord'), ('user-available-symbolic', 'fiolet'), lambda: subprocess.Popen(['mistos-ustawienia', 'sklep'], start_new_session=True)), lista(_('Miejsce komunikatora'), [('prawa', _('Z prawej')), ('srodek', _('Na środku')), ('lewa', _('Z lewej'))], gs(P, 'nakladka-strona'), pisz(P, 'nakladka-strona'), ik=('view-dual-symbolic', 'szary')))
    def rozmowy(self, s):
        P = U.PULPIT; self.dc = Adw.PreferencesGroup(title='Discord'); self.dc.w = []; s.add(self.dc)
        self.grupa(_('Rozmowa nad grą'), '', lista(_('Osoby z rozmowy'), [('wszyscy', _('Wszyscy')), ('mowiacy', _('Tylko ten, kto mówi')), ('nie', _('Nie pokazuj'))], gs(P, 'nakladka-glos'), pisz(P, 'nakladka-glos'), ik=('system-users-symbolic', 'zielony')), lista(_('Miejsce'), [('lewa-gora', _('Lewy górny róg')), ('prawa-gora', _('Prawy górny róg')), ('lewa-dol', _('Lewy dolny róg')), ('prawa-dol', _('Prawy dolny róg'))], gs(P, 'nakladka-glos-rog'), pisz(P, 'nakladka-glos-rog'), ik=('view-grid-symbolic', 'szary')))
        self.grupa(_('Powiadomienia w grze'), _('Działa z Discordem, Telegramem, Signalem i innymi komunikatorami.'), tak_nie(_('Ktoś dzwoni'), _('Okienko z przyciskiem Odbierz'), P, 'nakladka-dzwoni', ('call-start-symbolic', 'zielony')), tak_nie(_('Wiadomości'), _('Na kilka sekund w rogu gry'), P, 'nakladka-wiadomosci', ('mail-unread-symbolic', 'niebieski')))
        b = Gio.bus_get_sync(Gio.BusType.SESSION, None); N = 'pl.mistos.Rozmowy'
        def wolaj(m, a=None, po=None):
            def got(c, r):
                try: w = c.call_finish(r).unpack()
                except GLib.Error: w = None
                po and po(w)
            b.call(N, '/pl/mistos/Rozmowy', N, m, a, None, 0, 8000, None, got)
        def pokaz(t):
            st = json.loads(t); self.dc.stan = st; kl = (st['gotowe'], st['powod'], st.get('imie')); 
            if kl == getattr(self.dc, 'kl', None): return
            self.dc.kl = kl; self.discord(st, wolaj)
        sig = b.signal_subscribe(None, N, 'Zmiana', '/pl/mistos/Rozmowy', None, 0, lambda _c, _n, _s, _i, _m, a: pokaz(a.unpack()[0])); self.dc.connect('destroy', lambda _x: b.signal_unsubscribe(sig)); wolaj('Stan', None, lambda w: pokaz(w[0] if w else '{"gotowe": false, "powod": "brak-konta"}'))
    def discord(self, st, wolaj):
        for w in self.dc.w: self.dc.remove(w)
        jest = os.path.exists(os.path.join(GLib.get_user_data_dir(), 'mistos', 'rozmowy', 'discord.json')) or os.path.exists('/usr/share/mistos/discord-aplikacja'); p = st['powod']; w = self.dc.w = []; dod = lambda r: (self.dc.add(r), w.append(r), r)[2]; guz = lambda t, f, *k: (lambda b: (b.connect('clicked', lambda _b: f()), b)[1])(Gtk.Button(label=t, valign=Gtk.Align.CENTER, css_classes=list(k)))
        OP = {'brak-discorda': _('Połączony. Uruchom Discord, żeby zobaczyć rozmowę'), 'zgoda': _('Czeka na Twoją zgodę w Discordzie'), 'czekam-na-zgode': _('Kliknij Autoryzuj w oknie Discorda'), 'odmowa': _('Discord nie dał zgody') + (f": {st['opis']}" if st.get('opis') else ''), 'zla-aplikacja': _('Discord nie zna takiego Application ID'), 'siec': _('Brak połączenia z internetem')}
        r = dod(wiersz(_('Połączono jako {}').format(st.get('imie') or 'Discord') if st['gotowe'] else 'Discord', _('Nakładka pokazuje serwer, kanał, osoby i to, kto mówi') if st['gotowe'] else OP.get(p, _('Nie połączono')), ('emblem-ok-symbolic' if st['gotowe'] else 'call-start-symbolic', 'zielony' if st['gotowe'] else 'fiolet')))
        if jest and not st['gotowe'] and p in ('zgoda', 'odmowa', 'siec'): r.add_suffix(guz(_('Połącz'), lambda: wolaj('Polacz', GLib.Variant('(ss)', ('', ''))), 'suggested-action'))
        if jest: r.add_suffix(guz(_('Odłącz'), lambda: (wolaj('Odlacz'), setattr(self.dc, 'kl', None))))
        if st['gotowe'] or jest and p not in ('brak-konta', 'zla-aplikacja'): self.dc.set_description(None); return
        self.dc.set_description(_('Discord pokazuje rozmowy tylko programom z własnym numerem aplikacji. Zakłada się go raz i za darmo, w około dwie minuty. Dane zostają na tym komputerze.'))
        dod(wiersz(_('1. Utwórz aplikację'), _('Na stronie Discorda kliknij New Application i nazwij ją na przykład MistOS'), ('list-add-symbolic', 'niebieski'), lambda: Gio.AppInfo.launch_default_for_uri('https://discord.com/developers/applications', None), 'web-browser-symbolic'))
        dod(wiersz(_('2. Wejdź w OAuth2'), _('Dodaj adres przekierowania http://127.0.0.1, włącz Public Client i zapisz. Kliknij tutaj, żeby skopiować adres'), ('edit-copy-symbolic', 'niebieski'), lambda: (self.get_clipboard().set('http://127.0.0.1'), self.info(_('Skopiowano adres'))), 'edit-copy-symbolic'))
        e = dod(Adw.EntryRow(title=_('3. Wklej Application ID'), input_purpose=Gtk.InputPurpose.DIGITS)); x = dod(Adw.PasswordEntryRow(title=_('Client Secret (tylko gdy Public Client jest wyłączony)')))
        def polacz():
            i = e.get_text().strip()
            if not re.fullmatch(r'\d{15,22}', i): self.info(_('Application ID to długi numer ze strony General Information')); return
            self.dc.kl = None; wolaj('Polacz', GLib.Variant('(ss)', (i, x.get_text())), lambda _w: self.info(_('Teraz zajrzyj do okna Discorda i kliknij Autoryzuj')))
        k = Adw.ActionRow(title=_('4. Połącz'), subtitle=_('Discord musi być uruchomiony. Połączenie działa dla właściciela aplikacji i osób, które do niej zaprosi')); k.add_suffix(guz(_('Połącz'), polacz, 'suggested-action')); dod(k); e.connect('entry-activated', lambda _x: polacz())
    def skrotygra(self, _s):
        K = klawisze.Klucz; P = U.PULPIT
        self.grupa(_('Skróty w grze'), _('Kliknij klawisz, żeby go zmienić.'), *(klawisze.wiersz_skrotu(t, o, K(P, k), kafelek(i, c)) for t, o, k, i, c in ((_('Nakładka'), '', 'nakladka', 'input-gaming-symbolic', 'fiolet'), (_('Odbierz'), _('Gdy nikt nie dzwoni, pokazuje rozmowę'), 'skrot-rozmowa', 'call-start-symbolic', 'zielony'), (_('Rozłącz'), '', 'skrot-rozlacz', 'call-stop-symbolic', 'czerwony'), (_('Wycisz mikrofon'), '', 'skrot-mikrofon', 'audio-input-microphone-symbolic', 'pomarancz'), (_('Komunikator nad grą'), '', 'skrot-komunikator', 'user-available-symbolic', 'niebieski'), (_('Przeglądarka nad grą'), '', 'skrot-przegladarka', 'web-browser-symbolic', 'morski'))))
    def pamiec(self):
        m = {l.split(':')[0]: int(l.split()[1]) * 1024 for l in open('/proc/meminfo', encoding='ascii') if len(l.split()) > 1}; F = GLib.format_size; w = []; zaj = m['MemTotal'] - m['MemAvailable']
        r = wiersz(_('Zajęta pamięć'), f"{F(zaj)} / {F(m['MemTotal'])}", ('media-flash-symbolic', 'niebieski')); r.add_suffix(Gtk.LevelBar(max_value=m['MemTotal'], value=zaj, width_request=150, valign=Gtk.Align.CENTER)); w.append(r)
        try: dane, skomp = [int(x) for x in open('/sys/block/zram0/mm_stat', encoding='ascii').read().split()[:2]]
        except (OSError, ValueError): dane = None
        if dane is not None: w.append(wiersz(_('Pamięć skompresowana'), _('{} zmieszczone w {}').format(F(dane), F(skomp)) if dane > 5_000_000 else _('Gotowa, jeszcze niepotrzebna'), ('package-x-generic-symbolic', 'fiolet')))
        self.podmien('pamiec', _('Pamięć'), w)
        def pole(p, k):
            try: return next((l.split(None, 1)[1].strip() for l in open(f'/proc/{p}/status', encoding='utf-8') if l.startswith(k)), '')
            except OSError: return ''
        moj = str(os.getuid()); suma = {}
        for p in (x for x in os.listdir('/proc') if x.isdigit()):
            if pole(p, 'Uid:').split('\t')[0] != moj: continue
            n = pole(p, 'Name:'); kb = pole(p, 'RssAnon:').split(); suma[n] = suma.get(n, 0) + (int(kb[0]) if kb else 0)
        N = {'gnome-shell': _('Pulpit'), 'gjs': _('Ikony na pulpicie i inne'), 'python3': _('Aplikacje MistOS'), 'WebKitWebProces': _('Strony w MistWeb'), 'Isolated Web Co': 'Firefox', 'chrome': 'Chrome', 'nautilus': _('Pliki'), 'soffice.bin': 'LibreOffice'}
        self.podmien('kto', _('Najwięcej zajmują'), [wiersz(N.get(n, n), F(k * 1024), ('application-x-executable-symbolic', 'szary')) for n, k in sorted(suma.items(), key=lambda x: -x[1])[:6]], '', None)

# ---------------------------------------------------------------- Opcje programisty
JEZYKI = [('Python', 'python3', 'python', 'text/x-python', ''), ('Node.js', 'node', 'node', 'text/javascript', 'JavaScript, TypeScript'), ('Java', 'javac', 'java', 'text/x-java', 'JDK'), ('C, C++', 'g++', 'c++', 'text/x-c++src', 'GCC, make'), ('Rust', 'rustc', 'rust', 'text/rust', 'rustc, cargo'), ('Go', 'go', 'go', 'text/x-go', ''), ('PHP', 'php', 'php', 'application/x-php', ''), ('Ruby', 'ruby', 'ruby', 'application/x-ruby', ''), ('Lua', 'lua', 'lua', 'text/x-lua', ''), ('Git', 'git', 'git', 'text/x-git', '')]
class Programista(Panel):
    TYTUL, OPIS, IKONA = 'Opcje programisty', 'Kolory kodu, edytor MistCode i języki', 'mistos-kod'
    def buduj(self):
        import kod_kolory as K; self.zakladka('kolory', _('Kolory kodu'), 'preferences-color-symbolic'); g = Adw.PreferencesGroup(title=_('Zestawy'), description=_('Tak będzie wyglądał kod w MistCode.')); g.add(K.wybor_zestawu()); self.s.add(g); self.s.add(K.wiersze_kolorow())
        self.zakladka('edytor', _('Edytor'), 'document-edit-symbolic'); [self.s.add(x) for x in K.wiersze_edytora()]; self.grupa('', '', wiersz(_('Otwórz MistCode'), _('Edytor kodu z podpowiedziami'), ('text-x-script-symbolic', 'niebieski'), lambda: subprocess.Popen(['mistos-kod'], start_new_session=True)), wiersz(_('Programy do otwierania plików z kodem'), _('Domyślnie MistCode, pliki .txt otwiera Edytor tekstu'), ('emblem-default-symbolic', 'zielony'), lambda: self.get_root().otworz('programy')))
        self.zakladka('jezyki', _('Języki'), 'applications-engineering-symbolic', self.jezyki)
    def jezyki(self, _s=None):
        """Uruchamianie plikow potrzebuje jezyka; tu widac, co jest, i mozna doinstalowac jednym kliknieciem."""
        g = self.grupa(_('Zainstalowane języki'), _('Potrzebne do uruchamiania plików. Bez nich nadal możesz pisać kod.'))
        for n, pol, paczka, typ, opis in JEZYKI:
            r = Adw.ActionRow(title=n, subtitle=opis); r.add_prefix(Gtk.Image(gicon=Gio.content_type_get_icon(typ), pixel_size=32, margin_top=6, margin_bottom=6)); b = Gtk.Button(valign=Gtk.Align.CENTER); r.add_suffix(b); g.add(r)
            def stan(b=b, pol=pol): m = bool(shutil.which(pol)); b.set_label(_('Zainstalowany') if m else _('Zainstaluj')); b.set_sensitive(not m); m and b.add_css_class('flat')
            def instaluj(_x, b=b, paczka=paczka, stan=stan): b.set_sensitive(False); b.set_label(_('Instaluję…')); w_tle([['mist', 'install', paczka]], lambda ok, l, stan=stan: (stan(), None if ok else blad(self, _('Nie udało się zainstalować'), l)) and None)
            stan(); b.connect('clicked', instaluj)

STRONY = {'programista': Programista, 'wydajnosc': Wydajnosc, 'siec': Siec, 'bluetooth': Bluetooth, 'ekran': Ekran, 'dzwiek': Dzwiek, 'zasilanie': Zasilanie, 'powiadomienia': Powiadomienia, 'programy': ProgramyDomyslne, 'mysz': Mysz, 'klawiatura': Klawiatura, 'prywatnosc': Prywatnosc, 'ulatwienia': Ulatwienia, 'drukarki': Drukarki, 'system': System}
