// Zrzuty ekranu i nagrania: wlasny pasek narzedzi, ktory da sie przesunac albo schowac, zrzut od razu po zaznaczeniu i podglad wyniku w rogu.
// Wybor obszaru, okna i ekranu robi narzedzie GNOME (Main.screenshotUI); tu zmienia sie to, co wokol niego.
import Clutter from 'gi://Clutter';
import Gio from 'gi://Gio';
import GLib from 'gi://GLib';
import Shell from 'gi://Shell';
import St from 'gi://St';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import {InjectionManager} from 'resource:///org/gnome/shell/extensions/extension.js';
import {ScreenshotUI} from 'resource:///org/gnome/shell/ui/screenshot.js';
import {RemoteAccessApplet} from 'resource:///org/gnome/shell/ui/status/remoteAccess.js';
import {T, SR, pudlo, napis, ikona} from './nakl_wspolne.js';
import {odliczanie, spij, polecenie, zData, zegarek, okladka} from './nagrywanie.js';
import {ruch, uruchom} from './ruch.js';

const OPOZNIENIA = [0, 3, 5, 10], {EASE_OUT_QUAD, EASE_OUT_CUBIC} = Clutter.AnimationMode;
export const katZrzutow = (n = T('Zrzuty ekranu', 'Screenshots')) => { const k = GLib.build_filenamev([GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_PICTURES) ?? GLib.get_home_dir(), n]); GLib.mkdir_with_parents(k, 0o755); return k; };
const otworz = u => { try { Gio.AppInfo.launch_default_for_uri(u, global.create_app_launch_context(0, -1)); } catch (e) { Main.notifyError('MistOS', e.message); } };
const wFolderze = p => Gio.DBus.session.call('org.freedesktop.FileManager1', '/org/freedesktop/FileManager1', 'org.freedesktop.FileManager1', 'ShowItems', new GLib.Variant('(ass)', [[Gio.File.new_for_path(p).get_uri()], '']), null, 0, -1, null, null);

