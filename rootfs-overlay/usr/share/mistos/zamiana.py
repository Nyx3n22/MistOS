"""Zamiana plikow na inny format: kod na programy (.exe, .dll, Linux, .jar), zdjecia, dzwiek, filmy i dokumenty. Same przepisy, bez okien.
Kazdy cel: (rozszerzenie, nazwa, opis, potrzebne programy {polecenie: paczki}, funkcja(zrodlo, wynik, katalog roboczy) -> lista polecen)."""
import os, re, shutil, sys
import kod_jezyki as J
from tlumaczenia import _

MINGW = {'x86_64-w64-mingw32-gcc': 'gcc-mingw-w64-x86-64-posix binutils-mingw-w64-x86-64'}
MINGWPP = {'x86_64-w64-mingw32-g++': 'g++-mingw-w64-x86-64-posix gcc-mingw-w64-x86-64-posix binutils-mingw-w64-x86-64'}
GCC, GPP, GO, JDK, RUST = {'gcc': 'build-essential'}, {'g++': 'build-essential'}, {'go': 'golang-go'}, {'javac': 'default-jdk-headless'}, {'rustc': 'rustc'}
# program .exe z Pythona: w srodku jest skrypt, a uruchamia go Python zainstalowany w Windows
STARTER = r'''#include <windows.h>
#include <stdio.h>
static const unsigned char KOD[] = {@DANE@};
int main(void) {
    char kat[MAX_PATH], plik[MAX_PATH], pol[33000]; const char *czym[] = {"py -3", "python", "python3"}; DWORD kod = 1;
    GetTempPathA(MAX_PATH, kat); snprintf(plik, sizeof plik, "%smist_%lu.py", kat, GetCurrentProcessId());
    FILE *f = fopen(plik, "wb"); if (!f) return 1; fwrite(KOD, 1, sizeof KOD - 1, f); fclose(f);
    const char *a = GetCommandLineA(); if (*a == '"') { a++; while (*a && *a != '"') a++; if (*a) a++; } else while (*a && *a != ' ') a++;
    for (int i = 0; i < 3; i++) {
        STARTUPINFOA s = {sizeof s}; PROCESS_INFORMATION p; snprintf(pol, sizeof pol, "%s \"%s\"%s", czym[i], plik, a);
        if (CreateProcessA(NULL, pol, NULL, NULL, TRUE, 0, NULL, NULL, &s, &p)) { WaitForSingleObject(p.hProcess, INFINITE); GetExitCodeProcess(p.hProcess, &kod); DeleteFileA(plik); return (int) kod; }
    }
    DeleteFileA(plik); fputs("This program needs Python: https://www.python.org/downloads/\n", stderr);
    MessageBoxA(NULL, "This program needs Python.\nInstall it from python.org or the Microsoft Store.", "Python", MB_ICONINFORMATION); return 1;
}
'''
def _starter(z, w, k):
    d = open(z, 'rb').read() + b'\0'
    with open(k + '/s.c', 'w') as f: f.write(STARTER.replace('@DANE@', ','.join(map(str, d))))
    return [['x86_64-w64-mingw32-gcc', '-O2', '-static', '-s', k + '/s.c', '-o', w]]
def _jar(z, w, k):
    t = open(z, encoding='utf-8', errors='replace').read(); pak = re.search(r'^\s*package\s+([\w.]+)\s*;', t, re.M); os.makedirs(k + '/k'); return [['javac', '-encoding', 'UTF-8', '-d', k + '/k', z], ['jar', '--create', '--file', w, '--main-class', (pak[1] + '.' if pak else '') + os.path.splitext(os.path.basename(z))[0], '-C', k + '/k', '.']]
def _pyinst(z, w, k):
    v = os.path.expanduser('~/.local/share/mistos/budowanie'); return ([] if os.path.exists(v + '/bin/pyinstaller') else [['python3', '-m', 'venv', v], [v + '/bin/pip', 'install', '--quiet', 'pyinstaller']]) + [[v + '/bin/pyinstaller', '--onefile', '--clean', '--log-level', 'WARN', '--distpath', k + '/d', '--workpath', k + '/w', '--specpath', k, '--name', 'wynik', z], ['mv', k + '/d/wynik', w]]
