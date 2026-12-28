// Wspolne ruchy MistOS: krotkie, bez powiekszania tekstu i bez odbijania. Do tego uruchamianie programow z kursorem oczekiwania.
import Clutter from 'gi://Clutter';
import Gio from 'gi://Gio';
import GLib from 'gi://GLib';
import St from 'gi://St';
import * as AppDisplay from 'resource:///org/gnome/shell/ui/appDisplay.js';
import * as BoxPointer from 'resource:///org/gnome/shell/ui/boxpointer.js';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';

const {EASE_OUT_QUAD, EASE_OUT_CUBIC} = Clutter.AnimationMode;
export const ruch = () => St.Settings.get().enable_animations;
// bez karty 3D ekran rysuje procesor: zadnego przenikania, bo przy kilku klatkach widac dwa obrazy naraz
export const BEZ3D = global.backend?.is_rendering_hardware_accelerated?.() === false;

// Program dostaje znacznik startu: od razu widac kursor oczekiwania, a gotowe okno staje na wierzchu
export function uruchom(...p) {
    try {
        const co = p.map(x => GLib.shell_quote(x).replaceAll('%', '%%')).join(' ');
        Gio.AppInfo.create_from_commandline(co, null, Gio.AppInfoCreateFlags.SUPPORTS_STARTUP_NOTIFICATION).launch([], global.create_app_launch_context(0, -1)); return true;
    } catch (e) { Main.notifyError('MistOS', e.message); return false; }
}

// Kazde menu powloki wysuwa sie o pare pikseli z miejsca klikniecia i znika od razu; litery sa ostre od pierwszej klatki
const WYSUW = 10;
export function spokojneMenu(zamiany) {
    zamiany.overrideMethod(BoxPointer.BoxPointer.prototype, 'open', oryginal => function (animate, onComplete) {
        const byl = this.visible && this.opacity > 0; oryginal.call(this, BoxPointer.PopupAnimation.NONE, onComplete);
        if (!animate || byl || !ruch()) return;
        const S = St.Side, o = this._arrowSide, x = o === S.LEFT ? -WYSUW : o === S.RIGHT ? WYSUW : 0, y = o === S.TOP ? -WYSUW : o === S.BOTTOM ? WYSUW : 0;
        this.remove_all_transitions(); this._muteInput = false; this.set_scale(1, 1); this.translation_x = x; this.translation_y = y;
        this.ease({translation_x: 0, translation_y: 0, duration: 150, mode: EASE_OUT_CUBIC});
        if (BEZ3D) this.opacity = 255; else { this.opacity = 0; this.ease({opacity: 255, duration: 100, mode: EASE_OUT_QUAD}); }
    });
    zamiany.overrideMethod(BoxPointer.BoxPointer.prototype, 'close', oryginal => function (animate, onComplete) {
        return oryginal.call(this, animate && !BEZ3D && ruch() ? BoxPointer.PopupAnimation.FADE : BoxPointer.PopupAnimation.NONE, onComplete);
    });
    zamiany.overrideMethod(AppDisplay.AppIcon.prototype, 'animateLaunch', () => function () {});   // bez odlatujacej, rozmytej kopii ikony
}

// Krotkie wcisniecie ikony pod palcem
export function wcisnij(a) {
    if (!a || !ruch()) return;
    a.set_pivot_point(.5, .5); a.ease({scale_x: .9, scale_y: .9, duration: 70, mode: EASE_OUT_QUAD, onStopped: () => a.ease({scale_x: 1, scale_y: 1, duration: 150, mode: EASE_OUT_CUBIC})});
}
