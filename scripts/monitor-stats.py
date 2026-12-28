#!/usr/bin/env python3
"""Write per-service Docker stats without granting the dashboard Docker access."""
import argparse
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
DIRECTORY = ROOT / "monitoring/stats"


def docker(*args):
    return subprocess.check_output(["docker", *args], timeout=20, text=True).splitlines()


def collect(project):
    services = {}
    for line in docker("ps", "--filter", "label=com.docker.compose.project=" + project,
                       "--format", '{{.ID}} {{.Label "com.docker.compose.service"}}'):
        cid, _, service = line.partition(" ")
        if re.fullmatch(r"[a-zA-Z0-9_.-]+", service):
            services[cid] = service
    if not services:
        raise ValueError("No running containers in project " + project)
    lines = []
    for row in docker("stats", "--no-stream", "--format", "{{json .}}", *services):
        data = json.loads(row)
        cid = data["ID"][:12]
        match = re.fullmatch(r"([\d.]+)(B|KiB|MiB|GiB|TiB)", data["MemUsage"].split()[0])
        if cid not in services or not match or not data["CPUPerc"].endswith("%"):
            continue
        cpu = float(data["CPUPerc"][:-1])
        memory = float(match[1]) * 1024 ** ["B","KiB","MiB","GiB","TiB"].index(match[2])
        labels = f'container="{services[cid]}",pod="crw-{cid}"'
        lines.append(f'crw_container_cpu_percent{{{labels}}} {cpu}')
        lines.append(f'container_memory_working_set_bytes{{{labels}}} {memory:.0f}')
    DIRECTORY.mkdir(exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", dir=DIRECTORY, delete=False) as f:
        f.write("\n".join(lines)+"\n")
    tmp = Path(f.name)
    tmp.chmod(0o644)
    tmp.replace(DIRECTORY / "containers.prom")
    return len(lines) // 2


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", required=True)
    parser.add_argument("--once", action="store_true")
    args = parser.parse_args()
    while True:
        try:
            count = collect(args.project)
            if args.once:
                print(f"Recorded {count} containers")
                sys.exit(0 if count else 1)
        except (ValueError, OSError, subprocess.SubprocessError) as exc:
            if args.once:
                raise
            print(exc, file=sys.stderr)
        time.sleep(15)
