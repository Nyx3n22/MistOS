// Programy na pasku: styl Windows (podswietlenie, kreska pod ikona, podglad okien po najechaniu) i styl Mac (powiekszanie pod kursorem, kropki, podskok).
import Clutter from 'gi://Clutter';
import GLib from 'gi://GLib';
import Shell from 'gi://Shell';
import St from 'gi://St';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import * as PopupMenu from 'resource:///org/gnome/shell/ui/popupMenu.js';
import {ruch, uruchom, wcisnij} from './ruch.js';
import {Znaczniki} from './znacznik.js';

const {EASE_OUT_QUAD} = Clutter.AnimationMode, SR = Clutter.ActorAlign.CENTER;

const PL = /^(pl|csb|szl)/.test(GLib.get_language_names()[0]);
// wspolne pozycje menu programu, w Starcie i na pasku: jako administrator (nie dla programow z MistStore) i Wlasciwosci
export function dodatkiMenu(m, app) {
    const id = app.get_id() ?? '', inf = app.get_app_info(); if (!inf || app.is_window_backed()) return;
    const st = m._getMenuItems().find(x => ['App Details', 'Informacje o programie'].includes(x.label?.text?.replace(/\s/g, ' '))); if (st) st.destroy();   // zastepuja je Wlasciwosci
    // zaraz pod "Przypnij", a gdy go nie ma, na koncu
    const po = m._getMenuItems(), kt = po.findIndex(x => /^(Przypnij|Odepnij|Pin|Unpin)/.test(napisPozycji(x))); let gdzie = kt < 0 ? po.length : kt + 1;
    const dodaj = (n, f) => { const x = new PopupMenu.PopupMenuItem(n); x.connect('activate', f); m.addMenuItem(x, gdzie++); };
    if (!inf.get_string('X-Flatpak') && !/^(mistos-(sklep|ai|web|nakladka|powitanie|ochrona|aktualizacje)|org\.gnome\.Settings|steam)/.test(id)) dodaj(PL ? 'Uruchom jako administrator' : 'Run as administrator', () => uruchom('mistos-plik', 'admin', `app:${id}`));
    dodaj(PL ? 'Właściwości' : 'Properties', () => uruchom('mistos-plik', 'wlasciwosci', `app:${id}`)); ikonki(m);
    if (!m._mistKreski) m._mistKreski = m.connect('open-state-changed', (_m, otwarte) => { if (otwarte) { ikonki(m); kreski(m); } }); kreski(m);
}
const napisPozycji = x => x.label?.text?.replace(/\s/g, ' ') ?? '';
const IKONKI = [[/^(Nowe okno|New Window)/i, 'window-new-symbolic'], [/^(Przypnij|Odepnij|Pin|Unpin)/i, 'view-pin-symbolic'], [/administrator/i, 'security-high-symbolic'], [/^(Właściwości|Properties)/i, 'document-properties-symbolic'], [/^(Zakończ|Zamknij|Quit|Close)/i, 'window-close-symbolic'], [/graficz|graphics/i, 'video-display-symbolic'], [/prywat|incognito|private/i, 'view-conceal-symbolic'], [/kart|tab/i, 'tab-new-symbolic'], [/okna|windows/i, 'view-grid-symbolic']];
// ikony jak w pozostalych menu; pozycja bez pasujacej ikony dostaje puste miejsce, zeby napisy staly rowno
function ikonki(m) {
    for (const x of m._getMenuItems()) {
        if (x instanceof PopupMenu.PopupMenuSection) { ikonki(x); continue; }
        if (!(x instanceof PopupMenu.PopupMenuItem || x instanceof PopupMenu.PopupSubMenuMenuItem) || x._mistIk || !x.label) continue;
        x._mistIk = new St.Icon({icon_name: IKONKI.find(([w]) => w.test(napisPozycji(x)))?.[1] ?? '', style_class: 'popup-menu-icon'}); x.insert_child_below(x._mistIk, x.label);
    }
}
// jedna kreska miedzy grupami: puste sekcje i usuniete pozycje zostawialy po dwie obok siebie
function kreski(m) {
    const widac = a => a.visible && (!(a._delegate instanceof PopupMenu.PopupMenuSection) || a._delegate.box.get_children().some(widac));
    let ost = null, byla = true;
    for (const a of m.box.get_children()) {
        if (a._delegate instanceof PopupMenu.PopupSeparatorMenuItem) { if (!a._delegate.label?.text) a.visible = !byla; if (a.visible) { ost = a; byla = true; } } else if (widac(a)) byla = false;
    }
    if (byla && ost) ost.visible = false;
}

