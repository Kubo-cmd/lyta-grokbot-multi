#!/usr/bin/env bash
# device_sweep.sh — read-only macOS security/hygiene sweep.
#
# Scans only. Deletes nothing, changes nothing, never prints secret values.
# Key material is reported by permission/shape only, never contents.
#
# Usage:
#   ./security/device_sweep.sh            # no admin needed
#   ./security/device_sweep.sh --admin    # adds firewall/remote-login/auto-login checks (needs your admin password)
#
# Env: REAL_HOME (default: $HOME), REPO (default: this script's repository)

set -uo pipefail

ADMIN=0
for arg in "$@"; do
  case "$arg" in
    --admin) ADMIN=1 ;;
    *) echo "unknown arg: $arg (try --admin)" >&2; exit 2 ;;
  esac
done

REAL_HOME="${REAL_HOME:-$HOME}"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)" || exit 1
REPO="${REPO:-$(dirname "$SCRIPT_DIR")}"

say() { printf '\n== %s ==\n' "$1"; }
note() { printf '   %s\n' "$1"; }
INCOMPLETE=0
incomplete() { INCOMPLETE=1; note "INCOMPLETE: $1"; }

SECRET_RE='ghp_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{30,}|AKIA[0-9A-Z]{16}|xai-[A-Za-z0-9_-]{20,}|-----BEGIN [A-Z ]*PRIVATE KEY-----|sk-[A-Za-z0-9]{20,}'

say "HOST / POSTURE"
if command -v sw_vers >/dev/null 2>&1; then
  sw_vers 2>/dev/null | sed -n '1,2p'
else
  incomplete "sw_vers is unavailable; host version was not checked."
fi
uname -m
if command -v fdesetup >/dev/null 2>&1; then
  printf '   FileVault: %s\n' "$(fdesetup status 2>/dev/null || echo unknown)"
else
  incomplete "fdesetup is unavailable; FileVault was not checked."
fi
if command -v csrutil >/dev/null 2>&1; then
  printf '   SIP: %s\n' "$(csrutil status 2>/dev/null || echo unknown)"
else
  incomplete "csrutil is unavailable; SIP was not checked."
fi
if command -v spctl >/dev/null 2>&1; then
  printf '   Gatekeeper: %s\n' "$(spctl --status 2>/dev/null || echo unknown)"
else
  incomplete "spctl is unavailable; Gatekeeper was not checked."
fi
printf '   User: %s (uid %s)\n' "$(id -un)" "$(id -u)"

if [ "$ADMIN" -eq 1 ]; then
  say "ADMIN-GATED CHECKS (run locally with your password)"
  printf '   Remote login: %s\n' "$(sudo -n systemsetup -getremotelogin 2>&1 | head -1)"
  printf '   Firewall: %s\n' "$(sudo -n /usr/libexec/ApplicationFirewall/socketfilterfw --getglobalstate 2>&1 | head -1)"
  printf '   Auto-login user: %s\n' "$(sudo -n defaults read /Library/Preferences/com.apple.loginwindow autoLoginUser 2>&1 | head -1)"
else
  note "skipped (needs admin password). Re-run with --admin on your own Mac."
fi

say "LISTENING TCP"
if ! command -v lsof >/dev/null 2>&1; then
  incomplete "lsof is unavailable; listening ports were not checked."
else
  lsof_rc=0
  lsof_out="$(lsof -nP -iTCP -sTCP:LISTEN 2>/dev/null)" || lsof_rc=$?
  if [ "$lsof_rc" -eq 0 ]; then
    printf '%s\n' "$lsof_out"
  elif [ "$lsof_rc" -eq 1 ]; then
    note "lsof reported no listening TCP sockets."
  else
    incomplete "lsof failed with exit $lsof_rc."
  fi
  note "Lines bound to *:<port> (not 127.0.0.1) are reachable from your LAN; localhost-only is safer."
  ssh_rc=0
  lsof -nP -iTCP:22 -sTCP:LISTEN >/dev/null 2>&1 || ssh_rc=$?
  if [ "$ssh_rc" -eq 0 ]; then
    note "WARNING: a process is listening on :22."
  elif [ "$ssh_rc" -eq 1 ]; then
    note "No process listening on :22 was reported."
  else
    incomplete "port 22 check failed with lsof exit $ssh_rc."
  fi
fi

say "PERSISTENCE"
LAUNCH_DIR="$REAL_HOME/Library/LaunchAgents"
if [ -d "$LAUNCH_DIR" ]; then
  note "user LaunchAgents: $(ls -1 "$LAUNCH_DIR" 2>/dev/null | wc -l | tr -d ' ') file(s)"
  ls -1 "$LAUNCH_DIR" 2>/dev/null | sed 's/^/   - /'
else
  note "no user LaunchAgents directory"
fi
note "system LaunchDaemons:"
if [ -d /Library/LaunchDaemons ]; then
  for p in /Library/LaunchDaemons/*.plist; do
    [ -e "$p" ] || continue
    label=$(/usr/bin/plutil -p "$p" 2>/dev/null | grep -m1 'Label' | sed 's/.*= *"//; s/".*//')
    prog=$(/usr/bin/plutil -p "$p" 2>/dev/null | grep -m1 'Program' | sed 's/.*= *"//; s/".*//')
    if [ -n "${prog:-}" ]; then
      if [ -e "$prog" ]; then state=present; else state=MISSING; fi
    else
      state=no-Program-key
    fi
    printf '   - %s | program: %s [%s]\n' "${label:-?}" "${prog:-?}" "$state"
  done
