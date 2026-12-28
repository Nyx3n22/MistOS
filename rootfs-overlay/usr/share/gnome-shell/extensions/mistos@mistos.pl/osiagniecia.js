// Profil MistOS: czas w programach i grach, liczniki i osiagniecia z dymkiem jak na Steam. Wszystko zostaje na tym komputerze.
import Clutter from 'gi://Clutter';
import Gio from 'gi://Gio';
import GLib from 'gi://GLib';
import Shell from 'gi://Shell';
import St from 'gi://St';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import {uruchom} from './ruch.js';

const PL = /^(pl|csb|szl)/.test(GLib.get_language_names()[0]), KAT = GLib.build_filenamev([GLib.get_user_data_dir(), 'mistos', 'profile']);
const IFACE = '<node><interface name="pl.mistos.Osiagniecia"><method name="Dodaj"><arg type="s" direction="in"/><arg type="i" direction="in"/></method><method name="Przeladuj"/><method name="Zapisz"/></interface></node>';
const czytaj = p => { try { return JSON.parse(new TextDecoder().decode(GLib.file_get_contents(p)[1])); } catch { return null; } };
const teraz = () => Math.floor(Date.now() / 1000), dzis = (d = 0) => GLib.DateTime.new_now_local().add_days(d).format('%Y-%m-%d');
const POMIJAJ = /^(mistos-|org\.gnome\.(Settings|Nautilus|Shell)|gjs|pl\.mistos)/;

export class Osiagniecia {
    constructor(ust) {
        this._ust = ust; this.spis = czytaj('/usr/share/mistos/osiagniecia.json')?.lista ?? []; this._kolejka = []; this.id = null; this._wczytaj();
        const tr = this._tr = Shell.WindowTracker.get_default(); this._sygnaly = [[tr, tr.connect('notify::focus-app', () => this._zmiana())]];
        const ap = Shell.AppSystem.get_default(); this._sygnaly.push([ap, ap.connect('app-state-changed', (_s, a) => { if (a.state === Shell.AppState.RUNNING) this._start(a); })]);
        this._sygnaly.push([global.display, global.display.connect('window-created', () => this._ile())]);
        try { this._sygnaly.push([Main.screenshotUI, Main.screenshotUI.connect('screenshot-taken', () => this.dodaj('zrzuty'))]); } catch { /* inna wersja GNOME */ }
        // zmiany wygladu licza sie tylko wtedy, gdy robi je uzytkownik, a nie harmonogram: osobno sprawdza to okno Ustawien
        this._gs = [new Gio.Settings({schema_id: 'org.gnome.desktop.background'}), new Gio.Settings({schema_id: 'org.gnome.desktop.interface'})]; const s = (g, k, l) => this._sygnaly.push([g, g.connect(`changed::${k}`, () => { if (this._okno('org.gnome.Settings') || this._okno('pl.mistos')) this.dodaj(l); })]);
        s(this._gs[0], 'picture-uri', 'tapety'); s(this._gs[1], 'color-scheme', 'motyw'); if (ust) s(ust, 'akcent', 'akcent'); if (ust) this._sygnaly.push([ust, ust.connect('changed::osiagniecia', () => {})]);
        this._bus = Gio.DBusExportedObject.wrapJSObject(IFACE, this); try { this._bus.export(Gio.DBus.session, '/pl/mistos/Osiagniecia'); } catch { /* druga kopia */ }
        this._zegar = GLib.timeout_add_seconds(GLib.PRIORITY_LOW, 60, () => { this._zmiana(); this._pora(); if (++this._tik % 5 === 0) this.zapisz(); return GLib.SOURCE_CONTINUE; }); this._tik = 0; this._pora(); this._zmiana();
    }
    Dodaj(n, i) { if (/^[a-z_]{2,24}$/.test(n)) this.dodaj(n, Math.max(1, Math.min(i, 1000))); }
    Przeladuj() { this.zapisz(true); this._wczytaj(); this._pora(); }
    Zapisz() { this._zmiana(); this.zapisz(true); }
    _okno(id) { return (this._tr.focus_app?.get_id() ?? '').startsWith(id); }

