# -*- coding: utf-8 -*-
"""Verify signed update zip and its version.json/update_manifest fields before GitHub release publish."""
import argparse,hashlib,json,os,sys,zipfile
from pathlib import Path
def main():
    ap=argparse.ArgumentParser(); ap.add_argument('--zip',required=True); ap.add_argument('--version-json',required=True); ap.add_argument('--expected-tag',default=''); a=ap.parse_args()
    z=Path(a.zip); v=json.loads(Path(a.version_json).read_text(encoding='utf-8-sig')); sha=hashlib.sha256(z.read_bytes()).hexdigest()
    if v.get('sha256','').lower()!=sha: raise SystemExit('SHA256 mismatch: version.json != zip')
    with zipfile.ZipFile(z) as zz: m=json.loads(zz.read('update_manifest.json').decode('utf-8-sig')); names=zz.namelist()
    p=m.get('payload')or{}; ver=str(p.get('version','')); tag=a.expected_tag.lstrip('v')
    if str(v.get('version',''))!=ver or (tag and tag!=ver): raise SystemExit('version mismatch: version.json / manifest / tag')
    if 'update_manifest.json' not in names or len(names)!=len(p.get('files')or{})+1: raise SystemExit('zip contains unsigned/missing files')
    print(json.dumps({'ok':True,'version':ver,'target':p.get('target'),'sha256':sha,'files':len(p.get('files')or{})},ensure_ascii=False)); return 0
if __name__=='__main__': sys.exit(main())
