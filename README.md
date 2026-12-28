<p align="center"><img src="zdjecia/logo.svg" width="96" alt="MistOS"></p>
<h1 align="center">MistOS</h1>
<p align="center">System operacyjny na bazie Ubuntu 26.04 LTS: spokojny wygląd, gry ze Steam,<br>asystent działający bez internetu i wszystkie ustawienia w jednym miejscu.</p>
<p align="center"><b><a href="https://github.com/Nyx3n22/MistOS/releases">Pobierz MistOS</a></b></p>

![Pulpit MistOS](zdjecia/pulpit.png)

> **To wczesna wersja.** Sprawdzana głównie w maszynach wirtualnych. Zanim zainstalujesz ją na komputerze z ważnymi danymi, zrób ich kopię.

## Co jest w środku

| | |
|---|---|
| **Pulpit** | Menu Start z wyszukiwarką, pasek jak w Windows albo jak na Macu, do trzech pulpitów, jasny i ciemny wygląd, 16 motywów |
| **MistStore** | Programy i gry z Flathub, oceny, biblioteka z czasem gry i osiągnięcia z gier Steam |
| **MistAI** | Asystent, który działa na Twoim komputerze. Czyta pliki, ogląda zdjęcia, tworzy dokumenty i rysuje |
| **MistCode** | Edytor kodu z podpowiedziami, wyszukiwaniem w projekcie, Git i uruchamianiem jednym przyciskiem |
| **MistFoto** | Oglądanie i edycja zdjęć |
| **MistWeb** | Przeglądarka z blokowaniem reklam |
| **Menedżer zadań i urządzeń** | Procesy, wykresy, programy przy starcie (Ctrl + Shift + Esc), cały sprzęt i sterowniki |
| **Terminal** | Zwykły i administratora, ponad 100 prostych poleceń po angielsku, także znanych z Windows, macOS i SteamOS |
| **Skyfold** | Folder w chmurze: OneDrive, Dropbox, Nextcloud, własny serwer albo pendrive |
| **MistShield** | Antywirus na silniku ClamAV |
| **Gry** | Steam, programy z Windows przez Wine, tryb gry i nakładka z rozmową, przeglądarką i licznikiem klatek (Super + G) |

<table>
<tr><td><img src="zdjecia/menedzer.png" alt="Menedżer zadań"></td><td><img src="zdjecia/wybor.png" alt="Okno wyboru zdjęć"></td></tr>
<tr><td><img src="zdjecia/mistcode.png" alt="MistCode"></td><td><img src="zdjecia/ustawienia.png" alt="Ustawienia"></td></tr>
</table>

## Nakładka do gier

![Nakładka z rozmową nad grą](zdjecia/nakladka.png)

- **Rozmowa na Discordzie:** serwer, kanał, osoby i to, kto mówi. Z nakładki wyciszysz się, zmienisz głośność każdej osoby, przejdziesz na inny kanał albo się rozłączysz.
- **Przeglądarka i komunikator nad grą:** jeden klawisz otwiera program, ten sam klawisz wraca do gry. Okno możesz zostawić jako mały podgląd w rogu.
- **Ktoś dzwoni:** okienko nad grą i odbieranie jednym klawiszem.

