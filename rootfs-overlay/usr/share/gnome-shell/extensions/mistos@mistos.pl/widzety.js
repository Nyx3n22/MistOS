// Okienka nakladki do gier: kazde ma belke, da sie je przesunac, przypiac nad gra i zamknac. Uklad zapamietuje klucz nakladka-widzety.
import Clutter from 'gi://Clutter';
import Gio from 'gi://Gio';
import GLib from 'gi://GLib';
import Shell from 'gi://Shell';
import St from 'gi://St';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import {Slider} from 'resource:///org/gnome/shell/ui/slider.js';
import {getMixerControl} from 'resource:///org/gnome/shell/ui/status/volume.js';
import {T, SR, pudlo, napis, ikona} from './nakl_wspolne.js';
import {ruch, uruchom} from './ruch.js';
import {okladka} from './nagrywanie.js';

const plik = p => { try { const [ok, b] = GLib.file_get_contents(p); return ok ? new TextDecoder().decode(b).trim() : ''; } catch { return ''; } };
const lb = (x, m = 0) => x.toFixed(m).replace('.', T(',', '.')), PL_K = T(true, false);

// ---------------------------------------------------------------- pomiary: tylko gdy cos je pokazuje
const ILE = 60;   // sekund na wykresie
export class Pomiary {
    constructor() {
        this._cpu = [0, 0]; this.karta = null; this._nv = {}; this._klatki = 0; this._t = 0; this.fps = 0; this.h = {cpu: [], gpu: [], vram: [], ram: [], fps: []};
        try { const d = Gio.File.new_for_path('/sys/class/drm').enumerate_children('standard::name', 0, null); for (let i; (i = d.next_file(null));) { const k = `/sys/class/drm/${i.get_name()}/device`; if (/^card\d+$/.test(i.get_name()) && plik(`${k}/gpu_busy_percent`) !== '') this.karta = k; } } catch { /* brak karty */ }
        this.nvidia = !this.karta && GLib.find_program_in_path('nvidia-smi');
    }
    get maGpu() { return !!(this.karta || this.nvidia); }
    _termometr() {
        this._term = null; try { const d = Gio.File.new_for_path('/sys/class/hwmon').enumerate_children('standard::name', 0, null); for (let i; (i = d.next_file(null));) { const k = `/sys/class/hwmon/${i.get_name()}`; if (['coretemp', 'k10temp', 'zenpower', 'cpu_thermal'].includes(plik(`${k}/name`)) && plik(`${k}/temp1_input`)) { this._term = `${k}/temp1_input`; break; } } } catch { /* komputer bez czujnika */ }
    }
    // liczba nowych klatek, ktore wyslalo aktywne okno: dziala dla kazdej gry, bez dodatkow w grze
    sledz() {
        const o = global.display.focus_window, a = o?.get_compositor_private(); if (!o && this._aktor) return;   // nakladka na chwile zabiera fokus, licznik zostaje przy grze
        if (a === this._aktor) return; this.odepnij(); this.h.fps = []; this._aktor = a; if (a) { this._sid = a.connect('damaged', () => this._klatki++); this._did = a.connect('destroy', () => { this._aktor = null; }); } this._klatki = 0; this._t = GLib.get_monotonic_time();
    }
    odepnij() { if (this._aktor) { this._aktor.disconnect(this._sid); this._aktor.disconnect(this._did); } this._aktor = null; this.fps = 0; }
    odczyt() {
        const n = GLib.get_monotonic_time(); if (n - (this._ost ?? 0) < 6e5) return this; this._ost = n;   // kilka okienek naraz czyta ten sam pomiar
        this.sledz(); if (n - this._t > 5e5) { this.fps = Math.round(this._klatki * 1e6 / (n - this._t)); this._klatki = 0; this._t = n; }
        const c = plik('/proc/stat').split('\n')[0].split(/\s+/).slice(1).map(Number), razem = c.slice(0, 8).reduce((a, b) => a + b, 0), wolne = c[3] + c[4], dr = razem - this._cpu[0]; this.cpu = dr > 0 && this._cpu[0] ? Math.round(100 * (1 - (wolne - this._cpu[1]) / dr)) : this.cpu ?? 0; this._cpu = [razem, wolne];
        const m = Object.fromEntries(plik('/proc/meminfo').split('\n').map(l => [l.split(':')[0], parseInt(l.split(':')[1])])); this.ram = Math.round(100 * (1 - m.MemAvailable / m.MemTotal)); this.ramGB = [(m.MemTotal - m.MemAvailable) / 1048576, m.MemTotal / 1048576];
        const mhz = parseInt(plik('/sys/devices/system/cpu/cpu0/cpufreq/scaling_cur_freq')) / 1e6 || parseFloat(/cpu MHz\s*:\s*([\d.]+)/.exec(plik('/proc/cpuinfo'))?.[1]) / 1000; this.ghz = mhz || null;
        if (this._term === undefined) this._termometr(); this.temp = this._term ? Math.round(parseInt(plik(this._term)) / 1000) : null;
        if (this.karta) { this.gpu = parseInt(plik(`${this.karta}/gpu_busy_percent`)); const u = parseInt(plik(`${this.karta}/mem_info_vram_used`)), r = parseInt(plik(`${this.karta}/mem_info_vram_total`)); this.vramGB = r ? [u / 1073741824, r / 1073741824] : null; } else { this.gpu = this._nv.gpu ?? null; this.vramGB = this._nv.vram ?? null; }
        this.vram = this.vramGB ? Math.round(100 * this.vramGB[0] / this.vramGB[1]) : null;
        for (const k of Object.keys(this.h)) { this.h[k].push(this[k] ?? 0); if (this.h[k].length > ILE) this.h[k].shift(); }
        if (this.nvidia && !this._pyta) {
            this._pyta = true; const p = Gio.Subprocess.new(['nvidia-smi', '--query-gpu=utilization.gpu,memory.used,memory.total', '--format=csv,noheader,nounits'], Gio.SubprocessFlags.STDOUT_PIPE | Gio.SubprocessFlags.STDERR_SILENCE);
            p.communicate_utf8_async(null, null, (_p, r) => { this._pyta = false; try { const [g, u, w] = p.communicate_utf8_finish(r)[1].split(',').map(parseFloat); this._nv = isNaN(g) ? {} : {gpu: g, vram: w ? [u / 1024, w / 1024] : null}; } catch { this._nv = {}; } });
        }
        return this;
    }
}

