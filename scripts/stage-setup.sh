#!/bin/bash
set -euo pipefail
mkdir setup
cp release/setup/setup.cjs setup
cp -R bundle/payload setup
python3 scripts/plugin.py "$VERSION" generated
mv generated/* setup/plugin
COPYFILE_DISABLE=1 tar -czf setup.tgz setup
