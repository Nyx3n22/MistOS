// Lista otwartych okien dla Menedzera zadan: ktory proces ma okno i do jakiego programu nalezy.
import Gio from 'gi://Gio';
import Shell from 'gi://Shell';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';

const IFACE = '<node><interface name="pl.mistos.Okna"><method name="Lista"><arg type="a(uss)" direction="out"/></method><method name="Pokaz"><arg type="u" direction="in"/></method></interface></node>';
export class Okna {
    constructor() { this._bus = Gio.DBusExportedObject.wrapJSObject(IFACE, this); try { this._bus.export(Gio.DBus.session, '/pl/mistos/Okna'); } catch { /* druga kopia */ } }
    _okna() { return global.get_window_actors().map(a => a.meta_window).filter(o => o && !o.skip_taskbar && o.get_pid() > 0); }
    Lista() { const t = Shell.WindowTracker.get_default(); return this._okna().map(o => [o.get_pid(), t.get_window_app(o)?.id ?? '', o.title ?? '']); }
    Pokaz(pid) { const o = this._okna().find(x => x.get_pid() === pid); if (o) Main.activateWindow(o); }
    zniszcz() { this._bus.unexport(); }
}
