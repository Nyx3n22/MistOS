// Animacje MistOS: spokojne okna, reagujacy dok i wejscie pulpitu po zalogowaniu.
import Clutter from 'gi://Clutter';
import GLib from 'gi://GLib';
import Meta from 'gi://Meta';
import Shell from 'gi://Shell';
import St from 'gi://St';
import {Extension, InjectionManager} from 'resource:///org/gnome/shell/extensions/extension.js';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import {Start, mistaiGotowy, zapytajAI} from './start.js';
import {AnimowaneTlo} from './tlo.js';
import {Kolory, jasnosc} from './kolory.js';
import {Szybkie} from './szybkie.js';
import {Pulpit} from './pulpit.js';
import {ZnaczekSteam} from './steam.js';
import {Nakladka} from './nakladka.js';
import {Pulpity} from './pulpity.js';
import {Pasek} from './pasek.js';
import {Osiagniecia} from './osiagniecia.js';
import {Skyfold} from './skyfold.js';
import {ruch, BEZ3D, spokojneMenu} from './ruch.js';
import {Przejscie} from './przejscie.js';
import {Okna} from './okna.js';
import {Nagrywanie} from './nagrywanie.js';
import {Polecenia} from './polecenia.js';
import {Zrzuty} from './zrzuty.js';

const {EASE_OUT_BACK, EASE_OUT_QUAD, EASE_OUT_CUBIC} = Clutter.AnimationMode;

// styl otwierania okien: skala poczatkowa, przesuniecie w dol, czas, krzywa
const OKNA = {
    plynne: [0.97, 0, 180, EASE_OUT_CUBIC], sprezyste: [0.92, 14, 300, EASE_OUT_BACK],
    przyblizenie: [0.8, 0, 260, Clutter.AnimationMode.EASE_OUT_EXPO], unoszenie: [1, 60, 260, EASE_OUT_CUBIC],
};

// Zamykanie okna: zanikanie (z lekkim zmniejszeniem), opadanie, poswiata po oknie albo bez animacji. Dziala tak samo w kazdym programie.
function zamkniecie(actor, jak, koniec) {
    const D = BEZ3D ? 300 : 170, w = actor.meta_window, f = w.get_frame_rect(), cale = w.is_fullscreen();
    actor.set_pivot_point(0.5, 0.5);
    if (jak === 'brak') { actor.ease({opacity: 0, duration: 1, onStopped: koniec}); return; }
    if (jak === 'poswiata' && !cale) {
        const g = new St.Widget({style_class: 'mist-poswiata', reactive: false, x: f.x, y: f.y, width: f.width, height: f.height}); g.set_pivot_point(0.5, 0.5); global.window_group.add_child(g);
        g.ease({opacity: 0, scale_x: 1.02, scale_y: 1.02, duration: D * 2, mode: EASE_OUT_CUBIC, onStopped: () => g.destroy()}); actor.ease({opacity: 0, duration: D * .5, mode: EASE_OUT_QUAD, onStopped: koniec}); return;
    }
    const cel = jak === 'opadanie' ? {translation_y: 46} : {scale_x: cale ? 1 : .95, scale_y: cale ? 1 : .95};
    actor.ease({opacity: 0, ...cel, duration: D, mode: EASE_OUT_QUAD, onStopped: koniec});
}