def _pyz(z, w, k): os.makedirs(k + '/z'); shutil.copy(z, k + '/z/__main__.py'); return [['python3', '-m', 'zipapp', k + '/z', '-p', '/usr/bin/env python3', '-o', w]]
def _zdj(z, w, _k): return [['python3', '-B', '-c', 'import sys; sys.path.insert(0,"/usr/share/mistos"); import foto_obraz as F; F.zamien(*sys.argv[1:])', z, w]]
def _obraz_pdf(z, w, _k): return [['python3', '-c', 'import sys,gi,cairo; gi.require_version("Gdk","4.0"); gi.require_version("GdkPixbuf","2.0"); from gi.repository import Gdk, GdkPixbuf as G; b=(G.Pixbuf.new_from_file_at_scale(sys.argv[1],2400,2400,True) if sys.argv[1].lower().endswith(".svg") else G.Pixbuf.new_from_file(sys.argv[1])).apply_embedded_orientation(); n,m=b.get_width(),b.get_height(); a,c=(595,842) if m>=n else (842,595); s=min(a/n,c/m); p=cairo.PDFSurface(sys.argv[2],a,c); r=cairo.Context(p); r.translate((a-n*s)/2,(c-m*s)/2); r.scale(s,s); Gdk.cairo_set_source_pixbuf(r,b,0,0); r.paint(); p.finish()', z, w]]
def ff(*opcje): return lambda z, w, _k: [['ffmpeg', '-v', 'error', '-nostdin', '-y', '-i', z, *opcje, w]]
def biuro(ext, filtr=None): return lambda z, w, k: [['soffice', '-env:UserInstallation=file://' + k + '/lo', '--headless', '--norestore', '--convert-to', ext + (':' + filtr if filtr else ''), '--outdir', k + '/o', z], ['mv', os.path.join(k, 'o', os.path.splitext(os.path.basename(z))[0] + '.' + ext), w]]

