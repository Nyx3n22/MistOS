// Nagrywanie ekranu: caly ekran albo fragment, dzwiek z komputera i mikrofon, pauza oraz znacznik z czasem i przyciskami.
import Clutter from 'gi://Clutter';
import Gio from 'gi://Gio';
import GLib from 'gi://GLib';
import Shell from 'gi://Shell';
import St from 'gi://St';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import {T, SR, pudlo, napis, ikona} from './nakl_wspolne.js';
import {ruch, BEZ3D} from './ruch.js';

const MUX = 'mp4mux name=mux fragment-duration=500 fragment-mode=first-moov-then-finalise', JAKOSC = {mala: [28, 30], srednia: [23, 24], duza: [18, 18]};
export const katFilmow = () => { const k = GLib.build_filenamev([GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_VIDEOS) ?? GLib.get_home_dir(), T('Nagrania', 'Recordings')]); GLib.mkdir_with_parents(k, 0o755); return k; };
// pierwsza klatka filmu, zapisana do podgladu
export const okladka = p => GLib.build_filenamev([GLib.get_user_cache_dir(), 'mistos', 'filmy', `${GLib.path_get_basename(p)}.jpg`]);
export const zData = s => `${s} ${GLib.DateTime.new_now_local().format('%Y-%m-%d %H-%M-%S')}`.replaceAll('/', '-');
export const zegarek = s => { const g = Math.floor(s / 3600), m = Math.floor(s / 60) % 60; return `${g ? `${g}:${String(m).padStart(2, '0')}` : m}:${String(Math.floor(s) % 60).padStart(2, '0')}`; };
const spij = ms => new Promise(r => GLib.timeout_add(GLib.PRIORITY_DEFAULT, ms, () => { r(); return GLib.SOURCE_REMOVE; }));
const polecenie = l => new Promise(ok => { try { const p = Gio.Subprocess.new(l, Gio.SubprocessFlags.STDOUT_SILENCE | Gio.SubprocessFlags.STDERR_SILENCE); p.wait_check_async(null, (_p, r) => { try { p.wait_check_finish(r); ok(true); } catch { ok(false); } }); } catch { ok(false); } });

// duze cyfry na srodku ekranu; klikniecie albo Esc przerywa
export function odliczanie(sek, m = Main.layoutManager.primaryMonitor) {
    if (sek < 1) return Promise.resolve(true);
    return new Promise(ok => {
        const l = new St.Bin({style_class: 'mist-odliczanie', reactive: true, width: 132, height: 132}), cyfra = new St.Label({text: `${sek}`, x_align: SR, y_align: SR, x_expand: true, y_expand: true}); l.set_child(cyfra); Main.layoutManager.addTopChrome(l, {trackFullscreen: false}); let id = 0, n = sek;
        const miejsce = () => { l.set_position(m.x + Math.round((m.width - l.width) / 2), m.y + Math.round((m.height - l.height) / 2)); if (ruch() && !BEZ3D) { l.set_pivot_point(.5, .5); l.set_scale(1.15, 1.15); l.ease({scale_x: 1, scale_y: 1, duration: 260, mode: Clutter.AnimationMode.EASE_OUT_CUBIC}); } }; miejsce();
        const koniec = w => { if (!id) return; GLib.source_remove(id); id = 0; l.destroy(); ok(w); }; l.connect('button-press-event', () => { koniec(false); return Clutter.EVENT_STOP; });
        id = GLib.timeout_add(GLib.PRIORITY_DEFAULT, 1000, () => { if (--n < 1) { id = 0; l.destroy(); ok(true); return GLib.SOURCE_REMOVE; } cyfra.text = `${n}`; miejsce(); return GLib.SOURCE_CONTINUE; });
    });
}

export class Nagrywanie {
    constructor(ust) { this._ust = ust; this.trwa = false; this.pauza = false; this._sluch = new Set(); this._suma = 0; this._od = 0; this._pliki = []; }
    zniszcz() { if (this.trwa) this.stop(); this._znacznik(false); }
    sluchaj(f) { this._sluch.add(f); return () => this._sluch.delete(f); }
    _zmiana() { this._sluch.forEach(f => f()); }
    get czas() { return this._suma + (this._od ? (GLib.get_monotonic_time() - this._od) / 1e6 : 0); }
    get mikrofon() { return this._mik ?? this._ust.get_boolean('nagranie-mikrofon'); }

