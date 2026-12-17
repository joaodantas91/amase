#!/usr/bin/env bash
# ==============================================================================
# AMASE Terminal / Desktop Environment Detector
# Inspects DISPLAY, WAYLAND_DISPLAY, TMUX, KITTY_LISTEN_ON, WEZTERM_UNIX_SOCKET,
# AMASE_TERMINAL, TERMINAL, and known terminal binaries, setting TERMINAL_CMD.
# ==============================================================================

detect_terminal_cmd() {
  TERMINAL_CMD=""

  if [[ -n "${AMASE_TERMINAL:-}" ]] && command -v "$AMASE_TERMINAL" >/dev/null 2>&1; then
    TERMINAL_CMD=$(command -v "$AMASE_TERMINAL")
  elif [[ -n "${TERMINAL:-}" ]] && command -v "$TERMINAL" >/dev/null 2>&1; then
    TERMINAL_CMD=$(command -v "$TERMINAL")
  elif [[ -n "${KITTY_LISTEN_ON:-}" ]] && command -v kitty >/dev/null 2>&1; then
    TERMINAL_CMD=$(command -v kitty)
  elif [[ -n "${WEZTERM_UNIX_SOCKET:-}" ]] && command -v wezterm >/dev/null 2>&1; then
    TERMINAL_CMD=$(command -v wezterm)
  elif [[ -n "${DISPLAY:-${WAYLAND_DISPLAY:-}}" ]]; then
    local term
    for term in ptyxis gnome-terminal kitty alacritty wezterm konsole foot tilix xfce4-terminal mate-terminal x-terminal-emulator xterm; do
      if command -v "$term" >/dev/null 2>&1; then
        TERMINAL_CMD=$(command -v "$term")
        break
      fi
    done
  fi

  if [[ -z "$TERMINAL_CMD" ]] && [[ -n "${TMUX:-}" ]] && command -v tmux >/dev/null 2>&1; then
    TERMINAL_CMD=$(command -v tmux)
  fi

  if [[ -z "$TERMINAL_CMD" ]] && command -v tmux >/dev/null 2>&1; then
    TERMINAL_CMD=$(command -v tmux)
  fi

  export TERMINAL_CMD
}

if [[ "${BASH_SOURCE[0]}" == "${0}" ]]; then
  set -euo pipefail
  detect_terminal_cmd
  echo "TERMINAL_CMD=${TERMINAL_CMD}"
fi
