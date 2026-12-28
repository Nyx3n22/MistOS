"""Instalowanie programow z Flathub na koncie uzytkownika (bez hasla) z prawdziwym postepem w procentach."""
import os, subprocess, threading
import gi
gi.require_version('Flatpak', '1.0')
from gi.repository import Flatpak, Gio, GLib

FLATHUB = os.environ.get('MISTOS_FLATHUB_REPO', 'https://dl.flathub.org/repo/flathub.flatpakrepo')
_blokada = threading.Lock()   # jedna operacja naraz; kolejne czekaja
stan = {}                     # id -> ulamek postepu trwajacej operacji
sluchacze = []                # f(id, ulamek|None, blad|None) - wolane z watku roboczego
_przerwy = {}                 # id -> Gio.Cancellable trwajacej operacji
PRZERWANE = 'przerwane'

def _ikona_paska():
    """Pasek postepu na ikonie MistStore na pasku zadan."""
    try:
        w = {'progress-visible': GLib.Variant('b', bool(stan)), 'progress': GLib.Variant('d', sum(stan.values()) / len(stan) if stan else 0.0), 'count-visible': GLib.Variant('b', len(stan) > 1), 'count': GLib.Variant('x', len(stan))}
        Gio.bus_get_sync(Gio.BusType.SESSION, None).emit_signal(None, '/pl/mistos/sklep', 'com.canonical.Unity.LauncherEntry', 'Update', GLib.Variant('(sa{sv})', ('application://mistos-sklep.desktop', w)))
    except GLib.Error: pass
def _powiadom(ident, u, blad=None):
    if u is None: stan.pop(ident, None)
    else: stan[ident] = u
    _ikona_paska()
    for f in list(sluchacze): f(ident, u, blad)

def zainstalowane():
    """{id: (nazwa, wersja, rozmiar)} programow z konta i calego systemu."""
    w = {}
    for nowa in (Flatpak.Installation.new_system, Flatpak.Installation.new_user):
        try:
            for r in nowa(None).list_installed_refs_by_kind(Flatpak.RefKind.APP, None):
                w[r.get_name()] = (r.get_appdata_name() or r.get_name().rsplit('.', 1)[-1], r.get_appdata_version() or '', r.get_installed_size())
        except GLib.Error: pass   # brak katalogu flatpak: nic nie zainstalowano
    return w

def kategorie(i):
    """Dzialy programu z jego pliku .desktop."""
    from gi.repository import GioUnix
    try: a = GioUnix.DesktopAppInfo.new(i + '.desktop')
    except TypeError: a = None
    return (a.get_categories() or '').split(';') if a else []
def _repozytorium(inst):
    try: inst.get_remote_by_name('flathub', None); return
    except GLib.Error: pass
    r = subprocess.run(['flatpak', 'remote-add', '--user', '--if-not-exists', 'flathub', FLATHUB], capture_output=True, text=True)
    if r.returncode: raise RuntimeError(r.stderr.strip() or 'flathub')
    inst.drop_caches(None)

def _transakcja(ident, przygotuj, wiele=False):
    inst = Flatpak.Installation.new_user(None); _repozytorium(inst)
    t = Flatpak.Transaction.new_for_installation(inst, None); t.add_default_dependency_sources()
    przygotuj(t, inst); wagi, zrobione, bledy = {}, [0.0], []
    def gotowe(t):
        for o in t.get_operations(): wagi[o.get_ref()] = max(o.get_download_size(), 1 << 20)
        return True
    def operacja(_t, op, p):
        waga = wagi.get(op.get_ref(), 1 << 20); suma = sum(wagi.values()) or waga; baza = zrobione[0]; zrobione[0] += waga
        def zmiana(p): _powiadom(ident, min(.99, (baza + waga * p.get_progress() / 100) / suma))
        p.set_update_frequency(250); p.connect('changed', zmiana); zmiana(p)
    def zle(_t, op, e, _szczegoly):   # flagi "blad dodatku" nie da sie odczytac z Pythona, wiec decyduje rodzaj skladnika
        app = op.get_ref().startswith('app/'); bledy.append((app, e.message)); return wiele or not app   # nieudany dodatek (np. sterownik obrazu) nie przerywa instalacji
    t.connect('ready', gotowe); t.connect('new-operation', operacja); t.connect('operation-error', zle)
    p = _przerwy.setdefault(ident, Gio.Cancellable())
    try: t.run(p)
    except GLib.Error as e: raise RuntimeError(PRZERWANE if p.is_cancelled() else bledy[0][1] if bledy else e.message)
    finally: _przerwy.pop(ident, None)
    zly = next((m for app, m in bledy if app), None)
    if zly: raise RuntimeError(zly)

def zainstaluj(ident, ref=None):
    """Blokuje do konca; wolac z watku roboczego. Rzuca RuntimeError z przyczyna."""
    _powiadom(ident, 0.0)
    try:
        with _blokada: _transakcja(ident, lambda t, i: t.add_install('flathub', ref or f'app/{ident}/{Flatpak.get_default_arch()}/stable', None))
    except Exception as e: _powiadom(ident, None, str(e)); raise
    _powiadom(ident, None)

def anuluj(ident):
    """Przerywa pobieranie; pobrane czesci zostaja i nastepna proba idzie szybciej."""
    p = _przerwy.setdefault(ident, Gio.Cancellable()); p.cancel()

def do_aktualizacji():
    """[(id, nazwa, wersja, bajty)] programow z nowsza wersja we Flathub; wspolne skladniki aktualizuja sie razem z nimi."""
    inst = Flatpak.Installation.new_user(None); w = []
    for r in inst.list_installed_refs_for_update(None):
        app = r.get_kind() == Flatpak.RefKind.APP; ile = 0
        try: _ok, ile, _dysk = inst.fetch_remote_size_sync(r.get_origin(), r, None)
        except GLib.Error: pass
        w.append((r.get_name(), (r.get_appdata_name() or r.get_name().rsplit('.', 1)[-1]) if app else r.get_name(), r.get_appdata_version() or '', ile, app, r.format_ref()))
    return w
def aktualizuj(ident, refy):
    """Blokuje do konca; refy: pelne nazwy (app/... i runtime/...) do odswiezenia w jednej transakcji."""
    _powiadom(ident, 0.0)
    try:
        with _blokada: _transakcja(ident, lambda t, i: [t.add_update(r, None, None) for r in refy], len(refy) > 1)
    except Exception as e: _powiadom(ident, None, str(e)); raise
    _powiadom(ident, None)

def usun(ident, z_danymi=False):
    _powiadom(ident, 0.0)
    try:
        with _blokada:
            r = subprocess.run(['flatpak', 'uninstall', '-y', '--noninteractive'] + (['--delete-data'] if z_danymi else []) + [ident], capture_output=True, text=True)
            if r.returncode: raise RuntimeError(r.stderr.strip()[-300:] or ident)
            subprocess.run(['flatpak', 'uninstall', '--user', '--unused', '-y', '--noninteractive'], capture_output=True)   # wspolne skladniki, ktorych nic juz nie uzywa
    except Exception as e: _powiadom(ident, None, str(e)); raise
    _powiadom(ident, None)

def otworz(ident):
    p = next((p for p in (os.path.join(d, 'exports', 'share', 'applications', ident + '.desktop') for d in (os.path.join(GLib.get_user_data_dir(), 'flatpak'), '/var/lib/flatpak')) if os.path.exists(p)), None)
    subprocess.Popen(['gio', 'launch', p] if p else ['flatpak', 'run', ident], start_new_session=True, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