Rozmowę z Discorda łączy się raz, w Ustawienia > Wydajność i gry > Rozmowy i Discord. Discord wymaga do tego własnej, darmowej aplikacji z [Developer Portal](https://discord.com/developers/applications); Ustawienia prowadzą przez to krok po kroku. Sama nakładka i programy nad grą działają bez łączenia.

## Instalacja na komputerze

**Co jest potrzebne:** komputer 64-bitowy (Intel albo AMD), 4 GB pamięci (lepiej 8), 40 GB wolnego miejsca i pusty pendrive od 8 GB. Wszystko, co jest na pendrivie, zniknie.

**1. Zrób kopię ważnych plików.** Każda instalacja systemu może się nie udać.

**2. Pobierz wszystkie części** z [zakładki Releases](https://github.com/Nyx3n22/MistOS/releases): od `MistOS-0.6.iso.001` do `.009`, do jednego folderu. Obraz ma 3,5 GB, dlatego jest podzielony.

**3. Połącz je w jeden plik.** Program 7-Zip: prawy przycisk na pliku `.001`, potem 7-Zip → Wypakuj tutaj. Bez 7-Zip, w wierszu polecenia w folderze z plikami:

```bat
copy /b MistOS-0.6.iso.001+MistOS-0.6.iso.002+MistOS-0.6.iso.003+MistOS-0.6.iso.004+MistOS-0.6.iso.005+MistOS-0.6.iso.006+MistOS-0.6.iso.007+MistOS-0.6.iso.008+MistOS-0.6.iso.009 MistOS-0.6.iso
```

Na Linuksie i Macu: `cat MistOS-0.6.iso.0* > MistOS-0.6.iso`

**4. Nagraj obraz na pendrive** programem [Rufus](https://rufus.ie/pl/) (Windows) albo [balenaEtcher](https://etcher.balena.io/) (Windows, Mac, Linux). W Rufusie wybierz pendrive i plik ISO, kliknij Start, a na pytanie o tryb odpowiedz **Obraz DD**.

**5. Uruchom komputer z pendrive'a.** Włącz komputer i od razu naciskaj klawisz menu startowego: F12 (Dell, Lenovo, Acer), F9 (HP), F8 albo Esc (Asus), F11 (MSI). Wybierz pendrive, najlepiej z dopiskiem UEFI. Secure Boot może zostać włączony.

**6. Sprawdź system bez instalowania.** MistOS działa prosto z pendrive'a. Zobacz, czy działa Wi-Fi, dźwięk i obraz.

**7. Kliknij „Zainstaluj MistOS”** na pasku. Instalator prowadzi przez pięć kroków:

- **Cały dysk:** usuwa z dysku wszystko, także Windows.
- **Obok (na przykład „Obok: Windows”):** używa tylko wolnego miejsca, a Windows zostaje. Przy każdym włączeniu wybierasz system z listy.

### Obok Windows

Najpierw przygotuj wolne miejsce, w samym Windows:

1. Jeśli dysk jest zaszyfrowany (BitLocker albo Szyfrowanie urządzenia), zapisz klucz odzyskiwania z [account.microsoft.com/devices/recoverykey](https://account.microsoft.com/devices/recoverykey). Windows może o niego raz poprosić.
2. Prawy przycisk na Start → Zarządzanie dyskami → prawy przycisk na dysku C: → Zmniejsz wolumin. Wpisz co najmniej 60000 (to około 60 GB) i zostaw to miejsce nieprzydzielone.
3. Wyłącz Szybkie uruchamianie: Panel sterowania → Opcje zasilania → Wybierz działanie przycisków zasilania. Potem wyłącz komputer (Zamknij).

W instalatorze wybierz „Obok: Windows”. Przy włączaniu komputera zobaczysz potem listę z MistOS i Windows.

### W VirtualBox

Ubuntu (64-bit), 4 GB pamięci (lepiej 8), dysk 40 GB, 128 MB pamięci wideo, włączone EFI. Włożony plik `MistOS-0.6.iso` uruchomi się jak płyta.

### Masz już MistOS?

Pobierz `mistos-system_0.6_all.deb`, otwórz go w MistOS dwoma kliknięciami i wybierz Zainstaluj. Potem uruchom komputer ponownie.

### Coś nie działa?

| Problem | Co zrobić |
|---|---|
| Komputer nie widzi pendrive'a | Nagraj go jeszcze raz w trybie DD, spróbuj innego gniazda USB |
| Czarny ekran po starcie | W menu startowym wybierz „Bezpieczna grafika” |
| Karta NVIDIA działa wolno | Po instalacji otwórz Menedżer urządzeń i kliknij „Zainstaluj sterownik NVIDIA” |
| Nie ma Wi-Fi | Podłącz telefon kablem USB i włącz w nim tethering, potem zrób aktualizację w MistUpdate |

## Skróty

| Skrót | Działanie |
|---|---|
| Windows | Start i wyszukiwarka |
| Super + S | Szukaj |
| Super + E | Pliki |
| Super + R | Uruchom polecenie |
| Super + przecinek | Ustawienia |
| Super + M / Super + Shift + M | Schowaj okna / przywróć je |
| Super + N / Super + A | Powiadomienia / szybkie ustawienia |
| Super + Shift + S | Zrzut ekranu |
| Super + Alt + R | Nagrywanie ekranu |
| Super + I | MistAI (także z zaznaczonym tekstem) |
| Super + G | Nakładka do gier |
| Super + B / Super + K | Przeglądarka / komunikator nad grą |
| Super + C | Odbierz rozmowę |
| Ctrl + Super + M | Wycisz mikrofon |
| Ctrl + Super + K | Rozłącz się |
| Super + X | Menu systemu |
| Ctrl + Shift + Esc | Menedżer zadań |

## Budowanie

Potrzebujesz Ubuntu 24.04 lub nowszego i około 40 GB miejsca:

```bash
sudo ./build.sh
```

Opis plików, pakietu i wydawania aktualizacji: [BUDOWANIE.md](BUDOWANIE.md).

## Informacje

MistOS korzysta z pracy wielu projektów, między innymi Ubuntu, GNOME, Flatpak, llama.cpp, stable-diffusion.cpp, ClamAV, rclone i Wine. Każdy z nich ma własną licencję.

Projekt hobbystyczny, niezwiązany z Canonical, Valve, Apple ani Microsoft. Nazwy i znaki towarowe należą do ich właścicieli.

---

**English:** MistOS is a hobby Linux distribution based on Ubuntu 26.04 LTS and GNOME 50. Download all ISO parts from [Releases](https://github.com/Nyx3n22/MistOS/releases), join them with 7-Zip or `copy /b`, write the result to a USB stick (Rufus in DD mode or balenaEtcher) and boot from it, with Secure Boot on or off. Back up your files first. The system speaks English too: choose your language in the boot menu.
