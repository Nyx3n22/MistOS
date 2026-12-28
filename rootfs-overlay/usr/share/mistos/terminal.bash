# Ustawienia Terminala MistOS (wczytywane zamiast ~/.bashrc, ktory i tak jest tu dolaczany)
[ -f ~/.bashrc ] && . ~/.bashrc
if [ -d "$HOME/.local/share/mistos/python/bin" ]; then PATH="$HOME/.local/share/mistos/python/bin:$PATH"; fi
PATH="$PATH:$HOME/.local/bin"
command -v python >/dev/null || python() { python3 "$@"; }

# ---- wygoda: strzalka w gore szuka po wpisanym poczatku, Tab nie zwaza na wielkosc liter, kolorowe listy
if [[ $- == *i* ]]; then
    bind '"\e[A": history-search-backward' '"\e[B": history-search-forward' '"\eOA": history-search-backward' '"\eOB": history-search-forward' 2>/dev/null
    for _k in 'completion-ignore-case on' 'show-all-if-ambiguous on' 'colored-stats on' 'colored-completion-prefix on' 'mark-symlinked-directories on' 'skip-completed-text on' 'enable-bracketed-paste on'; do bind "set $_k"; done 2>/dev/null
fi
HISTCONTROL=ignoreboth:erasedups HISTSIZE=20000 HISTFILESIZE=40000; shopt -s histappend checkwinsize autocd cdspell 2>/dev/null
alias ls='ls --color=auto --group-directories-first' ll='ls -lh' la='ls -lhA' grep='grep --color=auto' diff='diff --color=auto' ..='cd ..' ...='cd ../..'

# ---- znak zachety: folder, galaz Git, srodowisko Pythona, czas i wynik ostatniego polecenia
_galaz() {   # nazwa galezi bez uruchamiania gita
    local k=$PWD g
    while [ -n "$k" ]; do
        if [ -f "$k/.git/HEAD" ]; then read -r g < "$k/.git/HEAD"; case $g in ref:*) _g=${g#ref: refs/heads/} ;; *) _g=${g:0:7} ;; esac; return; fi
        k=${k%/*}
    done
}
_przed() {
    local kod=$? ile=0 t='' f; _g=''
    [ -n "$_t0" ] && ile=$(( (${EPOCHREALTIME/[.,]/} - _t0) / 1000 )); _t0=
    printf '\e]666;vte.shell.postexec=%s\e\\\e]666;vte.shell.precmd!\e\\' "$kod"
    f=${PWD/#$HOME/\~}; printf '\e]7;file://%s%s\e\\\e]0;%s\a' "$HOSTNAME" "$(/usr/libexec/vte-urlencode-cwd 2>/dev/null || printf %s "$PWD")" "${f##*/}"
    local Z='\[\e[0m\]' S='\[\e[90m\]' strz='\[\e[1;32m\]'; [ $kod = 0 ] || strz='\[\e[1;31m\]'
    if [ "$EUID" = 0 ]; then t='\[\e[1;97;41m\] ADMIN \[\e[0m\] '; fi
    t+='\[\e[1;34m\]\w'$Z; _galaz; [ -z "$_g" ] || t+=" $S"'na '"\[\e[35m\]${_g//\\/}$Z"
    [ -z "$VIRTUAL_ENV" ] || t+=" $S"'py '"\[\e[33m\]$(basename "$VIRTUAL_ENV")$Z"
    if [ $ile -ge 2000 ]; then if [ $ile -ge 60000 ]; then t+=" $S$((ile / 60000)) min $((ile / 1000 % 60)) s$Z"; else t+=" $S$((ile / 1000)),$((ile / 100 % 10)) s$Z"; fi; fi
    [ $kod = 0 ] || [ $kod = 130 ] || t+=' \[\e[31m\]✗ '$kod$Z
    if [ "$MIST_ZNAK" = krotki ]; then PS1="$t $strz❯$Z "; else PS1="${_dalej:+\n}$t\n$strz❯$Z "; fi; _dalej=1
}
case "$TERM" in
    xterm*|vte*) PROMPT_COMMAND=_przed; _s0=' '; PS0='${_s0:$((_t0=${EPOCHREALTIME/[.,]/},0)):0}\e]666;vte.shell.preexec!\e\\'; PS2='\[\e[90m\]…\[\e[0m\] ' ;;
    *) if [ "$EUID" = 0 ]; then PS1='\u:\w# '; else PS1='\w $ '; fi ;;
