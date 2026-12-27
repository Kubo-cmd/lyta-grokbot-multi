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
# Env: REAL_HOME (default: /Users/$(id -un)), REPO (default: $REAL_HOME/projects/lyta-grokbot-multi)

set -uo pipefail

ADMIN=0
for arg in "$@"; do
  case "$arg" in
    --admin) ADMIN=1 ;;
    *) echo "unknown arg: $arg (try --admin)" >&2; exit 2 ;;
  esac
done

REAL_HOME="${REAL_HOME:-/Users/$(id -un)}"
REPO="${REPO:-$REAL_HOME/projects/lyta-grokbot-multi}"

say() { printf '\n== %s ==\n' "$1"; }
note() { printf '   %s\n' "$1"; }

SECRET_RE='ghp_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{30,}|AKIA[0-9A-Z]{16}|xai-[A-Za-z0-9_-]{20,}|-----BEGIN [A-Z ]*PRIVATE KEY-----|sk-[A-Za-z0-9]{20,}'

say "HOST / POSTURE"
sw_vers 2>/dev/null | sed -n '1,2p'
uname -m
printf '   FileVault: %s\n' "$(fdesetup status 2>/dev/null || echo unknown)"
printf '   SIP: %s\n' "$(csrutil status 2>/dev/null || echo unknown)"
printf '   Gatekeeper: %s\n' "$(spctl --status 2>/dev/null || echo unknown)"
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
lsof -nP -iTCP -sTCP:LISTEN 2>/dev/null
note "Lines bound to *:<port> (not 127.0.0.1) are reachable from your LAN; localhost-only is safer."
if lsof -nP -iTCP:22 -sTCP:LISTEN 2>/dev/null | grep -q LISTEN; then
  note "WARNING: sshd is listening on :22 - remote login is enabled."
else
  note "No sshd on :22 (remote SSH login not listening)."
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
note "cron:"
if crontab -l -u "$(id -un)" 2>/dev/null | grep -q .; then
  crontab -l -u "$(id -un)" 2>/dev/null | sed 's/^/   /'
else
  note "   none"
fi
note "login items:"
osascript -e 'tell application "System Events" to get the name of every login item' 2>/dev/null | sed 's/^/   /' || note "   (unavailable - grant Automation permission)"

say "SSH / KEYS (contents never printed)"
SSH_DIR="$REAL_HOME/.ssh"
if [ -d "$SSH_DIR" ]; then
  note "private keys and modes:"
  for f in "$SSH_DIR"/*; do
    [ -f "$f" ] || continue
    case "$(basename "$f")" in *.pub) continue ;; esac
    stat -f '   %Sp %Su %N' "$f" 2>/dev/null
  done
  note "authorized_keys entries: $(wc -l < "$SSH_DIR/authorized_keys" 2>/dev/null | tr -d ' ' || echo 0) (0 = no inbound SSH keys)"
else
  note "no ~/.ssh directory"
fi

say "GITHUB CLI"
if command -v gh >/dev/null 2>&1; then
  gh auth status 2>&1 | grep -E 'Logged in|scopes|account' | sed 's/^/   /'
  note "broad scopes (repo/workflow/admin) mean a stolen token can push or change workflows; prefer a fine-grained token or SSH key."
else
  note "gh not installed"
fi

say "SECRET SCAN (repo worktree + full git history)"
if [ -d "$REPO/.git" ]; then
  hits=0
  while IFS= read -r f; do
    [ -f "$REPO/$f" ] || continue
    if grep -qEI "$SECRET_RE" "$REPO/$f" 2>/dev/null; then
      printf '   WORK TREE HIT: %s\n' "$f"; hits=$((hits+1))
    fi
  done < <(git -C "$REPO" ls-files -co --exclude-standard 2>/dev/null | grep -vE '^(node_modules|\.git)/')

  while IFS= read -r o; do
    [ "$(git -C "$REPO" cat-file -t "$o" 2>/dev/null)" = blob ] || continue
    if git -C "$REPO" cat-file -p "$o" 2>/dev/null | grep -qEI "$SECRET_RE"; then
      path=$(git -C "$REPO" rev-list --all --objects 2>/dev/null | grep "^$o " | head -1 | cut -d' ' -f2-)
      printf '   HISTORY HIT: %s (%s)\n' "${path:-blob $o}" "$o"; hits=$((hits+1))
    fi
  done < <(git -C "$REPO" rev-list --all --objects 2>/dev/null | awk 'NF==2 {print $1}' | sort -u)

  note "matches (values not printed): $hits"
  note "repo: $REPO"
else
  note "no git repo at $REPO"
fi

say "DONE"
note "Point-in-time read-only check. A clean result is not proof of cleanliness:"
note "TCC-protected paths, unknown apps, and server-side account activity are out of scope."
