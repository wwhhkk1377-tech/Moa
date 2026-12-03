#!/bin/bash
# 시세를 받아 quotes 브랜치에 올려요.
set -e
python collector/quotes.py
rm -rf /tmp/q && mkdir -p /tmp/q && cp quotes.json /tmp/q/ && cd /tmp/q
git init -q -b quotes
git config user.name "github-actions[bot]"; git config user.email "41898499+github-actions[bot]@users.noreply.github.com"
git add quotes.json && git commit -qm "시세 $(date -u +%H:%M)"
git push -qf "$PUSH_URL" quotes