    _wolaj(metoda, arg, typ) { return new Promise((ok, zle) => Gio.DBus.session.call('org.gnome.Shell.Screencast', '/org/gnome/Shell/Screencast', 'org.gnome.Shell.Screencast', metoda, arg, new GLib.VariantType(typ), Gio.DBusCallFlags.NONE, 60000, null, (p, r) => { try { ok(p.call_finish(r).deepUnpack()); } catch (e) { zle(e); } })); }
    // od najlepszego: karta graficzna, procesor, a gdy nie da sie nagrac dzwieku, sam obraz
    _proby() {
        const [qx, qv] = JAKOSC[this._ust.get_string('nagranie-jakosc')] ?? JAKOSC.srednia, zr = [], src = d => `pulsesrc provide-clock=false device=${d} ! queue ! audioconvert ! audioresample ! audio/x-raw,rate=48000,channels=2`;
        if (this._ust.get_boolean('nagranie-dzwiek')) zr.push(src('@DEFAULT_MONITOR@')); if (this.mikrofon) zr.push(src('@DEFAULT_SOURCE@'));
        const aac = 'avenc_aac bitrate=160000 ! queue ! mux.', dzw = zr.length > 1 ? `${zr.map(z => `${z} ! mix.`).join(' ')} audiomixer name=mix ! audioconvert ! ${aac} mux.` : zr.length ? `${zr[0]} ! ${aac} mux.` : '';
        const va = `vapostproc ! vah264enc rate-control=cqp qpi=${qv - 2} qpp=${qv} ! queue ! h264parse ! ${MUX}`, x = `videoconvert chroma-mode=none dither=none matrix-mode=output-only n-threads=%T ! queue ! x264enc speed-preset=ultrafast tune=zerolatency pass=qual quantizer=${qx} key-int-max=120 threads=%T ! queue ! h264parse ! ${MUX}`;
        const l = BEZ3D ? [] : [`${va} ${dzw}`.trim()]; l.push(`${x} ${dzw}`.trim()); if (dzw) l.push(x); l.push(null); return l;
    }
    async _czesc() {
        const cel = GLib.build_filenamev([this._kat, `.nagranie-${this._nr}-${this._pliki.length + 1}`]), klatki = Math.min(this._ust.get_int('nagranie-klatki'), BEZ3D ? 24 : 120); let powod = '';
        const proby = this._dziala !== undefined ? [this._dziala] : this._proby(); let jeszcze = true;
        for (let i = 0; i < proby.length; i++) {
            const p = proby[i];
            try {
                const o = {framerate: new GLib.Variant('i', klatki), 'draw-cursor': new GLib.Variant('b', this._kursor)}; if (p) o.pipeline = new GLib.Variant('s', p);
                const [ok, jaki] = this._obszar ? await this._wolaj('ScreencastArea', new GLib.Variant('(iiiisa{sv})', [...this._obszar, cel, o]), '(bs)') : await this._wolaj('Screencast', new GLib.Variant('(sa{sv})', [cel, o]), '(bs)');
                if (ok) { this._dziala = p; this._pliki.push(jaki); this._od = GLib.get_monotonic_time(); return true; }
            } catch (e) {
                powod = e.message; console.log(`MistOS, nagrywanie: ${e.message}`);
                // na wolnym komputerze usluga potrafi ruszyc juz po naszym czekaniu: bez zatrzymania nagrywalaby dalej w tle i blokowala nastepne proby
                try { await this._wolaj('StopScreencast', null, '(b)'); } catch { /* nic nie nagrywala */ }
                const k = Gio.File.new_for_path(this._kat), nr = `.nagranie-${this._nr}-${this._pliki.length + 1}`; try { const en = k.enumerate_children('standard::name', 0, null); let i; while ((i = en.next_file(null))) if (i.get_name().startsWith(nr)) k.get_child(i.get_name()).delete(null); } catch { /* bez resztek */ }
                if (jeszcze && (e.matches?.(Gio.IOErrorEnum, Gio.IOErrorEnum.TIMED_OUT) || e.matches?.(Gio.DBusError, Gio.DBusError.NO_REPLY) || e.matches?.(Gio.DBusError, Gio.DBusError.TIMEOUT))) { jeszcze = false; i--; }   // usluga dopiero wstawala: ten sam zapis jeszcze raz, z dzwiekiem
            }
        }
        this._powod = powod; return false;
    }
    // obszar: [x, y, szerokosc, wysokosc] albo null (caly ekran)
    async start({nazwa = T('Nagranie', 'Recording'), obszar = null, kursor = null, odlicz = null} = {}) {
        if (this.trwa || this._rusza) return false; this._rusza = true; this._nazwa = nazwa; this._kat = katFilmow(); this._nr = Math.floor(Date.now() / 1000); this._pliki = []; this._suma = 0; this._dziala = undefined; this._mik = undefined; this.wGrze = !!global.display.focus_window?.is_fullscreen() && !obszar;
        // koder obrazu przyjmuje tylko parzyste wymiary
        this._obszar = obszar && [Math.round(obszar[0]), Math.round(obszar[1]), Math.max(16, Math.round(obszar[2]) & ~1), Math.max(16, Math.round(obszar[3]) & ~1)]; this._kursor = kursor ?? this._ust.get_boolean('nagranie-kursor');
        try {
            if (!await odliczanie(odlicz ?? (this._ust.get_boolean('nagranie-odliczanie') ? 3 : 0))) return false;
            if (!await this._czesc()) { Main.notifyError(T('Nie udało się rozpocząć nagrywania', 'Recording could not start'), /space|miejsc/i.test(this._powod) ? T('Brakuje miejsca na dysku.', 'There is no free disk space.') : T('Kliknij Nagraj jeszcze raz. Jeśli to nie pomoże, uruchom komputer ponownie.', 'Try Record once more. If it does not help, restart the computer.')); return false; }
        } finally { this._rusza = false; }
        this.trwa = true; this.pauza = false; this._znacznik(true); this._zmiana(); return true;
    }
    async _koniecCzesci() { if (this._od) { this._suma += (GLib.get_monotonic_time() - this._od) / 1e6; this._od = 0; } try { await this._wolaj('StopScreencast', null, '(b)'); } catch { /* usluga juz skonczyla */ } }
    async przelaczPauze() {
        if (!this.trwa || this._zajete) return; this._zajete = true;
        try { if (this.pauza) { if (await this._czesc()) this.pauza = false; } else { this.pauza = true; this._zmiana(); await this._koniecCzesci(); } } finally { this._zajete = false; this._zmiana(); }
    }
    // mikrofon w trakcie: nagranie idzie dalej nowym kawalkiem z nowym zestawem dzwiekow
    async przelaczMikrofon() { if (!this.trwa || this._zajete) return; this._zajete = true; try { this._mik = !this.mikrofon; this._dziala = undefined; if (!this.pauza) { await this._koniecCzesci(); await this._czesc(); } } finally { this._zajete = false; this._zmiana(); } }
    async stop() {
        if (!this.trwa) return null; this.trwa = false; const czas = this.czas; if (!this.pauza) await this._koniecCzesci(); this.pauza = false; this._znacznik(false); this._zmiana();
        const sa = this._pliki.filter(p => GLib.file_test(p, GLib.FileTest.EXISTS)); if (!sa.length) { Main.notifyError(T('Nagranie się nie zapisało', 'The recording was not saved'), T('Spróbuj jeszcze raz.', 'Please try again.')); return null; }
        const kon = /\.webm$/.test(sa[0]) ? 'webm' : 'mp4', cel = GLib.build_filenamev([this._kat, `${zData(this._nazwa)}.${kon}`]); let gotowe = false;
        if (sa.length > 1) {
            const spis = GLib.build_filenamev([this._kat, `.nagranie-${this._nr}.txt`]); GLib.file_set_contents(spis, sa.map(p => `file '${p.replaceAll("'", "'\\''")}'`).join('\n')); gotowe = await polecenie(['ffmpeg', '-v', 'error', '-y', '-f', 'concat', '-safe', '0', '-i', spis, '-c', 'copy', '-f', kon, cel]); GLib.unlink(spis);
            if (gotowe) sa.forEach(p => GLib.unlink(p));
        }
        if (!gotowe) sa.forEach((p, i) => { const c = i ? cel.replace(/(\.\w+)$/, ` (${i + 1})$1`) : cel; try { Gio.File.new_for_path(p).move(Gio.File.new_for_path(c), Gio.FileCopyFlags.NONE, null, null); } catch (e) { console.log(`MistOS, nagrywanie: ${e.message}`); } });
        this.poNagraniu?.(cel, czas); return cel;
    }

