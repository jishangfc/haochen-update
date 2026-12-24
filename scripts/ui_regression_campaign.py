# -*- coding: utf-8 -*-
"""Unattended UI regression campaign for HC v65+. Uses the same real HWND enumeration as ui_regression.py. Requires clean desktop/test machine."""
import ctypes,time,subprocess,sys
from ctypes import wintypes
from pathlib import Path
HERE=Path(__file__).resolve().parent; ROOT=HERE.parent; RG=HERE/'ui_regression.py'
u=ctypes.windll.user32
EnumProc=ctypes.WINFUNCTYPE(ctypes.c_bool,wintypes.HWND,wintypes.LPARAM)
def tx(h):
 n=u.GetWindowTextLengthW(h);b=ctypes.create_unicode_buffer(n+1);u.GetWindowTextW(h,b,n+1);return b.value
def cls(h):
 b=ctypes.create_unicode_buffer(256);u.GetClassNameW(h,b,256);return b.value
def rect(h):
 r=wintypes.RECT();u.GetWindowRect(h,ctypes.byref(r));return r.left,r.top,r.right,r.bottom
def tops(prefix):
 out=[]
 @EnumProc
 def cb(h,l):
  if u.IsWindowVisible(h) and tx(h).startswith(prefix):out.append(int(h))
  return True
 u.EnumWindows(cb,0);return out
def waitwin(prefix,timeout=30):
 end=time.time()+timeout
 while time.time()<end:
  a=tops(prefix)
  if a:return a[0]
  time.sleep(.2)
 raise RuntimeError('窗口未出现: '+prefix)
def find_button(root,exact=None,prefix=None):
 out=[]
 @EnumProc
 def cb(h,l):
  try:
   if u.IsWindowVisible(h) and '.button.' in cls(h).lower() and u.IsWindowEnabled(h):
    nm=tx(h)
    if (exact is not None and nm==exact) or (prefix is not None and nm.startswith(prefix)):out.append(int(h))
  except:pass
  return True
 u.EnumChildWindows(root,cb,0);return out[0] if out else None
def post_button(root,exact=None,prefix=None):
 h=find_button(root,exact,prefix)
 if not h: raise RuntimeError('按钮找不到: '+(exact or prefix or ''))
 u.PostMessageW(h,0x00F5,0,0);time.sleep(.35)
def click(x,y,right=False):
 u.SetCursorPos(int(x),int(y));time.sleep(.12)
 d,up=(8,16) if right else (2,4)
 u.mouse_event(d,0,0,0,0);time.sleep(.06);u.mouse_event(up,0,0,0,0);time.sleep(.25)
def key(vk):
 u.keybd_event(vk,0,0,0);time.sleep(.06);u.keybd_event(vk,0,2,0);time.sleep(.08)
def topmost(h,on=True):u.SetWindowPos(h,-1 if on else -2,0,0,0,0,0x0001|0x0002)
def rg(name,prefix,extra=None):
 a=[sys.executable,'-X','utf8',str(RG),'--name',name,'--prefix',prefix]+(extra or [])
 print('\n>>> UI check '+name,flush=True);r=subprocess.run(a,timeout=90);print('>>> %s rc=%d'%(name,r.returncode),flush=True);return r.returncode
def main():
 fails=[]; hce=Path(r'G:\Hao Chen Editing 发布包\HCEditing\HCEditing.exe'); rewrite=Path(r'G:\Hao Chen Editing 发布包\HCEditing\工具\AI原创改写.ps1')
 def check(name,pfx,extra=None):
  rc=rg(name,pfx,extra)
  if rc!=0:fails.append(name+' rc='+str(rc))
 # assume caller starts or we start workbench if missing
 hs=tops('HC超级智剪 v')
 if not hs:subprocess.Popen([str(hce)]);time.sleep(5)
 h=waitwin('HC超级智剪 v'); topmost(h);time.sleep(.8)
 check('main','HC超级智剪 v')
 # real mouse click project tab; main window at fixed layout
 L,T,R,B=rect(h);click(L+135,T+51);time.sleep(.8)
 check('project','HC超级智剪 v')
 post_button(h,exact='去AI设置…');d=waitwin('项目制去AI味设置',8);check('deai','项目制去AI味设置');post_button(d,exact='取消');time.sleep(.7)
 click(L+60,T+51);time.sleep(.8)
 post_button(h,exact='封面设置…');d=waitwin('封面工坊',8);check('cover','封面工坊');post_button(d,exact='关闭');time.sleep(.8)
 for btn,pref,nm in [('音频设置…','音频设置（配音','audio'),('导出设置','视频导出设置','export'),('弹窗设置','弹窗与提示设置','popups'),('升级日志','升级日志','changelog')]:
  post_button(h,exact=btn);d=waitwin(pref,8);check(nm,pref);post_button(d,exact='取消' if nm in ('audio','export','popups') else '关闭');time.sleep(.7)
 # short-lived update dialog: start waiter before clicking
 ubtn=find_button(h,exact='更新提示') or find_button(h,exact='有新版'); pw=subprocess.Popen([sys.executable,'-X','utf8',str(RG),'--name','update','--prefix','软件更新','--wait','15']);time.sleep(.2)
 if ubtn:u.PostMessageW(ubtn,0x00F5,0,0)
 rc=pw.wait(timeout=40);print('>>> update rc='+str(rc),flush=True)
 if rc!=0:fails.append('update rc='+str(rc))
 topmost(h,False);u.ShowWindow(h,6) # minimize workbench
 # start independent rewrite only if absent
 if not tops('HC爆文改写'):
  subprocess.Popen(['C:\\Windows\\System32\\WindowsPowerShell\\v1.0\\powershell.exe','-NoProfile','-STA','-ExecutionPolicy','Bypass','-WindowStyle','Hidden','-File',str(rewrite)],creationflags=0x08000000)
 r=waitwin('HC爆文改写',20);topmost(r);time.sleep(.7)
 check('rewrite','HC爆文改写')
 post_button(r,exact='自动批量改写流程…');b=waitwin('HC爆文改写 · 批量与智能配图',10);check('batch','HC爆文改写 · 批量与智能配图')
 post_button(b,exact='关闭');time.sleep(1)
 card=find_button(r,prefix='◆ 公众号')
 if not card: print('找不custom workflow card');fails.append('workflow-card')
 else:u.PostMessageW(card,0x00F5,0,0);time.sleep(6);w=waitwin('HC爆文改写 · 快捷工作流：公众号',15);check('workflow','HC爆文改写 · 快捷工作流：公众号')
 # receipt via batch right-click menu + keyboard (Home then Down*4 Enter)
 post_button(r,exact='自动批量改写流程…');b=waitwin('HC爆文改写 · 批量与智能配图',10);L2,T2,R2,B2=rect(b);click(L2+300,T2+373,True);time.sleep(.5);key(0x24)
 for _ in range(4):key(0x28)
 key(0x0D);time.sleep(1.5);rcpt=tops('改写流程回执')
 if not rcpt:fails.append('receipt-not-open')
 else:check('receipt','改写流程回执')
 topmost(r,False)
 print('\nCAMPAIGN_'+('OK' if not fails else 'FAIL')+' checks='+(str(13-len(fails))+'/13')+' fails='+','.join(fails))
 return 0 if not fails else 1
if __name__=='__main__':sys.exit(main())
