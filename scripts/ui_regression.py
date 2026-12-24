# -*- coding: utf-8 -*-
import ctypes,sys,os,json,hashlib,time,argparse
from ctypes import wintypes
from pathlib import Path
from PIL import Image,ImageChops,ImageGrab
ROOT=Path(__file__).resolve().parent.parent; UID=ROOT/'ui_regression';UID.mkdir(exist_ok=True)
u=ctypes.windll.user32; k=ctypes.windll.kernel32
u.WindowFromPoint.restype=wintypes.HWND; u.WindowFromPoint.argtypes=[wintypes.POINT]
EnumProc=ctypes.WINFUNCTYPE(ctypes.c_bool,wintypes.HWND,wintypes.LPARAM)
def text(h):
 n=u.GetWindowTextLengthW(h); b=ctypes.create_unicode_buffer(n+1);u.GetWindowTextW(h,b,n+1);return b.value
def cls(h):
 b=ctypes.create_unicode_buffer(256);u.GetClassNameW(h,b,256);return b.value
def rect(h):
 r=wintypes.RECT();u.GetWindowRect(h,ctypes.byref(r));return (r.left,r.top,r.right,r.bottom)
def windows(prefix='HC超级智剪 v'):
 out=[]
 def cb(h,l):
  if u.IsWindowVisible(h) and text(h).startswith(prefix):out.append(h)
  return True
 u.EnumWindows(EnumProc(cb),0);return out