// ---------------------------------------------------------------- okienko
export class Widzet {
    // opis: {id, tytul, ikona, szer, miejsce: m => [x, y], buduj: (srodek, widzet) => void, opcje?: fn}
    constructor(zb, opis) {
        this.zb = zb; Object.assign(this, opis); const s = zb.stan[this.id] ?? {}; this.otwarty = s.o ?? opis.domyslnie ?? false; this.przypiety = s.p ?? false; this._x = s.x; this._y = s.y; this.kasuj = [];
    }
    zapisz() { this.zb.stan[this.id] = {o: this.otwarty, p: this.przypiety, x: this._x, y: this._y}; this.zb.zapisz(); }
    postaw() {
        const a = this.aktor = pudlo('mist-nakl-panel mist-wid', true, {reactive: true}); a.width = this.szer; const b = this.belka = pudlo('mist-wid-belka', false, {reactive: true}); b.add_child(ikona(this.ikona, 16)); b.add_child(napis(this.tytul, 'mist-wid-tytul', {x_expand: true}));
        const g = (ik, t, f) => { const x = new St.Button({style_class: 'mist-wid-guzik', can_focus: true, accessible_name: t, y_align: SR, child: ikona(ik, 14)}); x.connect('clicked', () => f(x)); b.add_child(x); return x; };
        if (this.opcje) g('preferences-other-symbolic', T('Opcje', 'Options'), () => this.opcje(this)); this._pin = g('view-pin-symbolic', T('Przypnij nad grą', 'Pin over the game'), () => { this.przypiety = !this.przypiety; this._malujPin(); this.zapisz(); }); g('window-close-symbolic', T('Zamknij', 'Close'), () => this.zb.przelacz(this.id));
        this._malujPin(); a.add_child(b); this.srodek = pudlo('mist-wid-srodek', true); a.add_child(this.srodek); this.buduj(this.srodek, this); this._ciagnij(); return a;
    }
    _malujPin() { this._pin[this.przypiety ? 'add_style_pseudo_class' : 'remove_style_pseudo_class']('checked'); }
    odnow() { this._zwolnij(); this.srodek.destroy_all_children(); this.buduj(this.srodek, this); }
    _zwolnij() { this.kasuj.forEach(f => { try { f(); } catch { /* juz odpiete */ } }); this.kasuj = []; this.tyk = null; }
    // polozenie w ulamkach ekranu, zeby przetrwalo zmiane rozdzielczosci
    ustaw(m) {
        const [, wy] = this.aktor.get_preferred_height(this.szer), [dx, dy] = this.miejsce({width: m.width, height: m.height - nadPaskiem(m)}, wy); const x = this._x === undefined ? dx : m.width * this._x, y = this._y === undefined ? dy : m.height * this._y;
        this.aktor.set_position(Math.round(Math.max(6, Math.min(m.width - this.szer - 6, x))), Math.round(Math.max(6, Math.min(m.height - wy - 6, y))));
    }
    _ciagnij() {
        const b = this.belka; let od = null, ch = null; const T0 = z => z.get_coords();
        b.connect('button-press-event', (_a, z) => { const [x, y] = T0(z); od = [x - this.aktor.x, y - this.aktor.y]; ch = global.stage.grab(b); this.aktor.get_parent()?.set_child_above_sibling(this.aktor, null); return Clutter.EVENT_STOP; });
        b.connect('motion-event', (_a, z) => { if (!od) return Clutter.EVENT_PROPAGATE; const [x, y] = T0(z), m = this.zb.monitor; this._x = (x - od[0]) / m.width; this._y = (y - od[1]) / m.height; this.ustaw(m); return Clutter.EVENT_STOP; });
        b.connect('button-release-event', () => { if (!od) return Clutter.EVENT_PROPAGATE; od = null; ch?.dismiss(); ch = null; const m = this.zb.monitor; this._x = this.aktor.x / m.width; this._y = this.aktor.y / m.height; this.zapisz(); return Clutter.EVENT_STOP; });
    }
    // przypiete zostaje nad gra: bez belki i bez reagowania na mysz
    nadGre(tak) { this.belka.visible = !tak; this.aktor[tak ? 'add_style_class_name' : 'remove_style_class_name']('przypiety'); Shell.util_set_hidden_from_pick(this.aktor, tak); this.aktor.opacity = tak ? Math.round(2.55 * this.zb.krycie) : 255; }
    zdejmij() { this._zwolnij(); this.aktor?.destroy(); this.aktor = this.srodek = this.belka = null; }
}

