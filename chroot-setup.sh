#!/usr/bin/env bash
# Uruchamiane wewnatrz budowanego systemu przez build.sh.
set -euo pipefail
case "${1:-}" in
pakiety)
    dpkg --add-architecture i386
    apt-get update
    apt-get -y dist-upgrade
    mapfile -t PKGS < <(grep -v '^#' /tmp/packages.list | tr ' ' '\n' | grep .)
    apt-get install -y "${PKGS[@]}"
    apt-get install -y --no-install-recommends gir1.2-vte-3.91 python3-venv
    # Terminal i sklep GNOME: zamiast nich sa menu Start i MistStore
    apt-get purge -y gnome-terminal gnome-terminal-data gnome-software gnome-software-common gnome-software-plugin-flatpak gnome-software-plugin-deb xterm epiphany-browser epiphany-browser-data
    apt-get purge -y whoopsie   # wysyla raporty o bledach do Canonical
    ;;
mistos)
    apt-get install -y --reinstall --allow-downgrades -o Dpkg::Options::=--force-confnew /tmp/mistos-system_*_all.deb
    dpkg -i --force-confnew /tmp/mistos-system_*_all.deb   # apt pomija paczke o tym samym numerze wersji
    ;;
konfiguracja)
    # ustawienia samego obrazu; wszystko, co ma sie aktualizowac, jest w pakiet/postinst
    update-locale LANG=en_US.UTF-8
    ln -sf /usr/share/zoneinfo/Europe/Warsaw /etc/localtime
    printf 'network:\n  version: 2\n  renderer: NetworkManager\n' > /etc/netplan/01-network-manager.yaml
    chmod 600 /etc/netplan/01-network-manager.yaml
    systemctl enable NetworkManager systemd-resolved
    systemctl set-default graphical.target
    update-initramfs -u
    ;;
*) echo "uzycie: $0 pakiety|mistos|konfiguracja"; exit 1 ;;
esac
