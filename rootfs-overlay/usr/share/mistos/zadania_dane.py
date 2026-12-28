"""Dane dla Menedzera zadan: procesy, procesor, pamiec, dyski i siec prosto z /proc i /sys. Bez GTK, wiec moze liczyc w osobnym watku."""
import os, re, shutil, subprocess, time

TAKT = os.sysconf('SC_CLK_TCK'); STRONA = os.sysconf('SC_PAGE_SIZE'); RDZENIE = os.cpu_count() or 1; JA = os.getuid()
def czytaj(p, d=''):
    try:
        with open(p, encoding='utf-8', errors='replace') as f: return f.read()
    except OSError: return d
def odkoduj(s): return re.sub(r'\\x([0-9a-f]{2})', lambda m: chr(int(m[1], 16)), s)
def program_z_grupy(cg):
    """Identyfikator programu z nazwy grupy systemd (app-gnome-ID-123.scope, app-flatpak-ID-123.scope, dbus-:1.2-ID@0.service)."""
    o = cg.strip().rsplit('/', 1)[-1]
    m = re.fullmatch(r'app-(?:gnome-|flatpak-|dbus-:[\d.]+-)?(.+?)(?:-\d+\.scope|@[^/]*\.service)', o) or re.fullmatch(r'dbus-:[\d.]+-(.+?)@\d+\.service', o)
    return odkoduj(m[1]) if m else None

class Proces:
    __slots__ = ('pid', 'start', 'rodzic', 'nazwa', 'linia', 'plik', 'uid', 'program', 'stan', 'cpu', 'mem', 'dysk', 'watki', 'nice', '_cz', '_io', '_t')
