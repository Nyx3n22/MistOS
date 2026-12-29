// Nakladka do gier (Super+G): rozmowa glosowa, przegladarka i komunikator nad gra, Start i wyszukiwarka, licznik FPS i obciazenie, dzwiek kazdego programu, muzyka, zrzut, nagrywanie.
import Clutter from 'gi://Clutter';
import Gio from 'gi://Gio';
import GLib from 'gi://GLib';
import Meta from 'gi://Meta';
import Shell from 'gi://Shell';
import St from 'gi://St';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import {MprisSource} from 'resource:///org/gnome/shell/ui/mpris.js';
import {Slider} from 'resource:///org/gnome/shell/ui/slider.js';
import {getMixerControl} from 'resource:///org/gnome/shell/ui/status/volume.js';
import {T, PION, SR, pudlo, napis, ikona, program, krotki, czyGra, czyDiscord, domyslnaPrzegladarka, komunikator, skrot, KOMUNIKATORY} from './nakl_wspolne.js';
import {NadGra} from './nadgra.js';
import {Rozmowy} from './rozmowa.js';
import {TrybGry} from './gra.js';

const PL = T(true, false);
const ruch = () => St.Settings.get().enable_animations;
const IFACE = '<node><interface name="pl.mistos.Nakladka"><method name="Przelacz"/></interface></node>';
const plik = p => { try { const [ok, b] = GLib.file_get_contents(p); return ok ? new TextDecoder().decode(b).trim() : ''; } catch { return ''; } };
const uruchom = p => { try { GLib.spawn_async(null, p, null, GLib.SpawnFlags.SEARCH_PATH, null); return true; } catch { return false; } };
const nazwaPliku = s => `${s} ${GLib.DateTime.new_now_local().format('%Y-%m-%d %H-%M-%S')}`.replaceAll('/', '-');

// ---------------------------------------------------------------- pomiary: tylko gdy cos je pokazuje
class Pomiary {
    constructor() {
        this._cpu = [0, 0]; this.karta = null; this._nv = null; this._klatki = 0; this._t = 0; this.fps = 0; this.hist = [];
        try {
            const d = Gio.File.new_for_path('/sys/class/drm').enumerate_children('standard::name', 0, null);
            for (let i; (i = d.next_file(null));) if (/^card\d+$/.test(i.get_name()) && plik(`/sys/class/drm/${i.get_name()}/device/gpu_busy_percent`) !== '') this.karta = `/sys/class/drm/${i.get_name()}/device/gpu_busy_percent`;
        } catch { /* brak karty */ }
        this.nvidia = !this.karta && GLib.find_program_in_path('nvidia-smi');
    }
    _termometr() {
        this._term = null; try { const d = Gio.File.new_for_path('/sys/class/hwmon').enumerate_children('standard::name', 0, null); for (let i; (i = d.next_file(null));) { const k = `/sys/class/hwmon/${i.get_name()}`; if (['coretemp', 'k10temp', 'zenpower', 'cpu_thermal'].includes(plik(`${k}/name`)) && plik(`${k}/temp1_input`)) { this._term = `${k}/temp1_input`; break; } } } catch { /* komputer bez czujnika */ }
        return this._term;
    }
    // liczba nowych klatek, ktore wyslalo aktywne okno: dziala dla kazdej gry, bez dodatkow w grze
    sledz() {
        const o = global.display.focus_window, a = o?.get_compositor_private(); if (!o && this._aktor) return;   // nakladka na chwile zabiera fokus, licznik zostaje przy grze
        if (a === this._aktor) return;
        this.odepnij(); this.hist = []; this._aktor = a; if (a) { this._sid = a.connect('damaged', () => this._klatki++); this._did = a.connect('destroy', () => { this._aktor = null; }); } this._klatki = 0; this._t = GLib.get_monotonic_time();
    }
    odepnij() { if (this._aktor) { this._aktor.disconnect(this._sid); this._aktor.disconnect(this._did); } this._aktor = null; this.fps = 0; }
    odczyt() {
        this.sledz(); const n = GLib.get_monotonic_time(); if (n - this._t > 5e5) { this.fps = Math.round(this._klatki * 1e6 / (n - this._t)); this._klatki = 0; this._t = n; }
        const c = plik('/proc/stat').split('\n')[0].split(/\s+/).slice(1).map(Number), razem = c.slice(0, 8).reduce((a, b) => a + b, 0), wolne = c[3] + c[4], dr = razem - this._cpu[0]; this.cpu = dr > 0 ? Math.round(100 * (1 - (wolne - this._cpu[1]) / dr)) : 0; this._cpu = [razem, wolne];
        const m = Object.fromEntries(plik('/proc/meminfo').split('\n').map(l => [l.split(':')[0], parseInt(l.split(':')[1])])); this.ram = Math.round(100 * (1 - m.MemAvailable / m.MemTotal)); this.ramGB = [(m.MemTotal - m.MemAvailable) / 1048576, m.MemTotal / 1048576];
        this.gpu = this.karta ? parseInt(plik(this.karta)) : this._nv; this.temp = this._term === undefined ? this._termometr() : this._term; this.temp = this._term ? Math.round(parseInt(plik(this._term)) / 1000) : null; this.hist.push(this.fps); if (this.hist.length > 90) this.hist.shift();
        if (this.nvidia && !this._pyta) {
            this._pyta = true; const p = Gio.Subprocess.new(['nvidia-smi', '--query-gpu=utilization.gpu', '--format=csv,noheader,nounits'], Gio.SubprocessFlags.STDOUT_PIPE | Gio.SubprocessFlags.STDERR_SILENCE);
            p.communicate_utf8_async(null, null, (_p, r) => { this._pyta = false; try { const v = parseInt(p.communicate_utf8_finish(r)[1]); this._nv = isNaN(v) ? null : v; } catch { this._nv = null; } });
        }
        return this;
    }
}

