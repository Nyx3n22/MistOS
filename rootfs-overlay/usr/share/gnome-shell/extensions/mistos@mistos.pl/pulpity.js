// Pulpity: do trzech, z numerami w lewym gornym rogu. Klik w numer przelacza, plus dodaje, klik w obecny pokazuje podglady i zamykanie.
import Clutter from 'gi://Clutter';
import GLib from 'gi://GLib';
import GObject from 'gi://GObject';
import Meta from 'gi://Meta';
import Shell from 'gi://Shell';
import St from 'gi://St';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import * as PanelMenu from 'resource:///org/gnome/shell/ui/panelMenu.js';

export const NAJWIECEJ = 3;
const PL = /^(pl|csb|szl)/.test(GLib.get_language_names()[0]);
const T = PL ? {pulpit: 'Pulpit', nowy: 'Nowy pulpit', zamknij: 'Zamknij ten pulpit', okna: 'Pokaż wszystkie okna', pusty: 'Pusty'}
    : {pulpit: 'Desktop', nowy: 'New desktop', zamknij: 'Close this desktop', okna: 'Show all windows', pusty: 'Empty'};
const WM = () => global.workspace_manager;

const Przycisk = GObject.registerClass(class MistOSPulpity extends PanelMenu.Button {
    _init(p) {
        super._init(0, T.pulpit, false);
        this._clickGesture?.set_enabled(false);   // klikniecia obsluguja numery
        this.p = p; this.add_style_class_name('mist-pulpity');
        this.rzad = new St.BoxLayout({style_class: 'mist-pulpity-rzad', y_align: Clutter.ActorAlign.CENTER}); this.add_child(this.rzad);
        this.menu.actor.add_style_class_name('mist-pulpity-menu');
        this.menu.isEmpty = () => false;   // zawartosc powstaje dopiero przy otwarciu
        this.menu.connect('open-state-changed', (_m, o) => o ? this.podglady() : this.menu.box.destroy_all_children());
        this.odswiez();
    }
    odswiez() {
        this.rzad.destroy_all_children(); const n = WM().n_workspaces, t = WM().get_active_workspace_index();
        for (let i = 0; i < n; i++) {
            const b = new St.Button({label: String(i + 1), style_class: 'mist-pulpit-nr', can_focus: true, y_align: Clutter.ActorAlign.CENTER, accessible_name: `${T.pulpit} ${i + 1}`});
            if (i === t) b.add_style_pseudo_class('checked');
            b.connect('clicked', () => i === WM().get_active_workspace_index() ? this.menu.toggle() : this.p.idz(i)); this.rzad.add_child(b);
        }
        if (n < NAJWIECEJ) { const b = new St.Button({child: new St.Icon({icon_name: 'list-add-symbolic', icon_size: 13}), style_class: 'mist-pulpit-nr mist-pulpit-plus', can_focus: true, y_align: Clutter.ActorAlign.CENTER, accessible_name: T.nowy}); b.connect('clicked', () => this.p.dodaj()); this.rzad.add_child(b); }
        if (this.menu.isOpen) this.podglady();
    }
    // male obrazy pulpitow; okna sa klonami, wiec kosztuja tylko wtedy, gdy menu jest otwarte
    podglady() {
        const box = this.menu.box, m = Main.layoutManager.primaryMonitor, SZ = 208, s = SZ / m.width, WY = Math.round(m.height * s); box.destroy_all_children();
        const rzad = new St.BoxLayout({style_class: 'mist-pulpity-karty'}), n = WM().n_workspaces, teraz = WM().get_active_workspace_index();
        for (let i = 0; i < n; i++) {
            const v = new St.BoxLayout({orientation: Clutter.Orientation.VERTICAL, style_class: 'mist-pulpit-karta'}), ws = WM().get_workspace_by_index(i);
            const obraz = new St.Widget({clip_to_allocation: true, width: SZ, height: WY, layout_manager: new Clutter.FixedLayout()});
            const okna = global.display.sort_windows_by_stacking(ws.list_windows().filter(w => !w.minimized && !w.skip_taskbar && w.get_monitor() === m.index && w.get_compositor_private()));
            const doklej = (zr, x, y) => { const k = new Clutter.Clone({source: zr, x: (x - m.x) * s, y: (y - m.y) * s, scale_x: s, scale_y: s}); obraz.add_child(k); };
            doklej(Main.layoutManager._backgroundGroup, 0, 0); for (const w of okna) { const a = w.get_compositor_private(); doklej(a, a.x, a.y); }
            const b = new St.Button({style_class: 'mist-pulpit-obraz', child: obraz, can_focus: true}); if (i === teraz) b.add_style_pseudo_class('checked');
            b.connect('clicked', () => { this.menu.close(); this.p.idz(i); }); v.add_child(b);
            const dol = new St.BoxLayout({style_class: 'mist-pulpit-dol'}); dol.add_child(new St.Label({text: `${T.pulpit} ${i + 1}`, x_expand: true, y_align: Clutter.ActorAlign.CENTER}));
            if (n > 1) { const x = new St.Button({child: new St.Icon({icon_name: 'window-close-symbolic', icon_size: 14}), style_class: 'mist-pulpit-x', accessible_name: T.zamknij, can_focus: true}); x.connect('clicked', () => this.p.usun(i)); dol.add_child(x); }
            v.add_child(dol); rzad.add_child(v);
        }
        if (n < NAJWIECEJ) {
            const w = new St.BoxLayout({orientation: Clutter.Orientation.VERTICAL, style: 'spacing: 8px;', x_align: Clutter.ActorAlign.CENTER, y_align: Clutter.ActorAlign.CENTER, x_expand: true, y_expand: true}); w.add_child(new St.Icon({icon_name: 'list-add-symbolic', icon_size: 24})); w.add_child(new St.Label({text: T.nowy}));
            const b = new St.Button({style_class: 'mist-pulpit-obraz mist-pulpit-nowy', child: w, width: n === 1 ? SZ : 132, height: WY, can_focus: true, y_align: Clutter.ActorAlign.START}); b.connect('clicked', () => { this.menu.close(); this.p.dodaj(); }); rzad.add_child(b);
        }
        box.add_child(rzad); const o = new St.Button({label: T.okna, style_class: 'mist-pulpit-okna', x_align: Clutter.ActorAlign.CENTER, can_focus: true}); o.connect('clicked', () => { this.menu.close(); Main.overview.toggle(); }); box.add_child(o);
    }
});