class Pomiar:
    def __init__(self): self.p = {}; self._sys = None; self._d = None; self._n = None; self._t = 0; self.nv = shutil.which('nvidia-smi'); self.karty = [k for k in (f'/sys/class/drm/{x}/device/gpu_busy_percent' for x in (os.listdir('/sys/class/drm') if os.path.isdir('/sys/class/drm') else [])) if os.path.exists(k) and re.search(r'/card\d+/', k)]; self.procesor = (re.search(r'model name\s*:\s*(.+)', czytaj('/proc/cpuinfo')) or [0, ''])[1].strip(); self.temp = self._termometr(); self.model_dysku = {}
    @staticmethod
    def _termometr():
        for h in sorted(os.listdir('/sys/class/hwmon')) if os.path.isdir('/sys/class/hwmon') else []:
            if czytaj(f'/sys/class/hwmon/{h}/name').strip() in ('coretemp', 'k10temp', 'zenpower', 'cpu_thermal') and os.path.exists(p := f'/sys/class/hwmon/{h}/temp1_input'): return p
    def procesy(self):
        """{pid: Proces} z obciazeniem od poprzedniego wywolania (w procentach calego komputera)."""
        teraz = time.monotonic(); nowe = {}
        for x in os.listdir('/proc'):
            if not x.isdigit(): continue
            pid = int(x)
            try:
                with open(f'/proc/{x}/stat', 'rb') as f: s = f.read()
                with open(f'/proc/{x}/statm', 'rb') as f: m = f.read().split()
            except OSError: continue   # wlasnie sie skonczyl
            a, b = s.index(b'('), s.rindex(b')'); r = s[b + 2:].split(); start = int(r[19]); cz = int(r[11]) + int(r[12]); p = self.p.get(pid)
            if not p or p.start != start:
                p = Proces(); p.pid, p.start = pid, start; p._cz, p._t, p._io, p.cpu, p.dysk = cz, teraz, None, 0.0, 0.0; p.linia = czytaj(f'/proc/{x}/cmdline').rstrip('\0').split('\0'); p.nazwa = s[a + 1:b].decode('utf-8', 'replace'); p.program = program_z_grupy(czytaj(f'/proc/{x}/cgroup').split('::')[-1])
                try: p.uid = os.stat(f'/proc/{x}').st_uid
                except OSError: continue
                try: p.plik = os.readlink(f'/proc/{x}/exe').removesuffix(' (deleted)')
                except OSError: p.plik = ''
                if p.plik and p.nazwa[:15] == os.path.basename(p.plik)[:15]: p.nazwa = os.path.basename(p.plik)   # jadro obcina nazwy do 15 znakow
            elif teraz > p._t: p.cpu = .35 * p.cpu + .65 * max(0, cz - p._cz) / TAKT / (teraz - p._t) / RDZENIE * 100 if p.cpu else (cz - p._cz) / TAKT / (teraz - p._t) / RDZENIE * 100
            if p.uid == JA:
                io = re.findall(r'^(?:read|write)_bytes: (\d+)', czytaj(f'/proc/{x}/io'), re.M); io = sum(map(int, io)) if io else None
                if io is not None and p._io is not None and teraz > p._t: p.dysk = max(0, io - p._io) / (teraz - p._t)
                p._io = io
            p.stan = chr(r[0][0]); p.rodzic = int(r[1]); p.nice = int(r[16]); p.watki = int(r[17]); p.mem = max(0, int(m[1]) - int(m[2])) * STRONA; p._cz, p._t = cz, teraz; nowe[pid] = p
        self.p = nowe; return nowe
    def system(self):
        """Obciazenie calego komputera: slownik gotowy dla wykresow."""
        t = time.monotonic(); dt = max(.05, t - self._t) if self._t else 0; self._t = t; w = {}; st = []
        for l in czytaj('/proc/stat').splitlines():
            if not l.startswith('cpu'): break
            z = [int(x) for x in l.split()[1:9]]; st.append((sum(z), z[3] + z[4]))
        if self._sys and len(self._sys) == len(st): pr = [100 * (1 - (b[1] - a[1]) / (b[0] - a[0])) if b[0] > a[0] else 0 for a, b in zip(self._sys, st)]; w['cpu'], w['rdzenie'] = max(0, min(100, pr[0])), [max(0, min(100, x)) for x in pr[1:]]
        else: w['cpu'], w['rdzenie'] = 0, [0] * (len(st) - 1)
        self._sys = st; m = {l.split(':')[0]: int(l.split()[1]) * 1024 for l in czytaj('/proc/meminfo').splitlines() if len(l.split()) > 1}; w['mem'] = m; w['zajete'] = m['MemTotal'] - m['MemAvailable']; mhz = [float(x) for x in re.findall(r'cpu MHz\s*:\s*([\d.]+)', czytaj('/proc/cpuinfo'))]; w['mhz'] = sum(mhz) / len(mhz) if mhz else 0; w['czas'] = float(czytaj('/proc/uptime', '0').split()[0]); ob = czytaj('/proc/loadavg').split(); w['watki'] = int(ob[3].split('/')[1]) if len(ob) > 3 else 0
        try: w['temp'] = int(czytaj(self.temp)) / 1000 if self.temp else None
        except ValueError: w['temp'] = None
        d = {}
        for l in czytaj('/proc/diskstats').splitlines():
            z = l.split()
            if not re.fullmatch(r'sd[a-z]+|vd[a-z]+|hd[a-z]+|xvd[a-z]+|nvme\d+n\d+|mmcblk\d+', z[2]) or czytaj(f'/sys/block/{z[2]}/size', '0').strip() == '0': continue
            d[z[2]] = (int(z[5]) * 512, int(z[9]) * 512, int(z[12]))
        w['dyski'] = {n: tuple(max(0, a - b) / dt for a, b in zip(v[:2], self._d[n][:2])) + (min(100, max(0, v[2] - self._d[n][2]) / dt / 10),) if dt and self._d and n in self._d else (0, 0, 0) for n, v in d.items()}; self._d = d
        for n in d:
            if n not in self.model_dysku: self.model_dysku[n] = ((czytaj(f'/sys/block/{n}/device/model').strip() or n), int(czytaj(f'/sys/block/{n}/size', '0')) * 512, czytaj(f'/sys/block/{n}/queue/rotational').strip() == '0')
        s = {}
        for l in czytaj('/proc/net/dev').splitlines()[2:]:
            n, _x, r = l.partition(':'); n = n.strip(); z = r.split()
            if n != 'lo' and not n.startswith(('veth', 'docker', 'br-', 'virbr')) and czytaj(f'/sys/class/net/{n}/operstate').strip() in ('up', 'unknown'): s[n] = (int(z[0]), int(z[8]))
        w['siec'] = {n: tuple(max(0, a - b) / dt for a, b in zip(v, self._n[n])) if dt and self._n and n in self._n else (0, 0) for n, v in s.items()}; w['siec_razem'] = s; self._n = s; w['gpu'] = self.grafika(); return w
    def grafika(self):
        """[(nazwa, procent, zajeta pamiec, cala pamiec)]; puste, gdy sterownik nic nie podaje."""
        w = []
        for k in self.karty:
            try: d = os.path.dirname(k); w.append((None, int(czytaj(k)), int(czytaj(d + '/mem_info_vram_used', '0') or 0), int(czytaj(d + '/mem_info_vram_total', '0') or 0)))
            except ValueError: pass
        if self.nv:
            try: r = subprocess.run([self.nv, '--query-gpu=name,utilization.gpu,memory.used,memory.total', '--format=csv,noheader,nounits'], capture_output=True, text=True, timeout=3)
            except (OSError, subprocess.TimeoutExpired): self.nv = None; return w
            if r.returncode: self.nv = None
            for l in r.stdout.splitlines():
                try: n, u, a, b = [x.strip() for x in l.split(',')]; w.append((n, int(u), int(a) << 20, int(b) << 20))
                except ValueError: pass
        return w