    _wczytaj() {
        this.id = czytaj(GLib.build_filenamev([KAT, 'aktywny.json']))?.id ?? null; this.kat = this.id && GLib.build_filenamev([KAT, this.id]);
        const w = n => (this.kat && czytaj(GLib.build_filenamev([this.kat, n]))) || {}; this.licz = w('liczniki.json'); this.zdobyte = w('zdobyte.json'); this.czas = w('czas.json'); this._brudne = false;
    }
    zapisz(odrazu = false) {
        if (!this.kat || !this._brudne) return; this._brudne = false;
        for (const [n, d] of [['liczniki.json', this.licz], ['zdobyte.json', this.zdobyte], ['czas.json', this.czas]]) {
            const p = GLib.build_filenamev([this.kat, n]), t = JSON.stringify(d);
            if (odrazu) try { GLib.file_set_contents(p, t); } catch (e) { console.warn(`profil MistOS: ${e.message}`); }
            else { const f = Gio.File.new_for_path(p); f.replace_contents_bytes_async(new GLib.Bytes(new TextEncoder().encode(t)), null, false, Gio.FileCreateFlags.REPLACE_DESTINATION, null, (_f, r) => { try { f.replace_contents_finish(r); } catch (e) { console.warn(`profil MistOS: ${e.message}`); } }); }
        }
    }

    // ------------------------------------------------------------ liczniki
    dodaj(n, i = 1) { if (!this.id) return; this.licz[n] = (this.licz[n] ?? 0) + i; this._brudne = true; this._sprawdz(); }
    najwiecej(n, w) { if (!this.id || (this.licz[n] ?? 0) >= w) return; this.licz[n] = w; this._brudne = true; this._sprawdz(); }
    _pora() {
        if (!this.id) return; const g = GLib.DateTime.new_now_local().get_hour(), d = dzis();
        if (this.licz.ostatni_dzien !== d) { this.licz.seria_teraz = this.licz.ostatni_dzien === dzis(-1) ? (this.licz.seria_teraz ?? 0) + 1 : 1; this.licz.ostatni_dzien = d; this.dodaj('dni'); this.najwiecej('seria', this.licz.seria_teraz); if (d.endsWith('-01-01')) this.najwiecej('nowyrok', 1); }
        if (g < 4 && this._aktywny()) this.najwiecej('noc', 1); if (g === 5) this.najwiecej('ranek', 1);
    }
    _aktywny() { return global.backend.get_core_idle_monitor().get_idletime() < 3e5 || global.display.focus_window?.is_fullscreen(); }
    _ile() { this.najwiecej('okna', global.get_window_actors().filter(a => !a.meta_window.skip_taskbar && a.meta_window.get_window_type() === 0).length); }
    _gra(a) { const i = a.get_id() ?? '', c = a.get_app_info()?.get_categories?.() ?? ''; return /(^|;)Game(;|$)/.test(c) && !/^(com\.valvesoftware\.Steam|steam|com\.heroic|net\.lutris|com\.usebottles)/.test(i) || /^steam_app_|^steam_icon_/.test(i) || /^steam_app_/.test(a.get_windows()[0]?.get_wm_class() ?? ''); }
    // okno bez wpisu w menu liczy sie tylko wtedy, gdy to gra ze Steam
    _wpis(a) { let i = a.get_id() ?? ''; if (i.startsWith('window:')) i = a.get_windows()[0]?.get_wm_class() ?? ''; if (!i || POMIJAJ.test(i) || (a.is_window_backed() && !/^steam_app_/.test(i))) return null; const n = a.is_window_backed() ? a.get_windows()[0]?.get_title() ?? i : a.get_name(), w = this.czas[i.replace(/\.desktop$/, '')] ??= {n, s: 0, u: 0}; w.n = n; w.g = this._gra(a) || undefined; return w; }
    _start(a) { if (!this.id) return; const w = this._wpis(a); if (!w) return; w.u++; w.o = teraz(); this._brudne = true; const gry = Object.values(this.czas).filter(x => x.g).length; if (gry) this.najwiecej('gry', gry); }
    // czas liczy sie dla programu, ktorego naprawde uzywasz; po 5 minutach bez ruchu staje, chyba ze to gra albo film na caly ekran
    _zmiana() {
        const n = GLib.get_monotonic_time() / 1e6, a = this._tr.focus_app;
        if (this.id && this._app && !Main.sessionMode.isLocked) {
            const d = Math.min(90, n - this._od); if (d > 0 && (this._app !== a || this._aktywny())) { const w = this._wpis(this._app); if (w) { w.s = Math.round((w.s + d) * 10) / 10; w.o = teraz(); this._brudne = true; if (w.g) { this.licz.czas_gier_s = (this.licz.czas_gier_s ?? 0) + d; this.najwiecej('czas_gier', Math.floor(this.licz.czas_gier_s / 60)); } this.najwiecej('najdluzej', Math.floor(w.s / 60)); } }
        }
        this._app = a; this._od = n;
    }

