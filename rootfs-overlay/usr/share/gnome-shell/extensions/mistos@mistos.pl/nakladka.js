// Nakladka do gier (Super+G): rozmowa glosowa, przegladarka i komunikator nad gra, Start i wyszukiwarka, licznik FPS i obciazenie, dzwiek kazdego programu, muzyka, zrzut, nagrywanie.
import Clutter from 'gi://Clutter';
import Gio from 'gi://Gio';
import GLib from 'gi://GLib';
import Meta from 'gi://Meta';
import Shell from 'gi://Shell';
import St from 'gi://St';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import {MprisSource} from 'resource:///org/gnome/shell/ui/mpris.js';
import {T, SR, pudlo, napis, ikona, program, krotki, czyGra, czyDiscord, domyslnaPrzegladarka, komunikator, skrot, KOMUNIKATORY} from './nakl_wspolne.js';
import {NadGra} from './nadgra.js';
import {Rozmowy} from './rozmowa.js';
import {TrybGry} from './gra.js';
import {Pomiary, Zbior, wydajnosc, dzwiek, przechwytywanie, nadPaskiem} from './widzety.js';
import {katFilmow} from './nagrywanie.js';
import {katZrzutow} from './zrzuty.js';
import {uruchom} from './ruch.js';

const PL = T(true, false);
const ruch = () => St.Settings.get().enable_animations;
const IFACE = '<node><interface name="pl.mistos.Nakladka"><method name="Przelacz"/></interface></node>';

