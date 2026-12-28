#!/usr/bin/env bash
# Sklada rootfs-overlay w pakiet mistos-system_WERSJA_all.deb
# Uzycie: ./pakiet.sh WERSJA KATALOG_WYJSCIOWY ["Co nowego (moze miec kilka wierszy)"]
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")"
WERSJA=${1:?podaj wersje, np. 0.3}; WYJSCIE=$(mkdir -p "${2:?podaj katalog}" && cd "$2" && pwd); NOWOSCI=${3:-}
[[ $WERSJA =~ ^[0-9]+(\.[0-9]+)*$ ]] || { echo "Wersja musi wygladac jak 0.3 albo 1.0.2"; exit 1; }
# spis tego, co musi byc w paczce: brak ikon albo pliku programu zatrzymuje budowanie
[ "$(ls rootfs-overlay/usr/share/icons/MistOS/scalable/mimetypes | wc -l)" -ge 120 ] || { echo "BLAD: brakuje ikon plikow (grafika/pliki.py)"; exit 1; }
while read -r p; do [ -e "rootfs-overlay/$p" ] || { echo "BLAD: w paczce nie ma $p"; exit 1; }; done < pakiet/musi-byc
python3 grafika/indeks-ustawien.py   # wyszukiwarka opcji w Ustawieniach
T=$(mktemp -d); trap 'rm -rf --one-file-system "${T:?}"' EXIT
chmod 755 "$T"; cp -r --no-preserve=ownership rootfs-overlay/. "$T/"; mkdir -p "$T/DEBIAN"
find "$T" -type d -exec chmod 755 {} +; find "$T" -type f -exec chmod 644 {} +
chmod 755 "$T"/usr/bin/* "$T"/usr/sbin/* "$T/usr/share/mistos/menu-pulpitu.py" "$T"/usr/lib/systemd/user-environment-generators/* "$T"/usr/lib/mistos/* "$T"/etc/initramfs-tools/scripts/*/*
find "$T" -name __pycache__ -type d -prune -exec rm -r {} +
printf '%s\n' "${NOWOSCI:-Poprawki i ulepszenia.}" > "$T/usr/share/mistos/nowosci"; echo "$WERSJA" > "$T/usr/share/mistos/wersja"
# kanal aktualizacji: adres z kanal/kanal.conf i publiczny klucz podpisu
if [[ -s kanal/mistos.gpg ]]; then
    mkdir -p "$T/usr/share/keyrings"; cp kanal/mistos.gpg "$T/usr/share/keyrings/"; chmod 644 "$T/usr/share/keyrings/mistos.gpg"
    # shellcheck source=/dev/null
    (. kanal/kanal.conf; [[ -z ${ADRES:-} ]] || echo "${ADRES%/}" > "$T/usr/share/mistos/kanal")
fi
sed "s/@WERSJA@/$WERSJA/" pakiet/control > "$T/DEBIAN/control"
if [[ -n $NOWOSCI ]]; then echo "Mistos-Nowosci: $(printf '%s' "$NOWOSCI" | tr '\n' '|')" >> "$T/DEBIAN/control"; fi
sed "s/@WERSJA@/$WERSJA/" pakiet/postinst > "$T/DEBIAN/postinst"; cp pakiet/prerm "$T/DEBIAN/prerm"; chmod 755 "$T/DEBIAN/postinst" "$T/DEBIAN/prerm"
(cd "$T" && find etc -type f | sed 's|^|/|' > DEBIAN/conffiles)
dpkg-deb --root-owner-group -Zxz -b "$T" "$WYJSCIE/mistos-system_${WERSJA}_all.deb"
# ten sam pakiet jako jeden podpisany plik dla MistUpdate (Dodatkowe opcje aktualizacji)
K=$(dirname "$(readlink -f "$0")")/klucz/aktualizacje.key
if [[ -s $K ]]; then
    D=$2/mistos-system_$1_all.deb; P=$(mktemp); openssl pkeyutl -sign -inkey "$K" -rawin -in "$D" -out "$P"
    { printf 'MISTOS1\n'; cat "$P" "$D"; } > "$2/MistOS-$1.mistos"; rm -f "$P"; echo "podpisany plik: $2/MistOS-$1.mistos"
fi
