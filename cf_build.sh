#!/bin/sh
# Cloudflare Pages build: copy only the public files into dist/ (scripts, product data and notes stay out).
set -e
rm -rf dist && mkdir dist
cp -r index.html handmade plans img tt jtt links callback.html privacy.html privacy-jtt.html terms.html terms-jtt.html tele.html tele-remote.html tele.txt tiktok*.txt dist/
echo "dist ready:"; ls dist