export default class MistOS extends Extension {
    enable() {
        this._zamiany = new InjectionManager();
        this._doki = new Map();
        this._czasy = new Set();
        const mapowane = new WeakSet();

        // Bez karty 3D (np. maszyna wirtualna) GNOME wylacza wszystkie animacje. Tu dzialaja plynnie takze wtedy;
        // wylacznik "Animacje" w Ustawieniach nadal ma ostatnie slowo.
        this._wymuszone = global.force_animations;
        // Tryb lekki zostawia decyzje GNOME: na slabym komputerze bez karty 3D okna pojawiaja sie od razu.
        let lekko = false; try { lekko = new TextDecoder().decode(GLib.file_get_contents('/run/mistos/lekko')[1]).trim() === '1'; } catch { /* starsza wersja */ }
        if (!lekko) global.force_animations = true;

        let ust = null;
        try { ust = this.getSettings('pl.mistos.pulpit'); } catch { /* starszy system bez schematu */ }
        this.start = new Start(ust);
        this._ust = ust;
        if (ust) {
            this._pulpit = new Pulpit(ust);   // przeniesienie ustawien ze starszej wersji, motyw dzien/noc, pokaz slajdow
            this._kolory = new Kolory(ust);
            this._kolory.poZmianie = () => this._pasekKolor();
            this._szybkie = new Szybkie(ust);
            this._steam = new ZnaczekSteam(ust);
            this._skyfold = new Skyfold();
            this._przejscie = new Przejscie(); this._okna = new Okna();
            Main.wm.addKeybinding('zadania', ust, Meta.KeyBindingFlags.IGNORE_AUTOREPEAT, Shell.ActionMode.ALL & ~(Shell.ActionMode.LOCK_SCREEN | Shell.ActionMode.UNLOCK_SCREEN | Shell.ActionMode.LOGIN_SCREEN), () => { try { GLib.spawn_async(null, ['mistos-zadania'], null, GLib.SpawnFlags.SEARCH_PATH, null); } catch (e) { console.log(`MistOS: ${e.message}`); } });
            const klaw = (n, f) => { if (ust.settings_schema.has_key(n)) Main.wm.addKeybinding(n, ust, Meta.KeyBindingFlags.IGNORE_AUTOREPEAT, Shell.ActionMode.NORMAL | Shell.ActionMode.OVERVIEW, f); };
            klaw('skrot-szukaj', () => { const p = [...this.start._paski.values()]; if (p.length) this.start.szukajka.przelacz(p.find(x => x.get_children && Main.layoutManager.findIndexForActor(x) === global.display.get_current_monitor()) ?? p[0]); });
            // Win+M chowa wszystkie okna, Win+Shift+M przywraca dokladnie te, ktore schowal
            klaw('skrot-minimalizuj', () => { const o = global.workspace_manager.get_active_workspace().list_windows().filter(w => !w.minimized && w.can_minimize() && !w.skip_taskbar); if (o.length) { this._schowane = o; o.forEach(w => w.minimize()); } });
            klaw('skrot-przywroc', () => { const o = this._schowane ?? []; this._schowane = null; const z = global.display.sort_windows_by_stacking(o.filter(w => w.minimized && w.get_compositor_private())); z.forEach(w => w.unminimize()); z.at(-1)?.activate(global.get_current_time()); });
            this._pulpity = new Pulpity(ust);
            this._osiagniecia = new Osiagniecia(ust); this._pulpity.poDodaniu = () => this._osiagniecia.dodaj('pulpity'); this.start.poSzukaniu = () => this._osiagniecia.dodaj('szukaj');
            this._pasek = new Pasek(ust, this._pulpit.dok);
            this._nag = new Nagrywanie(ust); this._zrzuty = new Zrzuty(ust, this._nag); this._polecenia = new Polecenia(this._zrzuty, this._nag);
            this._nakladka = new Nakladka(ust, this.start, this._nag, this._zrzuty); this._nakladka.osiagniecia = this._osiagniecia;
        }
        this._wyglad();
        if (ust)
            this._tlo = new AnimowaneTlo(this.dir, ust);
        if (ust)
            this._zmiana = ust.connect('changed', () => this._wyglad());
        // Super+I: MistAI, a gdy cos jest zaznaczone, od razu z tym tekstem
        if (ust) {
            Main.wm.addKeybinding('mistai', ust, Meta.KeyBindingFlags.IGNORE_AUTOREPEAT, Shell.ActionMode.NORMAL, () => {
                if (!mistaiGotowy()) { zapytajAI(); return; }
                St.Clipboard.get_default().get_text(St.ClipboardType.PRIMARY, (_c, t) => t?.trim() ? zapytajAI('--tekst', t.slice(0, 6000)) : zapytajAI());
            });
        }

        // Blad GNOME 50: animacja z powtorzeniami (potrzasanie polem po zlym hasle) przy klatkach dluzszych niz ok. 0,2 s
        // ucieka na -792916736 px, a rysowanie bez karty graficznej wylacza wtedy cala sesje. Powtorzenia robimy sami, po kolei.
        this._zamiany.overrideMethod(Clutter.Actor.prototype, 'easeAsync', oryginal => async function (p) {
            const {repeatCount = 0, autoReverse = false, ...ruchy} = p;
            if (!(repeatCount > 0) || !autoReverse)
                return oryginal.call(this, p);
            const powrot = {...ruchy};
            for (const k of Object.keys(ruchy)) {
                if (!['duration', 'delay', 'mode', 'animationRequired', 'onStopped', 'onComplete'].includes(k))
                    powrot[k] = this[k];
            }
            for (let i = 0; i <= repeatCount; i++)
                await oryginal.call(this, i % 2 ? powrot : ruchy);
        });

        // Otwieranie i zamykanie okien. Okna dialogowe ruszaja sie tak samo jak zwykle, zamiast rozwijac sie od srodka jak roleta.
        const D = Meta.WindowType;
        this._zamiany.overrideMethod(Main.wm, '_getAnimationWindowType', oryginal => function (actor) {
            const typ = oryginal.call(this, actor);
            if (!ruch() || ![D.NORMAL, D.DIALOG, D.MODAL_DIALOG].includes(typ)) return typ;
            actor.ease = p => {
                delete actor.ease;
                const koniec = p.onStopped;
                if (p.opacity === 255 && !mapowane.has(actor)) {
                    mapowane.add(actor); actor.set_pivot_point(0.5, 0.5); actor.translation_y = 0;
                    if (BEZ3D) {   // okno od razu cale i ostre, tylko podjezdza o pare pikseli; na caly ekran bez ruchu
                        const w = actor.meta_window, cale = w.is_fullscreen() || w.is_maximized();
                        actor.opacity = 255; actor.set_scale(1, 1); actor.translation_y = cale ? 0 : 14;
                        actor.ease({translation_y: 0, duration: cale ? 1 : 220, mode: EASE_OUT_CUBIC, onStopped: koniec}); return;
                    }
                    const [skala, y, duration, mode] = OKNA[ust?.get_string('okna')] ?? OKNA.plynne;
                    actor.set_scale(skala, skala); actor.translation_y = y;
                    actor.ease({opacity: 255, duration: 120, mode: EASE_OUT_QUAD});
                    actor.ease({scale_x: 1, scale_y: 1, translation_y: 0, duration, mode, onStopped: koniec});
                } else if (BEZ3D && p.x !== undefined && p.opacity !== 0) {   // przywrocenie z paska
                    actor.set_scale(1, 1); actor.set_position(p.x, p.y); actor.translation_y = 14;
                    actor.ease({translation_y: 0, duration: 220, mode: EASE_OUT_CUBIC, onStopped: koniec});
                } else if (p.opacity === 0 && p.x === undefined) zamkniecie(actor, ust?.get_string('okna-zamykanie') ?? 'zanikanie', koniec);
                else if (p.opacity === 0 && BEZ3D) actor.ease({opacity: 0, translation_y: 30, duration: 260, mode: EASE_OUT_QUAD, onStopped: () => { actor.translation_y = 0; koniec?.(); }});   // chowanie na pasek
                else actor.ease(p);
            };
            return D.NORMAL;
        });
        // Bez karty 3D powiekszenie i przywrocenie okna od razu, bez dwoch obrazow jeden na drugim
        if (BEZ3D) this._zamiany.overrideMethod(Main.wm, '_sizeChangeWindow', () => (shellwm, actor) => shellwm.completed_size_change(actor));
        spokojneMenu(this._zamiany);
        // Menu na pulpicie i w programach: wysuwa sie spod kursora i pojawia plynnie
        this._okienka = global.window_manager.connect('map', (_wm, a) => {
            if (!ruch() || ![D.POPUP_MENU, D.DROPDOWN_MENU].includes(a.meta_window.get_window_type()) || a.height < 60) return;
            a.remove_all_transitions(); a.opacity = 0; a.translation_y = -12;
            a.ease({opacity: 255, duration: BEZ3D ? 230 : 130, mode: EASE_OUT_QUAD}); a.ease({translation_y: 0, duration: BEZ3D ? 320 : 200, mode: EASE_OUT_CUBIC});
        });

        // Wlasciwosci programu > Okno po uruchomieniu: pierwsze okno na caly ekran albo schowane na pasku
        this._noweOkna = global.display.connect('window-created', (_d, w) => this._pozniej(BEZ3D ? 260 : 120, () => {
            const a = w.get_compositor_private() && w.get_window_type() === Meta.WindowType.NORMAL && !w.get_transient_for() && Shell.WindowTracker.get_default().get_window_app(w), jak = a && a.get_n_windows() < 2 && a.get_app_info()?.get_string('X-MistOS-Okno');
            if (jak === 'max')
                w.maximize();
            else if (jak === 'min')
                w.minimize();
        }));

        // Dok: dok bywa tworzony od nowa po zmianie ustawien, wiec pilnujemy listy aktorow
        this._dodano = Main.layoutManager.uiGroup.connect('child-added', () => this._pozniej(400, () => this._podepnijDoki()));
        this._podepnijDoki();

        if (Main.layoutManager._startingUp)
            this._start = Main.layoutManager.connect('startup-complete', () => this._wejscie());
        else
            this._wejscie();
    }

