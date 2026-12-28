"""Dalsze proste komendy Terminala: komputer, pliki, gry i siec oraz nazwy znane z Windows, macOS i SteamOS. Uzywa ich /usr/bin/mist."""
import ast, glob, hashlib, math, operator, os, re, shlex, shutil, signal, subprocess, sys, time
PL = (os.environ.get('LC_ALL') or os.environ.get('LC_MESSAGES') or os.environ.get('LANG') or 'pl').startswith('pl'); T = lambda pl, en: pl if PL else en
KOLOR = sys.stdout.isatty()
C = lambda k, t: f'\x1b[{k}m{t}\x1b[0m' if KOLOR else str(t)
DOM = os.path.expanduser('~'); L = lambda x, n=1: f'{x:.{n}f}'.replace('.', ',') if PL else f'{x:.{n}f}'
def ok(t): print(C('1;32', '✓ ') + t); return 0
def zle(t): print(C('1;31', '✗ ') + t, file=sys.stderr); return 1
def uzycie(t): print(C('90', T('Użycie: ', 'Usage: ')) + C('1', t), file=sys.stderr); return 2
def mam(n): return shutil.which(n) is not None
def r(*p, **k):
    try: return subprocess.run(p, **k).returncode
    except FileNotFoundError: return zle(T(f'Brakuje programu „{p[0]}”.', f'“{p[0]}” is not installed.'))
    except KeyboardInterrupt: return 130
def wyn(*p, wej=None):
    try: return subprocess.run(p, capture_output=True, text=True, input=wej, errors='replace').stdout
    except OSError: return ''
def odpal(*p):
    try: subprocess.Popen(p, start_new_session=True, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); return 0
    except OSError: return zle(T(f'Nie da się uruchomić: {p[0]}', f'Could not start: {p[0]}'))
def rozmiar(b):
    for j in ('B', 'KB', 'MB', 'GB', 'TB'):
        if b < 1000 or j == 'TB': return f'{b:.0f} {j}' if j in ('B', 'KB') else f'{L(b)} {j}'
        b /= 1000
def krotka(p): p = os.path.abspath(p); return '~' + p[len(DOM):] if p == DOM or p.startswith(DOM + '/') else p
def zapytaj(t):
    if not sys.stdin.isatty(): return False
    try: return input(t + T(' [t/N] ', ' [y/N] ')).strip().lower() in ('t', 'tak', 'y', 'yes')
    except EOFError: return False
def tabela(w, nagl=None, prawo=()):
    """Rowne kolumny; prawo: numery kolumn wyrownanych do prawej."""
    if not w: return
    w = [[str(x) for x in l] for l in w]; sz = [max(len(l[i]) for l in w + ([list(nagl)] if nagl else [])) for i in range(len(w[0]))]; f = lambda l: '  '.join(x.rjust(s) if i in prawo else x.ljust(s) for i, (x, s) in enumerate(zip(l, sz))).rstrip()
    if nagl: print('  ' + C('90', f(list(nagl))))
    for l in w: print('  ' + f(l))
def pulpit(metoda, *a):
    """Wywolanie pulpitu MistOS; None, gdy nie odpowiada."""
    p = subprocess.run(['gdbus', 'call', '--session', '--timeout', '30', '--dest', 'org.gnome.Shell', '--object-path', '/pl/mistos/Polecenia', '--method', 'pl.mistos.Polecenia.' + metoda, *map(str, a)], capture_output=True, text=True)
    if p.returncode: zle(T('To działa tylko na pulpicie MistOS.', 'This only works on the MistOS desktop.')); return None
    return p.stdout.strip()
def gs(schemat, klucz=None, wartosc=None):
    if wartosc is None: return wyn('gsettings', 'get', schemat, klucz).strip().strip("'")
    return r('gsettings', 'set', schemat, klucz, wartosc)
def wlacznik(a): return {'on': True, '1': True, 'yes': True, 'enable': True, 'enabled': True, 'wlacz': True, 'off': False, '0': False, 'no': False, 'disable': False, 'disabled': False, 'wylacz': False}.get((a[0] if a else '').casefold())

# ---------------------------------------------------------------- komputer
def _ile(t, teraz):
    """'30', '30%', '+10', '-10', 'up', 'down' -> nowa wartosc 0-100 albo None"""
    t = {'up': '+10', 'down': '-10', 'max': '100', 'min': '0'}.get(t.casefold(), t).rstrip('%')
    if not re.fullmatch(r'[+-]?\d{1,3}', t): return None
    return max(0, min(100, teraz + int(t) if t[0] in '+-' else int(t)))
def pasek(u, n=20): p = max(0, min(n, round(u * n))); return C('1;36', '━' * p) + C('90', '━' * (n - p))
def glosnosc(a):
    st = wyn('wpctl', 'get-volume', '@DEFAULT_AUDIO_SINK@'); m = re.search(r'([\d.]+)', st)
    if not m: return zle(T('Nie widzę żadnych głośników ani słuchawek.', 'No speakers or headphones found.'))
    teraz, cicho = round(float(m[1]) * 100), 'MUTED' in st
    if a:
        x = a[0].casefold()
        if x in ('mute', 'unmute', 'toggle'): r('wpctl', 'set-mute', '@DEFAULT_AUDIO_SINK@', {'mute': '1', 'unmute': '0', 'toggle': 'toggle'}[x]); return glosnosc([])
        n = _ile(x, teraz)
        if n is None: return uzycie('volume 40 | up | down | mute | unmute')
        r('wpctl', 'set-volume', '@DEFAULT_AUDIO_SINK@', f'{n}%'); r('wpctl', 'set-mute', '@DEFAULT_AUDIO_SINK@', '0'); teraz, cicho = n, False
    print(f"  {pasek(teraz / 100)}  {teraz}%" + (C('33', T('  wyciszone', '  muted')) if cicho else '')); return 0
def jasnosc(a):
    def j(n): w = pulpit('Jasnosc', '--', n) if n < 0 else pulpit('Jasnosc', n); return None if w is None else int(re.search(r'-?\d+', w)[0])
    t = j(-1)
    if t is None: return 1
    if t < 0: return zle(T('Tego ekranu nie da się rozjaśnić z komputera. Użyj przycisków na monitorze.', 'This screen has no software brightness. Use the buttons on the monitor.'))
    if a:
        n = _ile(a[0], t)
        if n is None: return uzycie('brightness 70 | up | down')
        t = j(n)
    print(f'  {pasek(t / 100)}  {t}%'); return 0
def bateria(_a):
    w = 0
    for k in sorted(glob.glob('/sys/class/power_supply/*')):
        cz = lambda n: open(f'{k}/{n}').read().strip() if os.path.exists(f'{k}/{n}') else ''
        if cz('type') != 'Battery' or cz('scope') == 'Device' or not cz('capacity'): continue
        w += 1; n = int(cz('capacity')); s = {'Charging': T('ładuje się', 'charging'), 'Discharging': T('na baterii', 'on battery'), 'Full': T('naładowana', 'full'), 'Not charging': T('podłączona, nie ładuje', 'plugged in, not charging')}.get(cz('status'), '')
        pel, fab = (cz('energy_full') or cz('charge_full')), (cz('energy_full_design') or cz('charge_full_design')); moc, ilosc = (cz('power_now') or cz('current_now')), (cz('energy_now') or cz('charge_now'))
        print(f'  {pasek(n / 100)}  {n}%  {s}')
        if moc.isdigit() and int(moc) > 0 and ilosc.isdigit() and cz('status') == 'Discharging': g = int(ilosc) / int(moc); print('  ' + C('90', T('Zostało około ', 'About ') + f'{int(g)} h {int(g * 60 % 60)} min' + T('', ' left')))
        if pel.isdigit() and fab.isdigit() and int(fab): print('  ' + C('90', T('Kondycja: ', 'Health: ') + f'{min(100, round(int(pel) / int(fab) * 100))}%' + (T(' · cykle: ', ' · cycles: ') + cz('cycle_count') if cz('cycle_count') not in ('', '0') else '')))
    return 0 if w else zle(T('Ten komputer nie ma baterii.', 'This computer has no battery.'))