export class Zbior {
    constructor(ust) { this._ust = ust; this.w = new Map(); try { this.stan = JSON.parse(ust.get_string('nakladka-widzety')) || {}; } catch { this.stan = {}; } this.warstwa = null; }
    get krycie() { return this._ust.get_int('nakladka-krycie'); }
    get monitor() { return this._mon ?? Main.layoutManager.primaryMonitor; }
    dodaj(o) { this.w.set(o.id, new Widzet(this, o)); }
    zapisz() { this._ust.set_string('nakladka-widzety', JSON.stringify(this.stan)); }
    get nadGra() { return [...this.w.values()].some(x => x.aktor && x.otwarty && x.przypiety); }
    pokaz(warstwa, m) { this._mon = m; this.warstwa = warstwa; for (const x of this.w.values()) { if (!x.otwarty) continue; if (x.aktor) { this._zChrome(x); x.nadGre(false); } else x.postaw(); warstwa.add_child(x.aktor); x.ustaw(m); } }
    _zChrome(x) { Main.layoutManager.removeChrome(x.aktor); x.aktor.get_parent()?.remove_child(x.aktor); }
    _doChrome(x) { x.aktor.get_parent()?.remove_child(x.aktor); Main.layoutManager.addTopChrome(x.aktor, {trackFullscreen: false}); x.nadGre(true); const m = this.monitor; x.aktor.set_position(m.x + x.aktor.x, m.y + x.aktor.y); }
    schowaj(wszystko = false) { for (const x of this.w.values()) if (x.aktor) { if (!wszystko && x.przypiety && x.otwarty) this._doChrome(x); else { if (!this.warstwa) Main.layoutManager.removeChrome(x.aktor); x.zdejmij(); } } this.warstwa = null; this.zmiana?.(); }
    przelacz(id) { const x = this.w.get(id); if (!x || !this.warstwa) return; x.otwarty = !x.otwarty; if (x.otwarty) { x.postaw(); this.warstwa.add_child(x.aktor); x.ustaw(this.monitor); if (ruch()) { x.aktor.opacity = 0; x.aktor.ease({opacity: 255, duration: 140, mode: Clutter.AnimationMode.EASE_OUT_QUAD}); } } else x.zdejmij(); x.zapisz(); this.zmiana?.(); }
    domyslne() { this.stan = {}; this.zapisz(); }
    tik() { for (const x of this.w.values()) if (x.aktor) x.tyk?.(); }
}

