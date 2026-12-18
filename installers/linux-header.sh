#!/bin/sh
set -eu
fail() { echo "$*" >&2; exit 1; }
size=@SIZE@
expected=@SHA256@
payload() { tail -c "$size" -- "$0"; }
actual=$(payload | sha256sum)
[ "${actual%% *}" = "$expected" ] || fail "GitGetIt installer checksum mismatch."
case "${1:-}" in
  --verify) payload | tar -tzf - >/dev/null; echo "Verified GitGetIt archive"; exit 0 ;;
  '') ;;
  *) fail "Usage: sh $0 [--verify]" ;;
esac
[ "$(uname -s)-$(uname -m)" = Linux-x86_64 ] || fail "Requires Linux x86-64."
[ "$(id -u)" != 0 ] || fail "Install as your desktop user without sudo."
base=${XDG_DATA_HOME:-$HOME/.local/share}
case "$base" in /*) ;; *) fail "XDG_DATA_HOME must be an absolute path." ;; esac
target="$base/opt/gitgetit"
entry="$base/applications/gitgetit.desktop"
link="$HOME/.local/bin/gitgetit"
mkdir -p "$base/opt" "$base/applications" "$HOME/.local/bin"
[ ! -L "$target" ] || fail "Unexpected symlink at $target"
if [ -e "$target" ] && [ ! -f "$target/.gitgetit-install" ]; then
  fail "Move the existing $target aside before installing."
fi
if [ -L "$link" ]; then
  [ "$(readlink "$link")" = "$target/gitgetit" ] || fail "Unrelated symlink at $link"
elif [ -e "$link" ]; then
  [ -f "$link" ] && grep -qx '# GitGetIt launcher' "$link" || fail "Unrelated file at $link"
fi
[ ! -L "$entry" ] || fail "Unexpected symlink at $entry"
if [ -e "$entry" ]; then
  [ -f "$entry" ] && grep -qx 'Name=GitGetIt' "$entry" || fail "Unrelated file at $entry"
fi

work=$(mktemp -d "$base/opt/.gitgetit-XXXXXXXX")
cleanup() {
  if [ -d "$work/previous" ] && [ ! -e "$target" ]; then
    mv "$work/previous" "$target" || return
  fi
  rm -rf -- "$work"
}
trap cleanup EXIT
trap 'exit 1' HUP INT TERM
payload | tar -xzf - -C "$work"
app="$work/GitGetIt"
[ -x "$app/gitgetit" ] && [ -f "$app/resources/app/dist/index.html" ] || fail "Incomplete desktop app."
GITHUB_CLIENT_ID=$(cat "$app/resources/client-id") "$app/resources/backend/gitgetit-worker" --check
touch "$app/.gitgetit-install"
if [ -d "$target" ]; then mv "$target" "$work/previous"; fi
mv "$app" "$target"
ln -sfn "$target/gitgetit" "$link"
exe=$(printf '%s' "$target/gitgetit" | sed 's/%/%%/g;s/[\\"$`]/\\&/g;s/\\/\\\\/g')
printf '%s\n' '[Desktop Entry]' 'Name=GitGetIt' 'Type=Application' \
  'Terminal=false' 'Categories=Development;' "Exec=\"$exe\"" \
  "Icon=$target/resources/app/dist/logo.png" > "$entry"
echo "Installed GitGetIt to $target"
exit 0
