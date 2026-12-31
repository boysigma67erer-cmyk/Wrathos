# SPDX-License-Identifier: GPL-2.0-or-later
# WrathOS terminal themes. PRESENTATION ONLY: this file is sourced by /etc/profile for the login shell. It
# reads the kernel command line (theme=christmas) and changes the prompt and the startup text. wrathinit,
# the kernel, networking, permissions and the security settings never look at it.
#   theme              show the current theme
#   theme christmas    Christmas Edition (startup scene + seasonal prompt)
#   theme standard     back to the standard terminal
WRATH_THEME=standard
case " $(cat "${WRATH_PROC:-/proc}/cmdline" 2>/dev/null) " in *" theme=christmas "*) WRATH_THEME=christmas;; esac
wrath_ps1() {
  u=${WRATH_UID:-$(id -u)}   # WRATH_UID exists only so the host tests can exercise both prompts
  if [ "$u" = 0 ]; then C='1;31'; P='#'; else C='1;32'; P='$'; fi
  if [ "$WRATH_THEME" = christmas ] && [ "$u" != 0 ]; then
    PS1='\[\e[1;32m\]\u@\h\[\e[0m\]:\w\[\e[1;31m\]'$P'\[\e[0m\] '   # green user@host, red prompt mark; root keeps its red warning prompt
  else
    PS1='\[\e['$C'm\]\u@\h\[\e[0m\]:\w'$P' '
  fi
}
theme() {
  case "${1:-status}" in
    status)    echo "theme: $WRATH_THEME   (available: standard, christmas)";;
    standard)  WRATH_THEME=standard; wrath_ps1; echo "theme: standard";;
    christmas) WRATH_THEME=christmas; wrath_ps1; /bin/xmas;;
    *)         echo "usage: theme [status|standard|christmas]"; return 2;;
  esac
}