    // ------------------------------------------------------------ osiagniecia
    _sprawdz() {
        for (const o of this.spis) {
            if (this.zdobyte[o.id] || (o.licznik === 'zdobyte' ? Object.keys(this.zdobyte).length : this.licz[o.licznik] ?? 0) < o.cel) continue;
            this.zdobyte[o.id] = teraz(); this._brudne = true; this._kolejka.push(o); this._sprawdz(); break;
        }
        if (this._brudne && this._kolejka.length) this.zapisz(); if (!this._dymek) this._pokaz();
    }
    _pokaz() {
        const o = this._kolejka.shift(); if (!o || this._ust?.get_boolean('osiagniecia') === false || Main.sessionMode.isLocked) return;
        const m = Main.layoutManager.primaryMonitor, w = new St.BoxLayout({style_class: 'mist-osiagniecie', reactive: true, track_hover: true}); this._dymek = w;
        w.add_child(new St.Bin({style_class: `mist-osiag-ikona mist-osiag-${o.kolor}`, child: new St.Icon({icon_name: o.ikona, icon_size: 28}), y_align: Clutter.ActorAlign.CENTER})); const v = new St.BoxLayout({orientation: Clutter.Orientation.VERTICAL, y_align: Clutter.ActorAlign.CENTER, x_expand: true});
        for (const [t, k] of [[PL ? 'Osiągnięcie odblokowane' : 'Achievement unlocked', 'mist-osiag-nad'], [PL ? o.pl : o.en, 'mist-osiag-nazwa'], [PL ? o.plo : o.eno, 'mist-osiag-opis']]) { const l = new St.Label({text: t, style_class: k}); l.clutter_text.line_wrap = true; v.add_child(l); }
        w.add_child(v); w.add_child(new St.Label({text: `+${o.punkty}`, style_class: 'mist-osiag-xp', y_align: Clutter.ActorAlign.START})); Main.layoutManager.addTopChrome(w);
        // gra na caly ekran omija kompozytor; na czas dymka musi go uzyc
        let odblok = false; if (global.display.focus_window?.is_fullscreen()) { global.compositor.disable_unredirect(); odblok = true; }
        const [, sz] = w.get_preferred_width(-1), [, wy] = w.get_preferred_height(sz), pelny = m.inFullscreen, ob = Main.layoutManager.getWorkAreaForMonitor(m.index), x = m.x + m.width - sz - 18, karta = Main.layoutManager.uiGroup.get_children().find(c => c.visible && /\bmist-wynik\b/.test(c.style_class ?? '')), y = (karta ? karta.y + 6 : pelny ? m.y + m.height : ob.y + ob.height) - wy - 18;   // nad karta gotowego zrzutu
        w.set_position(x, y); global.display.get_sound_player().play_from_theme('complete', o.pl, null); const anim = St.Settings.get().enable_animations;
        if (anim) { w.translation_y = wy + 40; w.opacity = 0; w.ease({translation_y: 0, opacity: 255, duration: 220, mode: Clutter.AnimationMode.EASE_OUT_CUBIC}); }
        const koniec = () => { if (this._dymekId) { GLib.source_remove(this._dymekId); this._dymekId = 0; } const usun = () => { w.destroy(); if (odblok) global.compositor.enable_unredirect(); this._dymek = null; if (!this._koniec) this._pokaz(); }; if (anim && !this._koniec) w.ease({translation_x: sz + 30, opacity: 0, duration: 260, mode: Clutter.AnimationMode.EASE_IN_CUBIC, onStopped: usun}); else usun(); };
        this._zamknij = koniec; this._dymekId = GLib.timeout_add(GLib.PRIORITY_DEFAULT, 5500, () => { this._dymekId = 0; koniec(); return GLib.SOURCE_REMOVE; });
        const klik = new Clutter.ClickGesture(); klik.connect('recognize', () => { koniec(); uruchom('mistos-ustawienia', 'sklep', '@osiagniecia'); }); w.add_action(klik);
    }
    // dane dla nakladki do gier: ile razem w tym programie
    opis(a) { const w = a && this._wpis(a); if (!w || !this.id) return null; const m = Math.floor(w.s / 60); return PL ? `Razem: ${m < 60 ? `${m} min` : `${Math.floor(m / 60)} godz. ${m % 60} min`}` : `Total: ${m < 60 ? `${m} min` : `${Math.floor(m / 60)} h ${m % 60} min`}`; }
    zniszcz() { this._koniec = true; this._zmiana(); this.zapisz(true); if (this._dymek) this._zamknij(); GLib.source_remove(this._zegar); this._sygnaly.forEach(([o, i]) => o.disconnect(i)); this._bus.unexport(); }
}
