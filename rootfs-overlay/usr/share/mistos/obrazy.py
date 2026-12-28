"""Tworzenie obrazow z opisu na tym komputerze: stable-diffusion.cpp i maly model SDXS, ktory rysuje w jednym kroku."""
import os, random, re, subprocess, threading, time
from gi.repository import GLib
import silnik_ai as S
from tlumaczenia import _

KAT = os.path.join(GLib.get_user_data_dir(), 'mistos', 'ai', 'obrazy'); OBRAZ = r'(obraz|zdj[ęe]ci|fotk|fotografi|grafik|ilustracj|tapet|plakat|avatar|awatar|picture|image|photo|illustration|wallpaper|poster)'
CHCE = re.compile(r'^\W*((prosz[ęe],?\s+)?(narysuj|namaluj|naszkicuj|draw|paint|sketch)\b|(prosz[ęe],?\s+)?(stw[óo]rz|utw[óo]rz|wygeneruj|zr[óo]b|generate|create|make)\s+(mi\s+|me\s+|an?\s+)?(\w+\s+){0,2}' + OBRAZ + r'\w*)', re.I)
NIE = re.compile(r'\b(nud\w*|nak(ed|ie|a|i|iej)\b|nag(a|i|ie|iej|o)\b|goł(a|y|e|ej)\b|porn\w*|sex\w*|seks\w*|erot\w*|nsfw|hentai|topless|genital\w*|penis\w*|vagina\w*|breasts?|boobs?|piersi\w*|cyck\w*|bielizn\w*|lingerie|undress\w*|rozebran\w*|loli\w*|shota\w*|fetish\w*|gore|zwłok\w*|corpse\w*|behead\w*|suicid\w*|samob[óo]j\w*)', re.I)
def chce(t): return bool(CHCE.match(t))
def niedozwolone(t): return bool(NIE.search(t))
def mozna():
    """Program potrzebuje procesora z AVX2 (praktycznie kazdy od 2013 roku)."""
    try: return os.path.exists(S.RYSOWNIK_PROGRAM) and ' avx2 ' in open('/proc/cpuinfo', encoding='utf-8').read()
    except OSError: return False
def gotowy(): return S.RYSOWNIK.jest
class Rysunek:
    """Jedno rysowanie; przerwij() konczy je od razu."""
    def __init__(self): self.p = None; self.stop = False
    def przerwij(self):
        self.stop = True
        if self.p and self.p.poll() is None: self.p.terminate()
    def rysuj(self, opis, ziarno=None):
        """Zwraca sciezke gotowego PNG 512 x 512."""
        os.makedirs(KAT, mode=0o700, exist_ok=True); cel = os.path.join(KAT, f'{int(time.time() * 1000)}.png'); ziarno = ziarno if ziarno is not None else random.randrange(1, 2 ** 31)
        self.p = subprocess.Popen([*S.na_uboczu(), S.RYSOWNIK_PROGRAM, '-m', S.RYSOWNIK.sciezka, '-p', opis, '--cfg-scale', '1', '--steps', '1', '-W', '512', '-H', '512', '-s', str(ziarno), '-t', str(S.watki()), '--mmap', '-o', cel], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors='replace', start_new_session=True)
        log = self.p.communicate()[0]
        if self.stop: return None
        if self.p.returncode or not os.path.exists(cel): raise RuntimeError(_('Nie udało się narysować obrazu.') + ' ' + (log.strip().splitlines() or [''])[-1][:160])
        return cel