esac

# proste komendy: to samo, co "mist KOMENDA"
for _k in remove search update lib unlib run new space clean fix theme open ai admin; do eval "$_k() { mist $_k \"\$@\"; }"; done; unset _k
install() { case "$1" in ''|-*) command install "$@";; *) if [ $# -ge 2 ] && [ -e "$1" ]; then command install "$@"; else mist install "$@"; fi;; esac; }   # systemowe "install PLIK CEL" dziala jak zawsze
# Dalsze komendy i nazwy znane z Windows, macOS i SteamOS. Prawdziwy program o tej nazwie ma pierwszenstwo.
for _k in volume brightness battery temp dark light lock suspend restart logout awake timer notify say settings apps start tasks stop where startup findfile pack unpack convert trash edit props copytext pastetext note checksum games play bigpicture overlay fps power gpu screenshot record wifi bluetooth airplane speedtest ports web calc password qr disks verify \
    copy move del erase ren md rd ipconfig tracert netstat getmac tasklist taskkill taskmgr systeminfo ver winver sfc chkdsk diskpart winget choco findstr explorer notepad mspaint control regedit devmgmt.msc snippingtool powercfg \
    pbcopy pbpaste caffeinate sw_vers system_profiler screencapture softwareupdate brew mdfind diskutil pmset afplay networksetup shasum extract zip steamos-session-select steamos-update steamos-readonly; do type -P "$_k" >/dev/null || eval "$_k() { mist $_k \"\$@\"; }"; done; unset _k
dir() { mist dir "$@"; }; size() { mist size "$@"; }
type() { if [ $# = 1 ] && [ -f "$1" ] && ! builtin type -- "$1" &>/dev/null; then mist type "$1"; else builtin type "$@"; fi; }   # jak w Windows: type plik.txt
shutdown() { case "$1" in ''|/*) mist shutdown "$@" ;; *) command shutdown "$@" ;; esac; }
help() { if [ $# = 0 ]; then mist help; else builtin help "$@" 2>/dev/null || mist help "$@"; fi; }
ip() { if [ $# = 0 ]; then mist ip; else command ip "$@"; fi; }
info() { if [ $# = 0 ]; then mist info; else command info "$@"; fi; }
pip() { if [ -z "$VIRTUAL_ENV" ] && [ "$1" = install ]; then mist lib "${@:2}"; else command pip "$@"; fi; }
alias pip3=pip helpme='mist help' cls=clear
_mist() { [ "$COMP_CWORD" = 1 ] && mapfile -t COMPREPLY < <(compgen -W "$(mist --lista)" -- "${COMP_WORDS[1]}"); }; complete -F _mist mist

if [ "$EUID" = 0 ]; then _it() { set +f; /usr/lib/mistos/interrogate "$@"; }; alias interrogate='set -f; _it'; fi   # gwiazdka ma dojsc do programu, a nie zamienic sie w nazwy plikow
if [ "$EUID" != 0 ]; then
    # Zwykly Terminal: sudo tylko do instalowania i aktualizacji (pilnuje tego /etc/sudoers.d/zz-mistos), reszta w Terminalu (Administrator)
    sudo() {
        local -a p=("$@"); [ "${p[0]}" = mist ] && { mist "${p[@]:1}"; return; }
        case "${p[0]##*/}" in
            apt|apt-get) local -a r=(); local x; for x in "${p[@]:1}"; do case "$x" in -y|--yes|-q) ;; *) r+=("$x");; esac; done
                case "${r[0]}" in install) mist install "${r[@]:1}";; remove|purge) mist remove "${r[@]:1}";; update|upgrade|full-upgrade|dist-upgrade) mist update;; autoremove|clean|autoclean) mist clean;; *) mist --sudo "$*"; return 1;; esac;;
            reboot|poweroff|shutdown) /usr/bin/systemctl "$([ "${p[0]##*/}" = reboot ] && echo reboot || echo poweroff)";;
            *) mist --sudo "$*"; return 1;;
        esac
    }
fi
command_not_found_handle() { mist --brak "$1"; return 127; }
[ "$MISTOS_TERMINAL" != admin ] && [ "$MIST_POWITANIE" != 1 ] || mist --powitanie; unset MIST_POWITANIE   # w MistCode i w kolejnych kartach bez powitania
