// Dla prostych komend w Terminalu (mist screenshot, record, copy, paste, brightness): to, co umie zrobic tylko pulpit.
import Gio from 'gi://Gio';
import GLib from 'gi://GLib';
import Shell from 'gi://Shell';
import St from 'gi://St';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import {katZrzutow} from './zrzuty.js';
import {T} from './nakl_wspolne.js';

const IFACE = '<node><interface name="pl.mistos.Polecenia"><method name="Zrzut"><arg type="b" direction="in"/></method><method name="Nagraj"><arg type="s" direction="out"/></method><method name="Kopiuj"><arg type="s" direction="in"/></method><method name="Wklej"><arg type="s" direction="out"/></method><method name="Jasnosc"><arg type="i" direction="in"/><arg type="i" direction="out"/></method></interface></node>';
export class Polecenia {
    constructor(zrz, nag) { this._zrz = zrz; this._nag = nag; this._bus = Gio.DBusExportedObject.wrapJSObject(IFACE, this); try { this._bus.export(Gio.DBus.session, '/pl/mistos/Polecenia'); } catch { /* druga kopia */ } }
    // caly ekran od razu albo (wybor) pasek zrzutow
    Zrzut(wybor) {
        if (wybor) { Main.screenshotUI.open().catch(logError); return; }
        const m = Main.layoutManager.currentMonitor ?? Main.layoutManager.primaryMonitor;
        new Shell.Screenshot().screenshot_stage_to_content().then(([c, sk]) => this._zrz.zapiszObraz(c.get_texture(), [m.x, m.y, m.width, m.height].map(v => v * sk), sk, null, 0, 0, 1, katZrzutow(), T('Zrzut ekranu', 'Screenshot'))).catch(e => logError(e));
    }
    // odpowiada od razu: na wolnym komputerze nagrywanie rusza dopiero po kilkunastu sekundach, a o bledzie mowi powiadomienie
    Nagraj() { const n = this._nag; if (n.trwa) { n.stop(); return 'koniec'; } if (n._rusza) return 'rusza'; n.start().catch(logError); return 'start'; }
    Kopiuj(s) { St.Clipboard.get_default().set_text(St.ClipboardType.CLIPBOARD, s); }
    WklejAsync(_a, inv) { St.Clipboard.get_default().get_text(St.ClipboardType.CLIPBOARD, (_c, s) => inv.return_value(new GLib.Variant('(s)', [s ?? '']))); }
    // -1 tylko odczytuje; zwraca -1, gdy ekran nie pozwala zmienic jasnosci
    Jasnosc(ile) { const s = Main.brightnessManager?.globalScale; if (!s) return -1; if (ile >= 0) s.value = Math.max(.01, Math.min(1, ile / 100)); return Math.round(s.value * 100); }
    zniszcz() { this._bus.unexport(); }
}