// Podglad okien nad ikona, jak w Windows: najechanie pokazuje, klik otwiera, krzyzyk zamyka
class Podglad {
    constructor() {
        this.okno = new St.BoxLayout({style_class: 'mist-podglad', reactive: true, track_hover: true, visible: false}); Main.layoutManager.addTopChrome(this.okno);
        this.okno.connect('notify::hover', () => this.okno.hover ? this._stop() : this.schowaj(260)); this._ov = Main.overview.connect('showing', () => this.schowaj(0)); this.ikona = null;
    }
    _stop() { if (this._id) GLib.source_remove(this._id); this._id = 0; }
    _za(ms, co) { this._stop(); this._id = GLib.timeout_add(GLib.PRIORITY_DEFAULT, ms, () => { this._id = 0; co(); return GLib.SOURCE_REMOVE; }); }
    najechano(ikona) {
        if (ikona === this.ikona) { this._stop(); return; }
        if (!ikona?.app || !this._okna(ikona).length) { this.schowaj(this.ikona ? 200 : 0); return; }
        this._za(this.ikona ? 90 : 420, () => this._pokaz(ikona));
    }
    _okna(i) { return i.app.get_windows().filter(w => !w.skip_taskbar); }
    schowaj(ms) { const f = () => { this.okno.hide(); this.okno.destroy_all_children(); this.ikona = null; }; if (ms) this._za(ms, f); else { this._stop(); f(); } }
    _pokaz(ikona) {
        if (!ikona.get_stage() || Main.overview.visible || Main.actionMode & Shell.ActionMode.POPUP) return;
        const okna = this._okna(ikona).slice(0, 6), m = Main.layoutManager.findMonitorForActor(ikona) ?? Main.layoutManager.primaryMonitor, SZ = Math.min(210, Math.floor((m.width - 60) / Math.max(1, okna.length)) - 26), WY = Math.round(SZ * .62);
        this.okno.destroy_all_children(); if (!okna.length) { this.okno.hide(); return; } this.ikona = ikona;
        for (const w of okna) {
            const v = new St.BoxLayout({orientation: Clutter.Orientation.VERTICAL, style: 'spacing: 7px;'}), g = new St.BoxLayout({style: 'spacing: 7px;'}); g.add_child(ikona.app.create_icon_texture(16));
            const n = new St.Label({text: w.get_title() ?? ikona.app.get_name(), x_expand: true, y_align: SR}); n.clutter_text.ellipsize = 3; n.set_style(`max-width: ${SZ - 56}px;`); g.add_child(n);
            const x = new St.Button({style_class: 'mist-podglad-x', child: new St.Icon({icon_name: 'window-close-symbolic', icon_size: 14}), accessible_name: 'x', y_align: SR}); x.connect('clicked', () => { w.delete(global.get_current_time()); if (okna.length < 2) this.schowaj(0); else this._za(350, () => this._pokaz(ikona)); }); g.add_child(x); v.add_child(g);
            const obraz = new St.Widget({clip_to_allocation: true, width: SZ, height: WY, layout_manager: new Clutter.FixedLayout()}), a = w.get_compositor_private(), f = w.get_frame_rect(), b = w.get_buffer_rect(), s = Math.min(SZ / f.width, WY / f.height);
            if (a) obraz.add_child(new Clutter.Clone({source: a, scale_x: s, scale_y: s, x: (SZ - f.width * s) / 2 - (f.x - b.x) * s, y: (WY - f.height * s) / 2 - (f.y - b.y) * s}));
            v.add_child(obraz); const k = new St.Button({style_class: 'mist-podglad-okno', child: v}); if (w.has_focus()) k.add_style_pseudo_class('checked'); k.connect('clicked', () => { this.schowaj(0); Main.activateWindow(w); }); this.okno.add_child(k);
        }
        ikona.get_parent()?.hideLabel?.(); this.okno.show(); const [, sz] = this.okno.get_preferred_width(-1), [, wy] = this.okno.get_preferred_height(sz), [ix, iy] = ikona.get_transformed_position();
        const x = Math.round(Math.max(m.x + 8, Math.min(m.x + m.width - sz - 8, ix + ikona.width / 2 - sz / 2))), y = iy > m.y + m.height / 2 ? Math.round(iy - wy - 12) : Math.round(iy + ikona.height + 12); this.okno.set_position(x, y);
        if (ruch()) { this.okno.opacity = 0; this.okno.translation_y = 8; this.okno.ease({opacity: 255, translation_y: 0, duration: 140, mode: EASE_OUT_QUAD}); }
    }
    zniszcz() { this._stop(); Main.overview.disconnect(this._ov); this.okno.destroy(); }
}