// ---------------------------------------------------------------- Wydajnosc
// na pulpicie (bez gry na caly ekran) okienka u dolu staja nad paskiem zadan, a nie na nim
export function nadPaskiem(m) { if (m.inFullscreen) return 0; const o = Main.layoutManager.getWorkAreaForMonitor(m.index); return Math.max(0, m.y + m.height - o.y - o.height - 18); }
export function wydajnosc(pom, ust, podpis, profile) {
    const POLA = [['cpu', 'CPU', T('Procesor', 'Processor')], ['gpu', 'GPU', T('Karta graficzna', 'Graphics card')], ['vram', 'VRAM', T('Pamięć karty', 'Graphics memory')], ['ram', 'RAM', T('Pamięć', 'Memory')], ['fps', T('Kl./s', 'FPS'), T('Klatki na sekundę', 'Frames per second')]];
    return (s, w) => {
        pom.odczyt(); let wyb = w._wyb ?? 'cpu'; const h = pudlo('mist-wyd'), lewa = pudlo('mist-wyd-lista', true), prawa = pudlo('mist-wyd-prawa', true, {x_expand: true}), g = {}; h.add_child(lewa); h.add_child(prawa); s.add_child(h);
        for (const [k, n, opis] of POLA) { const b = g[k] = new St.Button({style_class: 'mist-wyd-poz', can_focus: true, accessible_name: opis}), r = pudlo('', false, {x_expand: true}); r.add_child(napis(n, '', {x_expand: true})); b.l = napis('', 'mist-nakl-liczba'); r.add_child(b.l); b.set_child(r); b.connect('clicked', () => { wyb = w._wyb = k; tyk(); }); lewa.add_child(b); }
        const gora = pudlo(''), duza = napis('', 'mist-wyd-duza', {x_expand: true}), maks = napis('100', 'mist-nakl-cichy', {y_align: Clutter.ActorAlign.START}), pod = napis('', 'mist-nakl-cichy'), wyk = new St.DrawingArea({style_class: 'mist-wyd-wykres', height: 74, x_expand: true}), dol = pudlo(''); gora.add_child(duza); gora.add_child(maks); prawa.add_child(gora); prawa.add_child(pod); prawa.add_child(wyk); dol.add_child(napis(T('60 sekund', '60 seconds'), 'mist-nakl-cichy', {x_expand: true})); dol.add_child(napis('0', 'mist-nakl-cichy')); prawa.add_child(dol);
        const skala = () => wyb === 'fps' ? Math.max(60, ...[60, 75, 120, 144, 165, 240, 360].filter((x, i, l) => (l[i - 1] ?? 0) < Math.max(...pom.h.fps, 1))) : 100;
        wyk.connect('repaint', a => { const c = a.get_context(), [sz, wy] = a.get_surface_size(), d = pom.h[wyb], m = skala(), k = sz / (ILE - 1), y = v => wy - 1 - (wy - 4) * Math.min(1, v / m); c.setLineWidth(1); c.setSourceRGBA(1, 1, 1, .10); for (const p of [.25, .5, .75]) { c.moveTo(0, Math.round(wy * p) + .5); c.lineTo(sz, Math.round(wy * p) + .5); } c.stroke();
            if (d.length > 1) { d.forEach((v, i) => { const x = sz - (d.length - 1 - i) * k; if (i) c.lineTo(x, y(v)); else c.moveTo(x, y(v)); }); c.setSourceRGBA(.36, .72, 1, 1); c.setLineWidth(1.8); c.strokePreserve(); c.lineTo(sz, wy); c.lineTo(sz - (d.length - 1) * k, wy); c.closePath(); c.setSourceRGBA(.36, .72, 1, .22); c.fill(); } c.$dispose(); });
        const opis = napis(podpis() ?? '', 'mist-nakl-cichy'); opis.visible = !!opis.text; s.add_child(opis); profile(s, w);
        const tyk = () => {
            pom.odczyt(); const W = {cpu: `${pom.cpu}%`, gpu: pom.gpu === null || isNaN(pom.gpu) ? '–' : `${pom.gpu}%`, vram: pom.vram === null ? '–' : `${pom.vram}%`, ram: `${pom.ram}%`, fps: `${pom.fps}`}, D = {cpu: [pom.ghz ? `${lb(pom.ghz, 2)} GHz` : '', pom.temp ? `${pom.temp}°C` : ''], gpu: [pom.maGpu ? '' : T('Ta karta nie podaje obciążenia', 'This card does not report load')], vram: [pom.vramGB ? `${lb(pom.vramGB[0], 1)} / ${lb(pom.vramGB[1], 1)} GB` : T('Brak danych', 'No data')], ram: [`${lb(pom.ramGB[0], 1)} / ${lb(pom.ramGB[1], 1)} GB`], fps: [pom.h.fps.length > 5 ? T(`średnio ${Math.round(pom.h.fps.reduce((a, b) => a + b, 0) / pom.h.fps.length)}`, `average ${Math.round(pom.h.fps.reduce((a, b) => a + b, 0) / pom.h.fps.length)}`) : '']};
            for (const [k, b] of Object.entries(g)) { b.l.text = W[k]; b[k === wyb ? 'add_style_pseudo_class' : 'remove_style_pseudo_class']('checked'); } duza.text = W[wyb]; pod.text = D[wyb].filter(x => x).join('  ·  ') || ' '; maks.text = `${skala()}`; wyk.queue_repaint();
        };
        w.tyk = tyk; tyk();
    };
}

