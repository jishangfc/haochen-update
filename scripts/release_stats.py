# -*- coding: utf-8 -*-
"""Read GitHub Releases download counters (public API) and write a compact JSON snapshot."""
import argparse,json,os,sys,time,urllib.request
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent

def main():
    ap=argparse.ArgumentParser(); ap.add_argument('--repo',default=os.environ.get('HC_GITHUB_REPO','jishangfc/haochen-update')); ap.add_argument('--out',default=''); a=ap.parse_args()
    h={'User-Agent':'HC-Release-Stats/1','Accept':'application/vnd.github+json'}
    if os.environ.get('GITHUB_TOKEN'): h['Authorization']='Bearer '+os.environ['GITHUB_TOKEN']
    req=urllib.request.Request('https://api.github.com/repos/%s/releases?per_page=100'%a.repo,headers=h)
    with urllib.request.urlopen(req,timeout=20) as x: rows=json.load(x)
    rel=[]; total=0
    for r in rows:
        assets=[{'name':a0.get('name',''),'size':a0.get('size',0),'downloads':a0.get('download_count',0),'updated_at':a0.get('updated_at','')} for a0 in r.get('assets') or []]
        n=sum(x0['downloads'] for x0 in assets); total+=n
        rel.append({'tag':r.get('tag_name',''),'name':r.get('name',''),'published_at':r.get('published_at'),'draft':bool(r.get('draft')),'prerelease':bool(r.get('prerelease')),'asset_downloads':assets,'downloads':n})
    out={'source':'GitHub Releases API（公开下载次数，含重复/机器人，不等于独立用户数）','repo':a.repo,'fetched_at':time.strftime('%Y-%m-%d %H:%M:%S'),'total_downloads':total,'releases':rel}
    s=json.dumps(out,ensure_ascii=False,indent=2); print(s[:4000]);
    if a.out:
        p=Path(a.out); p.parent.mkdir(parents=True,exist_ok=True); p.write_text(s,encoding='utf-8')
    return 0
if __name__=='__main__': sys.exit(main())
