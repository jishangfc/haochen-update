# -*- coding: utf-8 -*-
"""P0 hard gate: verify every published release file is installed byte-for-byte, plus first-start evidence."""
import argparse, hashlib, json, os, re, sys, zipfile
from pathlib import Path

def sha(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        while True:
            b = f.read(1024 * 1024)
            if not b:
                break
            h.update(b)
    return h.hexdigest()

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--zip', required=True)
    ap.add_argument('--root', required=True)
    ap.add_argument('--version', required=True)
    ap.add_argument('--bootlog', default='')
    ap.add_argument('--pending', default='')
    ap.add_argument('--json-out', default='')
    a = ap.parse_args()
    root = Path(a.root)
    errors = []
    checked = 0
    with zipfile.ZipFile(a.zip) as z:
        entries = [i for i in z.infolist() if not i.is_dir()]
        for i in entries:
            rel = i.filename.replace('\\', '/')
            if rel.startswith('/') or '..' in Path(rel).parts or ':' in rel:
                errors.append('unsafe entry: ' + rel)
                continue
            p = root / Path(*rel.split('/'))
            if not p.is_file():
                errors.append('missing: ' + rel)
                continue
            if p.stat().st_size != i.file_size:
                errors.append('size mismatch: ' + rel)
                continue
            h = hashlib.sha256()
            with z.open(i) as src:
                while True:
                    b = src.read(1024 * 1024)
                    if not b:
                        break
                    h.update(b)
            want = h.hexdigest()
            got = sha(p)
            if got != want:
                errors.append('sha256 mismatch: ' + rel)
                continue
            checked += 1
        manifest = json.loads(z.read('update_manifest.json').decode('utf-8-sig'))
        payload = manifest.get('payload') or {}
        manifest_version = str(payload.get('version') or '')
        if manifest_version != a.version:
            errors.append('zip manifest version mismatch: %r != %s' % (manifest_version, a.version))
        expected_files = len((payload.get('files') or {}))
        if expected_files + 1 != len(entries):
            errors.append('manifest file count mismatch: %d+1 != %d zip entries' % (expected_files, len(entries)))
    vf = root / 'version.txt'
    installed_version = vf.read_text(encoding='utf-8-sig').strip() if vf.is_file() else ''
    if installed_version != a.version:
        errors.append('installed version mismatch: %r != %s' % (installed_version, a.version))
    pending = bool(a.pending and Path(a.pending).is_file())
    if pending:
        errors.append('pending_update.json still exists')
    ui_ok = None
    if a.bootlog:
        bp = Path(a.bootlog)
        text = bp.read_text(encoding='utf-8', errors='ignore') if bp.is_file() else ''
        marker = '新版首次启动UI自检通过 v' + a.version
        ui_ok = marker in text
        if not ui_ok:
            errors.append('first-start UI self-check marker missing: ' + marker)
    report = {'ok': not errors, 'version': a.version, 'zip_entries': len(entries),
              'manifest_files': expected_files, 'checked_files': checked,
              'installed_version': installed_version, 'pending_exists': pending,
              'ui_selfcheck_marker': ui_ok, 'errors': errors[:50], 'error_count': len(errors)}
    out = json.dumps(report, ensure_ascii=False, indent=2)
    print(out)
    if a.json_out:
        Path(a.json_out).write_text(out + '\n', encoding='utf-8')
    return 0 if report['ok'] else 1

if __name__ == '__main__':
    sys.exit(main())