// ---------------------------------------------------------------- Dzwiek
export function dzwiek(rozm) {
    return (s, w) => {
        const mk = getMixerControl(), maks = mk.get_vol_max_norm(); let cicho = false, wybor = null; const sl = [], pol = (o, n, f) => { const i = o.connect(n, f); sl.push(() => o.disconnect(i)); }, stare = () => { sl.splice(0).forEach(f => { try { f(); } catch { /* strumien juz zniknal */ } }); }; w.kasuj.push(stare);
        const duzy = (ik, t, tak, f) => { const b = new St.Button({style_class: 'mist-dzw-duzy', can_focus: true, x_expand: true}), h = pudlo('', false, {x_align: SR}); h.add_child(ikona(ik, 16)); h.add_child(napis(t, '')); b.set_child(h); if (tak) b.add_style_pseudo_class('checked'); b.connect('clicked', f); return b; };
        const suwak = (cel, ik, x, nazwa = null) => {
            const r = pudlo('mist-dzw-suwak'), c = napis('', 'mist-nakl-liczba mist-dzw-ile'), z = new Slider(Math.min(1, x.volume / maks)), i = new St.Button({style_class: 'mist-nakl-cisz', can_focus: true, y_align: SR, child: ik instanceof Gio.Icon ? new St.Icon({gicon: ik, icon_size: 17}) : ikona(ik, 17)}); z.x_expand = true; z.y_align = SR; z.accessible_name = nazwa ?? ''; const pokaz = () => { c.text = `${Math.round(100 * x.volume / maks)}`; i.opacity = c.opacity = x.is_muted ? 110 : 255; }; pokaz(); i.connect('clicked', () => x.change_is_muted(!x.is_muted));
            z.connect('notify::value', () => { if (cicho) return; x.volume = z.value * maks; if (x.is_muted) x.change_is_muted(false); x.push_volume(); pokaz(); }); for (const n of ['volume', 'is-muted']) pol(x, `notify::${n}`, () => { cicho = true; z.value = Math.min(1, x.volume / maks); cicho = false; pokaz(); if (n === 'is-muted' && !nazwa) GLib.idle_add(GLib.PRIORITY_DEFAULT, () => { if (s.get_stage()) uloz(); return GLib.SOURCE_REMOVE; }); });
            if (nazwa) { const v = pudlo('mist-dzw-prog', true); v.add_child(napis(nazwa, 'mist-dzw-nazwa')); r.add_child(i); r.add_child(c); r.add_child(z); v.add_child(r); cel.add_child(v); } else { r.add_child(i); r.add_child(c); r.add_child(z); cel.add_child(r); }
        };
        // lista urzadzen rozwija sie w okienku, bo osobne menu nad gra zabieraloby jej klawiature
        const lista = (id, obecne, wszystkie, ustaw) => {
            const b = new St.Button({style_class: 'mist-dzw-lista', can_focus: true, x_expand: true}), h = pudlo('', false, {x_expand: true}); h.add_child(napis(obecne?.get_description() ?? T('Brak urządzenia', 'No device'), '', {x_expand: true})); h.add_child(ikona(wybor === id ? 'pan-up-symbolic' : 'pan-down-symbolic', 14)); b.set_child(h); b.connect('clicked', () => { wybor = wybor === id ? null : id; uloz(); }); s.add_child(b);
            if (wybor === id) { const v = pudlo('mist-rozm-kanaly', true); for (const x of wszystkie) { const p = new St.Button({style_class: 'mist-rozm-kanal', can_focus: true}), q = pudlo('', false, {x_expand: true}); q.add_child(napis(x.get_description() ?? x.name ?? '', '', {x_expand: true})); if (x.id === obecne?.id) { q.add_child(ikona('object-select-symbolic', 14)); p.add_style_pseudo_class('checked'); } p.set_child(q); p.connect('clicked', () => { wybor = null; ustaw(x); uloz(); }); v.add_child(p); } s.add_child(v); }
        };
        const uloz = () => {
            stare(); s.destroy_all_children(); const wy = mk.get_default_sink(), we = mk.get_default_source(), g = pudlo('mist-dzw-gora');
            g.add_child(duzy(wy?.is_muted ? 'audio-volume-muted-symbolic' : 'audio-volume-high-symbolic', wy?.is_muted ? T('Wyciszone', 'Muted') : T('Włączone', 'On'), !!wy && !wy.is_muted, () => wy?.change_is_muted(!wy.is_muted))); g.add_child(duzy(rozm.cicho ? 'microphone-disabled-symbolic' : 'audio-input-microphone-symbolic', rozm.cicho ? T('Mikrofon wył.', 'Mic off') : T('Mikrofon wł.', 'Mic on'), !!we && !rozm.cicho, () => { rozm.mikrofon(false); uloz(); })); s.add_child(g);
            if (wy) suwak(s, 'audio-speakers-symbolic', wy); if (we) suwak(s, 'audio-input-microphone-symbolic', we); s.add_child(new St.Widget({style_class: 'mist-wid-kreska', x_expand: true})); s.add_child(napis(T('Urządzenia domyślne', 'Default devices'), 'mist-wid-naglowek'));
            lista('wy', wy, mk.get_sinks(), x => mk.set_default_sink(x)); lista('we', we, mk.get_sources().filter(x => !/\.monitor$/.test(x.name ?? '')), x => mk.set_default_source(x));
            const pr = mk.get_sink_inputs().filter(x => !x.is_event_stream && x.name).slice(0, 5); if (pr.length) { s.add_child(napis(T('Programy', 'Apps'), 'mist-wid-naglowek')); for (const x of pr) suwak(s, Gio.ThemedIcon.new_with_default_fallbacks(x.get_icon_name() || 'audio-x-generic-symbolic'), x, x.name); }
            const m = new St.Button({style_class: 'mist-wid-link', can_focus: true, x_expand: true}), h = pudlo('', false, {x_expand: true}); h.add_child(napis(T('Zarządzaj wszystkimi urządzeniami', 'Manage all devices'), '', {x_expand: true})); h.add_child(ikona('go-next-symbolic', 14)); m.set_child(h); m.connect('clicked', () => { w.zb.zamknij?.(); uruchom('mistos-ustawienia', 'dzwiek'); }); s.add_child(m);
            for (const n of ['stream-added', 'stream-removed', 'default-sink-changed', 'default-source-changed', 'state-changed']) pol(mk, n, () => { if (!w._za) w._za = GLib.timeout_add(GLib.PRIORITY_DEFAULT, 60, () => { w._za = 0; if (s.get_stage()) uloz(); return GLib.SOURCE_REMOVE; }); });
        };
        w.kasuj.push(() => { if (w._za) GLib.source_remove(w._za); w._za = 0; }); uloz();
    };
}