def temperatura(_a):
    w = []
    for h in sorted(glob.glob('/sys/class/hwmon/hwmon*')):
        try: n = open(h + '/name').read().strip()
        except OSError: continue
        kto = {'k10temp': T('Procesor', 'Processor'), 'zenpower': T('Procesor', 'Processor'), 'coretemp': T('Procesor', 'Processor'), 'amdgpu': T('Karta graficzna', 'Graphics card'), 'nouveau': T('Karta graficzna', 'Graphics card'), 'nvme': T('Dysk NVMe', 'NVMe drive'), 'drivetemp': T('Dysk', 'Drive')}.get(n)
        if not kto: continue
        t = []
        for f in glob.glob(h + '/temp*_input'):
            try: t.append(int(open(f).read()) / 1000)
            except (OSError, ValueError): pass
        if t: w.append((kto, max(t)))
    if mam('nvidia-smi') and (m := re.match(r'\s*(\d+)', wyn('nvidia-smi', '--query-gpu=temperature.gpu', '--format=csv,noheader'))): w.append((T('Karta graficzna', 'Graphics card'), float(m[1])))
    for k, t in dict.fromkeys(w): print(f'  {k:<18}' + C('1;32' if t < 70 else '1;33' if t < 88 else '1;31', f'{t:.0f} °C'))
    return 0 if w else zle(T('Ten komputer nie podaje temperatur (w maszynie wirtualnej to normalne).', 'This computer reports no temperatures (normal in a virtual machine).'))
def wyglad(ciemny):
    def f(_a): import ustawienia as U; U.ustaw_wyglad(czy_ciemny=ciemny); from gi.repository import Gio; Gio.Settings.sync(); return ok(T('Ciemny wygląd.', 'Dark mode.') if ciemny else T('Jasny wygląd.', 'Light mode.'))
    return f
def zrzut(a): return 1 if pulpit('Zrzut', 'true' if a and a[0] in ('area', 'window', '-i', '-s') else 'false') is None else 0
def nagraj(_a):
    w = pulpit('Nagraj')
    if w is None: return 1
    if 'koniec' in w: return ok(T('Nagrywanie zakończone. Film za chwilę pojawi się w folderze ', 'Recording finished. The video will appear in ') + krotka((wyn('xdg-user-dir', 'VIDEOS').strip() or DOM) + T('/Nagrania', '/Recordings')))
    return ok(T('Nagrywanie zaraz ruszy. Zakończ: ', 'Recording is about to start. Stop with: ') + C('1', 'record'))
def _sekundy(t):
    m = re.fullmatch(r'(?:(\d+)h)?(?:(\d+)m(?:in)?)?(?:(\d+)s?)?', t.casefold()); return int(m[1] or 0) * 3600 + int(m[2] or 0) * 60 + int(m[3] or 0) if m and t else 0
def minutnik(a):
    s = _sekundy(a[0]) if a else 0
    if a and a[0].isdigit(): s = int(a[0]) * 60   # sama liczba to minuty
    if not 0 < s <= 86400: return uzycie('timer 10m ' + T('[tekst]', '[text]'))
    t = ' '.join(a[1:]) or T('Czas minął', 'Time is up'); odpal('sh', '-c', 'sleep "$1"; notify-send -u critical -a MistOS -i alarm-symbolic "$2" "$3"; pw-play /usr/share/sounds/freedesktop/stereo/complete.oga', 'timer', str(s), t, 'Timer ' + a[0])
    return ok(T('Dam znać o ', 'I will let you know at ') + time.strftime('%H:%M:%S' if s < 120 else '%H:%M', time.localtime(time.time() + s)))
def powiadom(a): return r('notify-send', '-a', 'MistOS', '-i', 'mistos', ' '.join(a)) if a else uzycie('notify TEXT')
def powiedz(a):
    if not a: return uzycie('say TEXT')
    return r('spd-say', '-w', '-l', 'pl' if PL else 'en', '--', ' '.join(a))
def czuwaj(a):
    s = _sekundy(a[0]) if a else 0; print(T('Komputer nie uśnie i nie zgasi ekranu', 'The computer will stay awake') + (f' ({a[0]})' if s else '') + '. ' + C('90', T('Ctrl+C kończy.', 'Ctrl+C stops.')))
    return r('gnome-session-inhibit', '--inhibit', 'idle:suspend', '--reason', 'mist awake', 'sleep', str(s) if s else 'infinity')
def sesja(co):
    def f(a):
        if co == 'lock': return r('loginctl', 'lock-session')
        if co == 'suspend': return r('systemctl', 'suspend')
        if co == 'logout': return odpal('gnome-session-quit', '--logout')
        a = [x.casefold() for x in a]; tryb = 'reboot' if co == 'restart' or '/r' in a or '-r' in a else 'poweroff'
        if '/a' in a or '-c' in a or 'cancel' in a: r('systemctl', tryb, '--when=cancel'); return ok(T('Odwołane.', 'Cancelled.'))
        t = next((int(a[i + 1]) for i, x in enumerate(a[:-1]) if x in ('/t', '-t') and a[i + 1].isdigit()), None)
        if t: k = r('systemctl', tryb, f'--when=+{t}s'); return k or ok((T('Ponowne uruchomienie', 'Restart') if tryb == 'reboot' else T('Wyłączenie', 'Shutdown')) + T(f' za {t} s. Odwołasz: ', f' in {t} s. Cancel with: ') + C('1', 'shutdown /a'))
        if 'now' in a or t == 0: return r('systemctl', tryb)
        return odpal('gnome-session-quit', '--reboot' if tryb == 'reboot' else '--power-off')   # okienko z pytaniem
    return f

# ---------------------------------------------------------------- programy i procesy
def _procesy():
    w = []
    for d in glob.glob('/proc/[0-9]*'):
        try: st = open(d + '/stat').read(); rss = int(open(d + '/statm').read().split()[1]) * os.sysconf('SC_PAGE_SIZE'); u = os.stat(d).st_uid; cmd = open(d + '/cmdline', 'rb').read().split(b'\0')
        except (OSError, IndexError): continue
        n = st[st.index('(') + 1:st.rindex(')')]; f = st[st.rindex(')') + 2:].split(); arg = [os.fsdecode(x) for x in cmd if x]
        if len(arg) > 1 and re.match(r'python[\d.]*$', os.path.basename(arg[0])) and 'start.py' in arg[1] and len(arg) > 2: n = 'mistos-' + arg[2]
        elif len(n) == 15 and arg and os.path.basename(arg[0]).startswith(n): n = os.path.basename(arg[0])   # jadro ucina nazwe do 15 znakow
        if rss: w.append({'pid': int(d[6:]), 'n': n, 'cpu': int(f[11]) + int(f[12]), 'ram': rss, 'u': u, 'arg': arg})
    return w
def zadania(a):
    if a and a[0] in ('-w', 'window'): return odpal('mistos-zadania')
    ile = next((int(x) for x in a if x.isdigit()), 15); p1 = {p['pid']: p['cpu'] for p in _procesy()}; t = time.monotonic(); time.sleep(.6); t = (time.monotonic() - t) * os.sysconf('SC_CLK_TCK') * (os.cpu_count() or 1); p2 = _procesy()
    for p in p2: p['cpu'] = max(0, p['cpu'] - p1.get(p['pid'], p['cpu'])) / t * 100
    p2.sort(key=lambda p: (-round(p['cpu']), -p['ram'])); tabela([(p['n'][:28], p['pid'], f"{p['cpu']:.0f}%", rozmiar(p['ram'])) for p in p2[:ile]], (T('Program', 'Program'), 'PID', 'CPU', 'RAM'), (1, 2, 3))
    print('\n  ' + C('90', T('Zakończ program: ', 'End a program: ')) + 'stop ' + T('NAZWA', 'NAME') + C('90', T('  ·  Okno: ', '  ·  Window: ')) + 'taskmgr'); return 0