    disable() {
        this._zamiany.clear();
        this._zamiany = null;
        global.force_animations = this._wymuszone;
        if (this._ust) { ['mistai', 'zadania', 'skrot-szukaj', 'skrot-minimalizuj', 'skrot-przywroc'].forEach(k => Main.wm.removeKeybinding(k)); this._schowane = null; }
        if (this._zmiana)
            this._ust.disconnect(this._zmiana);
        this._zmiana = this._ust = null;
        St.Settings.get().slow_down_factor = 1;
        this._klasy([]);
        global.window_manager.disconnect(this._okienka);
        global.display.disconnect(this._noweOkna);
        for (const k of ['_przejscie', '_okna', '_polecenia', '_skyfold', '_dane', '_osiagniecia', '_pasek', '_pulpity', '_nakladka', '_zrzuty', '_nag', '_tlo', '_steam', '_szybkie', '_kolory', '_pulpit']) {
            try { this[k]?.zniszcz(); } catch (e) { logError(e, `MistOS: ${k}`); }   // blokada ekranu wylacza dodatek: jeden blad nie moze zostawic polowy paska
            this[k] = null;
        }
        this.start.zniszcz();
        this.start = null;
        Main.layoutManager.uiGroup.disconnect(this._dodano);
        if (this._start)
            Main.layoutManager.disconnect(this._start);
        this._start = null;
        for (const id of this._czasy)
            GLib.source_remove(id);
        this._czasy.clear();
        for (const [dok, ids] of this._doki) {
            ids.forEach(id => dok.disconnect(id));
        }
        this._doki.clear();
        Main.panel.translation_y = 0;
        Main.panel.opacity = 255;
    }

