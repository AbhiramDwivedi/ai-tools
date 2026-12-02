#!/usr/bin/env sh
# Link every skill in ./skills into Claude Code, Codex, and Antigravity,
# and every plugin in ./plugins into Antigravity (plus plugin skills for Claude Code and Codex).
# Usage: ./install.sh            (symlink; edits in this repo go live)
#        ./install.sh --copy     (copy instead)
set -eu
repo=$(cd "$(dirname "$0")" && pwd)
mode=${1:-link}

install_dir() {
  src=$1
  dest=$2
  rm -rf "${dest:?}"
  if [ "$mode" = "--copy" ]; then
    cp -R "$src" "$dest"
  else
    ln -s "${src%/}" "$dest"
  fi
  echo "installed $(basename "$dest") -> $dest"
}

codex_home=${CODEX_HOME:-$HOME/.codex}

for target in "$HOME/.claude/skills" "$codex_home/skills" "$HOME/.gemini/config/skills"; do
  mkdir -p "$target"
  for skill in "$repo"/skills/*/; do
    [ -d "$skill" ] || continue
    name=$(basename "$skill")
    install_dir "$skill" "$target/$name"
  done
done

if [ -d "$repo/plugins" ]; then
  agy_plugins="$HOME/.gemini/config/plugins"
  mkdir -p "$agy_plugins"
  for plugin in "$repo"/plugins/*/; do
    [ -d "$plugin" ] || continue
    pname=$(basename "$plugin")
    install_dir "$plugin" "$agy_plugins/$pname"
    if [ -d "${plugin}skills" ]; then
      for target in "$HOME/.claude/skills" "$codex_home/skills"; do
        mkdir -p "$target"
        for pskill in "${plugin}"skills/*/; do
          [ -d "$pskill" ] || continue
          sname=$(basename "$pskill")
          install_dir "$pskill" "$target/$sname"
        done
      done
    fi
  done
fi
