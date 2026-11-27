#!/bin/sh
# Builds the Swift helper binaries into engines/bin (needs Xcode command line tools; macOS 26 for stt_apple).
set -e
cd "$(dirname "$0")"; mkdir -p bin
for n in ocr_vision stt_apple; do
  t=$(mktemp -d); cp swift/$n.swift $t/main.swift
  xcrun swiftc -O $t/main.swift -o bin/$n; rm -rf $t
done
