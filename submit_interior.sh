#!/usr/bin/env bash
# Send an interior: tries it, commits its file, and its script in examples/, on a branch of its own and opens a pull request with GitHub's gh.
# usage: submit_interior.sh ID        Needs what try_interior.sh needs, and gh, logged in
set -euo pipefail
[ $# = 1 ] || { sed -n 2,3p "$0"; exit 2; }
id=$1
cd "$(dirname "$0")"
file=interiors/$id.json branch=interior/$id
[ -f "$file" ] || { echo "there is no $file"; exit 2; }
if grep -qE '"(YOUR NAME|SAY WHAT IT IS)"' "$file"; then echo "fill in the author and the description first"; exit 1; fi
git diff --cached --quiet || { echo "other changes are staged: commit or unstage them first"; exit 1; }

body=$(mktemp)
trap 'rm -f "$body"' EXIT
{
	python3 -c 'import json, sys; i = json.load(open(sys.argv[1])); print(i["description"], "\n\nTested in the game by:", i.get("tested", "nobody yet"))' "$file"
	printf '\n```\n'
	./try_interior.sh "$id" | grep -v '^pictures: '       # that line names a folder of whoever sends it
	printf '```\n'
} | tee "$body"

base=$(git branch --show-current)
git switch --quiet -C "$branch"
trap 'rm -f "$body"; git switch --quiet "$base"' EXIT
git add "$file"
[ ! -f "examples/$id.py" ] || git add "examples/$id.py"
git diff --cached --quiet || git commit --quiet -m "Add the interior $id"
remote=origin
if [ "$(gh repo view --json viewerPermission --jq .viewerPermission)" = READ ]; then
	git remote get-url fork > /dev/null 2>&1 || gh repo fork --remote --remote-name fork
	remote=fork
fi
git push --quiet --force-with-lease -u "$remote" "$branch"
owner=$(git remote get-url "$remote" | sed -E 's#^.*[:/]([^/]+)/[^/]+$#\1#')
gh pr create --title "Interior: $id" --body-file "$body" --head "$owner:$branch"
