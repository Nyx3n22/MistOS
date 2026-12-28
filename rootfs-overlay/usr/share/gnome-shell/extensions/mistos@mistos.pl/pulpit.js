// Zachowania pulpitu z Ustawien: jednorazowe przeniesienie wygladu ze starszej wersji, ciemny motyw noca, pokaz slajdow.
import Gio from 'gi://Gio';
import GLib from 'gi://GLib';
import GdkPixbuf from 'gi://GdkPixbuf';

const WERSJA = 4, TAPETY = '/usr/share/backgrounds/mistos';
const schemat = id => Gio.SettingsSchemaSource.get_default().lookup(id, true) ? new Gio.Settings({schema_id: id}) : null;

export class Pulpit {
    constructor(ust) {
        this._ust = ust; this._ifc = schemat('org.gnome.desktop.interface'); this._tlo = schemat('org.gnome.desktop.background'); this.dok = schemat('org.gnome.shell.extensions.dash-to-dock'); this._wm = schemat('org.gnome.desktop.wm.preferences');
        this._przenies();
        this._ids = ['harmonogram', 'harmonogram-od', 'harmonogram-do'].map(k => ust.connect(`changed::${k}`, () => this._pora(true)));
        this._ids.push(...['pokaz-slajdow', 'slajdy-minuty', 'slajdy-folder'].map(k => ust.connect(`changed::${k}`, () => { this._ost = 0; })));
        this._ost = GLib.get_monotonic_time();
        this._czas = GLib.timeout_add_seconds(GLib.PRIORITY_LOW, 20, () => { this._pora(); this._slajd(); return GLib.SOURCE_CONTINUE; });
        this._pora();
        this._ding = schemat('org.gnome.shell.extensions.ding'); this._sl = []; for (const [g, k] of [[this._tlo, 'picture-uri'], [this._tlo, 'picture-uri-dark'], [this._ifc, 'color-scheme']]) this._sl.push([g, g.connect(`changed::${k}`, () => this._podpisy())]);
        this._podpisy();
    }
    // podpisy ikon na pulpicie: ciemne na jasnej tapecie, jasne na ciemnej
    _podpisy() {
        if (!this._ding?.settings_schema.has_key('dark-text-in-labels')) return;
        const u = this._tlo.get_string(this._ifc.get_string('color-scheme') === 'prefer-dark' ? 'picture-uri-dark' : 'picture-uri'); if (!u) return; this._anuluj?.cancel(); const an = this._anuluj = new Gio.Cancellable();
        Gio.File.new_for_uri(u).read_async(GLib.PRIORITY_LOW, an, (f, r) => {
            try {
                GdkPixbuf.Pixbuf.new_from_stream_at_scale_async(f.read_finish(r), 48, 48, false, an, (_o, w) => {
                    try {
                        const p = GdkPixbuf.Pixbuf.new_from_stream_finish(w), d = p.get_pixels(), n = p.get_n_channels(), s = p.get_rowstride(); let suma = 0, ile = 0;
                        for (let y = 2; y < 44; y++) for (let x = 30; x < 48; x++) { const i = y * s + x * n; suma += .299 * d[i] + .587 * d[i + 1] + .114 * d[i + 2]; ile++; }   // ikony stoja z prawej strony
                        const ciemne = suma / ile > 158; if (this._ding.get_boolean('dark-text-in-labels') !== ciemne) this._ding.set_boolean('dark-text-in-labels', ciemne);
                    } catch { /* nieznany format albo nowsza zmiana */ }
                });
            } catch { /* brak pliku */ }
        });
    }
    // Wersja 0.4: nowy domyslny wyglad (bialo-szaro-czarny) i przyciski okien po prawej, takze na kontach z 0.2 i 0.3
    _przenies() {
        if (this._ust.get_int('wersja-wygladu') >= WERSJA) return;
        for (const [s, klucze] of [[this._wm, ['button-layout']], [this._ifc, ['color-scheme', 'accent-color', 'gtk-theme', 'icon-theme', 'font-name', 'document-font-name']], [this._tlo, ['picture-uri', 'picture-uri-dark', 'picture-options']], [this.dok, ['background-color', 'custom-background-color', 'background-opacity', 'dash-max-icon-size']], [this._ust, ['pasek-kolor', 'gorny-pasek', 'akcent', 'rog', 'okna']]])
            for (const k of klucze) if (s?.settings_schema.has_key(k)) s.reset(k);
        // MistWeb zastepuje stara przegladarke w miejscu, w ktorym byla przypieta
        const pow = schemat('org.gnome.shell'), ul = pow.get_strv('favorite-apps'), nowe = [...new Set(ul.map(a => a === 'org.gnome.Epiphany.desktop' || a === 'mistos-przegladarki.desktop' ? 'mistos-web.desktop' : a))];
        if (nowe.join() !== ul.join()) pow.set_strv('favorite-apps', nowe);
        // Mozc dopisany kiedys przez Ubuntu osobom, ktore nie pisza po japonsku (uruchamial IBus i Xwayland)
        const kl = schemat('org.gnome.desktop.input-sources'), zr = kl?.get_value('sources').deepUnpack() ?? [];
        if (!GLib.get_language_names()[0].startsWith('ja') && zr.some(z => z[1] === 'mozc-jp')) kl.set_value('sources', new GLib.Variant('a(ss)', zr.filter(z => z[1] !== 'mozc-jp')));
        this._ust.set_int('wersja-wygladu', WERSJA);
        GLib.spawn_async(null, ['/usr/lib/mistos/wyglad-programow'], null, GLib.SpawnFlags.SEARCH_PATH, null);
    }
    _pora(odRazu = false) {
        if (!this._ust.get_boolean('harmonogram')) { this._noc = undefined; return; }
        const g = GLib.DateTime.new_now_local().get_hour(), od = this._ust.get_int('harmonogram-od'), doo = this._ust.get_int('harmonogram-do'), noc = od > doo ? g >= od || g < doo : g >= od && g < doo;
        if (noc === this._noc && !odRazu) return;   // reczna zmiana motywu dziala do nastepnej pory
        this._noc = noc; const cel = noc ? 'prefer-dark' : 'prefer-light';
        if (this._ifc.get_string('color-scheme') !== cel) this._ifc.set_string('color-scheme', cel);
    }
    _slajd() {
        if (!this._ust.get_boolean('pokaz-slajdow') || GLib.get_monotonic_time() - this._ost < this._ust.get_int('slajdy-minuty') * 6e7) return;
        this._ost = GLib.get_monotonic_time();
        const kat = Gio.File.new_for_path(this._ust.get_string('slajdy-folder') || TAPETY), obecna = this._tlo.get_string('picture-uri'), pliki = [];
        try {
            const w = kat.enumerate_children('standard::name,standard::content-type', Gio.FileQueryInfoFlags.NONE, null);
            for (let i; (i = w.next_file(null));) if (i.get_content_type()?.startsWith('image/')) pliki.push(kat.get_child(i.get_name()).get_uri());
        } catch { return; }
        const inne = pliki.filter(p => p !== obecna); if (!inne.length) return;
        const p = inne[Math.floor(Math.random() * inne.length)]; this._tlo.set_string('picture-uri', p); this._tlo.set_string('picture-uri-dark', p);
    }
    zniszcz() { this._anuluj?.cancel(); this._sl.forEach(([g, i]) => g.disconnect(i)); GLib.source_remove(this._czas); this._ids.forEach(i => this._ust.disconnect(i)); }
}
