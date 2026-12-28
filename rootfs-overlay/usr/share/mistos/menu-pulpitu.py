#!/usr/bin/python3
"""Zamienia menu prawego przycisku na pulpicie (rozszerzenie DING) na uklad znany z Windows.
Uruchamiane przy budowaniu i po kazdej aktualizacji pakietow (apt), bo aktualizacja przywraca oryginal.
Gdy nowa wersja DING wyglada inaczej niz oczekiwano, plik zostaje nietkniety."""
import json, re, sys
PLIK = '/usr/share/gnome-shell/extensions/ding@rastersoft.com/app/desktopManager.js'
ZNAK = '// menu MistOS'
KLUCZE = ['view', 'refresh', 'new', 'text', 'personalize', 'settings', 'auto', 'trash', 'home', 'tiny', 'small', 'medium', 'large', 'sort', 'folder', 'display', 'ai', 'file', 'hint', 'create']
AI = {'en': 'Ask MistAI', 'pl': 'Zapytaj MistAI', 'uk': 'Запитати MistAI', 'de': 'MistAI fragen', 'fr': 'Demander à MistAI', 'it': 'Chiedi a MistAI', 'be': 'Спытаць MistAI', 'ru': 'Спросить MistAI', 'zh_TW': '詢問 MistAI', 'zh_CN': '询问 MistAI', 'es': 'Preguntar a MistAI', 'pt': 'Perguntar ao MistAI', 'cs': 'Zeptat se MistAI', 'sk': 'Opýtať sa MistAI', 'sl': 'Vprašaj MistAI'}
T = {
 'en': 'View|Refresh|New|Text document|Personalize|Settings|Auto arrange icons|Show trash|Show home folder|Tiny icons|Small icons|Medium icons|Large icons|Sort by|Folder|Display settings',
 'pl': 'Widok|Odśwież|Nowy|Dokument tekstowy|Personalizuj|Ustawienia|Autorozmieszczanie ikon|Pokaż kosz|Pokaż katalog domowy|Bardzo małe ikony|Małe ikony|Średnie ikony|Duże ikony|Sortuj według|Folder|Ustawienia ekranu',
 'uk': 'Вигляд|Оновити|Створити|Текстовий документ|Персоналізація|Налаштування|Упорядковувати автоматично|Показати смітник|Показати домашню теку|Крихітні значки|Малі значки|Середні значки|Великі значки|Сортувати за|Тека|Параметри екрана',
 'de': 'Ansicht|Aktualisieren|Neu|Textdokument|Anpassen|Einstellungen|Symbole automatisch anordnen|Papierkorb anzeigen|Persönlichen Ordner anzeigen|Winzige Symbole|Kleine Symbole|Mittlere Symbole|Große Symbole|Sortieren nach|Ordner|Anzeigeeinstellungen',
 'fr': 'Affichage|Actualiser|Nouveau|Document texte|Personnaliser|Paramètres|Réorganiser automatiquement|Afficher la corbeille|Afficher le dossier personnel|Très petites icônes|Petites icônes|Icônes moyennes|Grandes icônes|Trier par|Dossier|Paramètres d’affichage',
 'it': 'Visualizza|Aggiorna|Nuovo|Documento di testo|Personalizza|Impostazioni|Disponi automaticamente|Mostra il cestino|Mostra la cartella Home|Icone minuscole|Icone piccole|Icone medie|Icone grandi|Ordina per|Cartella|Impostazioni schermo',
 'be': 'Выгляд|Абнавіць|Стварыць|Тэкставы дакумент|Персаналізацыя|Налады|Упарадкоўваць аўтаматычна|Паказаць сметніцу|Паказаць хатнюю папку|Малюсенькія значкі|Малыя значкі|Сярэднія значкі|Вялікія значкі|Сартаваць паводле|Папка|Налады экрана',
 'ru': 'Вид|Обновить|Создать|Текстовый документ|Персонализация|Параметры|Упорядочивать автоматически|Показать корзину|Показать домашнюю папку|Крошечные значки|Мелкие значки|Обычные значки|Крупные значки|Сортировка|Папка|Параметры экрана',
 'zh_TW': '檢視|重新整理|新增|文字文件|個人化|設定|自動排列圖示|顯示垃圾桶|顯示家目錄|極小圖示|小圖示|中圖示|大圖示|排序方式|資料夾|顯示設定',
 'zh_CN': '查看|刷新|新建|文本文档|个性化|设置|自动排列图标|显示回收站|显示主文件夹|极小图标|小图标|中等图标|大图标|排序方式|文件夹|显示设置',
 'es': 'Ver|Actualizar|Nuevo|Documento de texto|Personalizar|Configuración|Organizar automáticamente|Mostrar la papelera|Mostrar la carpeta personal|Iconos diminutos|Iconos pequeños|Iconos medianos|Iconos grandes|Ordenar por|Carpeta|Configuración de pantalla',
 'pt': 'Ver|Atualizar|Novo|Documento de texto|Personalizar|Definições|Organizar automaticamente|Mostrar o lixo|Mostrar a pasta pessoal|Ícones minúsculos|Ícones pequenos|Ícones médios|Ícones grandes|Ordenar por|Pasta|Definições de ecrã',
 'cs': 'Zobrazit|Obnovit|Nový|Textový dokument|Přizpůsobit|Nastavení|Automaticky uspořádat|Zobrazit koš|Zobrazit domovskou složku|Drobné ikony|Malé ikony|Střední ikony|Velké ikony|Seřadit podle|Složka|Nastavení zobrazení',
 'sk': 'Zobraziť|Obnoviť|Nový|Textový dokument|Prispôsobiť|Nastavenia|Automaticky usporiadať|Zobraziť kôš|Zobraziť domovský priečinok|Drobné ikony|Malé ikony|Stredné ikony|Veľké ikony|Zoradiť podľa|Priečinok|Nastavenia obrazovky',
 'sl': 'Pogled|Osveži|Novo|Besedilni dokument|Prilagodi|Nastavitve|Samodejno razporedi|Pokaži smeti|Pokaži domačo mapo|Drobne ikone|Majhne ikone|Srednje ikone|Velike ikone|Razvrsti po|Mapa|Nastavitve zaslona',
}
PLIK_T = {'en': 'File…|Name, e.g. Test or test.py|Create',
 'pl': 'Plik…|Nazwa, np. Test albo test.py|Utwórz',
 'uk': 'Файл…|Назва, напр. Test або test.py|Створити',
 'de': 'Datei…|Name, z. B. Test oder test.py|Erstellen',
 'fr': 'Fichier…|Nom, p. ex. Test ou test.py|Créer',
 'it': 'File…|Nome, ad es. Test o test.py|Crea',
 'be': 'Файл…|Назва, напр. Test або test.py|Стварыць',
 'ru': 'Файл…|Имя, напр. Test или test.py|Создать',
 'zh_TW': '檔案…|名稱，例如 Test 或 test.py|建立',
 'zh_CN': '文件…|名称，例如 Test 或 test.py|创建',
 'es': 'Archivo…|Nombre, p. ej. Test o test.py|Crear',
 'pt': 'Ficheiro…|Nome, p. ex. Test ou test.py|Criar',
 'cs': 'Soubor…|Název, např. Test nebo test.py|Vytvořit',
 'sk': 'Súbor…|Názov, napr. Test alebo test.py|Vytvoriť',
 'sl': 'Datoteka…|Ime, npr. Test ali test.py|Ustvari',
}
TEKSTY = {k: dict(zip(KLUCZE, v.split('|') + [AI[k]] + PLIK_T[k].split('|'))) for k, v in T.items()}