POCZATKI = (('gsd-', 'Usługi pulpitu'), ('gnome-session', 'Usługi pulpitu'), ('at-spi', 'Ułatwienia dostępu'), ('evolution-', 'Kalendarz i kontakty'), ('gnome-calendar', 'Kalendarz i kontakty'), ('goa-', 'Konta internetowe'), ('gvfs', 'Dostęp do plików i dysków'), ('ibus', 'Klawiatura (IBus)'), ('glycin', 'Wczytywanie obrazów'), ('mutter-x11', 'Okna starszych programów (Xwayland)'), ('xdg-', 'Uprawnienia programów'), ('(sd-pam)', 'Logowanie'), ('dconf', 'Zapis ustawień'), ('gnome-keyring', 'Hasła'), ('ikona-steam', 'Ikona Steam'), ('localsearch', 'Wyszukiwanie plików'), ('tinysparql', 'Wyszukiwanie plików'), ('mpris-proxy', 'Bluetooth'), ('VBox', 'VirtualBox'))
def zwykla(n): return NAZWY.get(n) or next((o for p, o in POCZATKI if n.startswith(p)), None)
MODULY = {'rozmowy': 'Rozmowy w nakładce', 'wybor_portal': 'Okno wyboru plików', 'skyfold': 'Skyfold', 'skyfold_usluga': 'Skyfold', 'silnik_ai': 'MistAI', 'kod_pomoc': 'MistCode: podpowiedzi'}
NAZWY = {'gnome-shell': 'Pulpit MistOS', 'Xwayland': 'Okna starszych programów (Xwayland)', 'pipewire': 'Dźwięk (PipeWire)', 'wireplumber': 'Dźwięk (WirePlumber)', 'pipewire-pulse': 'Dźwięk (PulseAudio)', 'NetworkManager': 'Sieć (NetworkManager)', 'wpa_supplicant': 'Wi-Fi', 'bluetoothd': 'Bluetooth', 'cupsd': 'Drukowanie', 'packagekitd': 'Instalowanie programów', 'polkitd': 'Uprawnienia', 'gdm3': 'Ekran logowania', 'gdm-session-worker': 'Ekran logowania', 'systemd': 'Usługi (systemd)', 'systemd-journald': 'Dziennik zdarzeń', 'systemd-logind': 'Logowanie', 'systemd-resolved': 'Adresy stron (DNS)', 'systemd-timesyncd': 'Synchronizacja zegara', 'systemd-udevd': 'Wykrywanie sprzętu', 'systemd-oomd': 'Ochrona pamięci', 'clamd': 'MistShield (ClamAV)', 'freshclam': 'MistShield: bazy wirusów', 'clamonacc': 'MistShield: ochrona na bieżąco', 'llama-server': 'MistAI: model', 'ollama': 'MistAI: model', 'tinysparql-xdg-portal-3': 'Wyszukiwanie plików', 'localsearch-3': 'Wyszukiwanie plików', 'udisksd': 'Dyski', 'upowerd': 'Zasilanie', 'fwupd': 'Aktualizacje sprzętu', 'xdg-desktop-portal': 'Uprawnienia programów', 'xdg-desktop-portal-gnome': 'Uprawnienia programów', 'xdg-desktop-portal-gtk': 'Uprawnienia programów', 'ibus-daemon': 'Klawiatura (IBus)', 'dbus-daemon': 'Łączność programów (D-Bus)', 'dbus-broker': 'Łączność programów (D-Bus)', 'snapd': 'Programy Snap', 'irqbalance': 'Podział pracy procesora', 'rsyslogd': 'Dziennik zdarzeń', 'cron': 'Zadania cykliczne', 'thermald': 'Chłodzenie', 'accounts-daemon': 'Konta użytkowników', 'colord': 'Kolory ekranu', 'avahi-daemon': 'Urządzenia w sieci', 'ModemManager': 'Modem', 'VBoxService': 'VirtualBox', 'VBoxClient': 'VirtualBox', 'VBoxDRMClient': 'VirtualBox', 'switcheroo-control': 'Wybór karty graficznej', 'power-profiles-daemon': 'Tryb zasilania', 'gvfsd': 'Dostęp do plików i dysków', 'rtkit-daemon': 'Pierwszeństwo dźwięku'}
WAZNE = {'gnome-shell', 'systemd', 'dbus-daemon', 'dbus-broker', 'dbus-broker-launch', 'gdm3', 'gdm-session-worker', 'gdm-wayland-session', 'gnome-session-binary', 'gnome-session-service', 'gnome-session-init-worker', 'systemd-logind', 'systemd-udevd', 'systemd-journald', 'polkitd', 'Xwayland', 'NetworkManager'}
def pogrupuj(proc, okna, programy):
    """proc: {pid: Proces}; okna: {pid: id programu} z pulpitu albo None; programy: {id bez .desktop: AppInfo}.
    Zwraca {klucz: (dzial, id programu albo None, nazwa, [procesy])}; dzial: 0 programy, 1 w tle, 2 system."""
    stop = {p.pid for p in proc.values() if p.pid <= 2 or p.nazwa in ('gnome-shell', 'systemd', 'gdm3', 'gdm-session-worker')}; swoj, pam, w = {}, {}, {}
    modul = lambda p: next((p.linia[i + 1] for i in range(len(p.linia) - 1) if p.linia[i].endswith('/mistos/start.py')), None)
    for p in proc.values():
        m = modul(p)
        if okna and p.pid in okna and okna[p.pid]: swoj[p.pid] = okna[p.pid].removesuffix('.desktop')
        elif p.pid in stop: continue
        elif p.program and p.program in programy: swoj[p.pid] = p.program
        elif m and 'mistos-' + m in programy: swoj[p.pid] = 'mistos-' + m
    def czyj(pid):
        if pid in pam: return pam[pid]
        p = proc.get(pid); pam[pid] = None; pam[pid] = r = swoj.get(pid) or (None if not p or pid in stop else czyj(p.rodzic)); return r
    zoknem = set(okna.values()) if okna is not None else None
    for p in proc.values():
        if p.pid == 2 or p.rodzic == 2: k, dz, idp, n = 'jadro', 2, None, 'Jądro systemu (Linux)'
        else:
            idp = czyj(p.pid)
            if idp: a = programy.get(idp); dz = 0 if (idp in zoknem or idp + '.desktop' in zoknem if zoknem is not None else a and a.should_show()) else 1; k, n = 'app:' + idp, a.get_name() if a else idp
            else:
                m = modul(p); n = zwykla(p.nazwa) or (MODULY.get(m) or f'MistOS: {m}' if m else 'Ikony pulpitu' if any('ding@' in a for a in p.linia) else p.nazwa); idp = None; dz = 1 if p.uid >= 1000 else 2; k = f'{dz}:{n}'
        if k not in w: w[k] = (dz, idp, n, [])
        w[k][3].append(p)
    return w