// ---------------------------------------------------------------- karta z wynikiem w rogu ekranu
export class Wynik {
    constructor() { this._t = 0; }
    zniszcz() { this._zamknij(true); }
    async pokaz(plik, {film = false, czas = 0} = {}) {
        this._zamknij(true); const m = Main.layoutManager.primaryMonitor; if (!m || Main.sessionMode.isLocked) return; const nazwa = GLib.path_get_basename(plik), znak = this._znak = {}; let obraz = plik;
        if (film) { obraz = okladka(plik); GLib.mkdir_with_parents(GLib.path_get_dirname(obraz), 0o755); await polecenie(['ffmpeg', '-v', 'error', '-y', '-ss', `${Math.min(1, czas / 3).toFixed(1)}`, '-i', plik, '-frames:v', '1', '-vf', 'scale=640:-2', obraz]); if (this._znak !== znak) return; }
        const k = this._karta = pudlo('mist-wynik', true, {reactive: true, track_hover: true}), pod = new St.Button({style_class: 'mist-wynik-obraz', can_focus: true, accessible_name: T('Otwórz', 'Open')}); if (GLib.file_test(obraz, GLib.FileTest.EXISTS)) pod.style = `background-image: url("file://${obraz.split('/').map(encodeURIComponent).join('/')}"); background-size: contain;`;
        if (film) pod.set_child(new St.Bin({style_class: 'mist-wynik-graj', x_align: SR, y_align: SR, child: ikona('media-playback-start-symbolic', 22)})); pod.connect('clicked', () => { this._zamknij(); otworz(Gio.File.new_for_path(plik).get_uri()); });
        const g = pudlo('mist-wynik-glowa'), v = pudlo('', true, {x_expand: true, y_align: SR}); v.add_child(napis(film ? T('Nagranie zapisane', 'Recording saved') : T('Zrzut zapisany', 'Screenshot saved'), 'mist-wynik-tytul')); v.add_child(napis(film ? `${zegarek(czas)}  ·  ${nazwa}` : T('Skopiowany do schowka', 'Copied to the clipboard'), 'mist-wynik-opis')); g.add_child(v);
        const x = new St.Button({style_class: 'mist-wynik-x', can_focus: true, accessible_name: T('Zamknij', 'Close'), child: ikona('window-close-symbolic', 14), y_align: SR}); x.connect('clicked', () => this._zamknij()); g.add_child(x); k.add_child(g); k.add_child(pod);
        const r = pudlo('mist-wynik-guziki'); for (const [t, f, kl] of [film ? [T('Odtwórz', 'Play'), () => otworz(Gio.File.new_for_path(plik).get_uri())] : [T('Edytuj', 'Edit'), () => uruchom('mistos-foto', plik)], [T('Pokaż w folderze', 'Show in folder'), () => wFolderze(plik)], [T('Usuń', 'Delete'), () => Gio.File.new_for_path(plik).trash_async(0, null, null), 'usun']]) { const b = new St.Button({style_class: `mist-wynik-guzik ${kl ?? ''}`, label: t, can_focus: true, x_expand: true}); b.connect('clicked', () => { this._zamknij(); f(); }); r.add_child(b); } k.add_child(r);
        Main.layoutManager.addTopChrome(k, {trackFullscreen: false}); const [, sz] = k.get_preferred_width(-1), [, wy] = k.get_preferred_height(sz), ob = m.inFullscreen ? m : Main.layoutManager.getWorkAreaForMonitor(m.index); k.set_position(ob.x + ob.width - sz - 16, ob.y + ob.height - wy - 16); const d = Main.layoutManager.uiGroup.get_children().find(c => (c.style_class ?? '').includes('mist-osiagniecie')); if (d) d.ease({y: k.y - d.height - 12, duration: 180, mode: EASE_OUT_CUBIC});
        if (ruch()) { k.translation_x = 40; k.opacity = 0; k.ease({translation_x: 0, opacity: 255, duration: 220, mode: EASE_OUT_CUBIC}); } this._za(7000); k.connect('notify::hover', () => k.hover ? this._stop() : this._za(3000));
    }
    _stop() { if (this._t) GLib.source_remove(this._t); this._t = 0; }
    _za(ms) { this._stop(); this._t = GLib.timeout_add(GLib.PRIORITY_DEFAULT, ms, () => { this._t = 0; this._zamknij(); return GLib.SOURCE_REMOVE; }); }
    _zamknij(odRazu = false) { this._stop(); this._znak = null; const k = this._karta; this._karta = null; if (!k) return; if (odRazu || !ruch()) k.destroy(); else k.ease({translation_x: 40, opacity: 0, duration: 160, mode: EASE_OUT_QUAD, onStopped: () => k.destroy()}); }
}

// ---------------------------------------------------------------- pasek narzedzi
export class Zrzuty {
    constructor(ust, nag) {
        this._ust = ust; this._nag = nag; this.wynik = new Wynik(); this._ui = Main.screenshotUI; this._zam = new InjectionManager(); this._syg = []; const ui = this._ui, ja = this; nag.poNagraniu = (p, c) => this.wynik.pokaz(p, {film: true, czas: c});
        if (!ui?._areaSelector || !ui._panel) return; for (const a of [ui._panel, ui._closeButton]) a.hide();
        this._warstwa = new St.Widget({layout_manager: new Clutter.FixedLayout(), x_expand: true, y_expand: true, reactive: false}); ui.add_child(this._warstwa); this._buduj();
        const s = (o, n, f) => this._syg.push([o, o.connect(n, f)]), A = ui._areaSelector; s(A, 'drag-started', () => this._ciagnie(true)); s(A, 'drag-ended', () => this._ciagnie(false)); s(ui, 'closed', () => this._rozmiar.hide());
        for (const b of ['_selectionButton', '_screenButton', '_windowButton', '_shotButton', '_showPointerButton']) if (ui[b]) s(ui[b], 'notify::checked', () => this._stan());
        s(ui, 'key-press-event', (_a, z) => this._klawisz(z));
        const P = ScreenshotUI.prototype;
        this._zam.overrideMethod(P, 'open', o => async function (tryb = 0) {
            if (tryb === 1 && nag.trwa) { nag.stop(); return; }   // ten sam skrot konczy nagranie
            ja.wynik._zamknij(true); await o.call(this, tryb); if (this.visible) ja._otwarto();
        });
        this._zam.overrideMethod(RemoteAccessApplet.prototype, '_isRecording', o => function () { return nag.trwa || nag._rusza ? this._handles.size > 1 : o.call(this); });   // bez drugiej, czarnej kropki obok naszego znacznika
        this._zam.overrideMethod(P, '_saveScreenshot', () => function () { return ja._zapisz(); });
        this._zam.overrideMethod(P, '_startScreencast', () => function () { return ja._film(); });
        this._zam.overrideMethod(Object.getPrototypeOf(A), '_updateSelectionRect', o => function () { o.call(this); if (this._dragButton) ja._pokazRozmiar(this.getGeometry()); });
    }
    zniszcz() { this._zam.clear(); this._syg.forEach(([o, i]) => o.disconnect(i)); this._warstwa?.destroy(); if (this._ui?._panel) { this._ui._panel.show(); this._ui._closeButton.show(); } this.wynik.zniszcz(); }

