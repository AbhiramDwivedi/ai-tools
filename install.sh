#!/usr/bin/env sh
# Install every standalone skill in ./skills into Claude Code, Codex, and Antigravity,
# and every plugin in ./plugins into Antigravity.
# Claude Code and Codex use symlinks by default (pass --copy to copy instead).
# Antigravity (~/.gemini/config/) always receives real copies so its scanner never skips symlinks.
# Usage: ./install.sh
#        ./install.sh --copy
set -eu
repo=$(cd "$(dirname "$0")" && pwd)
mode=${1:-link}

install_dir() {
  src=$1
  dest=$2
  item_mode=${3:-$mode}
  rm -rf "${dest:?}"
  if [ "$item_mode" = "--copy" ]; then
    cp -R "${src%/}" "$dest"
  else
    ln -s "${src%/}" "$dest"
  fi
  echo "installed $(basename "$dest") -> $dest"
}

codex_home=${CODEX_HOME:-$HOME/.codex}

for target in "$HOME/.claude/skills" "$codex_home/skills"; do
  mkdir -p "$target"
  for skill in "$repo"/skills/*/; do
    [ -d "$skill" ] || continue
    name=$(basename "$skill")
    install_dir "$skill" "$target/$name"
  done
done

agy_skills="$HOME/.gemini/config/skills"
mkdir -p "$agy_skills"
for skill in "$repo"/skills/*/; do
  [ -d "$skill" ] || continue
  name=$(basename "$skill")
  install_dir "$skill" "$agy_skills/$name" "--copy"
done

if [ -d "$repo/plugins" ]; then
  agy_plugins="$HOME/.gemini/config/plugins"
  mkdir -p "$agy_plugins"
  for plugin in "$repo"/plugins/*/; do
    [ -d "$plugin" ] || continue
    pname=$(basename "$plugin")
    install_dir "$plugin" "$agy_plugins/$pname" "--copy"
  done
fi