    // Ustawienia > Personalizacja: klasy stylow na calej powloce
    _klasy(nowe) {
        for (const [aktor, klasa] of this._nadane ?? []) aktor.remove_style_class_name(klasa);
        this._nadane = nowe;
        for (const [aktor, klasa] of nowe) aktor.add_style_class_name(klasa);
    }

    _wyglad() {
        St.Settings.get().slow_down_factor = (BEZ3D ? 0.6 : 1) / (this._ust?.get_double('szybkosc') ?? 1);
        this._klasy([[Main.layoutManager.uiGroup, `mist-rog-${this._ust?.get_string('rog') ?? 'srednie'}`], [Main.panel, `mist-gora-${this._ust?.get_string('gorny-pasek') ?? 'zwykly'}`]]);
        this._pasekKolor();
    }

    // Kolor paska zadan "jak motyw" oraz ciemne albo jasne napisy na nim
    _pasekKolor() {
        const dok = this._pulpit?.dok;
        if (!dok || !this._kolory)
            return;
        const tryb = this._ust.get_string('pasek-kolor');
        if (tryb === 'auto') {
            const k = this._kolory.ciemny ? '#1c1c1e' : '#f3f3f5';
            if (dok.get_string('background-color') !== k)
                dok.set_string('background-color', k);
            if (!dok.get_boolean('custom-background-color'))
                dok.set_boolean('custom-background-color', true);
        }
        const jasny = tryb !== 'przezroczysty' && jasnosc(dok.get_string('background-color')) > .6 && dok.get_double('background-opacity') >= .3;
        this.start.naJasnym(jasny); this._pasek?.znaczniki.naJasnym(jasny);
    }

    _pozniej(ms, co) {
        const id = GLib.timeout_add(GLib.PRIORITY_DEFAULT, ms, () => {
            this._czasy.delete(id);
            co();
            return GLib.SOURCE_REMOVE;
        });
        this._czasy.add(id);
    }

    _podepnijDoki() {
        for (const dok of Main.layoutManager.uiGroup.get_children()) {
            if (dok.name !== 'dashtodockContainer' || this._doki.has(dok))
                continue;
            this.start.dodajDoDoku(dok);
            this._pasek?.dodaj(dok);
            this._doki.set(dok, [
                dok.connect('destroy', () => this._doki.delete(dok)),
            ]);
        }
    }

    // Po zalogowaniu gorny pasek zjezdza (dok wjezdza sam; jego translation_* nie wolno ruszac, bo trzyma nim polozenie)
    _wejscie() {
        if (!ruch() || Main.sessionMode.isLocked)
            return;
        Main.panel.translation_y = -48;
        Main.panel.opacity = 0;
        Main.panel.ease({translation_y: 0, opacity: 255, duration: 600, mode: EASE_OUT_CUBIC});
    }
}