STYL = '''
menu { border-radius: 16px; padding: 7px; }
menu menuitem { border-radius: 10px; padding: 7px 14px 7px 10px; font-weight: 500; transition: background-color 110ms ease; }
menu separator { margin: 5px 8px; }
.k-morski { color: #35bdb6; } .k-niebieski { color: #4c9bf5; } .k-fiolet { color: #a678f0; }
.k-czerwony { color: #ee6a70; } .k-roz { color: #ee6fa8; } .k-pomarancz { color: #f59145; } .k-zielony { color: #4cbf73; }
menuitem:hover > box > image { color: inherit; } menuitem:disabled image { opacity: .5; }
window.nowy-plik, window.nowy-plik decoration { border-radius: 20px; } window.nowy-plik { border: none; background: @theme_bg_color; }
.nowy-plik .tytul { font-size: 19px; font-weight: 700; } .nowy-plik .rodzaj { opacity: .62; }
.nowy-plik entry { min-height: 42px; border-radius: 12px; padding: 0 14px; font-size: 15px; }
.nowy-plik button { border-radius: 99px; padding: 8px 20px; font-weight: 600; border: none; box-shadow: none; background-image: none; text-shadow: none; -gtk-icon-shadow: none; background-color: alpha(currentColor, .08); } .nowy-plik button:hover { background-color: alpha(currentColor, .14); }
.nowy-plik .titlebar { min-height: 0; padding: 0; margin: 0; border: none; background: transparent; box-shadow: none; } .nowy-plik entry selection { background-color: @theme_selected_bg_color; color: @theme_selected_fg_color; }
.nowy-plik button.suggested-action, .nowy-plik button.suggested-action:hover { background-color: @theme_selected_bg_color; color: @theme_selected_fg_color; } .nowy-plik button.suggested-action:disabled { opacity: .4; }
.nowy-plik button.rodzaj-pliku { padding: 5px 13px; font-weight: 500; font-size: 13px; opacity: 1; } .nowy-plik button.rodzaj-pliku:checked { background-color: @theme_selected_bg_color; color: @theme_selected_fg_color; }
.file-item { padding: 6px 8px 5px; border-width: 1px; border-radius: 12px; transition: background-color 120ms ease; }
.file-item-hover { background-color: rgba(130,130,138,.26); border-color: rgba(255,255,255,.20); box-shadow: none; }
.desktop-icons-selected, .desktop-icons-selected.file-item-hover { background-color: rgba(130,130,138,.40); border-color: rgba(255,255,255,.42); box-shadow: none; }
.file-label-dark, label.file-label-dark:backdrop { color: #1d1d1f; text-shadow: 0 0 4px rgba(255,255,255,.95), 0 0 2px rgba(255,255,255,.9); } .file-label, label.file-label:backdrop { text-shadow: 0 1px 3px rgba(0,0,0,.75); }
'''
MENU = '''_createDesktopBackgroundMenu() {
        ''' + ZNAK + '''
        const TEKSTY = @TEKSTY@;
        const jezyk = GLib.get_language_names().map(n => n.split('.')[0]);
        const kod = jezyk.map(n => TEKSTY[n] ? n : n.split('_')[0]).find(n => TEKSTY[n]) || 'en';
        const t = k => TEKSTY[kod][k];
        const styl = new Gtk.CssProvider();
        styl.load_from_data(`@STYL@`);
        Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), styl, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION + 1);
        const KOLORY = ['k-morski', 'k-niebieski', 'k-fiolet', 'k-roz', 'k-pomarancz', 'k-zielony'];
        let nrKoloru = 0;
        const pozycja = (tekst, ikona, akcja) => {
            const wiersz = new Gtk.MenuItem();
            const pudelko = new Gtk.Box({orientation: Gtk.Orientation.HORIZONTAL, spacing: 12});
            const obraz = Gtk.Image.new_from_icon_name(ikona, Gtk.IconSize.MENU);
            obraz.get_style_context().add_class(KOLORY[nrKoloru++ % KOLORY.length]);
            pudelko.pack_start(obraz, false, false, 0);
            pudelko.pack_start(new Gtk.Label({label: tekst, xalign: 0}), true, true, 0);
            wiersz.add(pudelko);
            if (akcja)
                wiersz.connect('activate', akcja);
            return wiersz;
        };
        const otworz = id => () => {
            const program = GioUnix.DesktopAppInfo.new(id);
            const context = Gdk.Display.get_default().get_app_launch_context();
            context.set_timestamp(Gtk.get_current_event_time());
            program.launch([], context);
        };
        const kreska = m => m.add(new Gtk.SeparatorMenuItem());
        const ustawienia = Prefs.desktopSettings;

        this._menu = DesktopIconsUtil.createDesktopMenu();
        this._menu.get_style_context().add_class('menu-mistos'); this._menu.reserve_toggle_size = false;

        // Widok
        const widok = new Gtk.Menu();
        let grupa = null;
        const rozmiary = [];
        for (const [klucz, wartosc] of [['large', 'large'], ['medium', 'standard'], ['small', 'small'], ['tiny', 'tiny']]) {
            const r = Gtk.RadioMenuItem.new_with_label_from_widget(grupa, t(klucz));
            grupa = grupa || r;
            r.connect('toggled', () => {
                if (r.get_active() && ustawienia.get_string('icon-size') !== wartosc)
                    ustawienia.set_string('icon-size', wartosc);
            });
            rozmiary.push([r, wartosc]);
            widok.add(r);
        }
        kreska(widok);
        const przelaczniki = [];
        for (const [klucz, nazwa] of [['auto', 'keep-arranged'], ['trash', 'show-trash'], ['home', 'show-home']]) {
            const p = new Gtk.CheckMenuItem({label: t(klucz)});
            p.connect('toggled', () => {
                if (ustawienia.get_boolean(nazwa) !== p.get_active())
                    ustawienia.set_boolean(nazwa, p.get_active());
            });
            przelaczniki.push([p, nazwa]);
            widok.add(p);
        }
        const wczytaj = () => {
            const rozmiar = ustawienia.get_string('icon-size');
            rozmiary.forEach(([r, w]) => w === rozmiar && r.set_active(true));
            przelaczniki.forEach(([p, n]) => p.set_active(ustawienia.get_boolean(n)));
        };
        wczytaj();
        this._menu.connect('show', wczytaj);
        const widokPozycja = pozycja(t('view'), 'view-grid-symbolic');
        widokPozycja.set_submenu(widok);
        this._menu.add(widokPozycja);

        this._ArrangeByMenuItem = pozycja(t('sort'), 'view-sort-descending-symbolic');
        this._menu.add(this._ArrangeByMenuItem);
        // podmenu sortowania wiaze sie z ta pozycja, wiec musi istniec wczesniej
        this._cleanUpMenuItem = new Gtk.MenuItem({label: _('Arrange Icons')});
        this._cleanUpMenuItem.connect('activate', () => this._sortAllFilesFromGridsByPosition());
        this._addSortingSubMenu();
        this._arrangeSubMenu.prepend(this._cleanUpMenuItem);
        this._arrangeSubMenu.show_all();

        this._menu.add(pozycja(t('refresh'), 'view-refresh-symbolic', () => {
            this._updateDesktop().catch(e => print(`Odswiezanie pulpitu: ${e.message}`));
        }));
        kreska(this._menu);

        this._pasteMenuItem = pozycja(_('Paste'), 'edit-paste-symbolic', () => this._doPaste());
        this._menu.add(this._pasteMenuItem);
        this._undoMenuItem = pozycja(_('Undo'), 'edit-undo-symbolic', () => this._doUndo());
        this._menu.add(this._undoMenuItem);
        this._redoMenuItem = pozycja(_('Redo'), 'edit-redo-symbolic', () => this._doRedo());
        this._menu.add(this._redoMenuItem);
        kreska(this._menu);

        // Nowy
        const nowy = new Gtk.Menu();
        nowy.reserve_toggle_size = false;
        nowy.add(pozycja(t('folder'), 'folder-new-symbolic', () => this.doNewFolder()));
        // pierwsza wolna nazwa: "Test.txt", "Test (2).txt"...
        const POCZATEK = {html: '<!DOCTYPE html>\\n<html>\\n<head>\\n  <meta charset="utf-8">\\n  <title></title>\\n</head>\\n<body>\\n\\n</body>\\n</html>\\n', json: '{}\\n'};
        const utworz = nazwa => {
            const katalog = DesktopIconsUtil.getDesktopDir();
            const kropka = nazwa.lastIndexOf('.') > 0 ? nazwa.lastIndexOf('.') : nazwa.length;
            for (let i = 1; i < 1000; i++) {
                const plik = katalog.get_child(nazwa.slice(0, kropka) + (i > 1 ? ` (${i})` : '') + nazwa.slice(kropka));
                if (plik.query_exists(null))
                    continue;
                try {
                    const s = plik.create(Gio.FileCreateFlags.NONE, null), r = Gio.content_type_guess(nazwa, null)[0];   // pusty plik system rozpoznaje jako "pusty", a nie jako Python albo HTML
                    if (Gio.content_type_is_a(r, 'text/plain') || POCZATEK[nazwa.split('.').pop()])
                        s.write_all(new TextEncoder().encode(POCZATEK[nazwa.split('.').pop().toLowerCase()] ?? '\\n'), null);
                    s.close(null);
                } catch (e) {
                    print(`Nowy plik: ${e.message}`);
                }
                break;
            }
        };
        nowy.add(pozycja(t('text'), 'document-new-symbolic', () => utworz(t('text') + '.txt')));
        // Plik...: nazwa decyduje o rodzaju ("Test" -> Test.txt, "test.py" -> test.py, "test.json" -> test.json)
        const pelnaNazwa = n => {
            n = n.trim().replace(/[/\\u0000]/g, '-').replace(/\\.+$/, '');
            return !n || /^\\.[^.]+$/.test(n) || /\\.[A-Za-z0-9_+-]{1,12}$/.test(n) ? n : `${n}.txt`;
        };
        nowy.add(pozycja(t('file'), 'document-edit-symbolic', () => {
            const okno = new Gtk.Window({title: t('file').replace('…', ''), resizable: false, modal: true, window_position: Gtk.WindowPosition.CENTER, type_hint: Gdk.WindowTypeHint.DIALOG, default_width: 460});
            const bezBelki = new Gtk.Box(); bezBelki.show(); okno.set_titlebar(bezBelki); okno.get_style_context().add_class('nowy-plik'); DesktopIconsUtil.windowHidePagerTaskbarModal(okno, true);
            const v = new Gtk.Box({orientation: Gtk.Orientation.VERTICAL, spacing: 18, margin: 24}), gora = new Gtk.Box({spacing: 16}), napisy = new Gtk.Box({orientation: Gtk.Orientation.VERTICAL, spacing: 2, valign: Gtk.Align.CENTER});
            const obraz = new Gtk.Image({icon_name: 'text-x-generic', pixel_size: 64}), tytul = new Gtk.Label({xalign: 0, label: `${t('new')} ${t('file').replace('…', '').toLowerCase()}`}), rodzaj = new Gtk.Label({xalign: 0, label: ' '});
            tytul.get_style_context().add_class('tytul'); rodzaj.get_style_context().add_class('rodzaj');
            napisy.add(tytul); napisy.add(rodzaj); gora.add(obraz); gora.add(napisy); v.add(gora);
            const pole = new Gtk.Entry({placeholder_text: t('hint'), text: `${t('new')} ${t('file').replace('…', '').toLowerCase()}.txt`}); v.add(pole);
            // rodzaje pod reka: klikniecie zmienia tylko koncowke nazwy
            const rzad = new Gtk.Box({spacing: 7}), guziki = [];
            for (const [n, k] of [[t('text').split(' ').pop().replace(/^./, c => c.toUpperCase()), 'txt'], ['Python', 'py'], ['HTML', 'html'], ['JavaScript', 'js'], ['Markdown', 'md'], ['JSON', 'json']]) {
                const g = new Gtk.ToggleButton({label: k === 'txt' ? '.txt' : n}); g.get_style_context().add_class('rodzaj-pliku'); g._k = k; guziki.push(g); rzad.add(g);
                g.connect('clicked', () => { if (g._cicho) return; const s = pole.text.replace(/\\.[A-Za-z0-9_+-]{1,12}$/, ''); pole.text = `${s}.${k}`; pole.grab_focus(); pole.select_region(0, s.length); });
            }
            v.add(rzad);
            const dol = new Gtk.Box({spacing: 10, halign: Gtk.Align.END}), nie = new Gtk.Button({label: _('Cancel')}), ok = new Gtk.Button({label: t('create')}); ok.get_style_context().add_class('suggested-action'); dol.add(nie); dol.add(ok); v.add(dol); okno.add(v);
            const zmiana = () => {
                const n = pelnaNazwa(pole.text), typ = Gio.content_type_guess(n || 'a.txt', null)[0], k = n.split('.').pop().toLowerCase();
                rodzaj.label = n ? Gio.content_type_get_description(typ).replace(/^./, c => c.toUpperCase()) : ' '; ok.sensitive = !!n;
                obraz.set_from_gicon(Gio.content_type_get_icon(typ), Gtk.IconSize.DIALOG);
                guziki.forEach(g => { g._cicho = true; g.active = g._k === k; g._cicho = false; });
            };
            const gotowe = () => { const n = pelnaNazwa(pole.text); if (!n) return; utworz(n); okno.destroy(); };
            pole.connect('changed', zmiana); pole.connect('activate', gotowe); ok.connect('clicked', gotowe); nie.connect('clicked', () => okno.destroy());
            okno.connect('key-press-event', (_o, z) => { if (z.get_keyval()[1] === Gdk.KEY_Escape) okno.destroy(); return false; });
            zmiana(); okno.show_all(); okno.present_with_time(Gtk.get_current_event_time());
            pole.grab_focus(); pole.select_region(0, pole.text.lastIndexOf('.'));
        }));
        this._newDocumentItem = new Gtk.MenuItem({label: _('New Document')});
        nowy.add(this._newDocumentItem);
        const nowyPozycja = pozycja(t('new'), 'list-add-symbolic');
        nowyPozycja.set_submenu(nowy);
        this._menu.add(nowyPozycja);

        this._showDesktopInFilesMenuItem = pozycja(_('Show Desktop in Files'), 'folder-symbolic', () => this._onOpenDesktopInFilesClicked());
        this._menu.add(this._showDesktopInFilesMenuItem);
        kreska(this._menu);

        // MistAI tylko wtedy, gdy uzytkownik pobral model
        const katalogAI = Gio.File.new_for_path(GLib.build_filenamev([GLib.get_user_data_dir(), 'mistos', 'ai']));
        const pozycjaAI = pozycja(t('ai'), 'mistos-ai-symbolic', otworz('mistos-ai.desktop'));
        this._menu.add(pozycjaAI);
        this._menu.connect('show', () => {
            let jest = false;
            try {
                const lista = katalogAI.enumerate_children('standard::name', Gio.FileQueryInfoFlags.NONE, null);
                for (let i = lista.next_file(null); i && !jest; i = lista.next_file(null))
                    jest = i.get_name().endsWith('.gguf');
            } catch (e) { /* brak katalogu: MistAI nie jest zainstalowany */ }
            pozycjaAI.visible = jest;
        });
        this._displaySettingsMenuItem = pozycja(t('display'), 'video-display-symbolic', otworz('gnome-display-panel.desktop'));
        this._menu.add(this._displaySettingsMenuItem);
        this._changeBackgroundMenuItem = pozycja(t('personalize'), 'preferences-desktop-appearance-symbolic', otworz('gnome-background-panel.desktop'));
        this._menu.add(this._changeBackgroundMenuItem);
        this._settingsMenuItem = pozycja(t('settings'), 'emblem-system-symbolic', otworz('org.gnome.Settings.desktop'));
        this._menu.add(this._settingsMenuItem);
        this._menu.show_all();
        nowy.show_all();
        widok.show_all();
    }'''

