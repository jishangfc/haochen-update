# -*- coding: utf-8 -*-
"""Gray release: upload only to self-hosted private-ish gray path. Does NOT touch public version.json or GitHub/Gitee/jsDelivr."""
import sys,os,json,hashlib,subprocess,tempfile,time,urllib.request,urllib.parse
from pathlib import Path
HERE=Path(__file__).resolve().parent; OPS=HERE.parent
sys.path.insert(0,str(OPS)); import publish_all as P
SSH=r'C:\Windows\System32\OpenSSH\ssh.exe'; SCP=r'C:\Windows\System32\OpenSSH\scp.exe'
def run(a):
 r=subprocess.run(a,capture_output=True,text=True,encoding='utf-8',errors='replace',timeout=120)
 if r.returncode!=0: raise RuntimeError((r.stderr or r.stdout)[-500:])
 return r
def gray_record_path(): return OPS/'docs'/'status'/'gray.json'
def main():
 ver=sys.argv[1].strip() if len(sys.argv)>1 and not sys.argv[1].startswith('--') else (OPS/'version.txt').read_text(encoding='utf-8-sig').strip()
 z=P.OUT/('haochen_v%s.zip'%ver); m=P.OUT/'update_manifest.json'
 if not z.is_file(): raise RuntimeError('找不到灰度ZIP '+str(z))
 if '--mark-verified' in sys.argv:
  gp=gray_record_path(); rec=json.loads(gp.read_text(encoding='utf-8-sig'))
  zipsha=hashlib.sha256(z.read_bytes()).hexdigest()
  if str(rec.get('version'))!=ver or rec.get('sha256')!=zipsha: raise RuntimeError('灰度记录不是当前版本或ZIP哈希不符，拒绝verified')
  if rec.get('status') not in ('staged','verified','promoted'): raise RuntimeError('灰度记录状态不是staged/verified/promoted：'+str(rec.get('status')))
  inst=(P.APP/'version.txt').read_text(encoding='utf-8-sig').strip()
  if inst!=ver: raise RuntimeError('测试机当前安装版本不是%s（实际%s），不能标记灰度通过'%(ver,inst))
  pend=Path(os.environ['APPDATA'])/'HCEditing'/'pending_update.json'
  if pend.exists(): raise RuntimeError('测试机仍有pending_update.json（首次启动尚未确认），不能标记灰度通过')
  blog=P.APP/'workbench_boot.log'; btxt=blog.read_text(encoding='utf-8',errors='ignore') if blog.exists() else ''
  if ('新版首次启动UI自检通过 v'+ver) not in btxt: raise RuntimeError('workbench_boot.log没有%s的首次启动UI自检通过记录，拒绝verified'%ver)
  import zipfile
  with zipfile.ZipFile(z) as zz:
   if hashlib.sha256(zz.read('workbench.vault')).hexdigest()!=hashlib.sha256((P.APP/'workbench.vault').read_bytes()).hexdigest(): raise RuntimeError('测试机workbench.vault与灰度ZIP不一致，拒绝verified')
  # P0 hard gate: every installed release file must byte-match the ZIP, plus version/UI-selfcheck/pending state.
  gate=subprocess.run([sys.executable,'-X','utf8',str(HERE/'verify_installed_release.py'),'--zip',str(z),'--root',str(P.APP),'--version',ver,'--bootlog',str(blog),'--pending',str(pend)],capture_output=True,text=True,encoding='utf-8',errors='replace',timeout=300)
  print(gate.stdout.strip())
  if gate.returncode!=0: raise RuntimeError('安装后逐文件硬门禁失败，拒绝verified；详见上方errors')
  if rec.get('status')!='promoted': rec['status']='verified'
  rec['verifiedAt']=time.strftime('%Y-%m-%d %H:%M:%S'); rec['lastHardGateAt']=rec['verifiedAt']; gp.write_text(json.dumps(rec,ensure_ascii=False,indent=2),encoding='utf-8'); print('GRAY_VERIFIED version='+ver+' status='+str(rec.get('status'))); return
 pf=subprocess.run([sys.executable,'-X','utf8',str(HERE/'release_preflight.py'),ver],capture_output=True,text=True,encoding='utf-8',errors='replace',timeout=600)
 print(pf.stdout.strip()); 
 if pf.returncode!=0: raise RuntimeError('灰度包未通过preflight，已拒绝上传')
 val=json.loads((OPS/'version.json').read_text(encoding='utf-8-sig')); val['version']=ver; val['url']='https://hczhijian.cn/updates/gray/haochen_v%s.zip'%ver; val['sha256']=hashlib.sha256(z.read_bytes()).hexdigest(); val['gray']=True
 td=Path(tempfile.mkdtemp(prefix='hc_gray_')); vp=td/'version.json'; vp.write_text(json.dumps(val,ensure_ascii=False,indent=4),encoding='utf-8')
 base='root@%s:/var/www/hc-official/updates/gray/'%P.SSH_HOST
 run([SSH,'-i',P.SSH_KEY,'-o','BatchMode=yes','-o','ConnectTimeout=10','root@'+P.SSH_HOST,'mkdir -p /var/www/hc-official/updates/gray'])
 for f,n in [(z,'haochen_v%s.zip'%ver),(m,'update_manifest.json'),(vp,'version.json')]:
  r=subprocess.run([SCP,'-i',P.SSH_KEY,'-o','BatchMode=yes','-o','ConnectTimeout=15',str(f),base+n],capture_output=True,text=True,encoding='utf-8',errors='replace',timeout=180)
  if r.returncode!=0: raise RuntimeError('灰度上传失败 '+n+' '+ (r.stderr or r.stdout)[-200:])
 url='https://hczhijian.cn/updates/gray/version.json?t=%d'%int(time.time()); got=json.loads(urllib.request.urlopen(url,timeout=30).read()); assert str(got.get('version'))==ver and got.get('sha256')==val['sha256'], 'gray version verify failed'
 rec={'version':ver,'sha256':val['sha256'],'url':'https://hczhijian.cn/updates/gray/version.json','zip_url':val['url'],'stagedAt':time.strftime('%Y-%m-%d %H:%M:%S'),'status':'staged','publicUntouched':True}
 (OPS/'docs'/'status'/'gray.json').parent.mkdir(parents=True,exist_ok=True); (OPS/'docs'/'status'/'gray.json').write_text(json.dumps(rec,ensure_ascii=False,indent=2),encoding='utf-8')
 # optional local test-machine channel: prepend gray URL to installed update_url for the designated test machine.
 if '--use-on-test-machine' in sys.argv:
  uf=P.APP/'update_url.txt'; lines=[x.strip() for x in uf.read_text(encoding='utf-8-sig').splitlines() if x.strip() and 'hc-official/updates/gray' not in x]
  uf.write_text('https://hczhijian.cn/updates/gray/version.json\n'+'\n'.join(lines)+'\n',encoding='utf-8'); print('test machine update_url gray channel enabled')
 print('GRAY_STAGED version=%s sha=%s public channels untouched'%(ver,val['sha256']))
if __name__=='__main__': main()
