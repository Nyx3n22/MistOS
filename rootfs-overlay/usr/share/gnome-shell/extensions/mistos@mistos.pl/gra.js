// Tryb gry: gdy gra jest na calym ekranie, komputer przechodzi na wydajny tryb zasilania, ekran nie gasnie (pad to nie klawiatura), a synchronizacja i MistAI czekaja. Po grze wszystko wraca.
import Gio from 'gi://Gio';
import GLib from 'gi://GLib';
import {T, czyGra} from './nakl_wspolne.js';

const PP = ['org.freedesktop.UPower.PowerProfiles', '/org/freedesktop/UPower/PowerProfiles', 'org.freedesktop.UPower.PowerProfiles'];
const ZNAK = GLib.build_filenamev([GLib.get_user_runtime_dir(), 'mistos-gra']);
export class TrybGry {
    constructor(ust) { this._ust = ust; this.trwa = false; this.okno = null; this._sluch = new Set(); this._t = 0; this._ids = ['notify::focus-window', 'in-fullscreen-changed'].map(s => global.display.connect(s, () => this._spr())); this._uid = ust.connect('changed::tryb-gry', () => this._spr()); GLib.unlink(ZNAK); this._spr(); }
    zniszcz() { this._ids.forEach(i => global.display.disconnect(i)); this._ust.disconnect(this._uid); if (this._t) GLib.source_remove(this._t); this._t = 0; this._koniec(); }
    sluchaj(f) { this._sluch.add(f); }
    _spr() {
        const o = global.display.focus_window, gra = this._ust.get_boolean('tryb-gry') && o?.is_fullscreen() && czyGra(o); if (gra && this.trwa && o === this.okno) { if (this._t) { GLib.source_remove(this._t); this._t = 0; } return; }
        if (this._t) { GLib.source_remove(this._t); this._t = 0; } if (!gra && !this.trwa) return;
        // wejscie po 3 s, wyjscie dopiero po minucie: krotkie przelaczenie okna niczego nie zmienia
        this._t = GLib.timeout_add_seconds(GLib.PRIORITY_LOW, gra ? 3 : 60, () => { this._t = 0; if (gra) { if (global.display.focus_window === o) this._start(o); } else this._koniec(); return GLib.SOURCE_REMOVE; });
    }
    _start(o) {
        this._koniec(true); this.okno = o; this.trwa = true; this._un = o.connect('unmanaged', () => { this._un = 0; this._koniec(); }); try { GLib.file_set_contents(ZNAK, '1'); } catch { /* bez znaku tez dziala */ }
        this._wolaj(Gio.DBus.session, ['org.gnome.SessionManager', '/org/gnome/SessionManager', 'org.gnome.SessionManager'], 'Inhibit', new GLib.Variant('(susu)', ['MistOS', 0, T('Trwa gra', 'A game is running'), 8]), r => { if (this.trwa) this._ekran = r[0]; else this._pusc(r[0]); });
        this._wolaj(Gio.DBus.system, ['org.freedesktop.UPower', '/org/freedesktop/UPower', 'org.freedesktop.DBus.Properties'], 'Get', new GLib.Variant('(ss)', ['org.freedesktop.UPower', 'OnBattery']), r => { if (r[0].deepUnpack() || !this.trwa) return; this._wolaj(Gio.DBus.system, PP, 'HoldProfile', new GLib.Variant('(sss)', ['performance', T('Trwa gra', 'A game is running'), 'pl.mistos']), x => { if (this.trwa) this._prad = x[0]; else this._zwolnij(x[0]); }); });   // na baterii zostaje wybrany tryb
        this._sluch.forEach(f => f(true));
    }
    _pusc(c) { this._wolaj(Gio.DBus.session, ['org.gnome.SessionManager', '/org/gnome/SessionManager', 'org.gnome.SessionManager'], 'Uninhibit', new GLib.Variant('(u)', [c])); }
    _zwolnij(c) { this._wolaj(Gio.DBus.system, PP, 'ReleaseProfile', new GLib.Variant('(u)', [c])); }
    _koniec(cicho = false) { if (!this.trwa) return; this.trwa = false; if (this._un) this.okno.disconnect(this._un); this._un = 0; this.okno = null; GLib.unlink(ZNAK); if (this._ekran) this._pusc(this._ekran); if (this._prad !== undefined) this._zwolnij(this._prad); this._ekran = this._prad = undefined; if (!cicho) this._sluch.forEach(f => f(false)); }
    _wolaj(b, [n, s, i], m, a, po = null) { b.call(n, s, i, m, a, null, Gio.DBusCallFlags.NO_AUTO_START, 4000, null, (c, r) => { try { const x = c.call_finish(r); po?.(x.deepUnpack()); } catch { /* komputer bez tej uslugi */ } }); }
}
