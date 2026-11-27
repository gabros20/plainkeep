#!/bin/sh
# Search the unified log (File Provider subsystem) for provider jobs on the t2b folder names only.
# usage: t2b_log.sh "<start time>"   — prints counts per name and job kind; never prints other items.
/usr/bin/log show --start "$1" --style compact --predicate 'subsystem BEGINSWITH "com.apple.FileProvider"' 2>/dev/null \
 | grep -E 'n:"(m[0-9]|o[0-9]|s[0-9]\.nosync)/?"' \
 | grep -oE '(done executing <[A-Za-z0-9]+ [^ ]+ +[a-z-]+|persist job: <[A-Za-z0-9]+ [^ ]+ +[a-z-]+).*n:"(m[0-9]|o[0-9]|s[0-9]\.nosync)/?"' \
 | sed -E 's/^(done executing|persist job): <[A-Za-z0-9]+ ([^ ]+) +([a-z-]+).*n:"([^"]*)".*/\3 \2 \4/' | sort | uniq -c