    get film() { return this._ui._castButton.checked; }
    get obszar() { return this._ui._selectionButton.checked; }
    _guzik(ik, t, f, {tekst = false, kl = ''} = {}) { const b = new St.Button({style_class: `mist-zrz-guzik ${kl}`, can_focus: true, accessible_name: t, y_align: SR}), h = pudlo(''); h.add_child(ikona(ik, 17)); if (tekst) h.add_child(napis(t, '')); b.set_child(h); b.ik = h.get_first_child(); b.connect('clicked', () => { f(); this._stan(); }); b.connect('notify::hover', () => { this._podp.text = b.hover ? t : this._stalyOpis(); }); return b; }
    _buduj() {
        const ui = this._ui, u = this._ust, caly = this.pasek = pudlo('mist-zrz', true, {reactive: true}), p = pudlo('mist-zrz-rzad'); caly.add_child(p); const kreska = () => p.add_child(new St.Widget({style_class: 'mist-zrz-kreska', y_align: SR})), prz = k => () => u.set_boolean(k, !u.get_boolean(k));
        this._podp = napis('', 'mist-zrz-podpis', {x_align: SR}); const uchwyt = this._uchwyt = new St.Bin({style_class: 'mist-zrz-uchwyt', child: ikona('list-drag-handle-symbolic', 16), y_align: SR}); p.add_child(uchwyt); const g = this._g = {};
        g.zdj = this._guzik('camera-photo-symbolic', T('Zrzut', 'Screenshot'), () => { ui._shotButton.checked = true; this._pusto(); }, {tekst: true}); g.film = this._guzik('camera-video-symbolic', T('Film', 'Video'), () => { ui._castButton.checked = true; this._pusto(); }, {tekst: true}); p.add_child(g.zdj); p.add_child(g.film); kreska();
        g.obszar = this._guzik('screenshot-ui-area-symbolic', T('Fragment', 'Area'), () => { ui._selectionButton.checked = true; this._pusto(); }); g.okno = this._guzik('screenshot-ui-window-symbolic', T('Okno', 'Window'), () => { ui._windowButton.checked = true; }); g.ekran = this._guzik('screenshot-ui-display-symbolic', T('Cały ekran', 'Whole screen'), () => { ui._screenButton.checked = true; }); for (const n of ['obszar', 'okno', 'ekran']) p.add_child(g[n]); kreska();
        g.kursor = this._guzik('screenshot-ui-show-pointer-symbolic', T('Pokaż kursor', 'Show pointer'), () => { if (this.film) prz('nagranie-kursor')(); else ui._showPointerButton.checked = !ui._showPointerButton.checked; }); g.czas = this._guzik('alarm-symbolic', T('Opóźnienie', 'Delay'), () => u.set_int('zrzut-opoznienie', OPOZNIENIA[(OPOZNIENIA.indexOf(u.get_int('zrzut-opoznienie')) + 1) % OPOZNIENIA.length]));
        g.czasT = napis('', 'mist-zrz-sek'); g.czas.child.add_child(g.czasT); g.dzwiek = this._guzik('audio-volume-high-symbolic', T('Dźwięk z komputera', 'Computer sound'), prz('nagranie-dzwiek')); g.mik = this._guzik('microphone-sensitivity-high-symbolic', T('Mikrofon', 'Microphone'), prz('nagranie-mikrofon')); g.odrazu = this._guzik('emblem-ok-symbolic', T('Zapisuj od razu po zaznaczeniu', 'Save right after selecting'), () => { prz('zrzut-od-razu')(); this._pusto(); }); for (const n of ['kursor', 'czas', 'dzwiek', 'mik', 'odrazu']) p.add_child(g[n]);
        g.rob = this._guzik('camera-photo-symbolic', T('Zrób zrzut', 'Capture'), () => ui._onCaptureButtonClicked().catch(logError), {tekst: true, kl: 'glowny'}); g.robT = g.rob.child.get_last_child(); p.add_child(g.rob); kreska(); p.add_child(this._guzik('go-up-symbolic', T('Schowaj pasek (klawisz H)', 'Hide the bar (H key)'), () => this._schowaj(true))); p.add_child(this._guzik('window-close-symbolic', T('Zamknij (Esc)', 'Close (Esc)'), () => ui.close())); caly.add_child(this._podp);
        this._warstwa.add_child(caly); this._maly = new St.Button({style_class: 'mist-zrz mist-zrz-maly', visible: false, child: napis(T('Pokaż pasek (H)', 'Show the bar (H)'), '')}); this._maly.connect('clicked', () => this._schowaj(false)); this._warstwa.add_child(this._maly); this._rozmiar = napis('', 'mist-zrz-rozmiar', {visible: false}); this._warstwa.add_child(this._rozmiar);
        // przesuwanie za dowolne puste miejsce paska
        let od = null; caly.connect('button-press-event', (_a, z) => { const [x, y] = z.get_coords(); od = [x - caly.x, y - caly.y]; this._chwyt = global.stage.grab(caly); return Clutter.EVENT_STOP; });
        caly.connect('motion-event', (_a, z) => { if (!od) return Clutter.EVENT_PROPAGATE; const [x, y] = z.get_coords(); this._poz = [x - od[0], y - od[1]]; this._naMiejsce(); return Clutter.EVENT_STOP; }); caly.connect('button-release-event', () => { od = null; this._chwyt?.dismiss(); this._chwyt = null; return Clutter.EVENT_STOP; });
    }
    get _mon() { return Main.layoutManager.primaryMonitor; }
    _naMiejsce(dol = null) {
        const m = this._mon; if (!m) return; const [, sz] = this.pasek.get_preferred_width(-1), [, wy] = this.pasek.get_preferred_height(sz); if (dol !== null) this._poz = [m.x + (m.width - sz) / 2, dol ? m.y + m.height - wy - 90 : m.y + 44];
        const [x, y] = this._poz; this.pasek.set_position(Math.round(Math.max(m.x + 6, Math.min(m.x + m.width - sz - 6, x))), Math.round(Math.max(m.y + 6, Math.min(m.y + m.height - wy - 6, y)))); const [, ms] = this._maly.get_preferred_width(-1); this._maly.set_position(m.x + Math.round((m.width - ms) / 2), m.y + 6);
    }
    _stalyOpis() { return this.film ? this.obszar && !this._bez ? T('Kliknij Nagraj albo popraw zaznaczenie', 'Click Record or adjust the selection') : T('Kliknij Nagraj, żeby nagrać cały ekran, albo najpierw zaznacz fragment', 'Click Record for the whole screen, or drag to select an area first') : !this._ust.get_boolean('zrzut-od-razu') ? T('Zaznacz i kliknij Zrób zrzut albo naciśnij Enter', 'Select, then click Capture or press Enter') : this.obszar ? T('Przeciągnij po ekranie. Zrzut zapisze się po puszczeniu myszy', 'Drag across the screen. It saves when you release the mouse') : this._ui._windowButton.checked ? T('Kliknij okno, które chcesz zapisać', 'Click the window you want to capture') : T('Kliknij ekran albo naciśnij Enter', 'Click the screen or press Enter'); }
    _otwarto() { this._stan(); this._schowaj(false); this._naMiejsce(false); this._pusto(); this._podepnij(); }
    // w trybie "od razu" nie ma gotowego prostokata: zaznaczanie zaczyna sie w dowolnym miejscu
    _pusto() { const A = this._ui._areaSelector; if (this.film || this._ust.get_boolean('zrzut-od-razu')) { A._startX = A._lastX = -60; A._startY = A._lastY = -60; this._bez = true; A._updateSelectionRect(); } else if (this._bez) { this._bez = false; A._startX = -1; A.reset(); } }
    _podepnij() { const ui = this._ui, f = () => { if (!this.film && this._ust.get_boolean('zrzut-od-razu')) ui._onCaptureButtonClicked().catch(logError); }; for (const w of ui._windowSelectors.flatMap(x => x.windows())) if (!w._mist) { w._mist = true; const b = w.boundingBox; w._mistOkno = global.get_window_actors().find(a => { const r = a.meta_window.get_frame_rect(); return r.x === b.x && r.y === b.y && r.width === b.width && r.height === b.height; }); w.connect('clicked', f); } for (const e of ui._screenSelectors) if (!e._mist) { e._mist = true; e.connect('clicked', f); } }
    _stan() {
        const ui = this._ui, u = this._ust, g = this._g, f = this.film, zazn = (b, t) => b[t ? 'add_style_pseudo_class' : 'remove_style_pseudo_class']('checked'); if (!g) return;
        zazn(g.zdj, !f); zazn(g.film, f); g.film.visible = ui._castButton.visible; zazn(g.obszar, ui._selectionButton.checked); zazn(g.okno, ui._windowButton.checked); zazn(g.ekran, ui._screenButton.checked); g.okno.visible = !f; zazn(g.kursor, f ? u.get_boolean('nagranie-kursor') : ui._showPointerButton.checked);
        for (const n of ['dzwiek', 'mik']) g[n].visible = f; g.odrazu.visible = !f; zazn(g.odrazu, u.get_boolean('zrzut-od-razu')); zazn(g.dzwiek, u.get_boolean('nagranie-dzwiek')); zazn(g.mik, u.get_boolean('nagranie-mikrofon')); g.mik.ik.icon_name = u.get_boolean('nagranie-mikrofon') ? 'microphone-sensitivity-high-symbolic' : 'microphone-disabled-symbolic'; g.dzwiek.ik.icon_name = u.get_boolean('nagranie-dzwiek') ? 'audio-volume-high-symbolic' : 'audio-volume-muted-symbolic';
        const o = u.get_int('zrzut-opoznienie'); g.czasT.visible = o > 0; g.czasT.text = `${o} s`; zazn(g.czas, o > 0); g.robT.text = f ? T('Nagraj', 'Record') : T('Zrób zrzut', 'Capture'); g.rob.ik.icon_name = f ? 'media-record-symbolic' : 'camera-photo-symbolic'; g.rob[f ? 'add_style_class_name' : 'remove_style_class_name']('nagraj'); this._podp.text = this._stalyOpis(); if (this._poz) this._naMiejsce();
    }
    _schowaj(tak) { this._schowany = tak; this.pasek.visible = !tak; this._maly.visible = tak; }
    _klawisz(z) { const k = z.get_key_symbol(); if (k === Clutter.KEY_h || k === Clutter.KEY_H) { this._schowaj(!this._schowany); return Clutter.EVENT_STOP; } return Clutter.EVENT_PROPAGATE; }
    _ciagnie(tak) {
        const ui = this._ui; if (tak) { this.pasek.remove_all_transitions(); this.pasek.ease({opacity: 0, duration: 90, mode: EASE_OUT_QUAD, onStopped: () => { if (ui._areaSelector._dragButton) this.pasek.hide(); }}); this._maly.hide(); return; }
        this._rozmiar.hide(); const [x, y, w, h] = ui._areaSelector.getGeometry(); this.pasek.remove_all_transitions(); this.pasek.opacity = 255; this._schowaj(this._schowany);
        if (!this.film && this._ust.get_boolean('zrzut-od-razu')) { if (w > 7 && h > 7) { this._bez = false; ui._onCaptureButtonClicked().catch(logError); } else this._pusto(); return; }
        if (w > 7 && h > 7) this._bez = false; else this._pusto(); this._stan();
        // pasek odsuwa sie od zaznaczenia na druga strone ekranu
        const m = this._mon, [px, py] = [this.pasek.x, this.pasek.y]; if (px < x + w && px + this.pasek.width > x && py < y + h && py + this.pasek.height > y) this._naMiejsce(y + h / 2 < m.y + m.height / 2);
    }
    _pokazRozmiar([x, y, w, h]) { const l = this._rozmiar, m = this._mon; l.text = `${w} × ${h}`; l.show(); const [, sz] = l.get_preferred_width(-1); l.set_position(Math.max(m.x + 4, Math.min(m.x + m.width - sz - 4, x + w - sz)), y + h + 34 < m.y + m.height ? y + h + 8 : y + h - 32); }

