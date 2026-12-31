#!/bin/sh
# Offline regression tests. All target commands resolve inside the fixture directory.
set -eu
cd "$(dirname "$0")/.."
tmp=$(mktemp -d)
trap 'rm -f "$tmp"/*; rmdir "$tmp"' EXIT
export FIXTURE="$tmp"
cat > "$tmp/ssh" <<'MOCK'
#!/bin/sh
set -eu
for last do :; done
case "$last" in
    "uname -s") exit 13 ;;
    "sh -c "*)
        # Execute only the checked-in target helper with an isolated PATH.
        expected=$(cat scripts/unix.sh)
        [ "$last" = "sh -c '$expected'" ] || exit 11
        PATH=$FIXTURE /bin/sh scripts/unix.sh ;;
    *) exit 12 ;;
esac
MOCK
cat > "$tmp/tool" <<'MOCK'
#!/bin/sh
case "$0" in
    */uname) echo Linux ;;
    */hostname) echo lab ;;
    */id) echo 1001 ;;
    */sed|*/tr) exit 0 ;;
    */python3) [ -f "$FIXTURE/done" ] || exit 1; echo "Python 3.13" ;;
    */sudo) echo "$*" > "$FIXTURE/action"; : > "$FIXTURE/done" ;;
    */dnf) exit 13 ;;
esac
MOCK
for tool in uname hostname id sed tr python3 sudo dnf; do cp "$tmp/tool" "$tmp/$tool"; done
chmod +x "$tmp"/*
simulate() {
    printf '%b' "$1" | PATH="$tmp:$PATH" /bin/sh start.sh
}
simulate '2\n-x\n0\n' | grep 'Invalid host'
simulate '2\nexample.org\n22\n\nU\nuser\nwrong\n0\n' | grep 'incomplete'
simulate '2\nexample.org\n22\n\nU\nuser\nlab\n1\n\n0\n' | grep 'incomplete'
[ ! -e "$tmp/action" ]
simulate '2\nexample.org\n22\n\nU\nuser\nlab\n3\nadmin\nlab\n1\nINSTALL lab\n0\n' | grep 'READY'
[ "$(cat "$tmp/action")" = "-- dnf install python3.12" ]
PATH="$tmp" /bin/sh scripts/unix.sh local </dev/null | grep READY
printf "#!/bin/sh\nexit 1\n" > "$tmp/hostname"
printf "#!/bin/sh\ncase \$1 in -n) exit 1 ;; *) echo Linux ;; esac\n" > "$tmp/uname"
PATH="$tmp" /bin/sh scripts/unix.sh local </dev/null | grep READY
if printf '\n' | PATH="$tmp" /bin/sh scripts/unix.sh; then exit 1; fi
echo "Offline local and SSH checks passed."