    // ------------------------------------------------ znacznik: ramka wokol fragmentu i pastylka z czasem
    _guzik(ik, t, f, kl = '') { const b = new St.Button({style_class: `mist-nag-guzik ${kl}`, can_focus: true, accessible_name: t, y_align: SR, child: ikona(ik, 15)}); b.connect('clicked', f); return b; }
    _znacznik(tak) {
        if (this._tik) GLib.source_remove(this._tik); this._tik = 0; this._odp?.(); this._odp = null; this._pastylka?.destroy(); this._pastylka = null; this._ramka?.destroy(); this._ramka = null; if (!tak) return;
        const p = this._pastylka = pudlo('mist-nag', false, {reactive: true, track_hover: true}), kropka = new St.Widget({style_class: 'mist-nag-kropka', y_align: SR}), czas = napis('0:00', 'mist-nag-czas'); p.add_child(kropka); p.add_child(czas);
        const mik = this._guzik('microphone-sensitivity-high-symbolic', T('Mikrofon', 'Microphone'), () => this.przelaczMikrofon()), pau = this._guzik('media-playback-pause-symbolic', T('Pauza', 'Pause'), () => this.przelaczPauze()), st = this._guzik('media-playback-stop-symbolic', T('Zakończ i zapisz', 'Stop and save'), () => this.stop(), 'stop'); for (const b of [mik, pau, st]) p.add_child(b);
        const maluj = () => { if (!this._pastylka) return; czas.text = zegarek(this.czas); kropka[this.pauza ? 'add_style_class_name' : 'remove_style_class_name']('pauza'); pau.child.icon_name = this.pauza ? 'media-playback-start-symbolic' : 'media-playback-pause-symbolic'; pau.accessible_name = this.pauza ? T('Wznów', 'Resume') : T('Pauza', 'Pause'); mik.child.icon_name = this.mikrofon ? 'microphone-sensitivity-high-symbolic' : 'microphone-disabled-symbolic'; mik[this.mikrofon ? 'add_style_class_name' : 'remove_style_class_name']('wlaczony'); kropka.opacity = this.pauza || !(Math.floor(this.czas) % 2) ? 255 : 110; };
        this._odp = this.sluchaj(maluj); this._tik = GLib.timeout_add(GLib.PRIORITY_DEFAULT, 1000, () => { maluj(); return GLib.SOURCE_CONTINUE; }); maluj();
        if (this._obszar) {
            const [x, y, w, h] = this._obszar; this._ramka = new St.Widget({style_class: 'mist-nag-ramka', x: x - 4, y: y - 4, width: w + 8, height: h + 8, reactive: false}); Main.layoutManager.addTopChrome(this._ramka, {affectsStruts: false, trackFullscreen: false}); Shell.util_set_hidden_from_pick(this._ramka, true);
            // pastylka stoi poza nagrywanym fragmentem; gdy nie ma miejsca, idzie na gorny pasek
            const m = Main.layoutManager.monitors.find(q => x + w / 2 >= q.x && x + w / 2 < q.x + q.width && y + h / 2 >= q.y && y + h / 2 < q.y + q.height) ?? Main.layoutManager.primaryMonitor; Main.layoutManager.addTopChrome(p, {trackFullscreen: false}); p.add_style_class_name('luzem');
            const [, sz] = p.get_preferred_width(-1), [, wy] = p.get_preferred_height(sz), px = Math.round(Math.max(m.x + 8, Math.min(m.x + m.width - sz - 8, x + (w - sz) / 2))), dol = y + h + 14, gora = y - wy - 14;
            if (dol + wy < m.y + m.height - 4) p.set_position(px, dol); else if (gora > m.y + 4) p.set_position(px, gora); else { Main.layoutManager.removeChrome(p); p.remove_style_class_name('luzem'); Main.panel._rightBox.insert_child_at_index(p, 0); }
        } else if (this.wGrze) {   // w grze pastylka znika po chwili, zeby nie bylo jej na filmie; steruje nakladka (Super+G)
            const m = Main.layoutManager.primaryMonitor; Main.layoutManager.addTopChrome(p, {trackFullscreen: false}); p.add_style_class_name('luzem'); p.set_position(m.x + Math.round((m.width - p.get_preferred_width(-1)[1]) / 2), m.y + 14);
            GLib.timeout_add(GLib.PRIORITY_DEFAULT, 2500, () => { if (this._pastylka === p) p.ease({opacity: 0, duration: ruch() ? 300 : 0, mode: Clutter.AnimationMode.EASE_OUT_QUAD, onStopped: () => p.hide()}); return GLib.SOURCE_REMOVE; });
        } else Main.panel._rightBox.insert_child_at_index(p, 0);
    }
}
export {spij, polecenie};
