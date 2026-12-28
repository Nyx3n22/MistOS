// Program nad gra: przegladarka albo komunikator staje na grze bez wychodzenia z niej. Ten sam skrot, klikniecie w gre albo "Wroc do gry" chowa go z powrotem.
// Maly podglad zostawia okno w rogu (np. film albo czat), a klawiature i mysz oddaje grze.
import Clutter from 'gi://Clutter';
import GLib from 'gi://GLib';
import Shell from 'gi://Shell';
import St from 'gi://St';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import {T, pudlo, napis, ikona, skrot} from './nakl_wspolne.js';
import {ruch} from './ruch.js';

export class NadGra {
    constructor(ust) { this._ust = ust; this.okno = null; this.gra = null; this.maly = false; this._czeka = null; }
    zniszcz() { if (this._gt) GLib.source_remove(this._gt); this._gt = 0; this._anuluj(); this.wroc(false); }
    // gra na calym ekranie: aktywne okno, a gdy fokus na chwile zniknal, najwyzsze okno na calym ekranie
    naEkranie() { const f = global.display.focus_window; if (f) return f.is_fullscreen() ? f : null; const m = Main.layoutManager.primaryIndex; return global.get_window_actors().map(a => a.meta_window).reverse().find(o => o.is_fullscreen() && !o.minimized && o.get_monitor() === m && o.located_on_workspace(global.workspace_manager.get_active_workspace())) ?? null; }
    get monitor() { return Main.layoutManager.monitors[this.gra?.get_monitor() ?? -1] ?? Main.layoutManager.primaryMonitor; }
    // ten sam program drugi raz: powrot do gry
    // otworz: wlasny sposob pokazania okna (np. klikniecie powiadomienia o polaczeniu)
    przelacz(app, strona = null, otworz = null) {
        if (!app) return; if (this.okno && this._app === app && !this.maly) { if (otworz) otworz(); else this.wroc(); return; }
        if (this.okno && this._app === app) { this.duzy(); return; }
        const gra = this.okno ? this.gra : this.naEkranie(); if (this.okno) this.wroc(false);
        if (!gra) { if (otworz) otworz(); else if (app.get_n_windows()) app.activate(); else app.open_new_window(-1); return; }   // zwykly pulpit: program otwiera sie normalnie
        this.gra = gra; this._app = app; this._strona = strona ?? this._ust.get_string('nakladka-strona'); const w = app.get_windows().find(x => !x.is_skip_taskbar());
        if (w) { otworz?.(); this._postaw(w); return; }
        this._anuluj(); this._osd(app); const c = this._czeka = {};
        c.id = global.display.connect('window-created', (_d, x) => { const spr = () => { if (this._czeka !== c) return; if (Shell.WindowTracker.get_default().get_window_app(x) === app && !x.is_skip_taskbar() && x.get_transient_for() === null) { this._anuluj(); this._postaw(x); } }; const a = x.get_compositor_private(); if (a) { const f = a.connect('first-frame', () => { a.disconnect(f); spr(); }); } else spr(); });
        c.t = GLib.timeout_add_seconds(GLib.PRIORITY_DEFAULT, 45, () => { c.t = 0; this._anuluj(); return GLib.SOURCE_REMOVE; }); c.f = global.display.connect('notify::focus-window', () => { if (!global.display.focus_window) this._doGryZaraz(); });   // zanim program sie otworzy, mozna dalej grac
        if (otworz) otworz(); else app.open_new_window(-1);
    }
    _anuluj() { const c = this._czeka; this._czeka = null; if (c) { global.display.disconnect(c.id); if (c.f) global.display.disconnect(c.f); if (c.t) GLib.source_remove(c.t); } }
    _osd(app) { Main.osdWindowManager.showOne(this.monitor.index, app.get_icon(), T(`Otwieram ${app.get_name()}…`, `Opening ${app.get_name()}…`), null, null); }
    _miejsce() {
        const m = this.monitor, st = this._strona;
        if (this.maly) { const w = Math.round(Math.max(360, m.width * .27)), h = Math.round(w * .62); return [m.x + m.width - w - 18, m.y + m.height - h - 18, w, h]; }
        const w = Math.min(m.width - 40, Math.round(Math.max(760, m.width * (st === 'srodek' ? .76 : .60)))), h = Math.round(m.height - 116), x = st === 'lewa' ? 20 : st === 'srodek' ? (m.width - w) / 2 : m.width - w - 20; return [m.x + Math.round(x), m.y + 70, w, h];
    }
    _postaw(w) {
        const r = w.get_frame_rect(); this.okno = w; this.maly = false; this._przed = {r: [r.x, r.y, r.width, r.height], max: w.is_maximized?.() ?? w.maximized_horizontally, min: w.minimized, gora: w.above};
        const t = global.get_current_time() || global.display.get_current_time_roundtrip(); if (w.is_fullscreen()) w.unmake_fullscreen(); try { w.unmaximize(); } catch { w.unmaximize(3); } if (w.minimized) w.unminimize();
        w.change_workspace(global.workspace_manager.get_active_workspace()); if (w.get_monitor() !== this.gra.get_monitor()) w.move_to_monitor(this.gra.get_monitor()); w.make_above(); w.activate(t); this._uloz();
        this._sid = [[w, w.connect('unmanaging', () => { this.okno = null; this._sprzatnij(); this._doGryZaraz(); })], [this.gra, this.gra.connect('unmanaging', () => { this.wroc(false); this.gra = null; })],
            [w, w.connect('position-changed', () => this._pasekNaMiejsce())], [w, w.connect('size-changed', () => this._pasekNaMiejsce())], [global.display, global.display.connect('notify::focus-window', () => { const f = global.display.focus_window; if (f && f === this.gra && !this.maly && this.okno && !this._zmiana) this.wroc(false); })]];
        this._zmiana = true; this._zt = GLib.timeout_add(GLib.PRIORITY_DEFAULT, 500, () => { this._zmiana = false; this._zt = 0; this._uloz(); return GLib.SOURCE_REMOVE; }); this._pasek(); this._cien(true);
    }
    _uloz() { if (this.okno) { this.okno.move_resize_frame(true, ...this._miejsce()); this._pasekNaMiejsce(); } }
    // gra pod spodem lekko przygasa, dzieki temu widac, gdzie teraz trafia klawiatura
    _cien(tak) {
        const a = this.gra?.get_compositor_private(); if (!tak) { this._mrok?.destroy(); this._mrok = null; return; } if (!a || this._mrok) return; const m = this.monitor;
        this._mrok = new St.Widget({style: 'background-color: rgba(0,0,0,.42);', x: m.x, y: m.y, width: m.width, height: m.height, opacity: 0}); global.window_group.insert_child_above(this._mrok, a); this._mrok.ease({opacity: 255, duration: ruch() ? 160 : 0, mode: Clutter.AnimationMode.EASE_OUT_QUAD});
        this._sid.push([global.display, global.display.connect_after('restacked', () => { const g = this.gra?.get_compositor_private(); if (this._mrok && g?.get_parent() === this._mrok.get_parent()) this._mrok.get_parent().set_child_above_sibling(this._mrok, g); })]);
    }
    _pasek() {
        const b = this.pasek = pudlo('mist-nad-pasek', false, {reactive: true}), g = (ik, t, f, tekst = false) => { const x = new St.Button({style_class: 'mist-nakl-guzik mist-nad-guzik', can_focus: true, accessible_name: t}), h = pudlo(''); h.add_child(ikona(ik, 16)); if (tekst) h.add_child(napis(t, '')); x.set_child(h); x.connect('clicked', f); b.add_child(x); return x; };
        g('go-previous-symbolic', T('Wróć do gry', 'Back to game'), () => this.wroc(), true); b.add_child(this._app.create_icon_texture(20)); b.add_child(napis(this._app.get_name(), 'mist-nakl-nazwa')); b.get_last_child().get_previous_sibling().y_align = Clutter.ActorAlign.CENTER;
        g('view-restore-symbolic', T('Mały podgląd w rogu', 'Small view in the corner'), () => this.zmniejsz()); g('view-reveal-symbolic', T('Przezroczystość', 'Transparency'), () => { const a = this.okno?.get_compositor_private(); if (a) a.opacity = a.opacity > 220 ? 190 : a.opacity > 150 ? 130 : 255; }); g('window-close-symbolic', T('Zamknij program', 'Close app'), () => { this.okno?.delete(global.get_current_time()); });
        Main.layoutManager.addTopChrome(b, {trackFullscreen: false}); this._pasekNaMiejsce(); b.opacity = 0; b.ease({opacity: 255, duration: ruch() ? 160 : 0, mode: Clutter.AnimationMode.EASE_OUT_QUAD});
    }
    _pasekNaMiejsce() { if (!this.pasek || !this.okno) return; const r = this.okno.get_frame_rect(), [, w] = this.pasek.get_preferred_width(-1), [, h] = this.pasek.get_preferred_height(-1); this.pasek.set_position(Math.round(r.x + (r.width - w) / 2), Math.max(this.monitor.y + 8, r.y - h - 8)); }
    zmniejsz() { if (!this.okno) return; this.maly = true; Main.osdWindowManager.showOne(this.monitor.index, this._app.get_icon(), T(`${skrot(this._ust, this._strona === 'srodek' ? 'skrot-przegladarka' : 'skrot-komunikator')}: duże okno`, `${skrot(this._ust, this._strona === 'srodek' ? 'skrot-przegladarka' : 'skrot-komunikator')}: large window`), null, null); this._cien(false); this.pasek?.hide(); this._uloz(); this._doGry(); }
    duzy() { if (!this.okno) return; this.maly = false; this.pasek?.show(); this._zmiana = true; this.okno.activate(global.get_current_time()); this._cien(true); this._uloz(); if (this._zt) GLib.source_remove(this._zt); this._zt = GLib.timeout_add(GLib.PRIORITY_DEFAULT, 300, () => { this._zmiana = false; this._zt = 0; return GLib.SOURCE_REMOVE; }); }
    // po zamknieciu okna fokus gubi sie chwile pozniej, dlatego gra dostaje go z opoznieniem
    _doGryZaraz() { if (this._gt) GLib.source_remove(this._gt); this._gt = GLib.timeout_add(GLib.PRIORITY_DEFAULT, 180, () => { this._gt = 0; if (!this.okno && !Main.modalCount && (!global.display.focus_window || global.display.focus_window === this.gra)) this._doGry(); return GLib.SOURCE_REMOVE; }); }
    _doGry() { if (this.gra && !this.gra.minimized) this.gra.activate(global.get_current_time() || global.display.get_current_time_roundtrip()); }
    _sprzatnij() { for (const [o, i] of this._sid ?? []) try { o.disconnect(i); } catch { /* okno juz zniknelo */ } this._sid = null; if (this._zt) GLib.source_remove(this._zt); this._zt = 0; this._zmiana = false; this._cien(false); this.pasek?.destroy(); this.pasek = null; this.maly = false; }
    wroc(doGry = true) {
        this._anuluj(); const w = this.okno, p = this._przed; this.okno = null; if (!w) return; this._sprzatnij();
        const a = w.get_compositor_private(); if (a) a.opacity = 255; if (!p.gora) w.unmake_above(); w.move_resize_frame(false, ...p.r); if (p.max) { try { w.maximize(); } catch { w.maximize(3); } } w.minimize(); if (doGry) this._doGry();
    }
}
