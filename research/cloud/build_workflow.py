"""Render one standalone, public workflow. Include only the public key."""
from pathlib import Path
from textwrap import indent
import hashlib
import json

ROOT=Path(__file__).resolve().parents[2]
CLOUD=ROOT/"research/cloud"


def render():
    config=ROOT/"research/protocol_config.yaml"
    worker=(CLOUD/"worker.py").read_text(encoding="utf-8")
    public=(ROOT/"research/data/processed/private/cloud/public.pem").read_text().strip()
    assert public.startswith("-----BEGIN PUBLIC KEY-----") and "PRIVATE" not in public
    assert hashlib.sha256(config.read_bytes()).hexdigest() in worker
    return """name: Bluesky three-day coverage
on:
  push:
    branches: [main]
    paths: ['.github/workflows/bluesky-72h.yml']
  schedule:
    - cron: '11 * 18-20 12 *'
    - cron: '17 0,3,6 21 12 *'
  workflow_dispatch:
permissions:
  actions: read
concurrency:
  group: bluesky-72h-20261218
  cancel-in-progress: false
jobs:
  sample:
    if: github.ref == 'refs/heads/main'
    runs-on: ubuntu-24.04
    timeout-minutes: 23
    steps:
      - name: Collect due one-minute samples and encrypt in memory
        id: sample
        env:
          GH_TOKEN: ${{ github.token }}
          PUBLIC_PEM: |
"""+indent(public," "*12)+"""
        shell: bash
        run: |
          /usr/bin/python3 - <<'PY'
"""+indent(worker.strip()," "*10)+"""
          PY
      - name: Store ciphertext only
        if: always() && steps.sample.outputs.batch != ''
        uses: actions/upload-artifact@cf430e030ddbb5b0abf93d22962f4752f3646cd9
        with:
          name: ${{ steps.sample.outputs.batch }}
          path: sealed/*.bin
          if-no-files-found: error
          retention-days: 12
          compression-level: 0
      - name: Bundle the encrypted batches for a single download
        if: steps.sample.outputs.bundle != ''
        uses: actions/upload-artifact@cf430e030ddbb5b0abf93d22962f4752f3646cd9
        with:
          name: ${{ steps.sample.outputs.bundle }}
          path: bundle/*.bin
          retention-days: 12
          compression-level: 0
"""


if __name__=="__main__":
    path=ROOT/".github/workflows/bluesky-72h.yml"
    path.parent.mkdir(exist_ok=True,parents=True)
    path.write_text(render(),encoding="utf-8",newline="\n")