def zakoncz(a):
    sila = any(x.casefold() in ('/f', '-9', '-f', '--force') for x in a); cel = [x for x in a if not re.match(r'[/-]', x)]
    if not cel: return uzycie('stop NAME | PID')
    ja = os.getuid(); rodzic = {os.getpid(), os.getppid()}; kod = 0
    for c in cel:
        n = re.sub(r'\.exe$', '', c, flags=re.I).casefold(); w = [p for p in _procesy() if p['pid'] not in rodzic and (p['pid'] == int(c) if c.isdigit() else n in (p['n'].casefold(), os.path.basename(p['arg'][0]).casefold() if p['arg'] else '') or (len(n) > 3 and n in p['n'].casefold()))]
        if not w: kod = zle(T(f'Nie działa żaden program „{c}”.', f'No running program “{c}”.')); continue
        if any(p['n'] in ('gnome-shell', 'systemd', 'gnome-session-b', 'Xwayland') for p in w): kod = zle(T(f'„{c}” to część pulpitu. Zamknięcie jej wylogowałoby Cię bez zapisywania.', f'“{c}” is part of the desktop. Ending it would log you out without saving.')); continue
        ud = 0
        for p in w:
            try: os.kill(p['pid'], signal.SIGKILL if sila else signal.SIGTERM); ud += 1
            except ProcessLookupError: ud += 1
            except PermissionError: pass
        if ud: ok(T('Zakończono: ', 'Ended: ') + ', '.join(dict.fromkeys(p['n'] for p in w)))
        else: kod = zle(T(f'„{c}” należy do systemu. Zakończysz go w Terminalu (Administrator).', f'“{c}” belongs to the system. End it in the Administrator terminal.'))
    return kod
def programy(a):
    q = ' '.join(a).casefold(); w = {}
    for k in ('/usr/share/applications', DOM + '/.local/share/applications', DOM + '/.local/share/flatpak/exports/share/applications', '/var/lib/flatpak/exports/share/applications'):
        for p in glob.glob(k + '/*.desktop'):
            try: t = open(p, encoding='utf-8', errors='replace').read().split('\n[')[0]
            except OSError: continue
            z = dict(re.findall(r'^([\w\[\]-]+)\s*=\s*(.*)$', t, re.M)); n = (PL and z.get('Name[pl]')) or z.get('Name')
            if n and z.get('Type', 'Application') == 'Application' and z.get('NoDisplay', '').lower() != 'true' and z.get('Hidden', '').lower() != 'true': w[os.path.basename(p)] = n
    return {k: n for k, n in w.items() if q in n.casefold() or q in k.casefold()}
