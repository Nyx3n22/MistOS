// Szybkie ustawienia (prawy gorny rog): kafelki z ikona w kolku, pelne nazwy, stan pod nazwa, konto u gory i ikony w menu wylaczania.
import AccountsService from 'gi://AccountsService';
import Clutter from 'gi://Clutter';
import GLib from 'gi://GLib';
import Pango from 'gi://Pango';
import St from 'gi://St';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import {Avatar} from 'resource:///org/gnome/shell/ui/userWidget.js';
import {QuickMenuToggle, QuickSlider, QuickToggle} from 'resource:///org/gnome/shell/ui/quickSettings.js';
import {uruchom} from './ruch.js';
import {litera} from './nakl_wspolne.js';

// ikony na wypadek, gdy przelacznik nie podal swojej (np. tryb zasilania w maszynie wirtualnej)
const IKONY = {PowerProfilesToggle: 'power-profile-balanced-symbolic', NMWiredToggle: 'network-wired-symbolic', NMWirelessToggle: 'network-wireless-symbolic', NMModemToggle: 'network-cellular-symbolic', NMBluetoothToggle: 'bluetooth-active-symbolic', NMVpnToggle: 'network-vpn-symbolic', BluetoothToggle: 'bluetooth-active-symbolic',
    NightLightToggle: 'night-light-symbolic', DarkModeToggle: 'dark-mode-symbolic', DoNotDisturbToggle: 'notifications-disabled-symbolic', KeyboardBrightnessToggle: 'keyboard-brightness-symbolic', RfkillToggle: 'airplane-mode-symbolic', RotationToggle: 'rotation-allowed-symbolic', BackgroundAppsToggle: 'background-app-ghost-symbolic'};
const MENU = ['weather-clear-night-symbolic', 'system-reboot-symbolic', 'system-shutdown-symbolic', null, 'system-log-out-symbolic', 'system-users-symbolic'];
const PL = GLib.get_language_names()[0].startsWith('pl'), STAN = PL ? ['Włączone', 'Wyłączone'] : ['On', 'Off'];

export class Szybkie {
    constructor(ust) {
        this._ust = ust; this._sprzatanie = []; this.menu = Main.panel.statusArea.quickSettings.menu; this.siatka = this.menu._grid;
        this.menu.box.add_style_class_name('mist-szybkie');
        for (const a of this.siatka.get_children()) this._ozdob(a);
        const id = this.siatka.connect('child-added', (_g, a) => this._ozdob(a));
        this._sprzatanie.push(() => this.siatka.disconnect(id));
        const u = ['szybkie-kolumny', 'szybkie-podpisy'].map(k => ust.connect(`changed::${k}`, () => this._uklad()));
        this._sprzatanie.push(() => u.forEach(i => ust.disconnect(i)));
        this._konto(); this._ikonyMenu(); this._uklad();
    }
    _uklad() { this.siatka.layout_manager.nColumns = this._ust.get_int('szybkie-kolumny'); for (const o of this._odswiez ?? []) o(); }

