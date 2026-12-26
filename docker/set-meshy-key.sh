#!/bin/sh
set -eu
umask 077

file=$(mktemp /run/sloy/meshy-key.XXXXXX)
trap 'rm -f -- "$file"' EXIT
head -c 4097 > "$file"
size=$(wc -c < "$file")
if [ "$size" -lt 1 ] || [ "$size" -gt 4096 ]; then
    exit 1
fi
mv -f -- "$file" /run/sloy/meshy-key
