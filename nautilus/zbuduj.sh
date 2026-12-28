#!/usr/bin/env bash
# Kompiluje dodatek do Plikow. INC: katalog z rozpakowanym libnautilus-extension-dev; potrzebny tez libglib2.0-dev.
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")"; INC=${1:?katalog z naglowkami}; I=$INC/usr/include
CEL=../rootfs-overlay/usr/lib/x86_64-linux-gnu/nautilus/extensions-4; mkdir -p "$CEL"
gcc -O2 -fPIC -shared -Wall -Wextra -Wno-unused-parameter -Wno-cast-function-type -fstack-protector-strong -D_FORTIFY_SOURCE=2 -Wl,-z,relro,-z,now -I"$I/nautilus" $(pkg-config --cflags gio-2.0) mistos.c -o "$CEL/libmistos-nautilus.so"
strip "$CEL/libmistos-nautilus.so"; ls -l "$CEL"