// ---------------------------------------------------------------- nagrywanie ekranu z dzwiekiem
class Nagrywanie {
    constructor(zmiana) { this.trwa = false; this._zmiana = zmiana; }
    _wolaj(metoda, arg, typ) { return new Promise((ok, zle) => Gio.DBus.session.call('org.gnome.Shell.Screencast', '/org/gnome/Shell/Screencast', 'org.gnome.Shell.Screencast', metoda, arg, new GLib.VariantType(typ), Gio.DBusCallFlags.NONE, 20000, null, (p, r) => { try { ok(p.call_finish(r).deepUnpack()); } catch (e) { zle(e); } })); }
    async start(nazwa) {
        const kat = GLib.build_filenamev([GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_VIDEOS) ?? GLib.get_home_dir(), T('Nagrania', 'Recordings')]); GLib.mkdir_with_parents(kat, 0o755);
        const cel = GLib.build_filenamev([kat, nazwaPliku(nazwa)]), mp4 = 'mp4mux name=mux fragment-duration=500 fragment-mode=first-moov-then-finalise', dzw = 'pulsesrc provide-clock=false device=@DEFAULT_MONITOR@ ! queue ! audioconvert ! audioresample ! avenc_aac bitrate=160000 ! queue ! mux. mux.';
        // najpierw karta graficzna, potem procesor, na koncu sam obraz bez dzwieku
        const proby = [`vapostproc ! vah264enc rate-control=cqp qpi=22 qpp=24 ! queue ! h264parse ! ${mp4} ${dzw}`, `videoconvert chroma-mode=none dither=none matrix-mode=output-only n-threads=%T ! queue ! x264enc speed-preset=ultrafast tune=zerolatency pass=qual quantizer=23 key-int-max=120 threads=%T ! queue ! h264parse ! ${mp4} ${dzw}`, null];
        for (const p of proby) {
            try {
                const opcje = {framerate: new GLib.Variant('i', 60), 'draw-cursor': new GLib.Variant('b', true)}; if (p) opcje.pipeline = new GLib.Variant('s', p);
                const [ok, jaki] = await this._wolaj('Screencast', new GLib.Variant('(sa{sv})', [cel, opcje]), '(bs)');
                if (ok) { this.trwa = true; this._plik = jaki; this.od = GLib.get_monotonic_time(); this._zmiana(); return true; }
            } catch (e) { console.log(`MistOS, nagrywanie: ${e.message}`); }
        }
        Main.notifyError(T('Nie udało się rozpocząć nagrywania', 'Recording could not start'), T('Sprawdź, czy jest wolne miejsce na dysku.', 'Check that there is free disk space.')); return false;
    }
    async stop() {
        if (!this.trwa) return; this.trwa = false; this._zmiana();
        try { await this._wolaj('StopScreencast', null, '(b)'); } catch { /* usluga juz skonczyla */ }
        let p = this._plik; if (p?.endsWith('.undefined')) { const d = p.replace(/\.undefined$/, '.mp4'); try { Gio.File.new_for_path(p).move(Gio.File.new_for_path(d), Gio.FileCopyFlags.NONE, null, null); p = d; } catch { /* zostaje stara nazwa */ } }
        Main.notify(T('Nagranie zapisane', 'Recording saved'), GLib.path_get_basename(p ?? ''));
    }
}

