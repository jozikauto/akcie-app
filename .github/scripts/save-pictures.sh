#!/usr/bin/env bash
# Replaces the branch "pictures" with ONE new commit that holds the files of app/data/pictures.
# The branch has no history, so old pictures do not make the repository bigger.
# Force push is used only for this branch, never for main. Run it in the project folder.
set -euo pipefail
source=app/data/pictures

count=$(find "$source" -maxdepth 1 -type f -name '*.webp' 2> /dev/null | wc -l || true)
if [ "$count" -eq 0 ]; then
  echo "::notice::There are no pictures. The branch stays as it is."
  exit 0
fi

# A separate index: the files and commits of main are not touched.
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
repository=$(git rev-parse --absolute-git-dir)
export GIT_INDEX_FILE="$work/index"
(cd "$source" && git --git-dir="$repository" --work-tree=. -c core.autocrlf=false -c core.safecrlf=false add --force -- '*.webp')
tree=$(git write-tree)

if git fetch --quiet --depth=1 --no-tags origin "+refs/heads/pictures:refs/remotes/origin/pictures" 2> /dev/null \
    && [ "$(git rev-parse 'refs/remotes/origin/pictures^{tree}')" = "$tree" ]; then
  echo "The pictures did not change."
  exit 0
fi

export GIT_AUTHOR_NAME="github-actions[bot]" GIT_COMMITTER_NAME="github-actions[bot]"
export GIT_AUTHOR_EMAIL="41898282+github-actions[bot]@users.noreply.github.com"
export GIT_COMMITTER_EMAIL="$GIT_AUTHOR_EMAIL"
commit=$(git commit-tree "$tree" -m "Offer pictures $(date -u +'%F %H:%M') UTC")
for attempt in 1 2 3; do
  if git push --quiet origin "+$commit:refs/heads/pictures"; then
    echo "Saved $count picture files."
    exit 0
  fi
  sleep $((attempt * 2))
done
echo "::error::The pictures could not be saved."
exit 1
