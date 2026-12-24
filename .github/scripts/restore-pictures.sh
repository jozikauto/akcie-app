#!/usr/bin/env bash
# Copies the offer pictures from the branch "pictures" to app/data/pictures.
# Never fails: without pictures the app still works. Run it in the project folder.
set -uo pipefail
target=app/data/pictures
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT

restore() {
  local found=0
  git ls-remote --exit-code --heads origin refs/heads/pictures > /dev/null || found=$?
  if [ "$found" -eq 2 ]; then
    echo "::notice::There is no branch 'pictures' yet."
    return 0
  fi
  [ "$found" -eq 0 ] || return 1
  git fetch --quiet --depth=1 --no-tags origin "+refs/heads/pictures:refs/remotes/origin/pictures" || return 1
  mkdir "$work/files" || return 1
  git archive --format=tar refs/remotes/origin/pictures > "$work/pictures.tar" || return 1
  tar -xf "$work/pictures.tar" -C "$work/files" || return 1
  mkdir -p "$target" || return 1
  # Only ordinary picture files, nothing else.
  find "$work/files" -maxdepth 1 -type f -name '*.webp' -exec cp -t "$target" -- {} + || return 1
  echo "Pictures restored: $(find "$target" -maxdepth 1 -type f -name '*.webp' | wc -l) files."
}

restore || echo "::warning::The pictures could not be restored. The app works without them."
exit 0