export class Nakladka {
    constructor(ust, start) {
        this._ust = ust; this._start = start; this.otwarta = false; this._pom = new Pomiary(); this._nag = new Nagrywanie(() => this._stanNagrywania());
        Main.wm.addKeybinding('nakladka', ust, Meta.KeyBindingFlags.IGNORE_AUTOREPEAT, Shell.ActionMode.NORMAL | Shell.ActionMode.OVERVIEW | Shell.ActionMode.POPUP, () => this.przelacz());
        this._dbus = Gio.DBusExportedObject.wrapJSObject(IFACE, {Przelacz: () => this.przelacz()}); this._dbus.export(Gio.DBus.session, '/pl/mistos/Nakladka');
        this._uid = ust.connect('changed::nakladka-licznik', () => this._licznik()); this._widziane = new Set();
        start.przedUruchomieniem = () => this.zamknij(); this._nad = new NadGra(ust); this._rozm = new Rozmowy(ust, this._nad); this._rozm.poRozmowie = () => this.przelacz(); this._rozm.przedOknem = () => this.zamknij(); this._tryb = new TrybGry(ust); this._tryb.sluchaj(t => this._probki(t));
        this._pid = global.display.connect('notify::focus-window', () => this._podpowiedz()); this._licznik();
    }
    zniszcz() {
        this.zamknij(true); this._probki(false); this._tryb.zniszcz(); this._rozm.zniszcz(); this._nad.zniszcz(); this._mini?.destroy(); this._mini = null; if (this._mczas) GLib.source_remove(this._mczas); this._mczas = 0; if (this._rczas) GLib.source_remove(this._rczas); if (this._hczas) GLib.source_remove(this._hczas); this._pom.odepnij(); this._nagranie?.destroy();
        if (this._nag.trwa) this._nag.stop(); Main.wm.removeKeybinding('nakladka'); this._dbus.unexport(); this._ust.disconnect(this._uid); global.display.disconnect(this._pid);
    }
    // w czasie gry klatki licza sie co sekunde, zeby po otwarciu nakladki byl gotowy wykres
    _probki(tak) { if (this._ptik) GLib.source_remove(this._ptik); this._ptik = 0; if (tak) this._ptik = GLib.timeout_add_seconds(GLib.PRIORITY_LOW, 1, () => { if (!this._mini && !this.otwarta && global.display.focus_window === this._tryb.okno) this._pom.odczyt(); return GLib.SOURCE_CONTINUE; }); }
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
        if (!chce) { this._mini?.destroy(); this._mini = null; if (!this.otwarta) this._pom.odepnij(); return; }
        if (!this._mini) {
            this._mini = pudlo('mist-licznik'); this._pola = {}; for (const k of ['FPS', 'CPU', 'GPU', 'RAM']) { const w = pudlo('mist-licznik-pole'); this._pola[k] = napis('–', 'mist-licznik-liczba'); w.add_child(napis(k, 'mist-licznik-nazwa')); w.add_child(this._pola[k]); this._mini.add_child(w); w.visible = k !== 'GPU' || !!(this._pom.karta || this._pom.nvidia); }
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
        if (Main.overview.visible) Main.overview.hide(); this._start.menu.close(); this._start.szukajka.menu.close(); const w = pod; this._app = w ? Shell.WindowTracker.get_default().get_window_app(w) : null; this._gra = this._app?.get_name() || T('Pulpit', 'Desktop'); if (!this._mini) this._pom.odczyt();
        const m = Main.layoutManager.currentMonitor ?? Main.layoutManager.primaryMonitor, a = this.aktor = new St.Widget({style_class: 'mist-nakladka', x: m.x, y: m.y, width: m.width, height: m.height, reactive: true, layout_manager: new Clutter.BinLayout(), opacity: 0});
        a.connect('button-press-event', (_a, z) => { if (global.stage.get_event_actor(z) !== a) return Clutter.EVENT_PROPAGATE; this.zamknij(); return Clutter.EVENT_STOP; }); a.connect('key-press-event', (_a, z) => { if (z.get_key_symbol() === Clutter.KEY_Escape) { this.zamknij(); return Clutter.EVENT_STOP; } return Clutter.EVENT_PROPAGATE; });
        global.compositor.disable_unredirect(); Main.layoutManager.uiGroup.add_child(a); this._grab = Main.pushModal(a, {actionMode: Shell.ActionMode.POPUP});
        if (this._grab.is_revoked?.()) { Main.popModal(this._grab); a.destroy(); global.compositor.enable_unredirect(); return; }   // gra trzyma klawiature
        this.otwarta = true; this._rozm.ukryjWidzet = true; this._rozm.odswiezWidzet(); this._pasek(a); this._lewa(a); this._prawa(a, m); this._dol(a); this._srodek(a); this._stanNagrywania(); global.stage.set_key_focus(a);
        a.ease({opacity: 255, duration: ruch() ? 160 : 0, mode: Clutter.AnimationMode.EASE_OUT_QUAD}); this._odswiez(); this._czas = GLib.timeout_add(GLib.PRIORITY_DEFAULT, 1000, () => { this._odswiez(); return GLib.SOURCE_CONTINUE; });
    }
    zamknij(odRazu = false) {
        if (!this.otwarta) return; this.otwarta = false; this._start.menu.close(); this._start.szukajka.menu.close(); GLib.source_remove(this._czas); this._mikser?.forEach(([o, i]) => o.disconnect(i)); this._mikser = null; this._mpris?.disconnectObject(this); if (!this._mini) this._pom.odepnij();
        this._rozm.ukryjWidzet = false; this._rozm.odswiezWidzet(); const a = this.aktor; this.aktor = null; Main.popModal(this._grab); this._grab = null; global.compositor.enable_unredirect();
        if (odRazu || !ruch()) a.destroy(); else a.ease({opacity: 0, duration: 130, mode: Clutter.AnimationMode.EASE_OUT_QUAD, onStopped: () => a.destroy()});
    }
    _panel(a, kl, wx, wy) { const p = pudlo(`mist-nakl-panel ${kl}`, true, {x_align: wx, y_align: wy, x_expand: true, y_expand: true, reactive: true}); a.add_child(p); return p; }
    _guzik(ikona, opis, klik, {tekst = false, stan = null} = {}) {
        const b = new St.Button({style_class: 'mist-nakl-guzik', can_focus: true, accessible_name: opis, y_align: SR}), h = pudlo('', true), i = new St.Icon({icon_name: ikona, icon_size: 20, x_align: SR}); h.add_child(i); if (tekst) h.add_child(napis(opis, 'mist-nakl-podpis', {x_align: SR})); b.set_child(h); b.ikona = i; b.podpis = h.get_last_child();
        const maluj = () => stan && b[stan() ? 'add_style_pseudo_class' : 'remove_style_pseudo_class']('checked'); b.maluj = maluj; maluj(); b.connect('clicked', () => { klik(b); maluj(); }); return b;
    }
    // gorny pasek: Start, wyszukiwarka, szybkie akcje, zegar
    _pasek(a) {
        const p = pudlo('mist-nakl-panel mist-nakl-pasek', false, {x_align: SR, y_align: Clutter.ActorAlign.START, x_expand: true, y_expand: true, reactive: true}); a.add_child(p);
        const start = pudlo('mist-nakl-start', false, {y_align: SR}), s = new St.Button({style_class: 'mist-start-przycisk', can_focus: true, accessible_name: 'Start', child: new St.Icon({icon_name: 'mistos', icon_size: 36}), y_align: SR}), sz = new St.Button({style_class: 'mist-szukaj', can_focus: true, y_align: SR}), h = pudlo(''); h.add_child(new St.Icon({icon_name: 'system-search-symbolic', icon_size: 17, y_align: SR})); h.add_child(napis(T('Szukaj', 'Search'), '')); sz.set_child(h); start.add_child(s); start.add_child(sz); start._start = s; p.add_child(start);
        s.connect('clicked', () => { this._start.przelacz(start); Main.uiGroup.set_child_above_sibling(this._start.menu.actor, null); }); start._szukaj = sz; sz.connect('clicked', () => { this._start.szukajka.przelacz(start); Main.uiGroup.set_child_above_sibling(this._start.szukajka.menu.actor, null); });
        p.add_child(new St.Widget({style_class: 'mist-nakl-kreska', y_align: SR})); const g = this._g = {}, mk = getMixerControl(), pow = new Gio.Settings({schema_id: 'org.gnome.desktop.notifications'});
        g.zrzut = this._guzik('camera-photo-symbolic', T('Zrzut', 'Screenshot'), () => this._zrzut(), {tekst: true}); g.nagraj = this._guzik('media-record-symbolic', T('Nagraj', 'Record'), () => { if (this._nag.trwa) this._nag.stop(); else { this.zamknij(); this._nag.start(this._gra); this.osiagniecia?.dodaj('nagrania'); } }, {tekst: true, stan: () => this._nag.trwa});
        g.mik = this._guzik('microphone-sensitivity-high-symbolic', T('Mikrofon', 'Microphone'), () => this._rozm.mikrofon(false), {tekst: true, stan: () => this._rozm.cicho}); g.cisza = this._guzik('notifications-disabled-symbolic', T('Cisza', 'Quiet'), () => pow.set_boolean('show-banners', !pow.get_boolean('show-banners')), {tekst: true, stan: () => !pow.get_boolean('show-banners')});
        g.licz = this._guzik('power-profile-performance-symbolic', T('Licznik', 'Counter'), () => this._ust.set_boolean('nakladka-licznik', !this._ust.get_boolean('nakladka-licznik')), {tekst: true, stan: () => this._ust.get_boolean('nakladka-licznik')}); for (const b of [g.zrzut, g.nagraj, g.mik, g.cisza, g.licz]) p.add_child(b);
        p.add_child(new St.Widget({style_class: 'mist-nakl-kreska', y_align: SR})); this._zegar = napis('', 'mist-nakl-zegar'); p.add_child(this._zegar); p.add_child(this._guzik('window-close-symbolic', T('Zamknij', 'Close'), () => this.zamknij()));
    }
    _lewa(a) {
        const p = this._panel(a, 'mist-nakl-lewa', Clutter.ActorAlign.START, SR); p.add_child(napis(T('Wydajność', 'Performance'), 'mist-nakl-tytul')); p.add_child(napis(this._gra, 'mist-nakl-cichy')); const cz = this.osiagniecia?.opis(this._app); if (cz) p.add_child(napis(cz, 'mist-nakl-cichy')); this._fps = napis('0', 'mist-nakl-fps'); const f = pudlo(''); f.add_child(this._fps); f.add_child(napis(T('klatek na sekundę', 'frames per second'), 'mist-nakl-cichy')); p.add_child(f); this._wyk = new St.DrawingArea({style_class: 'mist-nakl-wykres', height: 46}); this._wyk.connect('repaint', w => this._rysujFps(w)); p.add_child(this._wyk); this._paski = {};
        for (const [k, n] of [['cpu', T('Procesor', 'Processor')], ['gpu', T('Karta graficzna', 'Graphics card')], ['ram', T('Pamięć', 'Memory')]]) {
            if (k === 'gpu' && !this._pom.karta && !this._pom.nvidia) continue;
            const w = pudlo('mist-nakl-miara', true), h = pudlo(''), l = napis('', 'mist-nakl-liczba'); h.add_child(napis(n, '', {x_expand: true})); h.add_child(l); const tor = new St.Widget({style_class: 'mist-nakl-tor', layout_manager: new Clutter.FixedLayout()}), pas = new St.Widget({style_class: 'mist-nakl-wypelnienie', height: 6, width: 0}); tor.add_child(pas); w.add_child(h); w.add_child(tor); p.add_child(w); this._paski[k] = [l, pas];
        }
        this._profile(p);
    }
    _rysujFps(w) {
        const c = w.get_context(), [sz, wy] = w.get_surface_size(), h = this._pom.hist, m = Math.max(60, ...h) * 1.1, k = sz / 89, y = v => wy - 2 - (wy - 6) * v / m; c.setSourceRGBA(1, 1, 1, .12); c.setLineWidth(1); for (const v of [30, 60, 120, 144]) if (v < m) { c.moveTo(0, Math.round(y(v)) + .5); c.lineTo(sz, Math.round(y(v)) + .5); } c.stroke();
        if (h.length > 1) { h.forEach((v, i) => { const x = sz - (h.length - 1 - i) * k; if (i) c.lineTo(x, y(v)); else c.moveTo(x, y(v)); }); c.setSourceRGBA(1, 1, 1, .95); c.setLineWidth(1.8); c.strokePreserve(); c.lineTo(sz, wy); c.lineTo(sz - (h.length - 1) * k, wy); c.closePath(); c.setSourceRGBA(1, 1, 1, .10); c.fill(); } c.$dispose();
    }
    // srodek: rozmowa glosowa
    _srodek(a) { const k = this._rozm.karta(() => this.zamknij()); k.x_align = SR; k.y_align = Clutter.ActorAlign.END; k.x_expand = k.y_expand = true; a.add_child(k); }
    // tryb zasilania: oszczedny, zwykly, wydajny (power-profiles-daemon)
    _profile(p) {
        Gio.DBusProxy.new_for_bus(Gio.BusType.SYSTEM, Gio.DBusProxyFlags.DO_NOT_AUTO_START_AT_CONSTRUCTION, null, 'org.freedesktop.UPower.PowerProfiles', '/org/freedesktop/UPower/PowerProfiles', 'org.freedesktop.UPower.PowerProfiles', null, (_o, r) => {
            let x; try { x = Gio.DBusProxy.new_for_bus_finish(r); } catch { return; }
            const lista = x.get_cached_property('Profiles')?.recursiveUnpack().map(k => k.Profile) ?? []; if (lista.length < 2 || !this.otwarta || !p.get_parent()) return;
            const w = pudlo('mist-nakl-profile', false, {x_expand: true}), gz = {}, N = {'power-saver': T('Oszczędny', 'Saver'), balanced: T('Zwykły', 'Balanced'), performance: T('Wydajny', 'Performance')}, maluj = k => { for (const [n, b] of Object.entries(gz)) b[n === k ? 'add_style_pseudo_class' : 'remove_style_pseudo_class']('checked'); };
            for (const k of ['power-saver', 'balanced', 'performance'].filter(k => lista.includes(k))) { const b = gz[k] = new St.Button({style_class: 'mist-nakl-profil', label: N[k], can_focus: true, x_expand: true}); b.connect('clicked', () => { x.call('org.freedesktop.DBus.Properties.Set', new GLib.Variant('(ssv)', ['org.freedesktop.UPower.PowerProfiles', 'ActiveProfile', new GLib.Variant('s', k)]), 0, -1, null, null); maluj(k); }); w.add_child(b); }
            maluj(x.get_cached_property('ActiveProfile')?.unpack()); p.add_child(w);
        });
    }
    _prawa(a, m) {
        const p = this._panel(a, 'mist-nakl-prawa', Clutter.ActorAlign.END, SR); p.add_child(napis(T('Dźwięk', 'Sound'), 'mist-nakl-tytul')); const mk = getMixerControl(), lista = pudlo('mist-nakl-suwaki', true); p.add_child(lista); this._mikser = [];
        const suwak = (nazwa, ikona, s) => {
            const w = pudlo('mist-nakl-suwak', true), h = pudlo(''), maks = mk.get_vol_max_norm(), sl = new Slider(Math.min(1, s.volume / maks)), c = napis('', 'mist-nakl-liczba'), cisz = new St.Button({style_class: 'mist-nakl-cisz', can_focus: true}), ik = new St.Icon({gicon: ikona, icon_size: 18}); cisz.set_child(ik);
            const pokaz = () => { c.text = s.is_muted ? T('cisza', 'muted') : `${Math.round(100 * s.volume / maks)}%`; ik.opacity = s.is_muted ? 110 : 255; }; pokaz();
            sl.connect('notify::value', () => { if (this._cicho) return; s.volume = sl.value * maks; s.is_muted && s.change_is_muted(false); s.push_volume(); pokaz(); }); cisz.connect('clicked', () => s.change_is_muted(!s.is_muted)); h.add_child(cisz); h.add_child(napis(nazwa, 'mist-nakl-nazwa', {x_expand: true})); h.add_child(c); w.add_child(h); w.add_child(sl); lista.add_child(w);
            for (const n of ['volume', 'is-muted']) this._mikser.push([s, s.connect(`notify::${n}`, () => { this._cicho = true; sl.value = Math.min(1, s.volume / maks); this._cicho = false; pokaz(); })]);
        };
        const uloz = () => {
            if (!this.otwarta) return; const sta = this._mikser.filter(([o]) => o !== mk); sta.forEach(([o, i]) => o.disconnect(i)); this._mikser = this._mikser.filter(([o]) => o === mk); lista.destroy_all_children(); const g = mk.get_default_sink();
            if (!g) { lista.add_child(napis(T('Brak głośników', 'No speakers'), 'mist-nakl-cichy')); return; }
            suwak(T('Wszystko', 'Everything'), Gio.ThemedIcon.new('audio-volume-high-symbolic'), g); for (const s of mk.get_sink_inputs().filter(x => !x.is_event_stream && x.name).slice(0, 5)) suwak(s.name, Gio.ThemedIcon.new_with_default_fallbacks(s.get_icon_name() || 'audio-x-generic-symbolic'), s);
        };
        for (const s of ['stream-added', 'stream-removed', 'default-sink-changed', 'state-changed']) this._mikser.push([mk, mk.connect(s, uloz)]); uloz();
        const muz = pudlo('mist-nakl-muzyka', true); p.add_child(muz); this._mpris ??= new MprisSource(); const graj = () => { if (!this.otwarta) return; muz.destroy_all_children(); const x = this._mpris.players[0]; muz.visible = !!x; if (x) this._muzyka(muz, x, graj); }; this._mpris.connectObject('player-added', graj, 'player-removed', graj, this); graj();
    }
    _muzyka(muz, x, odnowa) {
        const h = pudlo('mist-nakl-utwor'), v = pudlo('', true, {x_expand: true, y_align: SR}); const u = x.trackCoverUrl; h.add_child(new St.Icon({style_class: 'mist-nakl-okladka', icon_size: 52, gicon: u?.startsWith('file:') ? Gio.FileIcon.new(Gio.File.new_for_uri(u)) : Gio.ThemedIcon.new('audio-x-generic-symbolic')})); v.add_child(napis(x.trackTitle ?? '', 'mist-nakl-nazwa')); v.add_child(napis((x.trackArtists ?? []).join(', '), 'mist-nakl-cichy')); h.add_child(v); muz.add_child(h);
        const s = pudlo('mist-nakl-sterowanie', false, {x_align: SR}), gra = x.status === 'Playing'; for (const [i, n, f, w] of [['media-skip-backward-symbolic', T('Poprzedni', 'Previous'), () => x.previous(), x.canGoPrevious], [gra ? 'media-playback-pause-symbolic' : 'media-playback-start-symbolic', T('Odtwarzaj', 'Play'), () => x.playPause(), true], ['media-skip-forward-symbolic', T('Następny', 'Next'), () => x.next(), x.canGoNext]]) { const b = this._guzik(i, n, f); b.reactive = w; b.opacity = w ? 255 : 90; s.add_child(b); }
        muz.add_child(s); const id = x.connect('changed', () => { x.disconnect(id); odnowa(); }); muz.connect('destroy', () => { try { x.disconnect(id); } catch { /* juz odpiete */ } });
    }
    // dol: programy przydatne przy graniu
    _dol(a) {
        const p = pudlo('mist-nakl-panel mist-nakl-dol', false, {x_align: SR, y_align: Clutter.ActorAlign.END, x_expand: true, y_expand: true, reactive: true}); a.add_child(p);
        const web = domyslnaPrzegladarka(this._ust), kom = this._rozm.program(), wid = new Set(), lista = [[web, 'srodek', T('Przeglądarka', 'Browser'), 'skrot-przegladarka'], [kom, null, kom?.get_name(), 'skrot-komunikator']];
        for (const i of KOMUNIKATORY) { const x = program(i); if (x && lista.length < 4) lista.push([x, null, x.get_name()]); } for (const [i, n] of [['steam', 'Steam'], ['com.spotify.Client', 'Spotify'], ['org.vinegarhq.Sober', 'Roblox'], ['mistos-ai', 'MistAI'], ['org.gnome.Nautilus', T('Pliki', 'Files')], ['mistos-zadania', T('Zadania', 'Tasks')]]) lista.push([program(i), 'srodek', n]);
        for (const [app, str, n, sk] of lista) {
            if (!app || wid.has(app.id)) continue; wid.add(app.id);
            const b = new St.Button({style_class: 'mist-nakl-guzik', can_focus: true, accessible_name: n}), v = pudlo('', true), ic = app.create_icon_texture(36); ic.x_align = SR; v.add_child(ic); v.add_child(napis(n, 'mist-nakl-podpis', {x_align: SR})); if (sk) v.add_child(napis(skrot(this._ust, sk), 'mist-nakl-skrot', {x_align: SR})); b.set_child(v); b.connect('clicked', () => { this.zamknij(); this._nad.przelacz(app, str); }); p.add_child(b);
        }
    }
    _odswiez() {
        if (!this.otwarta) return; const p = this._mini ? this._pom : this._pom.odczyt(); this._fps.text = `${p.fps}`; const TOR = 268, w = {cpu: [p.cpu, `${p.temp ? `${p.temp}°C · ` : ''}${p.cpu}%`], gpu: [p.gpu, `${p.gpu ?? '–'}%`], ram: [p.ram, `${p.ramGB[0].toFixed(1)} / ${p.ramGB[1].toFixed(1)} GB`]};
        for (const [k, [l, pas]] of Object.entries(this._paski)) { l.text = w[k][1].replaceAll('.', PL ? ',' : '.'); pas.ease({width: Math.round(TOR * Math.min(100, w[k][0] || 0) / 100), duration: ruch() ? 260 : 0, mode: Clutter.AnimationMode.EASE_OUT_QUAD}); }
        this._wyk?.queue_repaint(); this._zegar.text = GLib.DateTime.new_now_local().format('%H:%M'); Object.values(this._g).forEach(b => b.maluj());
    }
    _zrzut() {
        const kat = GLib.build_filenamev([GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_PICTURES) ?? GLib.get_home_dir(), T('Zrzuty z gier', 'Game screenshots')]); GLib.mkdir_with_parents(kat, 0o755); const p = GLib.build_filenamev([kat, `${nazwaPliku(this._gra)}.png`]); this.zamknij(true);
        GLib.timeout_add(GLib.PRIORITY_DEFAULT, 120, () => {   // jedna klatka bez nakladki
            const f = Gio.File.new_for_path(p).replace(null, false, 0, null); new Shell.Screenshot().screenshot(false, f, (o, r) => { try { o.screenshot_finish(r); f.close(null); global.display.get_sound_player().play_from_theme('screen-capture', T('Zrzut', 'Screenshot'), null); this.osiagniecia?.dodaj('zrzuty'); Main.notify(T('Zrzut zapisany', 'Screenshot saved'), GLib.path_get_basename(p)); } catch (e) { Main.notifyError(T('Nie udało się zapisać zrzutu', 'Screenshot failed'), e.message); } }); return GLib.SOURCE_REMOVE;
        });
    }
    // czerwony znacznik na gornym pasku, dopoki trwa nagrywanie
    _stanNagrywania() {
        const t = this._nag.trwa; if (this._g?.nagraj?.podpis && this.otwarta) { this._g.nagraj.podpis.text = t ? T('Zatrzymaj', 'Stop') : T('Nagraj', 'Record'); this._g.nagraj.maluj(); }
        if (t && !this._nagranie) {
            this._nagranie = new St.Button({style_class: 'panel-button mist-nagranie', can_focus: true, accessible_name: T('Zatrzymaj nagrywanie', 'Stop recording')}); const h = pudlo(''), l = napis('0:00', ''); h.add_child(new St.Icon({icon_name: 'media-record-symbolic', icon_size: 14, y_align: SR})); h.add_child(l); this._nagranie.set_child(h); this._nagranie.connect('clicked', () => this._nag.stop()); Main.panel._rightBox.insert_child_at_index(this._nagranie, 0);
            this._rczas = GLib.timeout_add_seconds(GLib.PRIORITY_DEFAULT, 1, () => { const s = Math.round((GLib.get_monotonic_time() - this._nag.od) / 1e6); l.text = `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`; return GLib.SOURCE_CONTINUE; });
        } else if (!t && this._nagranie) { GLib.source_remove(this._rczas); this._rczas = 0; this._nagranie.destroy(); this._nagranie = null; }
    }
}
