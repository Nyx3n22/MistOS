"""Skroty klawiszowe: wspolne okienko „Nacisnij klawisze” i sprawdzanie, kto juz uzywa skrotu."""
from gi.repository import Adw, Gdk, Gio, GLib, Gtk
from tlumaczenia import _

SKROTY = 'org.gnome.settings-daemon.plugins.media-keys'; SK_KAT = '/org/gnome/settings-daemon/plugins/media-keys/custom-keybindings/'
NAZWY = {'Super': 'Win', 'Escape': 'Esc', 'Print': 'Print Screen', 'Space': _('spacja').capitalize(), 'Delete': 'Del'}
def napis(b):
    """<Super><Shift>s -> Win + Shift + S; kolejnosc jak na zwyklych klawiaturach."""
    ok, k, m = Gtk.accelerator_parse(b)
    if not ok or not k: return b
    c = [n for n, x in (('Ctrl', Gdk.ModifierType.CONTROL_MASK), ('Win', Gdk.ModifierType.SUPER_MASK), ('Alt', Gdk.ModifierType.ALT_MASK), ('Shift', Gdk.ModifierType.SHIFT_MASK)) if m & x]; l = Gtk.accelerator_get_label(k, 0); return ' + '.join(c + [{'Left': '←', 'Right': '→', 'Up': '↑', 'Down': '↓'}.get(l) or NAZWY.get(l, l)])
def kto_ma(b, pomin=''):
    """Kto juz uzywa skrotu; pomin: sciezka wlasnego skrotu albo 'schemat klucz'."""
    l = Gio.Settings.new(SKROTY)
    for s in l.get_strv('custom-keybindings'):
        if s != pomin and (g := Gio.Settings.new_with_path(SKROTY + '.custom-keybinding', s)).get_string('binding') == b: return g.get_string('name')
    for sch in ('org.gnome.desktop.wm.keybindings', 'org.gnome.shell.keybindings', 'org.gnome.mutter.keybindings', 'pl.mistos.pulpit', SKROTY):
        z = Gio.SettingsSchemaSource.get_default().lookup(sch, True)
        if not z: continue
        g = Gio.Settings.new(sch)
        for k in z.list_keys():
            w = g.get_value(k)
            if f'{sch} {k}' != pomin and w.get_type_string() == 'as' and b in w.unpack(): return z.get_key(k).get_summary() or k
    return ''
class Klucz:
    """Skrot zapisany w ustawieniach pulpitu."""
    def __init__(self, schemat, klucz): self.g, self.s, self.k = Gio.Settings.new(schemat), schemat, klucz
    def jest(self): return (self.g.get_strv(self.k) or [''])[0]
    def ustaw(self, b): self.g.set_strv(self.k, [b] if b else [])
    def zajety(self, b): return kto_ma(b, f'{self.s} {self.k}')
def zlap(okno, sk, po):
    """Okienko, ktore czeka na nacisniecie klawiszy i zapisuje je w sk (jest, ustaw, zajety)."""
    d = Adw.AlertDialog(heading=_('Naciśnij klawisze'), body=_('Na przykład Ctrl + Alt + 1. Esc anuluje.')); l = Gtk.Label(label='…', css_classes=['title-1']); d.set_extra_child(l); d.add_response('nie', _('Anuluj')); d.add_response('tak', _('Zapisz')); d.set_response_enabled('tak', False); d.set_response_appearance('tak', Adw.ResponseAppearance.SUGGESTED); wyb = ['']; k = Gtk.EventControllerKey(propagation_phase=Gtk.PropagationPhase.CAPTURE)
    def klawisz(_k, kv, _kod, m):
        m &= Gtk.accelerator_get_default_mod_mask()
        if kv == Gdk.KEY_Escape and not m: d.close(); return True
        if not Gtk.accelerator_valid(kv, m): l.set_label(Gtk.accelerator_get_label(0, m) + '…' if m else '…'); return True
        if not m & (Gdk.ModifierType.CONTROL_MASK | Gdk.ModifierType.ALT_MASK | Gdk.ModifierType.SUPER_MASK) and not Gdk.KEY_F1 <= kv <= Gdk.KEY_F12: d.set_body(_('Dodaj Ctrl, Alt albo Windows, żeby nie przeszkadzać w pisaniu.')); return True
        wyb[0] = Gtk.accelerator_name(Gdk.keyval_to_lower(kv), m); z = sk.zajety(wyb[0]); l.set_label(napis(wyb[0])); d.set_body(_('Ten skrót ma już: {}').format(z) if z else _('Ten skrót jest wolny.')); d.set_response_enabled('tak', not z); return True
    k.connect('key-pressed', klawisz); d.add_controller(k)
    if (pow := okno.get_surface()) and hasattr(pow, 'inhibit_system_shortcuts'): pow.inhibit_system_shortcuts(None); d.connect('closed', lambda _d: pow.restore_system_shortcuts())
    d.connect('response', lambda _d, o: o == 'tak' and wyb[0] and (sk.ustaw(wyb[0]), po())); d.present(okno)
def wiersz_skrotu(tytul, opis, sk, ik=None):
    """Wiersz Ustawien z klawiszem, ktory mozna zmienic albo wylaczyc."""
    r = Adw.ActionRow(title=GLib.markup_escape_text(tytul), subtitle=GLib.markup_escape_text(opis)); ik and r.add_prefix(ik); us = Gtk.Button(icon_name='edit-clear-symbolic', tooltip_text=_('Usuń skrót'), valign=Gtk.Align.CENTER, css_classes=['flat']); b = Gtk.Button(valign=Gtk.Align.CENTER)
    def pokaz(): j = sk.jest(); b.set_label(napis(j) if j else _('Ustaw')); us.set_visible(bool(j))
    us.connect('clicked', lambda _x: (sk.ustaw(''), pokaz())); b.connect('clicked', lambda _x: zlap(r.get_root(), sk, pokaz)); r.add_suffix(us); r.add_suffix(b); pokaz(); return r