export class Pasek {
    constructor(ust, dok) { this.znaczniki = new Znaczniki(ust, this); this._ust = ust; this._dok = dok; this.podglad = new Podglad(); this._doki = new Set(); this._id = [ust?.connect('changed::pasek-styl', () => this.styl()), dok?.connect('changed::extend-height', () => this.styl())]; }
    get windows() { const s = this._ust?.get_string('pasek-styl') ?? 'auto'; return s === 'auto' ? this._dok?.get_boolean('extend-height') ?? true : s === 'windows'; }
    styl() { for (const d of this._doki) { this._opusc(d); d.remove_style_class_name(this.windows ? 'mist-pasek-mac' : 'mist-pasek-windows'); d.add_style_class_name(this.windows ? 'mist-pasek-windows' : 'mist-pasek-mac'); const v = d.dash?._box?.get_parent(); if (v && 'clip_to_view' in v) v.clip_to_view = this.windows; } this.znaczniki.odswiez(); }
    dodaj(dok) {
        this._doki.add(dok); dok.connect('destroy', () => this._doki.delete(dok)); this.styl(); this.znaczniki.dodaj(dok); const d = dok.dash; if (!d) return;
        d.reactive = true; d.track_hover = true;   // GNOME 50 oddaje ruch myszy tylko elementom reaktywnym
        // menu ikony buduje sie od nowa przy kazdym otwarciu, wiec nasze pozycje dochodza zaraz po nim
        d.connect('menu-opened', () => GLib.idle_add(GLib.PRIORITY_DEFAULT, () => { if (this._koniec) return GLib.SOURCE_REMOVE; this.podglad.schowaj(0); const i = d._box.get_children().map(e => e.child).find(c => c?._menu?.isOpen); if (i?.app) dodatkiMenu(i._menu, i.app); return GLib.SOURCE_REMOVE; }));
        d.connect('captured-event', (_a, z) => { this.zdarzenie(dok, z); return Clutter.EVENT_PROPAGATE; }); d.connect('notify::hover', () => { if (!d.hover) this.wyjscie(dok); });
    }
    zdarzenie(dok, z) {
        if (this._koniec) return;
        const typ = z.type(), T = Clutter.EventType;
        if (typ === T.ENTER || typ === T.MOTION) {
            const e = this._element(global.stage.get_event_actor(z), dok);
            if (this.windows) this.podglad.najechano(e?.child); else this._unies(dok, global.stage.get_event_actor(z));
        } else if (typ === T.BUTTON_PRESS) { this.podglad.schowaj(0); if (z.get_button() === Clutter.BUTTON_PRIMARY) wcisnij(this._cel(global.stage.get_event_actor(z), dok)); }   // prawy przycisk tylko otwiera menu
    }
    wyjscie(dok) { if (this._koniec) return; if (this.windows) this.podglad.schowaj(this.podglad.ikona ? 260 : 0); else this._opusc(dok); }
    // element paska pod kursorem: potomek listy ikon, ktory zawiera ikone programu
    _element(a, dok) { for (; a && a !== dok; a = a.get_parent()) if (a.has_style_class_name?.('dash-item-container')) return a; return null; }

    // ikona pod kursorem unosi sie o kilka pikseli i zostaje w pasku; nie rosnie, wiec jest ostra, a pasek i otwarte menu stoja w miejscu
    _unies(dok, a) {
        const c = this.windows ? null : this._cel(a, dok); if (c === dok._mistUnos) return; this._opusc(dok); if (!c || !ruch()) return;
        const o = Math.round(dok.dash.iconSize * .1), s = dok.position ?? dok._position ?? St.Side.BOTTOM; dok._mistUnos = c;
        c.ease({translation_x: s === St.Side.LEFT ? o : s === St.Side.RIGHT ? -o : 0, translation_y: s === St.Side.BOTTOM ? -o : s === St.Side.TOP ? o : 0, duration: 130, mode: EASE_OUT_QUAD});
    }
    _opusc(dok) { const c = dok._mistUnos; dok._mistUnos = null; try { c?.ease({translation_x: 0, translation_y: 0, duration: ruch() ? 150 : 0, mode: EASE_OUT_QUAD}); } catch { /* ikona juz zniknela */ } }
    // sama ikona: programu z paska albo Startu
    _cel(a, dok) { for (; a && a !== dok; a = a.get_parent()) { if (a.has_style_class_name?.('dash-item-container')) return a.child?.icon ?? a.child; if (a.has_style_class_name?.('mist-start-przycisk')) return a.child; } return null; }
    zniszcz() {
        this._koniec = true;
        if (this._id[0]) this._ust.disconnect(this._id[0]); if (this._id[1]) this._dok.disconnect(this._id[1]);
        for (const d of this._doki) { this._opusc(d); d.remove_style_class_name('mist-pasek-mac'); d.remove_style_class_name('mist-pasek-windows'); }
        this.podglad.zniszcz(); this.znaczniki.zniszcz();
    }
}