else
  note "no system LaunchDaemons directory"
fi
note "cron:"
if ! command -v crontab >/dev/null 2>&1; then
  incomplete "crontab is unavailable; user cron was not checked."
elif cron_out="$(crontab -l -u "$(id -un)" 2>&1)"; then
  if [ -n "$cron_out" ]; then
    printf '%s\n' "$cron_out" | sed 's/^/   /'
  else
    note "   none"
  fi
else
  case "$cron_out" in
    *"no crontab for"*) note "   none" ;;
    *) incomplete "could not read the user crontab." ;;
  esac
fi
note "login items:"
if ! command -v osascript >/dev/null 2>&1; then
  incomplete "osascript is unavailable; login items were not checked."
elif login_items="$(osascript -e 'tell application "System Events" to get the name of every login item' 2>/dev/null)"; then
  printf '%s\n' "$login_items" | sed 's/^/   /'
else
  incomplete "login items unavailable; grant Automation permission."
fi

say "SSH / KEYS (contents never printed)"
SSH_DIR="$REAL_HOME/.ssh"
if [ -d "$SSH_DIR" ]; then
  note "private keys and modes:"
  for f in "$SSH_DIR"/*; do
    [ -f "$f" ] || continue
    case "$(basename "$f")" in *.pub) continue ;; esac
    if stat -f '   %Sp %Su %N' "$f" 2>/dev/null; then
      :
    elif stat -c '   %A %U %n' "$f" 2>/dev/null; then
      :
    else
      incomplete "could not stat $f."
    fi
  done
  if [ -f "$SSH_DIR/authorized_keys" ] && [ -r "$SSH_DIR/authorized_keys" ]; then
    note "authorized_keys entries: $(wc -l < "$SSH_DIR/authorized_keys" | tr -d ' ')"
  elif [ ! -e "$SSH_DIR/authorized_keys" ]; then
    note "authorized_keys file does not exist"
  else
    incomplete "authorized_keys exists but could not be read."
  fi
else
  note "no ~/.ssh directory"
fi

say "GITHUB CLI"
if command -v gh >/dev/null 2>&1; then
  gh auth status 2>&1 | grep -E 'Logged in|scopes|account' | sed 's/^/   /' || incomplete "gh auth status did not report a login state."
  note "broad scopes (repo/workflow/admin) mean a stolen token can push or change workflows; prefer a fine-grained token or SSH key."
else
  note "gh not installed"
fi

say "SECRET SCAN (repo worktree + full git history)"
if git -C "$REPO" rev-parse --is-inside-work-tree >/dev/null 2>&1; then
  hits=0
  scan_tmp="$(mktemp -d)" || exit 1
  trap 'rm -rf "$scan_tmp"' EXIT

  check_stream_status() {
    case "$1" in
      0) return 0 ;;
      1) return 1 ;;
      *) incomplete "secret grep failed (exit $1)."; return 1 ;;
    esac
  }

  if git -C "$REPO" ls-files -co --exclude-standard > "$scan_tmp/files"; then
    if grep -vE '^(node_modules|\.git)/' "$scan_tmp/files" > "$scan_tmp/selected"; then
      :
    else
      grep_rc=$?
      if [ "$grep_rc" -eq 1 ]; then
        : > "$scan_tmp/selected"
      else
        incomplete "could not filter the repository file list."
        : > "$scan_tmp/selected"
      fi
    fi
    while IFS= read -r f; do
      [ -f "$REPO/$f" ] || continue
      rc=0; grep -qEI "$SECRET_RE" "$REPO/$f" || rc=$?
      if check_stream_status "$rc"; then
        printf '   WORK TREE HIT: %s\n' "$f"; hits=$((hits+1))
      fi
    done < "$scan_tmp/selected"
  else
    incomplete "could not list repository files."
  fi

  if git -C "$REPO" rev-list --all --objects > "$scan_tmp/objects"; then
    while read -r o path; do
      if ! typ="$(git -C "$REPO" cat-file -t "$o")"; then
        incomplete "could not read git object $o."; continue
      fi
      [ "$typ" = blob ] || continue
      if ! git -C "$REPO" cat-file -p "$o" > "$scan_tmp/blob"; then
        incomplete "could not read git object $o."; continue
      fi
      rc=0
      grep -qEI "$SECRET_RE" "$scan_tmp/blob" || rc=$?
      if check_stream_status "$rc"; then
        printf '   HISTORY HIT: %s (%s)\n' "${path:-blob $o}" "$o"; hits=$((hits+1))
      fi
    done < "$scan_tmp/objects"
  else
    incomplete "could not list git history."
  fi
  note "matches (values not printed): $hits"
  note "repo: $REPO"
else
  incomplete "no readable git repo at $REPO"
fi

say "DONE"
if [ "$INCOMPLETE" -ne 0 ]; then
  note "RESULT: INCOMPLETE. One or more checks did not finish or were inconclusive."
  exit 1
fi
note "Point-in-time read-only check. No matches does not prove the device is secure:"
note "TCC-protected paths, unknown apps, and server-side account activity are out of scope."