MENU_PLIKU = [('''    _addElementToMenu(label, action = null) {
        let element = new Gtk.MenuItem({label});
''', '''    _addElementToMenu(label, action = null) {
        // MistOS: ikona przy kazdej pozycji
        const IK = this._mistIkony ??= new Map([[_('Open'), 'document-open-symbolic'], [_('Open All...'), 'document-open-symbolic'], [_('Open With Other Application'), 'view-app-grid-symbolic'], [_('Open All With Other Application...'), 'view-app-grid-symbolic'], [_('Launch using Dedicated Graphics Card'), 'video-display-symbolic'],
            [_('Cut'), 'edit-cut-symbolic'], [_('Copy'), 'edit-copy-symbolic'], [_('Rename…'), 'document-edit-symbolic'], [_('Move to Trash'), 'user-trash-symbolic'], [_('Delete permanently'), 'edit-delete-symbolic'], [_('Empty Trash'), 'user-trash-symbolic'], [_('Allow Launching'), 'object-select-symbolic'], [_("Don't Allow Launching"), 'action-unavailable-symbolic'], [_('Don’t Allow Launching'), 'action-unavailable-symbolic'],
            [_('Run as a program'), 'media-playback-start-symbolic'], [_('Send to...'), 'mail-send-symbolic'], [_('Extract Here'), 'folder-download-symbolic'], [_('Extract To...'), 'folder-download-symbolic'], [_('Properties'), 'document-properties-symbolic'], [_('Common Properties'), 'document-properties-symbolic'], [_('Show in Files'), 'folder-symbolic'], [_('Show All in Files'), 'folder-symbolic'], [_('Open in Terminal'), 'utilities-terminal-symbolic'],
            [_('Eject'), 'media-eject-symbolic'], [_('Unmount'), 'media-eject-symbolic'], [_('Scripts'), 'text-x-script-symbolic'], [_('Stack This Type'), 'view-list-symbolic'], [_('Unstack This Type'), 'view-grid-symbolic']]);
        const WZORY = [[/administrator/i, 'security-high-symbolic'], [/^(Uruchom|Run)$/, 'media-playback-start-symbolic'], [/bajty|bytes/, 'mistos-bajty-symbolic'], [/MistCode/, 'text-x-script-symbolic'], [/^(Edytuj zdj|Edit photo)/, 'image-x-generic-symbolic'], [/^(Zamień|Convert)/, 'emblem-synchronizing-symbolic'], [/^(Kompres|Skompres|Compress)/, 'package-x-generic-symbolic'], [/^(Nowy katalog|Nowy folder|New Folder)/, 'folder-new-symbolic']];
        const KOL = ['k-morski', 'k-niebieski', 'k-fiolet', 'k-roz', 'k-pomarancz', 'k-zielony'], nazwaIk = IK.get(label) ?? WZORY.find(w => w[0].test(label))?.[1];
        const element = new Gtk.MenuItem(), pudlo = new Gtk.Box({spacing: 12}), obr = new Gtk.Image({icon_name: nazwaIk ?? 'text-x-generic-symbolic', pixel_size: 16, opacity: nazwaIk ? 1 : 0});
        obr.get_style_context().add_class(nazwaIk?.includes('trash') || nazwaIk?.includes('delete') ? 'k-czerwony' : KOL[this._menu.get_children().length % KOL.length]);
        pudlo.add(obr); pudlo.add(new Gtk.Label({label, xalign: 0})); element.add(pudlo); element.get_accessible()?.set_name(label);
'''),
 ('''        this._menuSignals.connectSignal(this._menu, 'selection-done', () => {''', '''        // MistOS
        this._menu.reserve_toggle_size = false;
        if (!fileItem.isStackMarker && !fileItem.isSpecial && selectedItemsNum === 1 && fileItem.file.get_path()) {
            const pl = GLib.get_language_names()[0].startsWith('pl'), sciezka = fileItem.file.get_path(), nazwa = sciezka.toLowerCase();
            const mist = (...p) => () => DesktopIconsUtil.trySpawn(null, [...p, sciezka]);
            const kod = /\\.(py|pyw|js|mjs|ts|sh|bash|java|jar|php|rb|lua|pl|go|c|cpp|cc|rs|r|dart|hs|exs?|zig|ps1|cs|bat|cmd|appimage|run|exe|msi)$/.test(nazwa), win = /\\.(exe|msi|bat|cmd)$/.test(nazwa);
            if (fileItem.isDirectory) {
                this._addElementToMenu(pl ? 'Otwórz w MistCode' : 'Open in MistCode', mist('mistos-kod'));
                this._addElementToMenu(pl ? 'Otwórz jako administrator' : 'Open as administrator', mist('mistos-plik', 'admin'));
            } else if (kod || fileItem.isValidDesktopFile || fileItem.attributeCanExecute) {
                if (!fileItem.isValidDesktopFile)
                    this._addElementToMenu(pl ? 'Uruchom' : 'Run', mist('mistos-plik', 'uruchom'));
                if (!win)
                    this._addElementToMenu(pl ? 'Uruchom jako administrator' : 'Run as administrator', mist('mistos-plik', 'admin'));
            }
            if (!fileItem.isDirectory && !fileItem.isValidDesktopFile && Gio.content_type_is_a(fileItem.attributeContentType, 'text/plain'))
                this._addElementToMenu(pl ? 'Edytuj w MistCode' : 'Edit in MistCode', mist('mistos-kod'));
            if (!fileItem.isDirectory && /\\.(exe|dll|so|sys|ocx|bin|dat|class|rom|img|o|pyc)$/.test(nazwa))
                this._addElementToMenu(pl ? 'Edytuj bajty w MistCode' : 'Edit bytes in MistCode', mist('mistos-kod'));
            const zdj = /\\.(png|jpe?g|jfif|webp|gif|bmp|tiff?|avif|hei[cf]|jxl|svg|ico|qoi|tga)$/.test(nazwa);
            if (!fileItem.isDirectory && zdj)
                this._addElementToMenu(pl ? 'Edytuj zdjęcie' : 'Edit photo', mist('mistos-foto', '--edytuj'));
            if (!fileItem.isDirectory && (zdj || /\\.(c|cpp|cc|cxx|go|rs|java|pyw?|mp3|wav|flac|og[ga]|m4a|aac|opus|wma|aiff|mp4|mkv|webm|mov|avi|wmv|flv|m4v|mpe?g|3gp|docx?|odt|rtf|txt|md|html?|xlsx?|ods|csv|pptx?|odp)$/.test(nazwa)))
                this._addElementToMenu(pl ? 'Zamień na…' : 'Convert to…', mist('mistos-plik', 'zamien'));
            this._addSeparator();
        }

        this._menuSignals.connectSignal(this._menu, 'selection-done', () => {'''),
 ('''        let propertiesFileList = this._desktopManager.getCurrentSelection(true);
        const timestamp = Gtk.get_current_event_time();''', '''        const wybrane = this._desktopManager.getCurrentSelection(false).filter(f => !f.isSpecial && f.file.get_path()).map(f => f.file.get_path());
        if (wybrane.length && GLib.find_program_in_path('mistos-plik')) {
            DesktopIconsUtil.trySpawn(null, ['mistos-plik', 'wlasciwosci', ...wybrane]);
            return;
        }
        let propertiesFileList = this._desktopManager.getCurrentSelection(true);
        const timestamp = Gtk.get_current_event_time();'''),
 ('''        let fileItems = this._desktopManager.getCurrentSelection(false);
        if (fileItems) {''', '''        let fileItems = this._desktopManager.getCurrentSelection(false);
        if (fileItems && GLib.find_program_in_path('mistos-plik')) {
            DesktopIconsUtil.trySpawn(null, ['mistos-plik', 'zapomoca', ...fileItems.filter(f => f.file.get_path()).map(f => f.file.get_path())]);
        } else if (fileItems) {''')]