    // ------------------------------------------------ zapis
    async _zapisz() {
        const ui = this._ui, zw = ui._selectionButton.checked || ui._screenButton.checked, okno = zw ? null : ui._windowSelectors.flatMap(s => s.windows()).find(w => w.checked), kur = ui._cursor.visible, s = this._ust.get_int('zrzut-opoznienie'); if (!zw && !okno) return; let g = zw ? ui._getSelectedGeometry(false) : null; if (g && this._bez && ui._selectionButton.checked) { const m = this._mon; g = [m.x, m.y, m.width, m.height]; }
        let tex, skala = ui._scale, kt = null, kx = 0, ky = 0, ks = ui._cursorScale ?? 1, geo = g && g.map(v => v * skala);
        if (s > 0) {   // z opoznieniem: narzedzie znika, a obraz powstaje dopiero po odliczeniu
            const akt = okno?._mistOkno; ui.close(true); if (!await odliczanie(s)) return; await spij(80);
            if (okno && akt?.paint_to_content) { const c = akt.paint_to_content(null); tex = c.get_texture(); skala = akt.get_resource_scale?.() ?? 1; geo = null; }
            else { const [c, sk, kc, kp, kz] = await new Shell.Screenshot().screenshot_stage_to_content(); tex = c.get_texture(); skala = sk; geo = g?.map(v => v * sk) ?? null; if (kur && kc) { kt = kc.get_texture(); kx = kp.x * sk; ky = kp.y * sk; ks = kz; } }
        } else if (okno) { tex = okno.windowContent?.get_texture(); skala = okno.bufferScale; if (kur) { kt = okno.getCursorTexture()?.get_texture() ?? null; kx = okno.cursorPoint.x * skala; ky = okno.cursorPoint.y * skala; } }
        else { tex = ui._stageScreenshot.get_content()?.get_texture(); if (kur) { kt = ui._cursor.content?.get_texture() ?? null; kx = ui._cursor.x * skala; ky = ui._cursor.y * skala; } }
        if (!tex) { Main.notifyError(T('Zrzut się nie udał', 'Screenshot failed'), T('Spróbuj jeszcze raz.', 'Please try again.')); return; }
        await this.zapiszObraz(tex, geo, skala, kt, kx, ky, ks, katZrzutow(), T('Zrzut ekranu', 'Screenshot'));
    }
    async zapiszObraz(tex, geo, skala, kt, kx, ky, ks, kat, nazwa) {
        const st = Gio.MemoryOutputStream.new_resizable(), [x, y, w, h] = geo ?? [0, 0, -1, -1]; global.display.get_sound_player().play_from_theme('screen-capture', T('Zrzut', 'Screenshot'), null);
        await Shell.Screenshot.composite_to_stream(tex, Math.round(x), Math.round(y), Math.round(w), Math.round(h), skala, kt, kx, ky, ks, st); st.close(null); const b = st.steal_as_bytes(); St.Clipboard.get_default().set_content(St.ClipboardType.CLIPBOARD, 'image/png', b);
        let p = GLib.build_filenamev([kat, `${zData(nazwa)}.png`]); for (let i = 2; GLib.file_test(p, GLib.FileTest.EXISTS); i++) p = GLib.build_filenamev([kat, `${zData(nazwa)}-${i}.png`]); const f = Gio.File.new_for_path(p);
        await new Promise((ok, zle) => f.replace_contents_bytes_async(b, null, false, 0, null, (_f, r) => { try { f.replace_contents_finish(r); ok(); } catch (e) { zle(e); } })); this._ui.emit('screenshot-taken', f); this.wynik.pokaz(p); return p;
    }
    async _film() { const ui = this._ui; if (ui._windowButton.checked) return; const caly = (ui._screenButton.checked || this._bez) && Main.layoutManager.monitors.length < 2, m = this._mon, g = caly ? null : this._bez && !ui._screenButton.checked ? [m.x, m.y, m.width, m.height] : ui._getSelectedGeometry(false); ui.close(true); await spij(120); await this._nag.start({obszar: g, odlicz: this._ust.get_int('zrzut-opoznienie') || null}); }
}
