// Wspolne klocki nakladki do gier.
import Clutter from 'gi://Clutter';
import GLib from 'gi://GLib';
import Gio from 'gi://Gio';
import Shell from 'gi://Shell';
import St from 'gi://St';

const PL = GLib.get_language_names()[0].startsWith('pl');
export const T = (p, e) => PL ? p : e, PION = Clutter.Orientation.VERTICAL, SR = Clutter.ActorAlign.CENTER;
export const pudlo = (kl, pion = false, kw = {}) => new St.BoxLayout({style_class: kl, orientation: pion ? PION : Clutter.Orientation.HORIZONTAL, ...kw});
export const napis = (t, kl, kw = {}) => { const l = new St.Label({text: t, style_class: kl, y_align: SR, ...kw}); l.clutter_text.ellipsize = 3; return l; };
export const ikona = (n, px = 18, kw = {}) => new St.Icon({icon_name: n, icon_size: px, y_align: SR, ...kw});
// konto bez zdjecia: pierwsza litera imienia zamiast ikony, ktora nie miesci sie w kole
export function litera(a, nazwa, px) {
    if (!a.child) return; const n = nazwa?.trim(); if (!n) { a.child.icon_size = Math.round(px * .56); return; }
    a.child = new St.Label({text: [...n][0].toUpperCase(), x_align: SR, y_align: SR, style: `font-weight: 700; font-size: ${Math.round(px * .45)}px;`});
}
// okragly obrazek z pliku (awatar, ikona serwera); bez pliku pierwsza litera nazwy
export function awatar(plik, nazwa, px, kl = '') {
    const w = new St.Bin({style_class: `mist-awatar ${kl}`, width: px, height: px, y_align: SR}); w.ustaw = (p, n) => {
        if (w._p === p && w._n === n) return; w._p = p; w._n = n;
        if (p) { w.set_child(null); w.style = `background-image: url("file://${p.split('/').map(encodeURIComponent).join('/')}"); background-size: cover;`; }
        else { w.style = `font-size: ${Math.round(px * .42)}px;`; w.set_child(napis((n || '?').trim()[0]?.toUpperCase() ?? '?', '', {x_align: SR})); }
    }; w.ustaw(plik, nazwa); return w;
}
export const PRZEGLADARKI = ['mistos-web', 'org.mozilla.firefox', 'com.google.Chrome', 'com.brave.Browser', 'com.opera.Opera', 'com.opera.opera-gx', 'com.vivaldi.Vivaldi', 'com.microsoft.Edge', 'org.chromium.Chromium', 'io.github.zen_browser.zen', 'app.zen_browser.zen', 'one.ablaze.floorp', 'io.gitlab.librewolf-community', 'net.waterfox.waterfox', 'firefox', 'google-chrome', 'brave-browser'];
export const KOMUNIKATORY = ['com.discordapp.Discord', 'com.discordapp.DiscordCanary', 'dev.vencord.Vesktop', 'discord', 'com.teamspeak.TeamSpeak3', 'com.teamspeak.TeamSpeak', 'info.mumble.Mumble', 'org.telegram.desktop', 'org.signal.Signal', 'com.rtosta.zapzap', 'im.riot.Riot', 'com.slack.Slack', 'com.skype.Client', 'us.zoom.Zoom', 'com.github.IsmaelMartinez.teams_for_linux', 'com.viber.Viber', 'com.ktechpit.whatsie', 'im.dino.Dino', 'org.gnome.Fractal', 'com.sindresorhus.Caprine', 'chat.revolt.RevoltDesktop', 'chat.stoat.StoatDesktop', 'network.loki.Session'];
export const program = id => id ? Shell.AppSystem.get_default().lookup_app(id.endsWith('.desktop') ? id : `${id}.desktop`) : null;
export const krotki = a => (a?.get_id() ?? '').replace(/\.desktop$/, '');
export const czyDiscord = a => /discord|vesktop|armcord/i.test(krotki(a));
// gra: kategoria Game, okno Steam albo program na caly ekran, ktory nie jest przegladarka ani filmem
export function czyGra(o) {
    if (!o) return false; const a = Shell.WindowTracker.get_default().get_window_app(o);
    return /(^|;)Game(;|$)|steam_app_|gamescope/.test(`${a?.app_info?.get_categories?.() ?? ''};${o.get_wm_class() ?? ''}`);
}
export function domyslnaPrzegladarka(ust) {
    const w = program(ust.get_string('nakladka-przegladarka')); if (w) return w;
    return program(Gio.AppInfo.get_default_for_uri_scheme('https')?.get_id()) ?? PRZEGLADARKI.map(program).find(a => a) ?? null;
}
export function komunikator(ust) { return program(ust.get_string('nakladka-komunikator')) ?? KOMUNIKATORY.map(program).find(a => a) ?? null; }
export const skrot = (ust, k) => (ust.get_strv(k)[0] ?? '').replace(/<Control>|<Primary>/i, 'Ctrl + ').replace(/<Super>/i, 'Win + ').replace(/<Shift>/i, 'Shift + ').replace(/<Alt>/i, 'Alt + ').replace(/([a-z])$/, z => z.toUpperCase());