# EKRAN: po zmianie rozmiaru ekranu (okno VirtualBox, inny monitor) ikony z prawej polowy trzymaja sie prawej krawedzi, zamiast zostac na srodku
EKRAN = ('''            this._addFilesToDesktop(this._fileList, Enums.StoredCoordinates.PRESERVE);
        }
    }

    _addFilesToDesktop(fileList, storeMode) {''', '''            try { this._mistosEkran(); } catch (e) { print(`mistos-ekran: ${e.message}`); }
            this._addFilesToDesktop(this._fileList, Enums.StoredCoordinates.PRESERVE);
        }
    }

    _mistosEkran() {
        const d = this._desktops[0], teraz = d?._windowWidth;
        if (this._desktops.length !== 1 || !(teraz > 0) || !this._fileList.length) return;
        const plik = GLib.build_filenamev([GLib.get_user_state_dir(), 'mistos', 'pulpit-szerokosc']);
        let bylo = 0;
        try { bylo = Number(new TextDecoder().decode(GLib.file_get_contents(plik)[1])) || 0; } catch { /* pierwszy raz */ }
        const xy = this._fileList.map(f => f.savedCoordinates).filter(w => w).map(w => w[0] - d._x);
        if (!bylo && xy.length) {   // starsza wersja nie zapisywala szerokosci: zgadujemy ja z najdalszej ikony
            const naj = Math.max(...xy);
            bylo = [800, 1024, 1280, 1366, 1440, 1600, 1680].find(s => s > naj && s - naj < 190) ?? teraz;
        }
        if (bylo && bylo !== teraz) {
            for (const f of this._fileList) {
                const w = f.savedCoordinates;
                if (w && w[0] - d._x > bylo / 2) f.savedCoordinates = [Math.max(d._x, w[0] + teraz - bylo), w[1]];
            }
        }
        if (bylo !== teraz || !xy.length) {
            GLib.mkdir_with_parents(GLib.path_get_dirname(plik), 0o700);
            GLib.file_set_contents(plik, String(teraz));
        }
    }

    _addFilesToDesktop(fileList, storeMode) {''')