def main():
 ap=argparse.ArgumentParser();ap.add_argument('--approve',action='store_true');ap.add_argument('--bootstrap',action='store_true');ap.add_argument('--name',default='main');ap.add_argument('--prefix',default='HC超级智剪 v');ap.add_argument('--wait',type=float,default=0);a=ap.parse_args()
 nm=a.name; hs=windows(a.prefix); _deadline=time.time()+a.wait
 while not hs and time.time()<_deadline:
  time.sleep(0.15); hs=windows(a.prefix)
 if not hs: print('UI_WINDOW_NOT_FOUND');return 2
 h=hs[0]; title=text(h); m=__import__('re').search(r'v(\d+(?:\.\d+)+)',title);ver=m.group(1) if m else ''
 if not ver:
  mh=windows('HC超级智剪 v')
  if mh: mm=__import__('re').search(r'v(\d+(?:\.\d+)+)',text(mh[0])); ver=mm.group(1) if mm else ''
 if not ver: print('UI_VERSION_UNKNOWN');return 5
 L,T,R,B=rect(h); rows=[];alln=[]
 def control_kind(c):
  cl=c.lower()
  if '.button.' in cl: return 'button'
  if '.combobox.' in cl: return 'combobox'
  if '.edit.' in cl or 'richedit' in cl: return 'edit'
  if 'syslistview32' in cl: return 'list'
  if 'sysdatetimepick' in cl: return 'pick'
  if 'trackbar' in cl: return 'slider'
  return ''
 def is_under(hit,ancestor):
  hh=hit
  while hh:
   if int(hh)==int(ancestor): return True
   hh=u.GetParent(hh)
  return False
 def ecb(ch,l):
  try:
   name=text(ch);c=cls(ch); rr=rect(ch); vis=bool(u.IsWindowVisible(ch)); alln.append(name); kd=control_kind(c)
   if vis and kd and rr[2]-rr[0]>1 and rr[3]-rr[1]>1:
    rows.append({'text':name,'kind':kd,'l':rr[0],'t':rr[1],'r':rr[2],'b':rr[3],'h':int(ch),'parent':int(u.GetParent(ch)),'enabled':bool(u.IsWindowEnabled(ch))})
  except:pass
  return True
 u.EnumChildWindows(h,EnumProc(ecb),0)
 over=[];out=[];occl=[]
 for i,x in enumerate(rows):
  if x['l']<L-1 or x['t']<T-1 or x['r']>R+1 or x['b']>B+1: out.append(x['kind']+'|'+x['text'])
  for y in rows[i+1:]:
   if x.get('parent')!=y.get('parent'): continue
   ow=min(x['r'],y['r'])-max(x['l'],y['l']);oh=min(x['b'],y['b'])-max(x['t'],y['t'])
   _tol=2 if (x['kind']=='button' and y['kind']=='button') else 4
   if ow>_tol and oh>_tol: over.append([x['kind']+'|'+x['text'],y['kind']+'|'+y['text'],ow,oh])
 for x in rows:
  if not x.get('enabled',True): continue
  pts=[(int(x['l']+dx*(x['r']-x['l'])),int(x['t']+(x['b']-x['t'])/2)) for dx in (0.25,0.5,0.75)]+[(int((x['l']+x['r'])/2),int(x['t']+dy*(x['b']-x['t']))) for dy in (0.25,0.75)]
  if any((lambda hit: hit and not is_under(hit,x['h']))(u.WindowFromPoint(wintypes.POINT(*pt))) for pt in pts) and x['text'] not in occl: occl.append(x['kind']+'|'+x['text'])
 req=['登录 · 会员中心','API Key','弹窗设置'] if nm=='main' else []
 if nm=='deai': req=['保存设置','取消']
 if nm=='rewrite': req=['自动批量改写流程…','创建桌面快捷方式','保存改写结果…']
 if nm=='batch': req=['保存为自定义模式…','删除自定义模式…','添加文档…','开始自动批量改写','清空队列','关闭']
 if nm=='workflow': req=['保存为自定义模式…','选择步骤…','开始自动批量改写','关闭']
 if nm=='receipt': req=['查看步骤对照 / 改回…','复制当前正文','复制改写前','复制改写后','复制前后对照','采用「改写前」（反悔此步）','恢复为「改写后」此步成品','关闭']
 if nm=='audio': req=['试听配音','替换配音…','另存配音…','试听 BGM','试听混音','打开AI音效工作台','保存','取消','恢复默认','重混并生成新视频']
 if nm=='export': req=['抖音/快手 60fps','视频号 1080P','小红书 1080P','B站 高质量','保存','恢复默认','取消']
 if nm=='popups': req=['全部开启','全部关闭','保存','取消']
 if nm=='update': req=['↻ 刷新网盘链接','百度网盘下载','夸克网盘下载','本地升级（选择升级包 zip）','稍后再说']
 if nm=='changelog': req=['只看最新版本','清除搜索','A+','A-','复制','关闭']
 if nm=='cover': req=['自动改写标题','AI 改短','换一张画面','保存为预设','应用（本次生效）']
 if nm=='project': req=['去AI设置…','去AI味改写（可选）','加入项目队列 →','开始队列']
 if nm=='placeholder': req=[]
 missing=[x for x in req if x not in alln and x.replace('✅ ','🌐 ') not in alln]
 if nm=='rewrite' and not any('标准批量改写' in x['text'] for x in rows): missing.append('右侧快捷工作流卡片')
 img=ImageGrab.grab(bbox=(L,T,R,B)).convert('RGB');cur=UID/('current_%s.png'%nm);img.save(cur)
 btns=[x for x in rows if x['kind']=='button']; snap={'title':title,'version':ver,'capturedAt':time.strftime('%Y-%m-%d %H:%M:%S'),'rect':[L,T,R,B],'controlCount':len(rows),'buttonCount':len(btns),'controls':rows,'buttons':btns,'overlaps':over,'outside':out,'occluded':occl,'missingRequired':missing}; (UID/('last_%s_window.json'%nm)).write_text(json.dumps(snap,ensure_ascii=False,indent=2),encoding='utf-8')
 print('UI_CONTROLS name=%s version=%s total=%d buttons=%d other=%d overlaps=%d outside=%d occluded=%d missing=%d'%(nm,ver,len(rows),len(btns),len(rows)-len(btns),len(over),len(out),len(occl),len(missing)))
 if over: print('OVERLAPS',over[:5])
 if out: print('OUTSIDE',out[:5])
 if occl: print('OCCLUDED',occl[:20])
 if missing: print('MISSING',missing[:10])
 if over or out or occl or missing: return 3
 base=UID/(('%s_baseline.png'%nm) if nm!='main' else 'baseline_main.png'); approval=UID/('%s_approval_v%s.json'%(nm,ver)); changed=False
 if a.approve or (a.bootstrap and not base.exists()):
  img.save(base); approval.write_text(json.dumps({'version':ver,'approvedAt':time.strftime('%Y-%m-%d %H:%M:%S'),'approvedBy':'human-confirm-required','sha256':hashlib.sha256(base.read_bytes()).hexdigest(),'buttonCount':len(btns),'controlCount':len(rows)},ensure_ascii=False,indent=2),encoding='utf-8'); print('UI_BASELINE_APPROVED version='+ver); return 0
 if not base.exists():
  print('UI_BASELINE_MISSING require explicit --approve for new window'); return 4
 b=Image.open(base).convert('RGB')
 if b.size!=img.size: print('UI_SCREENSHOT_CHANGED size %s -> %s'%(b.size,img.size)); return 4
 g1=b.convert('L').resize((320,200));g2=img.convert('L').resize((320,200));d=ImageChops.difference(g1,g2);h=d.histogram();n=sum(h);mean=sum(i*v for i,v in enumerate(h))/max(1,n);ratio=sum(h[20:])/max(1,n)
 print('UI_SCREENSHOT_DIFF mean=%.2f changed_ratio=%.4f'%(mean,ratio))
 if mean>2.0 or ratio>0.035: print('UI_SCREENSHOT_CHANGED require manual --approve');return 4
 approval.write_text(json.dumps({'version':ver,'verifiedAt':time.strftime('%Y-%m-%d %H:%M:%S'),'approvedBy':'auto-compare-pass','sha256':hashlib.sha256(base.read_bytes()).hexdigest(),'buttonCount':len(btns),'controlCount':len(rows),'screenshotDiffMean':round(mean,3),'changedRatio':round(ratio,5)},ensure_ascii=False,indent=2),encoding='utf-8')
 print('UI_REGRESSION_OK version='+ver);return 0
if __name__=='__main__':sys.exit(main())
