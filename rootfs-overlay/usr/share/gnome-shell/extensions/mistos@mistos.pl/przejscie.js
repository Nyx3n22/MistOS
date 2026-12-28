// Zmiana motywu, tapety albo ukladu bez skoku: stary obraz ekranu zostaje na wierzchu i powoli znika, a pod nim wszystko juz jest nowe.
import Clutter from 'gi://Clutter';
import Gio from 'gi://Gio';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import {ruch, BEZ3D} from './ruch.js';

const IFACE = '<node><interface name="pl.mistos.Wyglad"><method name="Przejscie"/></interface></node>';
export class Przejscie {
    constructor() { this._bus = Gio.DBusExportedObject.wrapJSObject(IFACE, this); try { this._bus.export(Gio.DBus.session, '/pl/mistos/Wyglad'); } catch { /* druga kopia */ } }
    // wolane przez Ustawienia tuz przed zmiana
    Przejscie() {
        const t = Main.layoutManager.screenTransition; if (!t || !ruch() || Main.sessionMode.isLocked) return;
        t.run(); t.remove_all_transitions(); t.show(); t.opacity = 255;   // przy kilku zmianach pod rzad zostaje pierwszy obraz
        t.ease({opacity: 0, delay: BEZ3D ? 650 : 280, duration: BEZ3D ? 750 : 450, mode: Clutter.AnimationMode.EASE_IN_OUT_QUAD, onStopped: () => t.hide()});
    }
    zniszcz() { this._bus.unexport(); }
}