def zamien(p, znak, pary):
    """Podmienia fragmenty pliku DING; gdy ktoregos brakuje (inna wersja), plik zostaje bez zmian."""
    try: s = open(p, encoding='utf-8').read()
    except OSError: return
    if znak in s:
        try: s = open(p + '.mistos-oryginal', encoding='utf-8').read()
        except OSError: return
    if not all(a in s for a, _b in pary): return
    with open(p + '.mistos-oryginal', 'w', encoding='utf-8') as f: f.write(s)
    for a, b in pary: s = s.replace(a, b, 1)
    with open(p, 'w', encoding='utf-8') as f: f.write(s)

def podmien(s):
    """Zwraca nowa tresc pliku albo None, gdy nie ma czego (lub jak) zmieniac."""
    m = re.search(r'^    _createDesktopBackgroundMenu\(\) \{', s, re.M)
    if not m: return None
    kon = re.compile(r'^    \}$', re.M).search(s, m.end())
    if not kon or not all(x in s for x in ('_addSortingSubMenu()', '_doPaste()', 'doNewFolder(', '_sortAllFilesFromGridsByPosition', 'GioUnix', '_onOpenTerminalClicked')): return None
    s = s[:m.start()] + '    ' + MENU.replace('@TEKSTY@', json.dumps(TEKSTY, ensure_ascii=False)).replace('@STYL@', STYL) + s[kon.end():]
    return s.replace(*EKRAN, 1)