// ---------------------------------------------------------------- Przechwytywanie
export function przechwytywanie(nag, {zrzut, nagraj, katalogi}) {
    return (s, w) => {
        const g = pudlo('mist-prz-gora'), guz = (ik, t, f, kl = '') => { const b = new St.Button({style_class: `mist-prz-guzik ${kl}`, can_focus: true, x_expand: true}), v = pudlo('', true); b.ik = ikona(ik, 22, {x_align: SR}); b.l = napis(t, 'mist-nakl-podpis', {x_align: SR}); v.add_child(b.ik); v.add_child(b.l); b.set_child(v); b.connect('clicked', f); g.add_child(b); return b; };
        guz('camera-photo-symbolic', T('Zrzut', 'Screenshot'), zrzut); const n = guz('media-record-symbolic', T('Nagraj', 'Record'), nagraj, 'nagraj'), p = guz('media-playback-pause-symbolic', T('Pauza', 'Pause'), () => nag.przelaczPauze()), m = guz('microphone-disabled-symbolic', T('Mikrofon', 'Mic'), () => { if (nag.trwa) nag.przelaczMikrofon(); else w.zb._ust.set_boolean('nagranie-mikrofon', !w.zb._ust.get_boolean('nagranie-mikrofon')); maluj(); }); s.add_child(g);
        const stan = napis('', 'mist-nakl-cichy'); s.add_child(stan); const z = t => { const c = nag.czas; return `${Math.floor(c / 60)}:${String(Math.floor(c) % 60).padStart(2, '0')}${t}`; };
        const maluj = () => { n.ik.icon_name = nag.trwa ? 'media-playback-stop-symbolic' : 'media-record-symbolic'; n.l.text = nag.trwa ? T('Zakończ', 'Stop') : T('Nagraj', 'Record'); n[nag.trwa ? 'add_style_pseudo_class' : 'remove_style_pseudo_class']('checked'); p.reactive = nag.trwa; p.opacity = nag.trwa ? 255 : 100; p.ik.icon_name = nag.pauza ? 'media-playback-start-symbolic' : 'media-playback-pause-symbolic'; p.l.text = nag.pauza ? T('Wznów', 'Resume') : T('Pauza', 'Pause'); m.ik.icon_name = nag.mikrofon ? 'microphone-sensitivity-high-symbolic' : 'microphone-disabled-symbolic'; m[nag.mikrofon ? 'add_style_pseudo_class' : 'remove_style_pseudo_class']('checked'); stan.text = nag.trwa ? z(nag.pauza ? T('  ·  pauza', '  ·  paused') : T('  ·  nagrywa', '  ·  recording')) : T('Ostatnie', 'Recent'); };
        w.kasuj.push(nag.sluchaj(maluj)); w.tyk = maluj; maluj();
        // trzy ostatnie zrzuty i nagrania z gier
        const l = []; for (const k of katalogi()) try { const d = Gio.File.new_for_path(k).enumerate_children('standard::name,standard::content-type,time::modified,thumbnail::path', 0, null); for (let i; (i = d.next_file(null));) if (!i.get_name().startsWith('.') && /^(image|video)\//.test(i.get_content_type() ?? '')) l.push([i.get_attribute_uint64('time::modified'), GLib.build_filenamev([k, i.get_name()]), i]); } catch { /* folderu jeszcze nie ma */ }
        l.sort((a, b) => b[0] - a[0]); const r = pudlo('mist-prz-ostatnie', false); for (const [, p2, i] of l.slice(0, 3)) { const film = i.get_content_type().startsWith('video/'), min = film ? [okladka(p2), i.get_attribute_byte_string('thumbnail::path')].find(q => q && GLib.file_test(q, GLib.FileTest.EXISTS)) : p2, b = new St.Button({style_class: 'mist-prz-mini', can_focus: true, x_expand: true, accessible_name: i.get_name()}); if (min) b.style = `background-image: url("file://${min.split('/').map(encodeURIComponent).join('/')}"); background-size: cover;`; if (film) b.set_child(ikona('media-playback-start-symbolic', 20, {x_align: SR})); b.connect('clicked', () => { w.zb.zamknij?.(); Gio.AppInfo.launch_default_for_uri(Gio.File.new_for_path(p2).get_uri(), global.create_app_launch_context(0, -1)); }); r.add_child(b); }
        if (l.length) s.add_child(r); else s.add_child(napis(T('Tu pojawią się zrzuty i nagrania z gier', 'Your game captures will appear here'), 'mist-nakl-cichy'));
    };
}
