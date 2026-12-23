# -*- coding: utf-8 -*-
"""HC update channel heartbeat: HTTP + JSON + version freshness. Read-only.
Exit 0 only when every configured channel serves a version >= expected.
"""
import argparse,json,os,sys,time,urllib.request
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent

def label(u):
    if 'gitee.com' in u: return 'gitee'
    if 'githubusercontent.com' in u or 'github.com' in u: return 'github'
    if 'jsdelivr.net' in u: return 'jsdelivr'
    return 'server'

def vt(v):
    try: return tuple(int(x) for x in str(v).split('.')[:4])
    except Exception: return (0,)

def check(url,expected):
    t0=time.time(); r={'channel':label(url),'url':url,'checked_at':time.strftime('%Y-%m-%d %H:%M:%S'),'ok':False}
    try:
        sep='&' if '?' in url else '?'
        req=urllib.request.Request(url+sep+'_hc_hb=%d'%int(time.time()),headers={'Cache-Control':'no-cache, no-store, max-age=0','Pragma':'no-cache','User-Agent':'HC-Update-Heartbeat/1'})
        with urllib.request.urlopen(req,timeout=12) as x:
            b=x.read(1024*1024); r['http']=x.status
        d=json.loads(b.decode('utf-8-sig')); ver=str(d.get('version') or d.get('new') or '')
        r['version']=ver; r['sha256']=str(d.get('sha256') or ''); r['download_url']=str(d.get('url') or '')
        r['ok']=bool(ver); r['fresh']=bool(ver) and vt(ver)>=vt(expected)
        if r['ok'] and not r['fresh']: r['reason']='通道在线但版本较旧，尚未发布 '+expected
        elif not r['ok']: r['reason']='JSON缺少version/new'
    except Exception as e:
        r['reason']=str(e)[:180]
    r['elapsed_ms']=int((time.time()-t0)*1000)
    return r

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--expected',default=(ROOT/'version.txt').read_text(encoding='utf-8-sig').strip() if (ROOT/'version.txt').exists() else '')
    ap.add_argument('--urls',default=str(ROOT/'update_url.txt'))
    ap.add_argument('--out',default='')
    a=ap.parse_args()
    urls=[x.strip() for x in Path(a.urls).read_text(encoding='utf-8-sig').splitlines() if x.strip() and not x.strip().startswith('#')]
    # jsDelivr @main 会被长缓存/节流；自动解析 GitHub main 最新提交号，用不可变地址检测。
    try:
        _gh=json.loads(urllib.request.urlopen(urllib.request.Request('https://api.github.com/repos/jishangfc/haochen-update/commits/main',headers={'User-Agent':'HC-Update-Heartbeat/1'}),timeout=12).read()); _sha=str(_gh.get('sha') or '')
        if _sha:
            urls=[(u.replace('@main/version.json','@'+_sha+'/version.json') if 'cdn.jsdelivr.net/gh/jishangfc/haochen-update@main/version.json' in u else u) for u in urls]
    except Exception: pass
    rows=[check(u,a.expected) for u in urls]
    rep={'expected':a.expected,'checked_at':time.strftime('%Y-%m-%d %H:%M:%S'),'channels':rows,'all_fresh':bool(rows) and all(x.get('fresh') for x in rows)}
    s=json.dumps(rep,ensure_ascii=False,indent=2); print(s)
    if a.out:
        p=Path(a.out); p.parent.mkdir(parents=True,exist_ok=True); p.write_text(s,encoding='utf-8')
    return 0 if rep['all_fresh'] else 1

if __name__=='__main__': sys.exit(main())
