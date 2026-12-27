#!/bin/bash
set -euo pipefail
contents="stage/Install AIO CRW.app/Contents"
mkdir -p "$contents/MacOS" "$contents/Resources"
cp release/Info.plist "$contents/"
swiftc -O release/Installer.swift -o "$contents/MacOS/Installer"
tar -C "$contents/Resources" -xzf setup.tgz
cp src/crw/target/release/crw-mcp "$contents/MacOS/"
