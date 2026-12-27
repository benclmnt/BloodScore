#!/bin/sh
# SPDX-License-Identifier: MIT
set -eu
here=$(CDPATH='' cd "$(dirname "$0")" && pwd)
for folder in "$HOME/.agents/skills" "$HOME/.claude/skills"; do
    mkdir -p "$folder"
    for name in bloodscore bloodscore-transcribe; do
        path="$folder/$name"
        if [ -L "$path" ] && [ "$(readlink "$path")" = "$here/$name" ]; then continue; fi
        if [ -e "$path" ] || [ -L "$path" ]; then
            echo "Keeping existing $path. Choose where to move it before installing." >&2
            exit 1
        fi
        ln -s "$here/$name" "$path"
    done
done
