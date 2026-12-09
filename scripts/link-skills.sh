#!/usr/bin/env bash
set -euo pipefail

dry_run=0
for arg in "$@"; do
  case "$arg" in
    --dry-run) dry_run=1 ;;
    *)
      printf 'unknown argument: %s\n' "$arg" >&2
      exit 2
      ;;
  esac
done

root=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
src=$root/plugins/personal-skills/skills
dest=${HOME}/.agents/skills
failed=0

if [[ ! -d "$src" ]]; then
  printf 'missing skills directory: %s\n' "$src" >&2
  exit 1
fi

if [[ ! -d "$dest" ]]; then
  if ((dry_run)); then
    printf 'would create %s\n' "$dest"
  else
    mkdir -p -- "$dest"
  fi
fi

shopt -s nullglob
for skill_dir in "$src"/*/; do
  name=${skill_dir%/}
  name=${name##*/}
  target=$src/$name
  link=$dest/$name

  if [[ -L "$link" ]]; then
    current=$(readlink "$link")
    if [[ "$current" == "$target" ]]; then
      continue
    fi
    if ((dry_run)); then
      printf 'would replace %s -> %s\n' "$link" "$target"
      continue
    fi
    rm -- "$link"
    ln -s -- "$target" "$link"
  elif [[ -e "$link" ]]; then
    printf 'warning: %s exists and is not a symlink; leaving it alone\n' "$link" >&2
    failed=1
  else
    if ((dry_run)); then
      printf 'would link %s -> %s\n' "$link" "$target"
      continue
    fi
    ln -s -- "$target" "$link"
  fi
done

exit "$failed"