export class Pulpity {
    constructor(ust) {
        this._akt = Main.panel.statusArea.activities; this._akt?.container.hide();
        this.przycisk = new Przycisk(this); Main.panel.addToStatusArea('mistos-pulpity', this.przycisk, 0, 'left'); const blok = () => { this.przycisk.container.visible = !Main.sessionMode.isLocked; }; this._tryb = Main.sessionMode.connect('updated', blok); blok();   // na ekranie blokady tylko zegar i zasilanie
        this._sygnaly = ['notify::n-workspaces', 'active-workspace-changed'].map(s => WM().connect(s, () => this.przycisk.odswiez()));
        for (const [k, f] of [['pulpit-nowy', () => this.dodaj()], ['pulpit-zamknij', () => this.usun(WM().get_active_workspace_index())]])
            if (ust.settings_schema.has_key(k)) Main.wm.addKeybinding(k, ust, Meta.KeyBindingFlags.IGNORE_AUTOREPEAT, Shell.ActionMode.NORMAL | Shell.ActionMode.OVERVIEW, f);
    }
    idz(i) { WM().get_workspace_by_index(i)?.activate(global.get_current_time()); }
    dodaj() { if (WM().n_workspaces < NAJWIECEJ) { WM().append_new_workspace(true, global.get_current_time()); this.poDodaniu?.(); } }
    // okna z zamykanego pulpitu przechodza na sasiedni, nic sie nie zamyka
    usun(i) { if (WM().n_workspaces > 1) WM().remove_workspace(WM().get_workspace_by_index(i), global.get_current_time()); }
    zniszcz() { Main.sessionMode.disconnect(this._tryb); this._sygnaly.forEach(s => WM().disconnect(s)); Main.wm.removeKeybinding('pulpit-nowy'); Main.wm.removeKeybinding('pulpit-zamknij'); this.przycisk.destroy(); if (Main.sessionMode.panel?.left?.includes('activities')) this._akt?.container.show(); }
}
