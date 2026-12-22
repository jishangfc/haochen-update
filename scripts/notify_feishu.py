# -*- coding: utf-8 -*-
"""Send release/health notification to a Feishu custom bot. Secret comes only from env, never a file in repo."""
import argparse,json,os,sys,urllib.request
def main():
    ap=argparse.ArgumentParser(); ap.add_argument('--title',default='HC 发布通知'); ap.add_argument('--text',required=True); ap.add_argument('--webhook',default=''); a=ap.parse_args()
    url=a.webhook or os.environ.get('HC_FEISHU_WEBHOOK','')
    payload={'msg_type':'text','content':{'text':a.title+'\n'+a.text}}
    if not url:
        print(json.dumps({'sent':False,'skipped':True,'reason':'未设置 HC_FEISHU_WEBHOOK'},ensure_ascii=False)); return 0
    req=urllib.request.Request(url,data=json.dumps(payload,ensure_ascii=False).encode('utf-8'),headers={'Content-Type':'application/json'},method='POST')
    with urllib.request.urlopen(req,timeout=12) as x: r=json.loads(x.read().decode('utf-8') or '{}')
    print(json.dumps({'sent':True,'feishu_code':r.get('code',r.get('StatusCode',0))},ensure_ascii=False)); return 0
if __name__=='__main__': sys.exit(main())