export class Nakladka {
    constructor(ust, start, nag, zrzuty) {
        this._ust = ust; this._start = start; this.otwarta = false; this._pom = new Pomiary(); this._nag = nag; this._zrz = zrzuty; this._nagOdp = nag.sluchaj(() => this._pasekStan()); const zb = this._zb = new Zbior(ust); zb.zamknij = () => this.zamknij(); zb.zmiana = () => { this._pasekStan(); this._tikaj(); };
        const LEWA = 28;
        Main.wm.addKeybinding('nakladka', ust, Meta.KeyBindingFlags.IGNORE_AUTOREPEAT, Shell.ActionMode.NORMAL | Shell.ActionMode.OVERVIEW | Shell.ActionMode.POPUP, () => this.przelacz());
        this._dbus = Gio.DBusExportedObject.wrapJSObject(IFACE, {Przelacz: () => this.przelacz()}); this._dbus.export(Gio.DBus.session, '/pl/mistos/Nakladka');
        this._uid = ust.connect('changed::nakladka-licznik', () => this._licznik()); this._widziane = new Set();
        start.przedUruchomieniem = () => this.zamknij(); this._nad = new NadGra(ust); this._rozm = new Rozmowy(ust, this._nad); this._rozm.poRozmowie = () => this.przelacz(); this._rozm.przedOknem = () => this.zamknij(); this._tryb = new TrybGry(ust); this._tryb.sluchaj(t => this._probki(t));
        const prawa = (m, sz) => m.width - sz - LEWA;
        zb.dodaj({id: 'wydajnosc', tytul: T('Wydajność', 'Performance'), ikona: 'utilities-system-monitor-symbolic', szer: 350, domyslnie: true, miejsce: m => [prawa(m, 350), 118], buduj: wydajnosc(this._pom, ust, () => [this._gra, this.osiagniecia?.opis(this._app)].filter(x => x).join('  ·  '), (p, w) => this._profile(p, w)), opcje: () => ust.set_boolean('nakladka-licznik', !ust.get_boolean('nakladka-licznik'))});
        zb.dodaj({id: 'przechwyt', tytul: T('Przechwytywanie', 'Capture'), ikona: 'camera-photo-symbolic', szer: 350, domyslnie: true, miejsce: (m, wy) => [prawa(m, 350), m.height - wy - 150], buduj: przechwytywanie(nag, {zrzut: () => this._zrzut(), nagraj: () => this._nagraj(), katalogi: () => [katZrzutow(T('Zrzuty z gier', 'Game screenshots')), katFilmow()]})});
        zb.dodaj({id: 'dzwiek', tytul: T('Dźwięk', 'Sound'), ikona: 'audio-volume-high-symbolic', szer: 330, domyslnie: true, miejsce: () => [LEWA, 118], buduj: dzwiek(this._rozm)});
        zb.dodaj({id: 'rozmowa', tytul: T('Rozmowa', 'Call'), ikona: 'system-users-symbolic', szer: 480, domyslnie: true, miejsce: (m, wy) => [(m.width - 480) / 2, m.height - wy - 168], buduj: (p, w) => { const k = this._rozm.karta(() => this.zamknij()); p.add_child(k); const f = () => { if (this.otwarta && w.aktor && w._y === undefined) w.ustaw(zb.monitor); }; const i = k.connect('notify::height', () => GLib.idle_add(GLib.PRIORITY_DEFAULT, () => { f(); return GLib.SOURCE_REMOVE; })); w.kasuj.push(() => k.disconnect(i)); }});
        zb.dodaj({id: 'muzyka', tytul: T('Muzyka', 'Music'), ikona: 'audio-x-generic-symbolic', szer: 330, miejsce: (m, wy) => [LEWA, m.height - wy - 150], buduj: (p, w) => this._muzykaOkno(p, w)});
        this._pid = global.display.connect('notify::focus-window', () => this._podpowiedz()); this._licznik();
    }
    zniszcz() {
        this.zamknij(true); this._zb.schowaj(true); if (this._wtik) GLib.source_remove(this._wtik); this._wtik = 0; this._probki(false); this._tryb.zniszcz(); this._rozm.zniszcz(); this._nad.zniszcz(); this._mini?.destroy(); this._mini = null; if (this._mczas) GLib.source_remove(this._mczas); this._mczas = 0; if (this._hczas) GLib.source_remove(this._hczas); this._pom.odepnij(); this._nagOdp();
        Main.wm.removeKeybinding('nakladka'); this._dbus.unexport(); this._ust.disconnect(this._uid); global.display.disconnect(this._pid);
    }
    // w czasie gry klatki licza sie co sekunde, zeby po otwarciu nakladki byl gotowy wykres
    _probki(tak) { if (this._ptik) GLib.source_remove(this._ptik); this._ptik = 0; if (tak) this._ptik = GLib.timeout_add_seconds(GLib.PRIORITY_LOW, 1, () => { if (!this._mini && !this.otwarta && !this._zb.nadGra && global.display.focus_window === this._tryb.okno) this._pom.odczyt(); return GLib.SOURCE_CONTINUE; }); }
    // pierwsza gra na pelnym ekranie w tej sesji: krotka podpowiedz
    _podpowiedz() {
        const o = global.display.focus_window; if (!o || this._podp || this._hczas) return;
        this._hczas = GLib.timeout_add_seconds(GLib.PRIORITY_LOW, 4, () => {
            this._hczas = 0; const w = global.display.focus_window;
            if (!this.otwarta && w?.is_fullscreen() && czyGra(w)) { this._podp = true; Main.osdWindowManager.showAll(Gio.ThemedIcon.new('input-gaming-symbolic'), T(`${skrot(this._ust, 'nakladka')}: nakładka do gier`, `${skrot(this._ust, 'nakladka')}: game overlay`), null, null); }
            return GLib.SOURCE_REMOVE;
        });
    }
    // ------------------------------------------------ maly licznik nad gra, takze po zamknieciu nakladki
    _licznik() {
        const chce = this._ust.get_boolean('nakladka-licznik'); if (this._mczas) { GLib.source_remove(this._mczas); this._mczas = 0; }
        if (!chce) { this._mini?.destroy(); this._mini = null; if (!this.otwarta && !this._zb.nadGra) this._pom.odepnij(); return; }
        if (!this._mini) {
            this._mini = pudlo('mist-licznik'); this._pola = {}; for (const k of ['FPS', 'CPU', 'GPU', 'RAM']) { const w = pudlo('mist-licznik-pole'); this._pola[k] = napis('–', 'mist-licznik-liczba'); w.add_child(napis(k, 'mist-licznik-nazwa')); w.add_child(this._pola[k]); this._mini.add_child(w); w.visible = k !== 'GPU' || this._pom.maGpu; }
            Main.layoutManager.addTopChrome(this._mini, {trackFullscreen: false}); this._mini.reactive = false;
        }
        const krok = () => {
            const m = Main.layoutManager.primaryMonitor, p = this._pom.odczyt(); if (!m || !this._mini) return GLib.SOURCE_CONTINUE;
            this._pola.FPS.text = `${p.fps}`; this._pola.CPU.text = `${p.cpu}%`; this._pola.RAM.text = `${p.ram}%`; this._pola.GPU.text = p.gpu === null || isNaN(p.gpu) ? '–' : `${p.gpu}%`; this._mini.set_position(m.x + m.width - this._mini.width - 14, m.y + 14 + (Main.layoutManager.primaryMonitor.inFullscreen ? 0 : Main.panel.height)); return GLib.SOURCE_CONTINUE;
        };
        krok(); this._mczas = GLib.timeout_add(GLib.PRIORITY_DEFAULT, 1000, krok);
    }
    // ------------------------------------------------ otwieranie
    przelacz() { if (this.otwarta) this.zamknij(); else { this.osiagniecia?.dodaj('nakladka'); this.otworz(); } }
    otworz() {
        if (this.otwarta || Main.sessionMode.isLocked || Main.sessionMode.isGreeter) return;
        const ost = global.display.focus_window, pod = this._nad.okno ? this._nad.gra : (ost && ost.window_type !== Meta.WindowType.DESKTOP && !/^(gjs|com\.rastersoft\.ding)$/i.test(`${ost.get_gtk_application_id?.() || ost.get_wm_class() || ''}`) ? ost : null) ?? this._nad.naEkranie(); this._nad.wroc(false);
        this._zrz?.wynik._zamknij(true); if (Main.overview.visible) Main.overview.hide(); this._start.menu.close(); this._start.szukajka.menu.close(); const w = pod; this._app = w ? Shell.WindowTracker.get_default().get_window_app(w) : null; this._gra = this._app?.get_name() || T('Pulpit', 'Desktop'); this._pom.odczyt();
        const m = Main.layoutManager.currentMonitor ?? Main.layoutManager.primaryMonitor, a = this.aktor = new St.Widget({style_class: 'mist-nakladka', x: m.x, y: m.y, width: m.width, height: m.height, reactive: true, layout_manager: new Clutter.BinLayout(), opacity: 0});
        a.connect('button-press-event', (_a, z) => { if (global.stage.get_event_actor(z) !== a) return Clutter.EVENT_PROPAGATE; this.zamknij(); return Clutter.EVENT_STOP; }); a.connect('key-press-event', (_a, z) => { if (z.get_key_symbol() === Clutter.KEY_Escape) { this.zamknij(); return Clutter.EVENT_STOP; } return Clutter.EVENT_PROPAGATE; });
        global.compositor.disable_unredirect(); Main.layoutManager.uiGroup.add_child(a); this._grab = Main.pushModal(a, {actionMode: Shell.ActionMode.POPUP});
        if (this._grab.is_revoked?.()) { Main.popModal(this._grab); a.destroy(); global.compositor.enable_unredirect(); return; }   // gra trzyma klawiature
        this.otwarta = true; this._rozm.ukryjWidzet = true; this._rozm.odswiezWidzet(); this._pasek(a); this._dol(a); const w0 = new St.Widget({layout_manager: new Clutter.FixedLayout(), x_expand: true, y_expand: true}); a.add_child(w0); this._zb.pokaz(w0, m); this._pasekStan(); global.stage.set_key_focus(a);
        a.ease({opacity: 255, duration: ruch() ? 160 : 0, mode: Clutter.AnimationMode.EASE_OUT_QUAD}); this._odswiez(); this._tikaj();
    }
    zamknij(odRazu = false) {
        if (!this.otwarta) return; this.otwarta = false; this._start.menu.close(); this._start.szukajka.menu.close(); this._zb.schowaj(); this._tikaj(); if (!this._mini && !this._zb.nadGra) this._pom.odepnij();
        this._rozm.ukryjWidzet = false; this._rozm.odswiezWidzet(); const a = this.aktor; this.aktor = null; Main.popModal(this._grab); this._grab = null; global.compositor.enable_unredirect();
        if (odRazu || !ruch()) a.destroy(); else a.ease({opacity: 0, duration: 130, mode: Clutter.AnimationMode.EASE_OUT_QUAD, onStopped: () => a.destroy()});
    }
    // co sekunde: zegar na pasku i okienka, takze te przypiete nad gra
    _tikaj() { const trzeba = this.otwarta || this._zb.nadGra; if (!trzeba && this._wtik) { GLib.source_remove(this._wtik); this._wtik = 0; } else if (trzeba && !this._wtik) this._wtik = GLib.timeout_add(GLib.PRIORITY_DEFAULT, 1000, () => { this._zb.tik(); this._odswiez(); return GLib.SOURCE_CONTINUE; }); }
    _nagraj() { if (this._nag.trwa) { this._nag.stop(); return; } this.zamknij(); this._nag.start({nazwa: this._gra}); this.osiagniecia?.dodaj('nagrania'); }
    _guzik(ikona, opis, klik, {tekst = false, stan = null} = {}) {
        const b = new St.Button({style_class: 'mist-nakl-guzik', can_focus: true, accessible_name: opis, y_align: SR}), h = pudlo('', true), i = new St.Icon({icon_name: ikona, icon_size: 20, x_align: SR}); h.add_child(i); if (tekst) h.add_child(napis(opis, 'mist-nakl-podpis', {x_align: SR})); b.set_child(h); b.ikona = i; b.podpis = h.get_last_child();
        const maluj = () => stan && b[stan() ? 'add_style_pseudo_class' : 'remove_style_pseudo_class']('checked'); b.maluj = maluj; maluj(); b.connect('clicked', () => { klik(b); maluj(); }); return b;
    }
    // gorny pasek: Start, wyszukiwarka, przelaczniki okienek, zegar, bateria i ustawienia
    _pasek(a) {
        const kol = pudlo('', true, {x_align: SR, y_align: Clutter.ActorAlign.START, x_expand: true, y_expand: true}), p = pudlo('mist-nakl-panel mist-nakl-pasek', false, {reactive: true, x_align: SR}); a.add_child(kol); kol.add_child(p); const podp = this._podpis = napis('', 'mist-nakl-dymek', {x_align: SR, opacity: 0}); kol.add_child(podp);
        const start = pudlo('mist-nakl-start', false, {y_align: SR}), s = new St.Button({style_class: 'mist-start-przycisk', can_focus: true, accessible_name: 'Start', child: new St.Icon({icon_name: 'mistos', icon_size: 30}), y_align: SR}), sz = new St.Button({style_class: 'mist-szukaj', can_focus: true, y_align: SR}), h = pudlo(''); h.add_child(new St.Icon({icon_name: 'system-search-symbolic', icon_size: 16, y_align: SR})); h.add_child(napis(T('Szukaj', 'Search'), '')); sz.set_child(h); start.add_child(s); start.add_child(sz); start._start = s; p.add_child(start);
        s.connect('clicked', () => { this._start.przelacz(start); Main.uiGroup.set_child_above_sibling(this._start.menu.actor, null); }); start._szukaj = sz; sz.connect('clicked', () => { this._start.szukajka.przelacz(start); Main.uiGroup.set_child_above_sibling(this._start.szukajka.menu.actor, null); });
        const kreska = () => p.add_child(new St.Widget({style_class: 'mist-nakl-kreska', y_align: SR})), guz = (ik, t, f) => { const b = this._guzik(ik, t, f); b.add_style_class_name('mist-nakl-ikona'); b.ikona.icon_size = 19; b.connect('notify::hover', () => { if (b.hover) podp.text = t; podp.remove_all_transitions(); podp.ease({opacity: b.hover ? 255 : 0, duration: ruch() ? 110 : 0}); }); p.add_child(b); return b; }; kreska(); this._g = {};
        for (const x of this._zb.w.values()) this._g[x.id] = guz(x.ikona, x.tytul, () => this._zb.przelacz(x.id)); const pow = this._pow ??= new Gio.Settings({schema_id: 'org.gnome.desktop.notifications'}); this._g.cisza = guz('notifications-disabled-symbolic', T('Cisza: bez powiadomień', 'Quiet: no notifications'), () => { pow.set_boolean('show-banners', !pow.get_boolean('show-banners')); this._pasekStan(); }); this._g.licznik = guz('power-profile-performance-symbolic', T('Licznik w rogu gry', 'Counter in the corner'), () => { this._ust.set_boolean('nakladka-licznik', !this._ust.get_boolean('nakladka-licznik')); this._pasekStan(); });
        kreska(); this._zegar = napis('', 'mist-nakl-zegar'); p.add_child(this._zegar); this._bat = new St.Icon({icon_size: 18, y_align: SR, visible: false}); p.add_child(this._bat); const up = Main.panel.statusArea.quickSettings?._system?._systemItem?.powerToggle?._proxy ?? null; this._up = up;
        guz('emblem-system-symbolic', T('Ustawienia nakładki', 'Overlay settings'), () => { this.zamknij(); uruchom('mistos-ustawienia', 'wydajnosc:nadgra'); }); guz('window-close-symbolic', T('Zamknij', 'Close'), () => this.zamknij());
    }
    _pasekStan() { if (!this.otwarta || !this._g) return; const m = (b, t) => b?.[t ? 'add_style_pseudo_class' : 'remove_style_pseudo_class']('checked'); for (const x of this._zb.w.values()) m(this._g[x.id], x.otwarty); m(this._g.cisza, !this._pow.get_boolean('show-banners')); m(this._g.licznik, this._ust.get_boolean('nakladka-licznik')); this._g.przechwyt?.[this._nag.trwa ? 'add_style_class_name' : 'remove_style_class_name']('nagrywa'); }
    // tryb zasilania: oszczedny, zwykly, wydajny (power-profiles-daemon)
    _profile(p, wid) {
        Gio.DBusProxy.new_for_bus(Gio.BusType.SYSTEM, Gio.DBusProxyFlags.DO_NOT_AUTO_START_AT_CONSTRUCTION, null, 'org.freedesktop.UPower.PowerProfiles', '/org/freedesktop/UPower/PowerProfiles', 'org.freedesktop.UPower.PowerProfiles', null, (_o, r) => {
            let x; try { x = Gio.DBusProxy.new_for_bus_finish(r); } catch { return; }
            const lista = x.get_cached_property('Profiles')?.recursiveUnpack().map(k => k.Profile) ?? []; if (lista.length < 2 || !this.otwarta || !wid.aktor || !p.get_stage()) return;
            const w = pudlo('mist-nakl-profile', false, {x_expand: true}), gz = {}, N = {'power-saver': T('Oszczędny', 'Saver'), balanced: T('Zwykły', 'Balanced'), performance: T('Wydajny', 'Performance')}, maluj = k => { for (const [n, b] of Object.entries(gz)) b[n === k ? 'add_style_pseudo_class' : 'remove_style_pseudo_class']('checked'); };
            for (const k of ['power-saver', 'balanced', 'performance'].filter(k => lista.includes(k))) { const b = gz[k] = new St.Button({style_class: 'mist-nakl-profil', label: N[k], can_focus: true, x_expand: true}); b.connect('clicked', () => { x.call('org.freedesktop.DBus.Properties.Set', new GLib.Variant('(ssv)', ['org.freedesktop.UPower.PowerProfiles', 'ActiveProfile', new GLib.Variant('s', k)]), 0, -1, null, null); maluj(k); }); w.add_child(b); }
            maluj(x.get_cached_property('ActiveProfile')?.unpack()); p.add_child(w); wid.ustaw(this._zb.monitor);
        });
    }
    _muzykaOkno(p, w) {
        this._mpris ??= new MprisSource(); const graj = () => { if (!p.get_stage() && p.get_n_children()) return; p.destroy_all_children(); const x = this._mpris.players[0], muz = pudlo('mist-nakl-muzyka', true); if (x) { p.add_child(muz); this._muzyka(muz, x, graj); } else { muz.destroy(); p.add_child(napis(T('Nic teraz nie gra', 'Nothing is playing'), 'mist-nakl-cichy')); } };
        this._mpris.connectObject('player-added', graj, 'player-removed', graj, w); w.kasuj.push(() => this._mpris?.disconnectObject(w)); graj();
    }
    _muzyka(muz, x, odnowa) {
        const h = pudlo('mist-nakl-utwor'), v = pudlo('', true, {x_expand: true, y_align: SR}); const u = x.trackCoverUrl; h.add_child(new St.Icon({style_class: 'mist-nakl-okladka', icon_size: 52, gicon: u?.startsWith('file:') ? Gio.FileIcon.new(Gio.File.new_for_uri(u)) : Gio.ThemedIcon.new('audio-x-generic-symbolic')})); v.add_child(napis(x.trackTitle ?? '', 'mist-nakl-nazwa')); v.add_child(napis((x.trackArtists ?? []).join(', '), 'mist-nakl-cichy')); h.add_child(v); muz.add_child(h);
        const s = pudlo('mist-nakl-sterowanie', false, {x_align: SR}), gra = x.status === 'Playing'; for (const [i, n, f, w] of [['media-skip-backward-symbolic', T('Poprzedni', 'Previous'), () => x.previous(), x.canGoPrevious], [gra ? 'media-playback-pause-symbolic' : 'media-playback-start-symbolic', T('Odtwarzaj', 'Play'), () => x.playPause(), true], ['media-skip-forward-symbolic', T('Następny', 'Next'), () => x.next(), x.canGoNext]]) { const b = this._guzik(i, n, f); b.reactive = w; b.opacity = w ? 255 : 90; s.add_child(b); }
        muz.add_child(s); const id = x.connect('changed', () => { x.disconnect(id); odnowa(); }); muz.connect('destroy', () => { try { x.disconnect(id); } catch { /* juz odpiete */ } });
    }
    // dol: programy przydatne przy graniu
    _dol(a) {
        const p = pudlo('mist-nakl-panel mist-nakl-dol', false, {x_align: SR, y_align: Clutter.ActorAlign.END, x_expand: true, y_expand: true, reactive: true, style: `margin-bottom: ${34 + nadPaskiem(Main.layoutManager.currentMonitor ?? Main.layoutManager.primaryMonitor)}px;`}); a.add_child(p);
        const web = domyslnaPrzegladarka(this._ust), kom = this._rozm.program(), wid = new Set(), lista = [[web, 'srodek', T('Przeglądarka', 'Browser'), 'skrot-przegladarka'], [kom, null, kom?.get_name(), 'skrot-komunikator']];
        for (const i of KOMUNIKATORY) { const x = program(i); if (x && lista.length < 4) lista.push([x, null, x.get_name()]); } for (const [i, n] of [['steam', 'Steam'], ['com.spotify.Client', 'Spotify'], ['org.vinegarhq.Sober', 'Roblox'], ['mistos-ai', 'MistAI'], ['org.gnome.Nautilus', T('Pliki', 'Files')], ['mistos-zadania', T('Zadania', 'Tasks')]]) lista.push([program(i), 'srodek', n]);
        for (const [app, str, n, sk] of lista) {
            if (!app || wid.has(app.id)) continue; wid.add(app.id);
            const b = new St.Button({style_class: 'mist-nakl-guzik', can_focus: true, accessible_name: n}), v = pudlo('', true), ic = app.create_icon_texture(36); ic.x_align = SR; v.add_child(ic); v.add_child(napis(n, 'mist-nakl-podpis', {x_align: SR})); if (sk) v.add_child(napis(skrot(this._ust, sk), 'mist-nakl-skrot', {x_align: SR})); b.set_child(v); b.connect('clicked', () => { this.zamknij(); this._nad.przelacz(app, str); }); p.add_child(b);
        }
    }
    _odswiez() {
        if (!this.otwarta) return; this._zegar.text = GLib.DateTime.new_now_local().format('%H:%M'); const u = this._up; if (u?.IsPresent) { this._bat.visible = true; this._bat.icon_name = u.IconName || 'battery-symbolic'; }
    }
    _zrzut() {
        this.zamknij(true); const kat = katZrzutow(T('Zrzuty z gier', 'Game screenshots')), m = Main.layoutManager.currentMonitor ?? Main.layoutManager.primaryMonitor;
        GLib.timeout_add(GLib.PRIORITY_DEFAULT, 120, () => {   // jedna klatka bez nakladki
            new Shell.Screenshot().screenshot_stage_to_content().then(([c, sk]) => this._zrz.zapiszObraz(c.get_texture(), [m.x, m.y, m.width, m.height].map(v => v * sk), sk, null, 0, 0, 1, kat, this._gra)).catch(e => Main.notifyError(T('Nie udało się zapisać zrzutu', 'Screenshot failed'), e.message)); return GLib.SOURCE_REMOVE;
        });
    }
}