WIN, LIN = _('Program Windows'), _('Program Linux')
KOD = {
    'c': [('.exe', WIN, _('Działa bez instalowania dodatków'), MINGW, lambda z, w, k: [['x86_64-w64-mingw32-gcc', '-O2', '-static', '-s', z, '-o', w, '-lm']]), ('.dll', _('Biblioteka Windows'), _('Funkcje do użycia w innym programie'), MINGW, lambda z, w, k: [['x86_64-w64-mingw32-gcc', '-O2', '-shared', '-static-libgcc', '-s', z, '-o', w]]),
          ('', LIN, _('Uruchamia się podwójnym kliknięciem'), GCC, lambda z, w, k: [['gcc', '-O2', '-s', z, '-o', w, '-lm']]), ('.so', _('Biblioteka Linux'), '', GCC, lambda z, w, k: [['gcc', '-O2', '-shared', '-fPIC', '-s', z, '-o', w]])],
    'cpp': [('.exe', WIN, _('Działa bez instalowania dodatków'), MINGWPP, lambda z, w, k: [['x86_64-w64-mingw32-g++', '-O2', '-static', '-s', z, '-o', w]]), ('.dll', _('Biblioteka Windows'), _('Funkcje do użycia w innym programie'), MINGWPP, lambda z, w, k: [['x86_64-w64-mingw32-g++', '-O2', '-shared', '-static', '-s', z, '-o', w]]),
            ('', LIN, _('Uruchamia się podwójnym kliknięciem'), GPP, lambda z, w, k: [['g++', '-O2', '-s', z, '-o', w]]), ('.so', _('Biblioteka Linux'), '', GPP, lambda z, w, k: [['g++', '-O2', '-shared', '-fPIC', '-s', z, '-o', w]])],
    'go': [('.exe', WIN, _('Działa bez instalowania dodatków'), GO, lambda z, w, k: [['env', 'GOOS=windows', 'GOARCH=amd64', 'GOCACHE=' + k + '/c', 'go', 'build', '-ldflags=-s -w', '-o', w, z]]), ('', LIN, _('Uruchamia się podwójnym kliknięciem'), GO, lambda z, w, k: [['env', 'GOCACHE=' + k + '/c', 'go', 'build', '-ldflags=-s -w', '-o', w, z]])],
    'rust': [('', LIN, _('Uruchamia się podwójnym kliknięciem'), RUST, lambda z, w, k: [['rustc', '-O', '-C', 'strip=symbols', z, '-o', w]])],
    'java': [('.jar', _('Program Java'), _('Działa w Windows i Linuksie, gdzie jest Java'), JDK, _jar)],
    'python3': [('.exe', WIN, _('Mały plik. Na komputerze z Windows musi być zainstalowany Python'), MINGW, _starter), ('', LIN, _('Jeden plik z Pythonem w środku. Pierwszy raz pobiera narzędzia z internetu'), {}, _pyinst), ('.pyz', _('Archiwum Pythona'), _('Jeden plik, uruchamia go Python'), {}, _pyz)],
}
FFM = {'ffmpeg': 'ffmpeg'}; LO = {'soffice': 'libreoffice-writer libreoffice-calc libreoffice-impress'}
ZDJ = [('.png', 'PNG', _('Bez utraty jakości')), ('.jpg', 'JPG', _('Mały plik, dobry do zdjęć')), ('.webp', 'WebP', _('Najmniejszy, do stron internetowych')), ('.gif', 'GIF', ''), ('.bmp', 'BMP', ''), ('.tiff', 'TIFF', ''), ('.ico', _('Ikona Windows'), _('Kwadratowa, do programów i stron'))]
DZW = [('.mp3', 'MP3', _('Odtworzy się wszędzie'), ('-vn', '-q:a', '2')), ('.wav', 'WAV', _('Bez utraty jakości, duży plik'), ('-vn',)), ('.flac', 'FLAC', _('Bez utraty jakości, mniejszy niż WAV'), ('-vn',)), ('.ogg', 'OGG', '', ('-vn', '-c:a', 'libvorbis', '-q:a', '6')), ('.m4a', 'M4A', _('Dobry do telefonów Apple'), ('-vn', '-c:a', 'aac', '-b:a', '192k')), ('.opus', 'Opus', _('Najmniejszy przy dobrej jakości'), ('-vn', '-c:a', 'libopus', '-b:a', '128k'))]
FLM = [('.mp4', 'MP4', _('Odtworzy się wszędzie'), ('-c:v', 'libx264', '-preset', 'veryfast', '-crf', '21', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-movflags', '+faststart')), ('.webm', 'WebM', _('Do stron internetowych'), ('-c:v', 'libvpx-vp9', '-crf', '33', '-b:v', '0', '-row-mt', '1', '-cpu-used', '4', '-c:a', 'libopus')), ('.mkv', 'MKV', _('Zmienia tylko opakowanie, bez utraty jakości'), ('-c', 'copy')), ('.gif', 'GIF', _('Krótka animacja bez dźwięku'), ('-an', '-vf', 'fps=12,scale=480:-1:flags=lanczos,split[a][b];[a]palettegen[p];[b][p]paletteuse')), ('.mp3', 'MP3', _('Sam dźwięk'), ('-vn', '-q:a', '2'))]
DOK = [('.pdf', 'PDF', _('Wygląda wszędzie tak samo')), ('.docx', 'Word (DOCX)', ''), ('.odt', 'OpenDocument (ODT)', ''), ('.rtf', 'RTF', ''), ('.txt', _('Zwykły tekst'), ''), ('.html', _('Strona HTML'), '')]
ARK = [('.xlsx', 'Excel (XLSX)', ''), ('.ods', 'OpenDocument (ODS)', ''), ('.csv', 'CSV', _('Sama tabela, pierwszy arkusz')), ('.pdf', 'PDF', _('Wygląda wszędzie tak samo'))]
PRE = [('.pdf', 'PDF', _('Wygląda wszędzie tak samo')), ('.pptx', 'PowerPoint (PPTX)', ''), ('.odp', 'OpenDocument (ODP)', '')]
FILTR = {'.txt': 'Text (encoded):UTF8', '.html': 'HTML (StarWriter)', '.docx': 'MS Word 2007 XML', '.csv': 'Text - txt - csv (StarCalc):44,34,76'}
ROZ = {'zdj': '.png .jpg .jpeg .jfif .webp .gif .bmp .tif .tiff .avif .ico .svg .heic .heif .jxl .qoi .tga', 'dzw': '.mp3 .wav .flac .ogg .oga .m4a .aac .opus .wma .aiff', 'flm': '.mp4 .mkv .webm .mov .avi .wmv .flv .m4v .mpg .mpeg .3gp .ts', 'dok': '.docx .doc .odt .rtf .txt .md .html .htm', 'ark': '.xlsx .xls .ods .csv', 'pre': '.pptx .ppt .odp'}
def rodzaj(p):
    e = os.path.splitext(p)[1].lower()
    if e == '.ts':   # film z telewizji czy TypeScript: film zaczyna sie bajtem 0x47
        try: return 'flm' if open(p, 'rb').read(1) == b'G' else None
        except OSError: return None
    return next((k for k, v in ROZ.items() if e in v.split()), None)
def cele(p):
    """Na co da sie zamienic plik: [(rozszerzenie, nazwa, opis, potrzebne, przepis)]."""
    e = os.path.splitext(p)[1].lower(); r = rodzaj(p); j = J.jezyk(p); w = []
    if j in KOD: return KOD[j]
    if r == 'zdj': w = [(x, n, o, {}, _zdj) for x, n, o in ZDJ] + [('.pdf', 'PDF', _('Jedna strona A4'), {}, _obraz_pdf)]
    elif r == 'dzw': w = [(x, n, o, FFM, ff(*op)) for x, n, o, op in DZW]
    elif r == 'flm': w = [(x, n, o, FFM, ff(*op)) for x, n, o, op in FLM]
    elif r: w = [(x, n, o, LO, biuro(x[1:], FILTR.get(x))) for x, n, o in {'dok': DOK, 'ark': ARK, 'pre': PRE}[r]]
    return [x for x in w if x[0] != e and (x[0], e) not in (('.jpg', '.jpeg'), ('.jpg', '.jfif'), ('.tiff', '.tif'), ('.html', '.htm'), ('.rtf', '.html'), ('.rtf', '.htm'))]
def brakuje(potrzebne): return ' '.join(dict.fromkeys(p for pol, pk in potrzebne.items() if not shutil.which(pol) for p in pk.split()))
def wynik(p, ext):
    """Wolna nazwa obok pliku zrodlowego."""
    b = os.path.splitext(p)[0]; n = b + ext; i = 2
    while os.path.exists(n): n = f'{b} ({i}){ext}'; i += 1
    return n
