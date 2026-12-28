#!/bin/bash
set -euo pipefail
SRC="${1:-.}"
DEST="${2:-/var/www/santabayanian}"
APP_DIR="${APP_DIR:-/opt/santabayanian-theme}"
SCRIPT_DIR="${SCRIPT_DIR:-$APP_DIR/scripts}"
DEPLOY_DIR="${DEPLOY_DIR:-$APP_DIR/deploy}"
if [ ! -f "$SRC/scripts/build-theme.py" ] || [ ! -f "$SRC/css/theme.css" ]; then
  echo "Usage: $0 <src-dir> [webroot]"
  exit 1
fi
if [ -z "$DEST" ] || [ "$DEST" = "/" ]; then
  echo "refusing to deploy into '$DEST'"
  exit 1
fi

abs_path() {
  realpath -m "$1"
}

DEST_ABS="$(abs_path "$DEST")"
SCRIPT_ABS="$(abs_path "$SCRIPT_DIR")"
DEPLOY_ABS="$(abs_path "$DEPLOY_DIR")"

under_webroot() {
  local candidate="$1"
  case "$candidate" in
    "$DEST_ABS"|"$DEST_ABS"/*) return 0 ;;
    *) return 1 ;;
  esac
}

if under_webroot "$SCRIPT_ABS" || under_webroot "$DEPLOY_ABS"; then
  echo "refusing to install scripts or unit templates inside the public webroot ($DEST_ABS)"
  exit 1
fi

mkdir -p "$DEST" "$SCRIPT_DIR" "$DEPLOY_DIR"
mkdir -p "$DEST/css" "$DEST/js" "$DEST/images/site/mascot" "$DEST/images/blog" "$DEST/images/about"
install -m 644 "$SRC/scripts/build-theme.py" "$SCRIPT_DIR/build-theme.py"
install -m 644 "$SRC/scripts/site_content.py" "$SCRIPT_DIR/site_content.py"
install -m 644 "$SRC/css/theme.css" "$DEST/css/theme.css"
install -m 644 "$SRC/js/theme.js" "$DEST/js/theme.js"
if [ -d "$SRC/deploy/theme-builder" ]; then
  mkdir -p "$DEPLOY_DIR/theme-builder"
  cp -a "$SRC/deploy/theme-builder/." "$DEPLOY_DIR/theme-builder/"
fi
if [ -f "$SRC/js/site.js" ]; then
  install -m 644 "$SRC/js/site.js" "$DEST/js/site.js"
elif [ -f "$DEST/js/site.js" ]; then
  sed -i 's|mailto:hello@santabayanian.com|mailto:keith@santabayanian.com|' "$DEST/js/site.js"
fi
if [ -f "$SRC/robots.txt" ]; then
  install -m 644 "$SRC/robots.txt" "$DEST/robots.txt"
fi
if [ -f "$SRC/sitemap.xml" ]; then
  install -m 644 "$SRC/sitemap.xml" "$DEST/sitemap.xml"
fi
if [ -f "$SRC/pages/index.html" ]; then
  install -m 644 "$SRC/pages/index.html" "$DEST/index.html"
fi
for page in about contact videos; do
  if [ -f "$SRC/pages/$page/index.html" ]; then
    mkdir -p "$DEST/$page"
    install -m 644 "$SRC/pages/$page/index.html" "$DEST/$page/index.html"
  fi
done
# mascot.jpg was removed; published blog covers still point at it and 404.
if [ -d "$DEST/blog" ]; then
  find "$DEST/blog" -name index.html -print0 | xargs -0 -r sed -i 's|/images/site/mascot.jpg|/images/site/mascot.png|g'
fi

# Drop previously published internal files from the public docroot.
for stale in scripts deploy; do
  stale_path="$DEST/$stale"
  if [ -e "$stale_path" ] || [ -L "$stale_path" ]; then
    rm -rf -- "$stale_path"
  fi
done

if id nginx >/dev/null 2>&1; then
  chown nginx:nginx "$SCRIPT_DIR/build-theme.py" "$SCRIPT_DIR/site_content.py" "$DEST/css/theme.css" "$DEST/js/theme.js" || true
  chown nginx:nginx "$DEST/js/site.js" "$DEST/robots.txt" "$DEST/sitemap.xml" 2>/dev/null || true
  chown nginx:nginx "$DEST/index.html" "$DEST/about/index.html" "$DEST/contact/index.html" "$DEST/videos/index.html" 2>/dev/null || true
  chown -R nginx:nginx "$DEST/images/site" "$DEST/images/blog" "$DEST/images/about" "$SCRIPT_DIR" "$DEPLOY_DIR" || true
fi
echo installed into "$DEST"
echo scripts installed into "$SCRIPT_DIR"