    _ozdob(a) {
        const zMenu = a instanceof QuickMenuToggle;
        if (a instanceof QuickSlider) { this._suwak(a); return; }
        if (!zMenu && !(a instanceof QuickToggle)) return;
        const srodek = zMenu ? a._box.get_first_child() : a, {_title: tytul, _subtitle: pod, _icon: ikona} = srodek;
        a.add_style_class_name('mist-kafelek'); if (zMenu) a.track_hover = true;
        tytul.clutter_text.set({ellipsize: Pango.EllipsizeMode.NONE, line_wrap: true, line_wrap_mode: Pango.WrapMode.WORD_CHAR, max_length: 0});
        tytul.x_align = Clutter.ActorAlign.FILL; tytul.get_parent().x_align = Clutter.ActorAlign.FILL; pod.x_align = Clutter.ActorAlign.FILL; pod.clutter_text.ellipsize = Pango.EllipsizeMode.END;
        ikona.set({y_align: Clutter.ActorAlign.CENTER, y_expand: false});
        const separator = zMenu ? a._box.get_child_at_index(1) : null;
        const popraw = () => {
            a[a.checked ? 'add_style_class_name' : 'remove_style_class_name']('wlaczony');
            if (!ikona.gicon && !ikona.icon_name) ikona.icon_name = IKONY[a.constructor.name] ?? 'emblem-system-symbolic';
            const podpisy = this._ust.get_boolean('szybkie-podpisy'); pod.text = podpisy ? (srodek.subtitle || STAN[a.checked ? 0 : 1]) : ''; pod.visible = podpisy;
            separator?.hide();
        };
        const ids = [['notify::checked', a], ['notify::subtitle', srodek], ['notify::title', srodek], ['notify::icon-name', ikona], ['notify::gicon', ikona]].map(([s, o]) => [o, o.connect_after(s, popraw)]);
        if (separator) ids.push([separator, separator.connect('notify::visible', () => separator.visible && separator.hide())]);
        this._dodaj(a, popraw, ids); popraw();
    }
    _dodaj(a, popraw, ids) {
        (this._odswiez ??= new Set()).add(popraw); let zyje = true;
        ids.push([a, a.connect('destroy', () => { zyje = false; this._odswiez.delete(popraw); })]);
        this._sprzatanie.push(() => { if (!zyje) return; ids.forEach(([o, i]) => { try { o.disconnect(i); } catch { /* juz zniknal */ } }); a.remove_style_class_name('mist-kafelek'); a.remove_style_class_name('wlaczony'); });
    }
    _suwak(a) {
        const proc = new St.Label({style_class: 'mist-suwak-procent', y_align: Clutter.ActorAlign.CENTER}), s = a.slider, stan = () => { proc.text = `${Math.round(s.value * 100)}%`; };
        const rzad = a.child; if (!rzad?.add_child || !s) return;
        rzad.insert_child_above(proc, a._iconButton ? s.get_parent() : null); const i = s.connect('notify::value', stan); stan(); this._sprzatanie.push(() => { try { s.disconnect(i); proc.destroy(); } catch { /* juz zniknal */ } });
    }

    // Zdjecie i nazwa konta zamiast pustego miejsca u gory; klikniecie otwiera Ustawienia
    _konto() {
        const system = Main.panel.statusArea.quickSettings._system?._systemItem, rzad = system?.child; if (!rzad) return;
        const osoba = AccountsService.UserManager.get_default().get_user(GLib.get_user_name()), b = new St.Button({style_class: 'mist-konto', can_focus: true, y_align: Clutter.ActorAlign.CENTER}), h = new St.BoxLayout({style_class: 'mist-konto-rzad'});
        const zdj = new Avatar(osoba, {iconSize: 30, styleClass: 'mist-konto-awatar'}), n = new St.Label({y_align: Clutter.ActorAlign.CENTER, style_class: 'mist-konto-nazwa'}); n.clutter_text.ellipsize = Pango.EllipsizeMode.END;
        const stan = () => { n.text = (osoba.is_loaded && osoba.get_real_name()?.trim()) || GLib.get_real_name().replace(/^Unknown$/, '') || GLib.get_user_name(); b.accessible_name = n.text; zdj.update(); litera(zdj, n.text, 30); };
        h.add_child(zdj); h.add_child(n); b.set_child(h); b.connect('clicked', () => { Main.panel.closeQuickSettings(); uruchom('mistos-ustawienia', 'system'); });
        const ids = ['notify::is-loaded', 'changed'].map(s => osoba.connect(s, stan)); stan(); rzad.insert_child_at_index(b, 0);
        // zrzut ekranu i Ustawienia przechodza na prawo, obok blokady i wylaczania
        const odstep = system._desktopSpacer; const [zrzut, ust] = rzad.get_children().filter(x => x.has_style_class_name?.('icon-button')).slice(0, 2);
        if (odstep && zrzut && ust) { rzad.set_child_below_sibling(odstep, zrzut); this._sprzatanie.push(() => rzad.set_child_above_sibling(odstep, ust)); }
        this._sprzatanie.push(() => { ids.forEach(i => osoba.disconnect(i)); b.destroy(); });
    }
    _ikonyMenu() {
        const poz = Main.panel.statusArea.quickSettings._system?._systemItem?.menu?._getMenuItems?.() ?? [], dodane = [];
        poz.forEach((p, i) => { if (!MENU[i] || !p.label) return; const ik = new St.Icon({icon_name: MENU[i], style_class: 'popup-menu-icon mist-menu-ikona', y_align: Clutter.ActorAlign.CENTER}); p.insert_child_below(ik, p.label); dodane.push(ik); });
        this._sprzatanie.push(() => dodane.forEach(i => i.destroy()));
    }
    zniszcz() { this._sprzatanie.reverse().forEach(f => f()); this._sprzatanie = []; this.menu.box.remove_style_class_name('mist-szybkie'); this.siatka.layout_manager.nColumns = 2; }
}