def lista_programow(a):
    w = sorted(set(programy(a).values()), key=str.casefold)
    if not w: return zle(T('Nie ma takiego programu.', 'No such program.'))
    kol = max(1, min(4, shutil.get_terminal_size().columns // 30)); ws = -(-len(w) // kol)
    for i in range(ws): print('  ' + ''.join(f'{w[j][:27]:<29}' for j in range(i, len(w), ws)).rstrip())
    return 0
def uruchom_program(a):
    """start NAZWA: program po nazwie, a gdy to plik, folder albo adres - otwiera go."""
    a = [x for x in a if x != '-a' and not re.fullmatch(r'/(b|wait|max|min)', x.casefold())]; q = ' '.join(a)
    if not q: return odpal('xdg-open', '.')
    if os.path.exists(q) or re.match(r'\w[\w+.-]*:', q): return odpal('xdg-open', q)
    w = programy([q]); kl = lambda n: re.sub(r'\W', '', n.casefold()); d = next((k for k, n in w.items() if kl(n) == kl(q) or kl(k[:-8]) == kl(q)), None) or next((k for k, n in sorted(w.items(), key=lambda x: len(x[1])) if n.casefold().startswith(q.casefold())), None) or (next(iter(w)) if len(w) == 1 else None)
    if d: return odpal('gtk-launch', d) if mam('gtk-launch') else odpal('gio', 'launch', next(p for k in ('/usr/share/applications', DOM + '/.local/share/applications', DOM + '/.local/share/flatpak/exports/share/applications', '/var/lib/flatpak/exports/share/applications') if os.path.exists(p := f'{k}/{d}')))
    if mam(a[0]): return odpal(*a)
    if re.fullmatch(r'[\w-]+(\.[\w-]+)+(/\S*)?', q): return odpal('xdg-open', 'https://' + q)
    return zle(T(f'Nie znalazłem „{q}”.', f'Could not find “{q}”.') + (T(' Może: ', ' Maybe: ') + ', '.join(sorted(set(w.values()))[:4]) if w else ''))
def gdzie(a):
    if not a: return uzycie('where NAME')
    kod = 0
    for n in a:
        w = list(dict.fromkeys(os.path.realpath(k + '/' + n) if False else k + '/' + n for k in os.environ.get('PATH', '').split(':') if k and os.access(k + '/' + n, os.X_OK) and not os.path.isdir(k + '/' + n)))
        if w: [print(p) for p in w]
        else: kod = zle(T(f'Nie ma programu „{n}”.', f'“{n}” was not found.'))
    return kod
def okno(*p): return lambda a: odpal(*p, *a)

# ---------------------------------------------------------------- pliki
def wzory(a):
    """Gwiazdki w stylu Windows: del *.tmp dziala takze wtedy, gdy powloka ich nie rozwinela."""
    w = []
    for x in a: w += sorted(glob.glob(os.path.expanduser(x))) or [x] if re.search(r'[*?]', x) and not os.path.exists(x) else [x]
    return w
def _przelaczniki(a): return [x for x in a if not re.fullmatch(r'/[a-z?]{1,2}(:\S*)?', x, re.I) or os.path.exists(x)]
def lista(a):
    k = next(iter(_przelaczniki(a)), '.')
    if re.search(r'[*?]', k): p = wzory([k]); k = os.path.dirname(k) or '.'
    elif os.path.isfile(k): p = [k]
    elif not os.path.isdir(k): return zle(T('Nie ma folderu: ', 'No such folder: ') + k)
    else: p = [os.path.join(k, x) for x in os.listdir(k) if not x.startswith('.')]
    w, suma, fol = [], 0, 0
    for x in sorted(p, key=lambda x: (not os.path.isdir(x), os.path.basename(x).casefold())):
        try: s = os.stat(x)
        except OSError: continue
        d = os.path.isdir(x); fol += d; suma += 0 if d else s.st_size; w.append((time.strftime('%d.%m.%Y  %H:%M' if PL else '%m/%d/%Y  %H:%M', time.localtime(s.st_mtime)), T('<FOLDER>', '<DIR>') if d else rozmiar(s.st_size), os.path.basename(x)))
    print('\n  ' + C('1', krotka(k)) + '\n'); tabela(w, None, (1,)); print('\n  ' + C('90', T(f'Pliki: {len(w) - fol} ({rozmiar(suma)}) · foldery: {fol} · wolne: ', f'{len(w) - fol} files ({rozmiar(suma)}) · {fol} folders · free: ') + rozmiar(shutil.disk_usage(k).free))); return 0
def _cel(z, c): return os.path.join(c, os.path.basename(z.rstrip('/'))) if os.path.isdir(c) else c
def _nadpisac(c, a): return not os.path.lexists(c) or '/y' in [x.casefold() for x in a] or zapytaj(T(f'Zastąpić „{c}”?', f'Replace “{c}”?'))
def kopiuj(a):
    p = wzory(_przelaczniki(a))
    if len(p) == 1: p.append('.')
    if len(p) < 2: return uzycie(T('copy PLIK DOKĄD', 'copy FILE WHERE'))
    if len(p) > 2 and not os.path.isdir(p[-1]): return zle(T('Kilka plików można skopiować tylko do folderu.', 'Several files can only be copied into a folder.'))
    n = 0
    for z in p[:-1]:
        c = _cel(z, os.path.expanduser(p[-1]))
        if not os.path.exists(z): zle(T('Nie ma pliku: ', 'No such file: ') + z); continue
        if os.path.exists(c) and os.path.samefile(z, c): zle(T('To ten sam plik: ', 'This is the same file: ') + z); continue
        if not _nadpisac(c, a): continue
        try: shutil.copytree(z, c, symlinks=True, dirs_exist_ok=True) if os.path.isdir(z) else shutil.copy2(z, c); n += 1
        except (OSError, shutil.Error) as e: zle(str(e))
    return ok(T('Skopiowano: ', 'Copied: ') + str(n)) if n else 1
def przenies(a):
    p = wzory(_przelaczniki(a))
    if len(p) < 2: return uzycie(T('move PLIK DOKĄD', 'move FILE WHERE'))
    if len(p) > 2 and not os.path.isdir(p[-1]): return zle(T('Kilka plików można przenieść tylko do folderu.', 'Several files can only be moved into a folder.'))
    n = 0
    for z in p[:-1]:
        c = _cel(z, os.path.expanduser(p[-1]))
        if not os.path.lexists(z): zle(T('Nie ma pliku: ', 'No such file: ') + z); continue
        if os.path.isdir(c) and not os.path.isdir(z) or os.path.lexists(c) and os.path.samefile(z, c) or not _nadpisac(c, a): continue
        try: shutil.move(z, c); n += 1
        except (OSError, shutil.Error) as e: zle(str(e))
    return ok(T('Przeniesiono: ', 'Moved: ') + str(n)) if n else 1
def nazwij(a):
    a = _przelaczniki(a)
    if len(a) != 2: return uzycie(T('ren STARA NOWA', 'ren OLD NEW'))
    c = os.path.join(os.path.dirname(a[0]), a[1]) if '/' not in a[1] else a[1]
    if not os.path.lexists(a[0]): return zle(T('Nie ma pliku: ', 'No such file: ') + a[0])
    if os.path.lexists(c): return zle(T('Taka nazwa już jest: ', 'This name is taken: ') + c)
    os.rename(a[0], c); return ok(c)
def do_kosza(a):
    p = wzory(_przelaczniki([x for x in a if x not in ('-r', '-f', '-rf')]))
    if not p: return uzycie(T('del PLIK', 'del FILE'))
    n = 0
    for x in p:
        if not os.path.lexists(x): zle(T('Nie ma pliku: ', 'No such file: ') + x); continue
        if os.path.realpath(x) in (DOM, '/') or os.path.ismount(x): zle(T('Tego nie usunę: ', 'Not removing: ') + x); continue
        n += not r('gio', 'trash', '--', x)
    return ok(T(f'W Koszu: {n}. Przywrócisz je w programie Kosz.', f'Moved to Trash: {n}. Restore them in the Trash app.')) if n else 1
def nowy_folder(a):
    a = _przelaczniki(a)
    if not a: return uzycie(T('md NAZWA', 'md NAME'))
    for x in a:
        try: os.makedirs(os.path.expanduser(x)); ok(x)
        except FileExistsError: zle(T('Już istnieje: ', 'Already exists: ') + x)
        except OSError as e: zle(str(e))
    return 0
def pokaz_plik(a):
    kod = 0
    for x in wzory(a):
        if not os.path.isfile(x): kod = zle(T('Nie ma pliku: ', 'No such file: ') + x); continue
        d = open(x, 'rb').read(4096)
        if b'\0' in d and not d.startswith((b'\xff\xfe', b'\xfe\xff')): kod = zle(T(f'„{x}” nie jest plikiem tekstowym. Otwórz go: ', f'“{x}” is not a text file. Open it: ') + 'open ' + shlex.quote(x)); continue
        t = open(x, encoding='utf-16' if d[:2] in (b'\xff\xfe', b'\xfe\xff') else 'utf-8', errors='replace').read(); print(t, end='' if t.endswith('\n') else '\n')
    return kod
def szukaj_pliku(a):
    q = ' '.join(x for x in a if not x.startswith('-')).casefold()
    if not q: return uzycie(T('findfile NAZWA', 'findfile NAME'))
    od, n, t0 = DOM, 0, time.monotonic(); wz = re.compile(re.escape(q).replace(r'\*', '.*').replace(r'\?', '.'))
    for k, d, f in os.walk(od):
        d[:] = sorted(x for x in d if not x.startswith('.') and x not in ('node_modules', '__pycache__'))
        for x in d + sorted(f):
            if not x.startswith('.') and wz.search(x.casefold()):
                print('  ' + C('90', krotka(k) + '/') + C('1', x)); n += 1
                if n >= 60: print('  ' + C('90', T('To pierwsze 60 wyników. Podaj dokładniejszą nazwę.', 'These are the first 60 results. Use a more exact name.'))); return 0
        if time.monotonic() - t0 > 30: print('  ' + C('90', T('Przerwałem po 30 s.', 'Stopped after 30 s.'))); break
    return 0 if n else zle(T('Nic nie znalazłem w Twoim folderze domowym.', 'Nothing found in your home folder.'))
def wielkosc(a):
    kod = 0
    for x in wzory(a) or ['.']:
        if not os.path.lexists(x): kod = zle(T('Nie ma pliku: ', 'No such file: ') + x); continue
        s = n = 0
        if os.path.isdir(x):
            for k, _d, f in os.walk(x):
                for y in f:
                    try: s += os.lstat(os.path.join(k, y)).st_size; n += 1
                    except OSError: pass
        else: s = os.stat(x).st_size
        print(f'  {rozmiar(s):>9}  ' + C('1', krotka(x)) + (C('90', T(f'  pliki: {n}', f'  {n} files')) if os.path.isdir(x) else ''))
    return kod
def spakuj(a):
    p = wzory([x for x in a if not re.fullmatch(r'-[rq0-9]+', x)]); p = p[1:] + p[:1] if len(p) > 1 and p[0].casefold().endswith('.zip') and not os.path.exists(p[0]) else p   # jak w poleceniu zip: najpierw nazwa archiwum
    if not p: return uzycie(T('pack PLIK… [NAZWA.zip]', 'pack FILE… [NAME.zip]'))
    cel = p.pop() if len(p) > 1 and p[-1].casefold().endswith('.zip') and not os.path.exists(p[-1]) else os.path.basename(os.path.abspath(p[0])) + '.zip'
    if br := [x for x in p if not os.path.exists(x)]: return zle(T('Nie ma pliku: ', 'No such file: ') + br[0])
    if os.path.exists(cel): return zle(T('Już istnieje: ', 'Already exists: ') + cel)
    import zipfile; n = 0
    with zipfile.ZipFile(cel, 'w', zipfile.ZIP_DEFLATED, compresslevel=6, strict_timestamps=False) as z:
        for x in p:
            b = os.path.dirname(os.path.abspath(x))
            for y in ([os.path.join(k, f) for k, _d, fs in os.walk(x) for f in fs] if os.path.isdir(x) else [x]):
                if os.path.isfile(y) and os.path.abspath(y) != os.path.abspath(cel): z.write(y, os.path.relpath(os.path.abspath(y), b)); n += 1
    return ok(f'{cel}  {rozmiar(os.path.getsize(cel))}' + C('90', T(f'  pliki: {n}', f'  {n} files')))
def rozpakuj(a):
    if not a: return uzycie(T('unpack PLIK', 'unpack FILE'))
    kod = 0
    for x in wzory(a):
        if not os.path.isfile(x): kod = zle(T('Nie ma pliku: ', 'No such file: ') + x); continue
        b = re.sub(r'(\.tar)?\.[A-Za-z0-9]{1,4}$', '', x) or x + '_'; cel, i = b, 2
        while os.path.exists(cel): cel = f'{b} ({i})'; i += 1
        try:
            os.makedirs(cel)
            if re.search(r'\.(7z|rar|iso|cab|arj)$', x, re.I):
                n = next((n for n in ('7zz', '7z', 'bsdtar') if mam(n)), None)
                if not n: os.rmdir(cel); kod = zle(T('Do tego pliku potrzebny jest program 7-Zip. Wpisz: ', 'This file needs 7-Zip. Type: ') + C('1', 'install 7zip')); continue
                k = r(n, '-xf', x, '-C', cel) if n == 'bsdtar' else r(n, 'x', '-y', '-bso0', '-o' + cel, x)
                if k: kod = zle(T('Nie udało się rozpakować: ', 'Could not unpack: ') + x); continue
            else: shutil.unpack_archive(x, cel, **({} if x.casefold().endswith(('.zip', '.jar')) else {'filter': 'data'}))
            ok(T('Rozpakowano do: ', 'Unpacked to: ') + cel + '/')
        except (shutil.ReadError, OSError, ValueError, EOFError) as e: kod = zle(f'{x}: {e}'); os.path.isdir(cel) and not os.listdir(cel) and os.rmdir(cel)
        except Exception as e: kod = zle(f'{x}: {type(e).__name__}')   # uszkodzone archiwum
    return kod
def zamien(a):
    if len(a) < 2: return uzycie(T('convert PLIK FORMAT, np. convert foto.heic jpg', 'convert FILE FORMAT, e.g. convert photo.heic jpg'))
    p, e = a[0], '.' + a[1].split('.')[-1].casefold()
    if not os.path.isfile(p): return zle(T('Nie ma pliku: ', 'No such file: ') + p)
    import tempfile, zamiana as Z
    c = Z.cele(p); w = next((x for x in c if x[0] == e), None)
    if not w: return zle(T('Tego pliku nie zamienię na ', 'Cannot convert this file to ') + e[1:] + (T('. Mogę na: ', '. Possible: ') + ', '.join(x[0][1:] or 'linux' for x in c) if c else ''))
    if b := Z.brakuje(w[3]): return zle(T('Najpierw wpisz: ', 'First type: ') + C('1', 'install ' + b))
    cel = Z.wynik(os.path.abspath(p), e)
    with tempfile.TemporaryDirectory() as k:
        for krok in w[4](os.path.abspath(p), cel, k):
            if (s := subprocess.run(krok, capture_output=True, text=True, errors='replace')).returncode: return zle(T('Nie udało się: ', 'Failed: ') + (s.stderr.strip().splitlines() or ['?'])[-1][:200])
        if not os.path.exists(cel):   # LibreOffice zapisuje pod wlasna nazwa
            g = [x for x in glob.glob(k + '/**/*' + e, recursive=True)]
            if not g: return zle(T('Program nie zapisał wyniku.', 'The converter saved no result.'))
            shutil.move(g[0], cel)
    return ok(f'{krotka(cel)}  {rozmiar(os.path.getsize(cel))}')
def suma(a):
    a = [x for x in a if x.casefold() not in ('sha256', '-a', '256')]
    if not a: return uzycie('checksum FILE')
    for x in a:
        if not os.path.isfile(x): return zle(T('Nie ma pliku: ', 'No such file: ') + x)
        with open(x, 'rb') as f: print(hashlib.file_digest(f, 'sha256').hexdigest() + C('90', '  ' + x))
    return 0
def notatka(a):
    k = wyn('xdg-user-dir', 'DOCUMENTS').strip() or DOM; p = os.path.join(k, T('Notatki.txt', 'Notes.txt'))
    if not a: return odpal('mistos-kod', p) if os.path.exists(p) else zle(T('Nie masz jeszcze notatek. Wpisz: note kup mleko', 'No notes yet. Type: note buy milk'))
    os.makedirs(k, exist_ok=True)
    with open(p, 'a', encoding='utf-8') as f: f.write(time.strftime('%Y-%m-%d %H:%M  ') + ' '.join(a) + '\n')
    return ok(T('Zapisane w ', 'Saved in ') + krotka(p))
def schowek(a):
    t = ' '.join(a) if a else '' if sys.stdin.isatty() else sys.stdin.read()
    if not t: return uzycie(T('copytext TEKST  albo  ls | pbcopy', 'copytext TEXT  or  ls | pbcopy'))
    if len(t) > 100000: return zle(T('To za dużo tekstu na jeden raz.', 'That is too much text at once.'))
    return 1 if pulpit('Kopiuj', "'" + t.rstrip('\n').replace('\\', '\\\\').replace("'", "\\'").replace('\n', '\\n').replace('\r', '\\r').replace('\t', '\\t') + "'") is None else 0
def wklej(_a):
    w = pulpit('Wklej')
    if w is None: return 1
    try: t = ast.literal_eval(w)[0]
    except (ValueError, SyntaxError, IndexError): return 1
    print(t, end='' if t.endswith('\n') else '\n'); return 0

# ---------------------------------------------------------------- liczby i drobiazgi
DZIALANIA = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv, ast.FloorDiv: operator.floordiv, ast.Mod: operator.mod, ast.USub: operator.neg, ast.UAdd: operator.pos}
FUNKCJE = {n: getattr(math, n) for n in ('sqrt', 'sin', 'cos', 'tan', 'log', 'log10', 'log2', 'floor', 'ceil', 'radians', 'degrees', 'exp')} | {'abs': abs, 'round': round, 'min': min, 'max': max}
def policz(w):
    if isinstance(w, ast.Expression): return policz(w.body)
    if isinstance(w, ast.Constant) and type(w.value) in (int, float): return w.value
    if isinstance(w, ast.Name) and w.id in ('pi', 'e'): return getattr(math, w.id)
    if isinstance(w, ast.UnaryOp) and type(w.op) in DZIALANIA: return DZIALANIA[type(w.op)](policz(w.operand))
    if isinstance(w, ast.BinOp):
        x, y = policz(w.left), policz(w.right)
        if isinstance(w.op, ast.Pow):
            if abs(y) > 1000 or abs(x) > 1e9: raise ValueError(T('za duża liczba', 'number too large'))
            return x ** y
        if type(w.op) in DZIALANIA: return DZIALANIA[type(w.op)](x, y)
    if isinstance(w, ast.Call) and isinstance(w.func, ast.Name) and w.func.id in FUNKCJE and not w.keywords: return FUNKCJE[w.func.id](*map(policz, w.args))
    raise ValueError(T('nie rozumiem działania', 'cannot read the expression'))
def kalkulator(a):
    if not a: return uzycie('calc 2+2*3')
    t = ' '.join(a); t = re.sub(r'(\d),(\d)', r'\1.\2', t) if '(' not in t else t; t = re.sub(r'(\d+(?:\.\d+)?)\s*%\s*(?:of|z)\s*', r'\1/100*', t).replace('^', '**').replace('×', '*').replace('÷', '/').replace(':', '/'); t = re.sub(r'(?<=[\d) ])x(?=[\d( ])', '*', t)
    try: w = policz(ast.parse(t.strip(), mode='eval'))
    except ZeroDivisionError: return zle(T('Nie dziel przez zero.', 'Division by zero.'))
    except (SyntaxError, ValueError, TypeError, OverflowError) as e: return zle(str(e) if isinstance(e, ValueError) else T('Nie rozumiem działania. Przykład: calc "(12+3)*4"', 'Cannot read this. Example: calc "(12+3)*4"'))
    print('  ' + C('1;36', (f'{w:.10g}' if isinstance(w, float) else str(w)).replace('.', ',' if PL else '.'))); return 0
def haslo(a):
    import secrets
    n = next((int(x) for x in a if x.isdigit()), 16)
    if not 8 <= n <= 128: return zle(T('Długość od 8 do 128.', 'Length from 8 to 128.'))
    zn = 'abcdefghijkmnopqrstuvwxyzABCDEFGHJKLMNPQRSTUVWXYZ23456789!@#%*-_=+?'
    while True:
        h = ''.join(secrets.choice(zn) for _ in range(n))
        if re.search('[a-z]', h) and re.search('[A-Z]', h) and re.search(r'\d', h) and re.search(r'[^\w]|_', h): print(h); return 0
def kod_qr(a): return r('qrencode', '-t', 'ANSIUTF8', '-m', '2', '--', ' '.join(a)) if a else uzycie('qr TEXT')

# ---------------------------------------------------------------- gry
def _gry(): import steam_gry as S; return [g for g in S.gry()]
def gry(_a):
    w = _gry()
    if not w: return zle(T('Nie widzę gier. Wpisz: ', 'No games found. Type: ') + C('1', 'install steam') + T(' albo otwórz Steam i zaloguj się.', ' or open Steam and sign in.'))
    tabela([(g['nazwa'][:40], f"{L(g['minuty'] / 60)} h" if g['minuty'] else '-', f"{g['zdobyte']}/{g['wszystkie']}" if g['wszystkie'] else '-') for g in w], (T('Gra', 'Game'), T('Czas', 'Time'), T('Osiągnięcia', 'Achievements')), (1, 2)); print('\n  ' + C('90', T('Uruchom: ', 'Start one: ')) + 'play ' + T('NAZWA', 'NAME')); return 0
def graj(a):
    q = ' '.join(a).casefold()
    if not q: return uzycie('play NAME')
    kl = lambda n: re.sub(r'\W', '', n.casefold()); w = [g for g in _gry() if kl(q) in kl(g['nazwa'])]
    if w: g = next((x for x in w if kl(x['nazwa']) == kl(q)), w[0]); ok(T('Uruchamiam: ', 'Starting: ') + g['nazwa']); return odpal('xdg-open', 'steam://rungameid/' + g['id'])
    return uruchom_program(a)
def steam(a):
    if a and a[0] in ('big', 'bigpicture'): return odpal('xdg-open', 'steam://open/bigpicture')
    if a and a[0] in ('desktop', 'close'): return odpal('xdg-open', 'steam://close/bigpicture')
    return uruchom_program(['steam'])
def tryb_steam(a):
    x = (a[0] if a else '').casefold()
    if x in ('gamescope', 'game', 'gamepadui'): return steam(['big'])
    if x in ('plasma', 'plasma-x11-persistent', 'plasma-persistent', 'desktop'): return steam(['desktop'])
    return uzycie('steamos-session-select gamescope | desktop')
def fps(a):
    w = wlacznik(a)
    if w is None: w = gs('pl.mistos.pulpit', 'nakladka-licznik') != 'true'
    gs('pl.mistos.pulpit', 'nakladka-licznik', 'true' if w else 'false'); return ok(T('Licznik FPS włączony.', 'FPS counter on.') if w else T('Licznik FPS wyłączony.', 'FPS counter off.'))
def moc(a):
    N = {'performance': 'performance', 'fast': 'performance', 'high': 'performance', 'balanced': 'balanced', 'normal': 'balanced', 'saver': 'power-saver', 'power-saver': 'power-saver', 'eco': 'power-saver', 'low': 'power-saver'}; O = {'performance': T('Najwyższa wydajność', 'Performance'), 'balanced': T('Zrównoważony', 'Balanced'), 'power-saver': T('Oszczędzanie energii', 'Power saver')}
    s = wyn('powerprofilesctl', 'list'); jest = re.findall(r'^\*?\s*([\w-]+):$', s, re.M)
    if not jest: return zle(T('Ten komputer nie pozwala zmieniać trybu zasilania.', 'This computer has no power modes.'))
    if a:
        c = N.get(a[0].casefold())
        if not c: return uzycie('power performance | balanced | saver')
        if c not in jest: return zle(T('Ten komputer nie ma tego trybu. Dostępne: ', 'Not available here. Available: ') + ', '.join(O.get(x, x) for x in jest))
        if r('powerprofilesctl', 'set', c): return 1
    t = wyn('powerprofilesctl', 'get').strip()
    for x in jest: print('  ' + (C('1;32', '● ' + O.get(x, x)) if x == t else C('90', '○ ') + O.get(x, x)) + C('90', '  power ' + {'power-saver': 'saver'}.get(x, x)))
    return 0
def grafika(_a):
    w = []
    for l in wyn('lspci', '-knn').split('\n'):
        if re.search(r'\[03\d\d\]', l): n = re.findall(r'\[([^\[\]]*[A-Za-z][^\[\]]*)\](?=[^\[]*\[[0-9a-f]{4}:)', l); w.append([(n[-1] if n else re.sub(r'^\S+ [^:]+: |\s*\[[0-9a-f:]+\].*', '', l)).strip(), ''])
        elif w and 'Kernel driver in use' in l and not w[-1][1]: w[-1][1] = l.split(':')[1].strip()
    if not w: return zle(T('Nie widzę karty graficznej.', 'No graphics card found.'))
    for n, s in w: print('  ' + C('1', n) + C('90', T('  sterownik: ', '  driver: ') + (s or T('brak', 'none'))))
    if m := re.search(r'OpenGL renderer string: (.*)', wyn('glxinfo', '-B')): print('  ' + C('90', 'OpenGL: ' + m[1]) + (C('33', T('  bez przyspieszenia 3D', '  no 3D acceleration')) if 'llvmpipe' in m[1] else ''))
    return 0

# ---------------------------------------------------------------- siec
def siec(rodzaj):
    def f(a):
        w = wlacznik(a)
        if rodzaj == 'wifi':
            if w is not None: return r('nmcli', 'radio', 'wifi', 'on' if w else 'off') or ok('Wi-Fi: ' + (T('włączone', 'on') if w else T('wyłączone', 'off')))
            if a and a[0] != 'list': return r('nmcli', '--ask', 'device', 'wifi', 'connect', ' '.join(a[1:] if a[0] == 'connect' else a))
            if 'enabled' not in wyn('nmcli', 'radio', 'wifi'): return zle(T('Wi-Fi jest wyłączone. Wpisz: wifi on', 'Wi-Fi is off. Type: wifi on'))
            s = {}
            for l in wyn('nmcli', '-t', '-f', 'IN-USE,SIGNAL,SECURITY,SSID', 'device', 'wifi', 'list').splitlines():
                c = re.split(r'(?<!\\):', l, maxsplit=3)
                if len(c) == 4 and c[3] and (c[3] not in s or c[0] == '*'): s[c[3]] = c
            if not s: return zle(T('Nie widzę żadnych sieci.', 'No networks found.'))
            for n, c in s.items(): print('  ' + (C('1;32', '● ') if c[0] == '*' else '  ') + f"{n.replace(chr(92) + ':', ':')[:32]:<34}" + pasek(int(c[1]) / 100, 8) + f'  {c[1]:>3}%' + C('90', '  ' + (c[2] or T('bez hasła', 'open'))))
            print('\n  ' + C('90', T('Połącz: ', 'Connect: ')) + 'wifi ' + T('NAZWA', 'NAME')); return 0
        if rodzaj == 'bluetooth':
            if w is not None: return r('bluetoothctl', 'power', 'on' if w else 'off', stdout=subprocess.DEVNULL) or ok('Bluetooth: ' + (T('włączony', 'on') if w else T('wyłączony', 'off')))
            try: l = subprocess.run(['bluetoothctl', 'devices'], capture_output=True, text=True, timeout=6).stdout
            except (subprocess.TimeoutExpired, OSError): l = ''
            u = [x.split(' ', 2)[2] for x in l.splitlines() if x.startswith('Device ')]
            if not u: return zle(T('Brak sparowanych urządzeń. Dodasz je w Ustawieniach: ', 'No paired devices. Add one in Settings: ') + 'settings bluetooth')
            [print('  ' + x) for x in u]; return 0
        if w is None: return uzycie('airplane on | off')
        return r('nmcli', 'radio', 'all', 'off' if w else 'on') or ok(T('Tryb samolotowy: ', 'Airplane mode: ') + (T('włączony', 'on') if w else T('wyłączony', 'off')))
    return f
def adresy(a):
    x = [y.casefold() for y in a]
    if '/flushdns' in x: return r('resolvectl', 'flush-caches') or ok(T('Pamięć DNS wyczyszczona.', 'DNS cache cleared.'))
    if '/renew' in x: return r('nmcli', 'networking', 'off') or r('nmcli', 'networking', 'on') or ok(T('Połączono od nowa.', 'Reconnected.'))
    brama = dict(re.findall(r'^default via (\S+) dev (\S+)', wyn('ip', '-4', 'route'), re.M)); brama = {v: k for k, v in brama.items()}
    for l in wyn('ip', '-br', 'addr').splitlines():
        c = l.split()
        if c[0] == 'lo' or len(c) < 2: continue
        n = c[0].split('@')[0]; v4 = [y.split('/')[0] for y in c[2:] if '.' in y]; v6 = [y.split('/')[0] for y in c[2:] if ':' in y]
        if not v4 and '/all' not in x: continue
        try: mac = open(f'/sys/class/net/{n}/address').read().strip()
        except OSError: mac = ''
        print('  ' + C('1', ('Wi-Fi' if os.path.exists(f'/sys/class/net/{n}/wireless') else T('Kabel', 'Ethernet') if n[:2] in ('en', 'et') else n)) + C('90', f'  {n}')); [print(f'    {k:<16}{w}') for k, w in ((T('Adres IPv4', 'IPv4 address'), ', '.join(v4)), ('IPv6', v6[0] if v6 and '/all' in x else ''), (T('Brama', 'Gateway'), brama.get(n, '')), (T('Adres MAC', 'MAC address'), mac if '/all' in x else '')) if w]
    if d := re.findall(r'DNS Servers: (.*)', wyn('resolvectl', 'status', '--no-pager')): print('  ' + C('90', 'DNS: ') + ' '.join(dict.fromkeys(' '.join(d).split())))
    return 0
def porty(_a):
    w = {}
    for l in wyn('ss', '-Htlnp').splitlines() + ['']:
        c = l.split()
        if len(c) > 3: m = re.search(r'"([^"]+)"', l); w[(int(c[3].rsplit(':', 1)[1]), T('tylko ten komputer', 'this computer only') if re.match(r'127\.|\[::1\]', c[3]) else T('cała sieć', 'whole network'))] = m[1] if m else T('system', 'system')
    if not w: return ok(T('Nic nie nasłuchuje.', 'Nothing is listening.'))
    tabela([(p, n, d) for (p, d), n in sorted(w.items())], ('Port', T('Program', 'Program'), T('Dostępny dla', 'Reachable from')), (0,)); return 0
def predkosc(_a):
    import urllib.request
    def pobierz(b, s):
        t = time.monotonic(); n = 0
        with urllib.request.urlopen(urllib.request.Request(f'https://speed.cloudflare.com/__down?bytes={b}', headers={'User-Agent': 'MistOS'}), timeout=15) as o:
            while (d := o.read(262144)):
                n += len(d); c = time.monotonic() - t
                if KOLOR: print(f'\r\x1b[K  ' + T('Pobieranie  ', 'Download  ') + C('1;36', f'{L(n * 8 / 1e6 / max(c, .001))} Mb/s'), end='', flush=True)
                if c > s: break
        return n * 8 / 1e6 / max(time.monotonic() - t, .001)
    try:
        t = time.monotonic(); pobierz(1, 5); op = (time.monotonic() - t) * 1000; v = pobierz(100_000_000, 8)
    except OSError as e: print(); return zle(T('Nie udało się zmierzyć: ', 'Could not measure: ') + str(getattr(e, 'reason', e)))
    print(f'\r\x1b[K' if KOLOR else '', end=''); print('  ' + T('Pobieranie  ', 'Download    ') + C('1;36', f'{L(v)} Mb/s') + C('90', T(f'  (około {L(v / 8)} MB na sekundę)', f'  (about {L(v / 8)} MB per second)'))); return 0
def w_sieci(a):
    if not a: return odpal('mistos-web')
    q = ' '.join(a); from urllib.parse import quote_plus
    return odpal('xdg-open', q if re.match(r'https?://', q) else 'https://' + q if re.fullmatch(r'[\w-]+(\.[\w-]+)+(/\S*)?', q) else 'https://duckduckgo.com/?q=' + quote_plus(q))
def trasa(a):
    a = [x for x in a if not x.startswith(('/', '-'))]
    if not a: return uzycie('tracert ADDRESS')
    n = next((x for x in ('traceroute', 'tracepath', 'mtr') if mam(x)), None)
    return r(n, *(['-rwc', '3'] if n == 'mtr' else []), a[0]) if n else zle(T('Wpisz najpierw: ', 'First type: ') + C('1', 'install traceroute'))

# ---------------------------------------------------------------- odpowiedniki z innych systemow
def dyski(_a):
    import json
    try: d = json.loads(wyn('lsblk', '-J', '-b', '-o', 'NAME,SIZE,TYPE,FSTYPE,LABEL,MODEL,MOUNTPOINTS,FSUSED,FSSIZE'))['blockdevices']
    except (ValueError, KeyError): return zle('lsblk')
    for x in d:
        if x['type'] not in ('disk', 'rom') or not x['size']: continue
        print('  ' + C('1', (x.get('model') or x['name']).strip()) + C('90', f"  {x['name']}  {rozmiar(x['size'])}"))
        def dzieci(l, g=2):
            for y in l or []:
                m = next((z for z in y.get('mountpoints') or [] if z), ''); u = y.get('fsused'); s = y.get('fssize')
                print('  ' + ' ' * g + f"{y['name']:<12}{rozmiar(y['size']):>9}  {(y.get('fstype') or '-'):<12}" + (pasek(int(u) / int(s), 8) + '  ' if u and s and int(s) else '') + C('90', ' '.join(z for z in (y.get('label') or '', m) if z))); dzieci(y.get('children'), g + 2)
        dzieci(x.get('children'))
    return 0
def sprawdz_system(_a):
    print(T('Sprawdzam pliki MistOS…', 'Checking MistOS files…')); w = [l.split()[-1] for l in wyn('dpkg', '--verify', 'mistos-system').splitlines() if ' c ' not in l and (len(l) > 2 and (l[2] == '5' or l.startswith('missing')))]
    if not w: return ok(T('Pliki systemu są w porządku.', 'System files are fine.'))
    zle(T(f'Zmienione albo brakujące pliki: {len(w)}', f'Changed or missing files: {len(w)}')); [print('    ' + x) for x in w[:10]]; print('  ' + T('Przywróci je następna aktualizacja MistOS (', 'The next MistOS update restores them (') + C('1', 'update') + ').'); return 1
def wersja(_a):
    try: w = open('/usr/share/mistos/wersja').read().strip()
    except OSError: w = ''
    print(f'MistOS {w} (Linux {os.uname().release})'); return 0
def tylko_odczyt(_a): print(T('MistOS nie blokuje plików systemu, a zwykły Terminal i tak nie może ich zmienić. Pełne prawa: ', 'MistOS system files are not locked, but the regular terminal cannot change them. Full rights: ') + C('1', 'admin')); return 0
def ustaw(a):
    """settings [strona]"""
    return odpal('mistos-ustawienia', *a[:1])
def menedzer(a):
    """winget / choco / brew: te same slowa co w tamtych systemach."""
    co = (a[0] if a else '').casefold(); reszta = [x for x in a[1:] if not x.startswith('-')]; co = {'add': 'install', 'uninstall': 'remove', 'rm': 'remove', 'upgrade': 'update', 'find': 'search', 'show': 'search', 'ls': 'apps', 'list': 'apps'}.get(co, co)
    if co not in ('install', 'remove', 'update', 'search', 'apps'): return uzycie('install | remove | search | update | list')
    return r('mist', co, *([] if co == 'update' else reszta))
def autostart(_a):
    w = [os.path.basename(p)[:-8] for p in glob.glob(DOM + '/.config/autostart/*.desktop')]; [print('  ' + x) for x in sorted(w)]; print('  ' + C('90', T('Zmienisz to w Menedżerze zadań, na karcie Autostart: ', 'Change it in Task Manager, Startup: ')) + 'taskmgr'); return 0

# nazwa: (grupa, zapis, opis po polsku, opis po angielsku, funkcja)
P = {}
def _d(g, zapis, pl, en, f): P[zapis.split()[0]] = (g, zapis, pl, en, f)
for w in (
    ('sys', 'volume [0-100]', 'Głośność: volume 40, volume up, volume mute', 'Volume: volume 40, volume up, volume mute', glosnosc), ('sys', 'brightness [0-100]', 'Jasność ekranu', 'Screen brightness', jasnosc), ('sys', 'battery', 'Stan baterii i ile czasu zostało', 'Battery level and time left', bateria), ('sys', 'temp', 'Temperatura procesora, karty i dysku', 'Processor, graphics and drive temperature', temperatura),
    ('sys', 'dark', 'Ciemny wygląd', 'Dark mode', wyglad(True)), ('sys', 'light', 'Jasny wygląd', 'Light mode', wyglad(False)), ('sys', 'lock', 'Blokuje ekran', 'Lock the screen', sesja('lock')), ('sys', 'suspend', 'Usypia komputer', 'Put the computer to sleep', sesja('suspend')), ('sys', 'restart', 'Uruchamia komputer ponownie (z pytaniem)', 'Restart (asks first)', sesja('restart')), ('sys', 'shutdown', 'Wyłącza komputer: shutdown, shutdown /t 600, shutdown /a', 'Shut down: shutdown, shutdown /t 600, shutdown /a', sesja('shutdown')), ('sys', 'logout', 'Wylogowuje', 'Log out', sesja('logout')),
    ('sys', 'awake [TIME]', 'Komputer nie uśnie: awake 2h', 'Keep the computer awake: awake 2h', czuwaj), ('sys', 'timer TIME [TEXT]', 'Minutnik: timer 10m herbata', 'Timer: timer 10m tea', minutnik), ('sys', 'notify TEXT', 'Pokazuje powiadomienie', 'Show a notification', powiadom), ('sys', 'say TEXT', 'Czyta tekst na głos', 'Read text aloud', powiedz), ('sys', 'settings [PAGE]', 'Otwiera Ustawienia', 'Open Settings', ustaw),
    ('prog', 'apps [TEXT]', 'Zainstalowane programy', 'Installed apps', lista_programow), ('prog', 'start NAME', 'Uruchamia program, plik albo stronę: start discord', 'Start an app, file or website: start discord', uruchom_program), ('prog', 'tasks', 'Co teraz działa i ile zużywa', 'What is running and how much it uses', zadania), ('prog', 'stop NAME', 'Zamyka program: stop firefox (/f wymusza)', 'End a program: stop firefox (/f forces it)', zakoncz), ('prog', 'where NAME', 'Pokazuje, gdzie jest program', 'Show where a program is', gdzie), ('prog', 'startup', 'Co uruchamia się razem z systemem', 'What starts with the system', autostart),
    ('plik', 'findfile NAME', 'Szuka pliku w Twoich folderach', 'Find a file in your folders', szukaj_pliku), ('plik', 'size [PATH]', 'Ile miejsca zajmuje plik albo folder', 'Size of a file or folder', wielkosc), ('plik', 'pack FILE…', 'Pakuje do pliku ZIP', 'Pack into a ZIP file', spakuj), ('plik', 'unpack FILE', 'Rozpakowuje zip, tar, 7z, rar', 'Unpack zip, tar, 7z, rar', rozpakuj), ('plik', 'convert FILE FORMAT', 'Zamienia plik: convert film.mkv mp4', 'Convert a file: convert movie.mkv mp4', zamien), ('plik', 'trash FILE…', 'Przenosi do Kosza', 'Move to Trash', do_kosza),
    ('plik', 'edit FILE', 'Otwiera plik w MistCode', 'Open a file in MistCode', okno('mistos-kod')), ('plik', 'props FILE', 'Właściwości pliku', 'File properties', lambda a: odpal('mistos-plik', 'wlasciwosci', *map(os.path.abspath, a)) if a else uzycie('props FILE')), ('plik', 'copytext TEXT', 'Kopiuje tekst do schowka', 'Copy text to the clipboard', schowek), ('plik', 'pastetext', 'Wypisuje tekst ze schowka', 'Print the clipboard', wklej), ('plik', 'note [TEXT]', 'Dopisuje notatkę do pliku Notatki', 'Add a line to your Notes file', notatka), ('plik', 'checksum FILE', 'Suma kontrolna SHA-256', 'SHA-256 checksum', suma),
    ('gry', 'games', 'Twoje gry ze Steam, czas i osiągnięcia', 'Your Steam games, time and achievements', gry), ('gry', 'play NAME', 'Uruchamia grę', 'Start a game', graj), ('gry', 'bigpicture', 'Steam na pełnym ekranie, pod pada', 'Steam in Big Picture mode', lambda _a: steam(['big'])), ('gry', 'overlay', 'Nakładka do gier (Win+G)', 'Game overlay (Win+G)', okno('mistos-nakladka')), ('gry', 'fps [on|off]', 'Licznik klatek na ekranie', 'On-screen frame counter', fps), ('gry', 'power [MODE]', 'Tryb zasilania: performance, balanced, saver', 'Power mode: performance, balanced, saver', moc), ('gry', 'gpu', 'Karta graficzna i sterownik', 'Graphics card and driver', grafika), ('gry', 'screenshot [area]', 'Zrzut całego ekranu albo fragmentu', 'Screenshot of the screen or an area', zrzut), ('gry', 'record', 'Zaczyna albo kończy nagrywanie ekranu', 'Start or stop screen recording', nagraj),
    ('siec', 'wifi [NAME]', 'Sieci Wi-Fi, łączenie, wifi on, wifi off', 'Wi-Fi networks, connect, wifi on, wifi off', siec('wifi')), ('siec', 'bluetooth [on|off]', 'Urządzenia Bluetooth', 'Bluetooth devices', siec('bluetooth')), ('siec', 'airplane on|off', 'Tryb samolotowy', 'Airplane mode', siec('airplane')), ('siec', 'speedtest', 'Mierzy szybkość internetu', 'Measure internet speed', predkosc), ('siec', 'ports', 'Które programy czekają na połączenia', 'Programs waiting for connections', porty), ('siec', 'web TEXT', 'Otwiera stronę albo szuka w internecie', 'Open a website or search the web', w_sieci),
    ('inne', 'calc 2+2', 'Liczy: calc 12x4, calc 20% of 150, calc "(2+3)*4"', 'Calculate: calc 12x4, calc 20% of 150, calc "(2+3)*4"', kalkulator), ('inne', 'password [LENGTH]', 'Losuje mocne hasło', 'Make a strong password', haslo), ('inne', 'qr TEXT', 'Kod QR w Terminalu', 'QR code in the terminal', kod_qr), ('inne', 'disks', 'Dyski i partycje', 'Drives and partitions', dyski), ('inne', 'verify', 'Sprawdza, czy pliki systemu są całe', 'Check that system files are intact', sprawdz_system)): _d(*w)
del w

# obce nazwy: system -> {nazwa: (polecenie MistOS do pokazania w pomocy, funkcja)}
OBCE = {
    'Windows': {'dir': ('ls', lista), 'type': ('cat', pokaz_plik), 'copy': ('cp', kopiuj), 'move': ('mv', przenies), 'del': ('trash', do_kosza), 'erase': ('trash', do_kosza), 'ren': ('mv', nazwij), 'md': ('mkdir', nowy_folder), 'rd': ('trash', do_kosza), 'cls': ('clear', None), 'ipconfig': ('ip', adresy), 'tracert': ('traceroute', trasa), 'netstat': ('ports', porty), 'getmac': ('ip', lambda _a: adresy(['/all'])),
        'tasklist': ('tasks', lambda a: zadania(['40'])), 'taskkill': ('stop', zakoncz), 'taskmgr': (T('Menedżer zadań', 'Task Manager'), okno('mistos-zadania')), 'systeminfo': ('info', lambda _a: r('mist', 'info')), 'ver': ('info', wersja), 'winver': ('info', lambda _a: r('mist', 'info')), 'sfc': ('verify', sprawdz_system), 'chkdsk': ('disks', dyski), 'diskpart': ('disks', dyski), 'winget': ('install', menedzer), 'choco': ('install', menedzer), 'findstr': ('grep', lambda a: r('grep', '--color=auto', '-n', *[x for x in a if not x.startswith('/')])),
        'explorer': ('open', lambda a: odpal('xdg-open', a[0] if a else '.')), 'notepad': ('edit', okno('mistos-kod')), 'mspaint': ('MistFoto', okno('mistos-foto')), 'control': ('settings', ustaw), 'regedit': ('settings', ustaw), 'devmgmt.msc': (T('Menedżer urządzeń', 'Device Manager'), okno('mistos-urzadzenia')), 'snippingtool': ('screenshot area', lambda _a: zrzut(['area'])), 'powercfg': ('power', lambda a: bateria([]) if any('battery' in x for x in a) else moc([]))},
    'macOS': {'pbcopy': ('copytext', schowek), 'pbpaste': ('pastetext', wklej), 'caffeinate': ('awake', czuwaj), 'sw_vers': ('info', wersja), 'system_profiler': ('info', lambda _a: r('mist', 'info')), 'screencapture': ('screenshot', zrzut), 'softwareupdate': ('update', lambda _a: r('mist', 'update')), 'brew': ('install', menedzer), 'mdfind': ('findfile', szukaj_pliku), 'diskutil': ('disks', dyski), 'pmset': ('battery', bateria), 'afplay': ('pw-play', lambda a: r('pw-play', *a)), 'networksetup': ('wifi', lambda _a: siec('wifi')([])), 'shasum': ('checksum', suma)},
    'SteamOS': {'steamos-session-select': ('bigpicture', tryb_steam), 'steamos-update': ('update', lambda _a: r('mist', 'update')), 'steamos-readonly': ('admin', tylko_odczyt)}}
GRUPY = {'sys': ('System', 'System'), 'prog': ('Uruchomione programy', 'Running programs'), 'plik': ('Pliki', 'Files'), 'gry': ('Gry', 'Games'), 'siec': ('Sieć', 'Network'), 'inne': ('Przydatne', 'Handy')}
KLUCZ = {'system': 'sys', 'programs': 'prog', 'files': 'plik', 'games': 'gry', 'network': 'siec', 'handy': 'inne'}
CO = {k: x[4] for k, x in P.items()} | {k: x[1] for s in OBCE.values() for k, x in s.items() if x[1]} | {'reboot': sesja('restart'), 'extract': rozpakuj, 'zip': spakuj, 'kill': zakoncz, 'steam': steam, 'recycle': do_kosza}
