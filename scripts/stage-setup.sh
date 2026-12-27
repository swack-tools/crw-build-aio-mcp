#!/bin/bash
set -euo pipefail
mkdir setup
cp release/setup/setup.cjs setup
cp -R bundle/payload setup
CRW_PLUGIN_SKILLS=bundle/payload/skills python3 scripts/plugin.py "$VERSION" generated
mv generated/* setup/plugin
COPYFILE_DISABLE=1 tar -czf setup.tgz setup