if __name__ == '__main__':
    plik = sys.argv[1] if len(sys.argv) > 1 else PLIK
    # oryginal zostaje obok, zeby kolejna wersja MistOS mogla nalozyc nowsze menu
    kopia = plik + '.mistos-oryginal'
    try:
        s = biezacy = open(plik, encoding='utf-8').read()
        if ZNAK in s: s = open(kopia, encoding='utf-8').read()
        else:
            with open(kopia, 'w', encoding='utf-8') as f: f.write(s)
    except OSError: sys.exit(0)
    n = podmien(s)
    if n and n != biezacy:
        with open(plik, 'w', encoding='utf-8') as f: f.write(n)
        print('menu pulpitu MistOS: zainstalowane')
    # SPOWOLNIENIE: DING zabija i uruchamia ikony pulpitu od nowa, gdy nie wstana w 3 s - na wolnych
    # komputerach i w maszynach wirtualnych konczy sie to petla; dajemy im 25 s
    ext = plik.replace('/app/desktopManager.js', '/extension.js')
    try: e = open(ext, encoding='utf-8').read()
    except OSError: sys.exit(0)
    # skroty na pulpicie: programy nie dostaja lacza DING jako stdout; gdy DING startuje od nowa, Discord i inne
    # programy na Electronie pokazywaly bez konca "JavaScript error ... write EPIPE"
    fi = plik.replace('desktopManager.js', 'fileItem.js')
    try:
        f = open(fi, encoding='utf-8').read(); s = 'context, GLib.SpawnFlags.SEARCH_PATH, null, null)'
        if s in f:
            with open(fi, 'w', encoding='utf-8') as w: w.write(f.replace(s, 'context, GLib.SpawnFlags.SEARCH_PATH | GLib.SpawnFlags.STDOUT_TO_DEV_NULL | GLib.SpawnFlags.STDERR_TO_DEV_NULL, null, null)'))
    except OSError: pass
    # PUSTY PLIK: system widzi w nim "pusty plik", a powinien ikone i program wedlug nazwy (test.py to Python)
    zamien(fi, '// MistOS: pusty plik', [('''        this._attributeContentType = fileInfo.get_content_type();
        this._isDesktopFile''', '''        this._attributeContentType = fileInfo.get_content_type();
        if (this._attributeContentType === 'application/x-zerosize') {   // MistOS: pusty plik
            let t = Gio.content_type_guess(fileInfo.get_name(), null)[0];
            if (Gio.content_type_is_unknown(t)) t = 'text/plain';
            this._attributeContentType = t; fileInfo.set_content_type(t); fileInfo.set_icon(Gio.content_type_get_icon(t));
        }
        this._isDesktopFile''')])
    # RAMKA: podswietlenie obejmuje sama ikone z podpisem, a nie cala kratke pulpitu
    zamien(plik.replace('desktopManager.js', 'desktopIconItem.js'), 'this._ramka', [('''        this.container.pack_start(this._shieldEventBox, false, false, 0);
        this.container.pack_start(this._shieldLabelEventBox, false, false, 0);

        this._fullStyleContext = this.container.get_style_context();''', '''        this._ramka = new Gtk.Box({orientation: Gtk.Orientation.VERTICAL, halign: Gtk.Align.CENTER, valign: Gtk.Align.START});
        this._ramka.pack_start(this._shieldEventBox, false, false, 0);
        this._ramka.pack_start(this._shieldLabelEventBox, false, false, 0);
        this.container.pack_start(this._ramka, false, false, 0);

        this._fullStyleContext = this._ramka.get_style_context();'''),
        ('''            if (this._isBrokenSymlink) {
                pixbuf =''', '''            const wlasna = this._fileInfo.get_attribute_as_string('metadata::custom-icon-name');   // MistOS: ikona wybrana we Wlasciwosciach
            if (wlasna) {
                pixbuf = this._createEmblemedIcon(null, wlasna);
            } else if (this._isBrokenSymlink) {
                pixbuf ='''),
        ('        this._eventBox.set_tooltip_text(text);', '        this._eventBox.set_tooltip_text(text && text.length > 26 ? text : null);'),
        ('''emblemIcon.composite(pixbuf, 0, 0, finalSize, finalSize, 0, 0, 1, 1, GdkPixbuf.InterpType.BILINEAR, 255);
        }
        return pixbuf;''', '''emblemIcon.composite(pixbuf, 0, 0, finalSize, finalSize, 0, 0, 1, 1, GdkPixbuf.InterpType.BILINEAR, 255);
        }
        try {   // MistOS: kolorowe etykiety z Wlasciwosci w lewym dolnym rogu ikony
            const etykiety = (this._file.query_info('xattr::xdg.tags', 0, null).get_attribute_as_string('xattr::xdg.tags') ?? '').split(',').filter(e => /^(Red|Orange|Yellow|Green|Blue|Purple|Gray)$/.test(e)).slice(0, 3);
            const bok = Math.round(finalSize * .72), motyw = Gtk.IconTheme.get_default();
            if (etykiety.length)
                pixbuf = this._copyAndResizeIfNeeded(pixbuf);
            etykiety.forEach((e, i) => {
                const x = Math.round(i * bok * .55), y = pixbuf.height - bok;
                motyw.lookup_icon_for_scale(`emblem-mistos-${e.toLowerCase()}`, bok / scale, scale, Gtk.IconLookupFlags.FORCE_SIZE)?.load_icon().composite(pixbuf, x, y, bok, bok, x, y, 1, 1, GdkPixbuf.InterpType.BILINEAR, 255);
            });
        } catch (e) {}
        return pixbuf;''')])
    # MENU PLIKU: uruchamianie zwykle, jako administrator i za pomoca, edycja w MistCode, wlasne okno Wlasciwosci
    zamien(plik.replace('desktopManager.js', 'fileItemMenu.js'), 'mistos-plik', MENU_PLIKU)
    n = e.replace('GLib.timeout_add(GLib.PRIORITY_DEFAULT, 3000, () => {\n                    this._launch_timer = 0;', 'GLib.timeout_add(GLib.PRIORITY_DEFAULT, 25000, () => {\n                    this._launch_timer = 0;')
    if n != e:
        with open(ext, 'w', encoding='utf-8') as f: f.write(n)
