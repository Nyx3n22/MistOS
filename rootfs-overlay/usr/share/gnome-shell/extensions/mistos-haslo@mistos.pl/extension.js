// Ekran hasla MistOS: plynace fale za polem hasla (logowanie i blokada), kropki dokladnie na srodku, wyrazne pole i zegar do wyboru.
import Clutter from 'gi://Clutter';
import Gio from 'gi://Gio';
import GLib from 'gi://GLib';
import St from 'gi://St';
import {Extension, InjectionManager} from 'resource:///org/gnome/shell/extensions/extension.js';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import {UnlockDialog} from 'resource:///org/gnome/shell/ui/unlockDialog.js';
import {ZywaTapeta, barwyTapety, jasneTlo} from './fale.js';

const LOGOWANIE = '/etc/mistos/logowanie';   // nazwa tapety na ekranie logowania (zapisuja ja Ustawienia, po podaniu hasla)
const KLASY = ['mist-haslo-jasne', 'mist-haslo-ciemne', 'mist-zegar-gruby', 'mist-zegar-cienki', 'mist-zegar-maly', 'mist-zegar-ukryty', 'mist-bez-awatara'];

// Pole hasla: tekst, podpowiedz i kropki na srodku w pionie i w poziomie
function srodkuj(pole) {
    if (!pole || pole._mistSrodek) return;
    pole._mistSrodek = true; const t = pole.clutter_text;
    t.set({x_align: Clutter.ActorAlign.CENTER, y_align: Clutter.ActorAlign.CENTER, x_expand: true});
const pod = () => { const p = pole.hint_actor; if (p) p.translation_x = Math.round((pole.width - p.width) / 2 - p.x); };   // St.Entry zawsze uklada podpowiedz od lewej
    pole.connect('notify::allocation', pod); pole.connect('notify::hint-text', () => { pole.hint_actor?.connect('notify::allocation', pod); pod(); }); pole.hint_actor?.connect('notify::allocation', pod); pod();
    // kreska kursora nie przecina podpowiedzi: pojawia sie z pierwszym znakiem
    const kreska = () => { if (t.cursor_visible === !t.text) t.cursor_visible = !!t.text; };
    t.connect_after('text-changed', kreska); t.connect_after('notify::cursor-visible', () => { if (!t.text && t.cursor_visible) kreska(); }); kreska();
    // ikona oka jest po prawej, wiec po lewej zostawiamy tyle samo miejsca, inaczej srodek bylby przesuniety
    if (pole instanceof St.PasswordEntry && !pole.primary_icon) pole.primary_icon = new St.Icon({icon_name: 'view-reveal-symbolic', style_class: 'peek-password', opacity: 0, reactive: false});
}

export default class Haslo extends Extension {
    enable() {
        this._z = new InjectionManager(); this._tapety = [];
        this._ust = Gio.SettingsSchemaSource.get_default().lookup('pl.mistos.pulpit', true) ? new Gio.Settings({schema_id: 'pl.mistos.pulpit'}) : null;
        this._ifc = new Gio.Settings({schema_id: 'org.gnome.desktop.interface'}); this._tlo = new Gio.Settings({schema_id: 'org.gnome.desktop.background'});
        if (Main.sessionMode.isGreeter) this._logowanie(); else this._blokada();
    }
    _klasy(nowe) { const g = Main.layoutManager.uiGroup; KLASY.forEach(k => g.remove_style_class_name(k)); nowe.forEach(k => g.add_style_class_name(k)); }

    // ---------------------------------------------------------------- ekran logowania
    _logowanie() {
        const s = Main.screenShield, grupa = s?._lockDialogGroup ?? Main.layoutManager.screenShieldGroup;
        let nazwa = '0-klasyczna-ciemna'; try { nazwa = new TextDecoder().decode(GLib.file_get_contents(LOGOWANIE)[1]).trim() || nazwa; } catch { /* bez wyboru: domyslna */ }
        let ruch = 'auto'; try { ruch = new TextDecoder().decode(GLib.file_get_contents(`${LOGOWANIE}-fale`)[1]).trim(); } catch { /* bez wyboru: auto */ }
        const barwy = barwyTapety(nazwa, true); this._klasy([jasneTlo(barwy) ? 'mist-haslo-jasne' : 'mist-haslo-ciemne']);
        const rysuj = () => { this._tapety.forEach(t => t.zniszcz()); this._tapety = Main.layoutManager.monitors.map(m => new ZywaTapeta(grupa, m, barwy, 1, ruch)); [...this._tapety].reverse().forEach(t => grupa.set_child_below_sibling(t.aktor, null)); };
        rysuj(); this._mon = Main.layoutManager.connect('monitors-changed', rysuj);
        const pole = () => { const p = s?._dialog?._authPrompt; if (!p) return false; srodkuj(p._passwordEntry); srodkuj(p._textEntry); return true; };
        if (!pole()) { let n = 0; this._czekaj = GLib.timeout_add(GLib.PRIORITY_DEFAULT, 250, () => { if (!pole() && ++n < 80) return GLib.SOURCE_CONTINUE; this._czekaj = 0; return GLib.SOURCE_REMOVE; }); }
    }

    // ---------------------------------------------------------------- ekran blokady
    _blokada() {
        const ja = this, U = UnlockDialog.prototype, ust = (k, d) => ja._ust?.settings_schema.has_key(k) ? ja._ust.get_value(k).deepUnpack() : d;
        this._z.overrideMethod(U, '_updateBackgrounds', o => function () {
            ja._ciemny = ja._ifc.get_string('color-scheme') === 'prefer-dark'; const tryb = ust('blokada-tlo', 'krajobraz');
            ja._barwy = barwyTapety(ja._tlo.get_string(ja._ciemny ? 'picture-uri-dark' : 'picture-uri'), ja._ciemny); const jasne = tryb === 'krajobraz' && jasneTlo(ja._barwy);
            ja._klasy([jasne ? 'mist-haslo-jasne' : 'mist-haslo-ciemne', `mist-zegar-${ust('blokada-zegar', 'gruby')}`, ...(ust('blokada-avatar', true) ? [] : ['mist-bez-awatara'])]);
            o.call(this);
        });
        this._z.overrideMethod(U, '_createBackground', o => function (nr) {
            const tryb = ust('blokada-tlo', 'krajobraz');
            if (tryb === 'krajobraz') { new ZywaTapeta(this._backgroundGroup, Main.layoutManager.monitors[nr], ja._barwy, 1, ust('fale-ruch', 'auto')); return; }
            o.call(this, nr);
            if (tryb === 'tapeta') this._backgroundGroup.get_last_child().remove_effect_by_name('blur');
        });
        this._z.overrideMethod(U, '_ensureAuthPrompt', o => function () { o.call(this); srodkuj(this._authPrompt?._passwordEntry); srodkuj(this._authPrompt?._textEntry); });
    }

    disable() {
        this._z.clear(); this._z = null; if (this._mon) Main.layoutManager.disconnect(this._mon); if (this._czekaj) GLib.source_remove(this._czekaj);
        this._tapety.forEach(t => t.zniszcz()); this._tapety = []; this._klasy([]); this._mon = this._czekaj = 0; this._ust = this._ifc = this._tlo = null;
    }
}
