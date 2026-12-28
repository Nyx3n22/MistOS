"""Ikony typow plikow (kod, archiwa, programy) do motywu MistOS i rozpoznawanie rozszerzen (shared-mime-info). Litery sa zamieniane na krzywe."""
import math, os, sys
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.pens.boundsPen import BoundsPen
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont

def krzywe(f, t, szer, wys, sx, sy, odstep=0):
    """Napis jako sciezka SVG wpisana w prostokat szer x wys o srodku (sx, sy)."""
    g, cm, h = f.getGlyphSet(), f.getBestCmap(), f['hmtx']; x = 0; poz = []
    for z in t: n = cm[ord(z)]; poz.append((n, x)); x += h[n][0] + odstep
    b = BoundsPen(g)
    for n, dx in poz: g[n].draw(TransformPen(b, (1, 0, 0, 1, dx, 0)))
    x0, y0, x1, y1 = b.bounds; s = min(szer / (x1 - x0), wys / (y1 - y0)); p = SVGPathPen(g, lambda v: f'{v:.2f}'.rstrip('0').rstrip('.'))
    for n, dx in poz: g[n].draw(TransformPen(p, (s, 0, 0, -s, sx + (dx - (x0 + x1) / 2) * s, sy + (y0 + y1) / 2 * s)))
    return p.getCommands()

