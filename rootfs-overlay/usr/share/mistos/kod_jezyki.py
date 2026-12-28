"""Jezyki programowania: rozszerzenie -> (nazwa, id podswietlania GtkSourceView, czy da sie uruchomic, komentarz). Wspolne dla MistCode, menu plikow i Wlasciwosci."""
import os
_J = {  # id: (nazwa, rozszerzenia, uruchamialny, komentarz wiersza)
    'python3': ('Python', '.py .pyw', 1, '#'), 'js': ('JavaScript', '.js .mjs .cjs', 1, '//'), 'typescript': ('TypeScript', '.ts .mts .cts', 1, '//'), 'jsx': ('JavaScript JSX', '.jsx', 0, '//'), 'typescript-jsx': ('TypeScript JSX', '.tsx', 0, '//'),
    'java': ('Java', '.java', 1, '//'), 'rust': ('Rust', '.rs', 1, '//'), 'php': ('PHP', '.php', 1, '//'), 'html': ('HTML', '.html .htm .xhtml', 1, ''), 'css': ('CSS', '.css', 0, ''), 'scss': ('SCSS', '.scss .sass', 0, '//'), 'json': ('JSON', '.json .jsonc', 0, ''),
    'c': ('C', '.c', 1, '//'), 'chdr': ('C', '.h', 0, '//'), 'cpp': ('C++', '.cpp .cc .cxx', 1, '//'), 'cpphdr': ('C++', '.hpp .hh', 0, '//'), 'c-sharp': ('C#', '.cs', 1, '//'), 'go': ('Go', '.go', 1, '//'), 'ruby': ('Ruby', '.rb', 1, '#'), 'lua': ('Lua', '.lua', 1, '--'), 'luau': ('Luau (Roblox)', '.luau', 0, '--'),
    'sh': ('Shell', '.sh .bash .zsh', 1, '#'), 'dosbatch': ('Batch', '.bat .cmd', 1, 'REM'), 'powershell': ('PowerShell', '.ps1', 1, '#'), 'sql': ('SQL', '.sql', 0, '--'), 'kotlin': ('Kotlin', '.kt .kts', 0, '//'), 'swift': ('Swift', '.swift', 0, '//'), 'dart': ('Dart', '.dart', 1, '//'), 'vue': ('Vue', '.vue', 0, ''), 'svelte': ('Svelte', '.svelte', 0, ''),
    'r': ('R', '.r', 1, '#'), 'perl': ('Perl', '.pl .pm', 1, '#'), 'asm': ('Asembler', '.asm .s .nasm', 0, ';'), 'gdscript': ('GDScript', '.gd', 0, '#'), 'haskell': ('Haskell', '.hs', 1, '--'), 'elixir': ('Elixir', '.ex .exs', 1, '#'), 'zig': ('Zig', '.zig', 1, '//'), 'vbnet': ('Visual Basic', '.vb .vbs', 0, "'"), 'st': ('Structured Text (PLC)', '.st .scl', 0, '//'),
    'xml': ('XML', '.xml .svg .xaml .csproj .ui', 0, ''), 'yaml': ('YAML', '.yml .yaml', 0, '#'), 'toml': ('TOML', '.toml', 0, '#'), 'ini': ('INI', '.ini .cfg .conf .env .properties .desktop .service', 0, '#'), 'markdown': ('Markdown', '.md .markdown', 0, ''), 'diff': ('Diff', '.diff .patch', 0, ''), 'makefile': ('Makefile', '.mk', 0, '#'), 'dockerfile': ('Docker', '.dockerfile', 0, '#'), 'latex': ('LaTeX', '.tex', 0, '%'),
}
NAZWY_PLIKOW = {'dockerfile': 'dockerfile', 'containerfile': 'dockerfile', 'makefile': 'makefile', 'gnumakefile': 'makefile', '.gitignore': 'ini', '.editorconfig': 'ini', '.bashrc': 'sh', '.profile': 'sh', '.env': 'ini'}
ROZ = {r: k for k, v in _J.items() for r in v[1].split()}
def jezyk(sciezka):
    n = os.path.basename(sciezka).lower(); return NAZWY_PLIKOW.get(n) or ROZ.get(os.path.splitext(n)[1])
def nazwa(j): return _J[j][0] if j in _J else ''
def komentarz(j): return _J[j][3] if j in _J else ''
def uruchamialny(sciezka):
    j = jezyk(sciezka); return bool(j and _J[j][2]) or os.path.splitext(sciezka)[1].lower() in ('.jar', '.exe', '.msi', '.appimage', '.run')
def wszystkie(): return [(k, v[0]) for k, v in _J.items()]