def kartka(jasny, ciemny, znak, id_='a'):
    """Biala kartka z zagietym rogiem i kolorowym polem na znak."""
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="64" height="64" viewBox="0 0 64 64">
<defs><linearGradient id="k" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#ffffff"/><stop offset="1" stop-color="#e9ebef"/></linearGradient><linearGradient id="p" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{jasny}"/><stop offset="1" stop-color="{ciemny}"/></linearGradient></defs>
<path d="M16.500 5h20.700a4 4 0 0 1 2.830 1.170l11.300 11.300A4 4 0 0 1 52.500 20.300V53.500a5.500 5.500 0 0 1-5.500 5.500h-30.500a5.500 5.500 0 0 1-5.500-5.500v-43A5.500 5.500 0 0 1 16.500 5z" fill="url(#k)" stroke="#000" stroke-opacity=".14"/>
<path d="M38 5.200v10.300a4.500 4.500 0 0 0 4.500 4.500h9.900" fill="#d5d9e0"/>
<rect x="16" y="26" width="31.500" height="26.500" rx="6.500" fill="url(#p)"/>{znak}</svg>
'''
B = '#ffffff'
T = {  # nazwa: (jasny, ciemny, napis, kolor napisu, [typy MIME])
    'js': ('#f7d84a', '#e8b90e', 'JS', '#2b2400', ['text/javascript', 'application/javascript', 'application/x-javascript', 'text/x-javascript']), 'ts': ('#5a9bf0', '#2f6fd0', 'TS', B, ['text/x-typescript', 'application/typescript']),
    'jsx': ('#5fd3ec', '#1b9cc0', 'JSX', B, ['text/x-jsx']), 'tsx': ('#59b6ea', '#1f74bd', 'TSX', B, ['text/x-tsx']), 'py': ('#5aa3e0', '#2f6ea8', 'PY', '#ffe169', ['text/x-python', 'text/x-python3', 'application/x-python-code']), 'nb': ('#ffab5e', '#ee7420', 'NB', B, ['application/x-ipynb+json']),
    'java': ('#f08a5d', '#cf4a2f', 'JAVA', B, ['text/x-java', 'text/x-java-source']), 'class': ('#c98a72', '#97543c', 'CLS', B, ['application/x-java']), 'jar': ('#e2775a', '#b03a2a', 'JAR', B, ['application/java-archive', 'application/x-java-archive']), 'kt': ('#b98af5', '#7a4de0', 'KT', B, ['text/x-kotlin']),
    'rs': ('#d99a6c', '#a5592b', 'RS', B, ['text/rust', 'text/x-rust']), 'go': ('#5fd0e6', '#1d9dbd', 'GO', B, ['text/x-go']), 'php': ('#9aa4e8', '#5d68b8', 'PHP', B, ['application/x-php', 'text/x-php']), 'html': ('#ff8a5c', '#e2502a', '<>', B, ['text/html', 'application/xhtml+xml']),
    'css': ('#6fa8ff', '#3a5fe0', '#', B, ['text/css']), 'scss': ('#f08ab8', '#cf4f8c', '#', B, ['text/x-scss', 'text/x-sass']), 'json': ('#f5c95a', '#d99a1c', '{}', B, ['application/json', 'application/schema+json']), 'xml': ('#8fc46a', '#569233', '</>', B, ['application/xml', 'text/xml']),
    'yaml': ('#e58a96', '#bd4f60', 'YML', B, ['application/yaml', 'application/x-yaml', 'text/x-yaml']), 'toml': ('#b59a86', '#85664f', 'TML', B, ['application/toml']), 'ini': ('#a4adb9', '#6b7686', 'CFG', B, ['text/x-config', 'text/x-ini']), 'md': ('#8f9db0', '#566477', 'MD', B, ['text/markdown', 'text/x-markdown']),
    'c': ('#7fb2e8', '#3f78b8', 'C', B, ['text/x-csrc']), 'h': ('#b49be0', '#7f61b5', 'H', B, ['text/x-chdr', 'text/x-c++hdr']), 'cpp': ('#6ba3e6', '#2b5ea6', 'C++', B, ['text/x-c++src']), 'cs': ('#9fd07a', '#5c9b34', 'C#', B, ['text/x-csharp']), 'rb': ('#ef7d7d', '#c03437', 'RB', B, ['application/x-ruby', 'text/x-ruby']),
    'lua': ('#7c86e8', '#3a41b0', 'LUA', B, ['text/x-lua']), 'luau': ('#66b8f2', '#2472c4', 'LUAU', B, ['text/x-luau']), 'sh': ('#5a5f68', '#26292e', '>_', '#8df0b0', ['application/x-shellscript', 'text/x-shellscript']), 'bat': ('#7d8794', '#454d58', '>_', B, ['application/x-bat', 'text/x-msdos-batch']), 'ps1': ('#6a9be6', '#2c56a4', 'PS', B, ['application/x-powershell']),
    'sql': ('#f0a565', '#cc6f22', 'SQL', B, ['application/sql', 'text/x-sql', 'application/vnd.sqlite3']), 'swift': ('#ff9b68', '#f0532d', 'SW', B, ['text/x-swift']), 'dart': ('#5cc4e8', '#1a7fb8', 'DART', B, ['application/vnd.dart', 'text/x-dart']), 'vue': ('#6fd3a2', '#2f9c6a', 'VUE', B, ['text/x-vue']), 'svelte': ('#ff8a66', '#e8441c', 'SV', B, ['text/x-svelte']),
    'r': ('#86ace6', '#3b69b4', 'R', B, ['text/x-r']), 'pl': ('#7fa6c8', '#466f94', 'PL', B, ['application/x-perl', 'text/x-perl']), 'asm': ('#c0a05a', '#8d6d25', 'ASM', B, ['text/x-asm']), 'gd': ('#74aede', '#3f77a8', 'GD', B, ['application/x-gdscript']), 'hs': ('#a493dd', '#6a55a8', 'HS', B, ['text/x-haskell']), 'ex': ('#a884c4', '#6b4589', 'EX', B, ['text/x-elixir']),
    'zig': ('#f9bd55', '#e08e10', 'ZIG', B, ['text/x-zig']), 'vb': ('#8c8fe6', '#4d50b4', 'VB', B, ['text/x-vb']), 'docker': ('#63b4f4', '#1f73cc', 'DOC', B, ['text/x-dockerfile']), 'make': ('#9ba38f', '#626a54', 'MK', B, ['text/x-makefile', 'text/x-cmake']), 'git': ('#f58a63', '#d84a28', 'GIT', B, ['text/x-git']), 'lock': ('#b0b5bd', '#767c86', 'LCK', B, ['text/x-lock']),
    'diff': ('#8bcf8f', '#3f9a50', '+−', B, ['text/x-patch', 'text/x-diff']), 'log': ('#b3b9c3', '#7a828e', 'LOG', B, ['text/x-log']), 'csv': ('#74c98d', '#2f8d4c', 'CSV', B, ['text/csv', 'text/tab-separated-values']), 'st': ('#5fc3b8', '#25837a', 'PLC', B, ['text/x-structured-text']), 'rbx': ('#8a8f98', '#33363c', 'RBX', B, ['application/x-roblox-place']),
    'so': ('#9aa7bd', '#56637c', 'SO', B, ['application/x-sharedlib', 'application/x-object']), 'exe': ('#74a9f5', '#2f62c4', 'EXE', B, ['application/x-msdownload', 'application/x-ms-dos-executable', 'application/x-dosexec', 'application/vnd.microsoft.portable-executable']), 'msi': ('#8fa8d8', '#4d68a4', 'MSI', B, ['application/x-msi']), 'apk': ('#9ccf5a', '#5c9422', 'APK', B, ['application/vnd.android.package-archive']),
    'deb': ('#f08ca0', '#c93b58', 'DEB', B, ['application/vnd.debian.binary-package', 'application/x-deb', 'application/vnd.flatpak.ref', 'application/vnd.flatpak']), 'app': ('#6ccdc4', '#23877f', 'APP', B, ['application/vnd.appimage', 'application/x-iso9660-appimage', 'application/x-executable', 'application/x-pie-executable']),
    'zip': ('#f4c65f', '#d08f1a', 'ZIP', B, ['application/zip', 'application/x-zip-compressed']), 'rar': ('#b48be8', '#7547b8', 'RAR', B, ['application/vnd.rar', 'application/x-rar']), '7z': ('#9aa3b0', '#5b6472', '7Z', B, ['application/x-7z-compressed']), 'tar': ('#d8a878', '#a06a34', 'TAR', B, ['application/x-tar', 'application/x-compressed-tar', 'application/x-xz-compressed-tar', 'application/x-bzip-compressed-tar', 'application/x-zstd-compressed-tar', 'application/gzip', 'application/x-xz', 'application/zstd']),
    'iso': ('#a8b4c4', '#657387', 'ISO', B, ['application/vnd.efi.iso', 'application/x-cd-image', 'application/x-raw-disk-image']), '3d': ('#f5a25a', '#d66a1c', '3D', B, ['model/gltf-binary', 'model/gltf+json', 'application/x-blender', 'model/stl', 'model/obj']),
}
# rozszerzenia, ktorych baza Ubuntu nie zna albo rozumie inaczej (np. .ts jako plik tlumaczen Qt)
TYPY = {'text/x-typescript': ('TypeScript', 'Kod TypeScript', '*.ts *.mts *.cts'), 'text/x-tsx': ('TypeScript with JSX', 'Kod TypeScript z JSX', '*.tsx'), 'text/x-jsx': ('JavaScript with JSX', 'Kod JavaScript z JSX', '*.jsx'), 'text/x-luau': ('Luau script', 'Skrypt Luau (Roblox)', '*.luau'), 'text/x-swift': ('Swift source', 'Kod Swift', '*.swift'),
    'text/x-vue': ('Vue component', 'Składnik Vue', '*.vue'), 'text/x-svelte': ('Svelte component', 'Składnik Svelte', '*.svelte'), 'text/x-r': ('R script', 'Skrypt R', '*.r *.R'), 'text/x-asm': ('Assembly source', 'Kod asemblera', '*.asm *.s *.S *.nasm'), 'text/x-zig': ('Zig source', 'Kod Zig', '*.zig'), 'text/x-config': ('Settings file', 'Plik ustawień', '*.ini *.cfg *.conf *.env .env *.properties .editorconfig'),
    'text/x-dockerfile': ('Dockerfile', 'Plik Dockera', 'Dockerfile *.dockerfile Containerfile'), 'text/x-vb': ('Visual Basic source', 'Kod Visual Basic', '*.vb *.vbs'), 'text/x-git': ('Git settings', 'Ustawienia Git', '.gitignore .gitattributes .gitmodules'), 'text/x-lock': ('Lock file', 'Lista wersji bibliotek', '*.lock'), 'text/x-structured-text': ('PLC program', 'Program sterownika PLC', '*.st *.scl'), 'application/x-roblox-place': ('Roblox place', 'Gra Roblox Studio', '*.rbxl *.rbxlx *.rbxm *.rbxmx')}
OPISY = {'text/javascript': 'Kod JavaScript', 'text/x-python': 'Kod Python', 'text/x-java': 'Kod Java', 'text/rust': 'Kod Rust', 'application/x-php': 'Kod PHP', 'text/css': 'Arkusz stylów CSS', 'text/html': 'Strona HTML'}

if __name__ == '__main__':
    U = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'rootfs-overlay', 'usr', 'share'); f = TTFont(sys.argv[1]); os_ = {a.axisTag for a in f['fvar'].axes} if 'fvar' in f else set()
    if os_: f = instantiateVariableFont(f, {k: v for k, v in (('wght', 750), ('opsz', 32), ('wdth', 100), ('slnt', 0)) if k in os_})
    d = os.path.join(U, 'icons', 'MistOS', 'scalable', 'mimetypes'); os.makedirs(d, exist_ok=True); [os.remove(os.path.join(d, x)) for x in os.listdir(d)]
    for j, c, n, k, typy in T.values():
        svg = kartka(j, c, f'<path fill="{k}" d="{krzywe(f, n, 24.5 if len(n) > 2 else 19, 12.500 if len(n) > 1 else 15, 31.750, 39.250, 40 if len(n) > 2 else 0)}"/>')
        for t in typy: open(os.path.join(d, t.replace('/', '-') + '.svg'), 'w').write(svg)
    m = os.path.join(U, 'mime', 'packages'); os.makedirs(m, exist_ok=True)
    with open(os.path.join(m, 'mistos.xml'), 'w', encoding='utf-8') as x:
        x.write('<?xml version="1.0" encoding="UTF-8"?>\n<mime-info xmlns="http://www.freedesktop.org/standards/shared-mime-info">\n')
        for t, (en, pl, g) in TYPY.items():
            x.write(f'  <mime-type type="{t}">\n    <comment>{en}</comment>\n    <comment xml:lang="pl">{pl}</comment>\n' + ('' if t.startswith('application/') else '    <sub-class-of type="text/plain"/>\n') + ''.join(f'    <glob pattern="{w}" weight="80"/>\n' for w in g.split()) + '  </mime-type>\n')
        x.write('</mime-info>\n')
    print('ikony plikow:', len(os.listdir(d)))
