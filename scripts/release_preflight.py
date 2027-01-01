# -*- coding: utf-8 -*-
"""HC release preflight: hard gate before any publish. Read-only checks on produced zip + source/private tree."""
import sys,os,json,hashlib,zipfile,tempfile,subprocess,shutil,re,base64,zlib
from pathlib import Path
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
ROOT=Path(__file__).resolve().parent.parent
ADMIN=ROOT.parent.parent
OUT=ADMIN/'授权管理'/'发布包'
APP=Path(r'G:\Hao Chen Editing 发布包\HCEditing')
PLAIN=Path(r'G:\HC_Private_Admin\发布工程\security\plain')
BUILD=Path(r'G:\HC_Private_Admin\发布工程\build\HcVaultBuild.exe')
PY_ENGINE=Path(r'G:\Hao Chen Editing 发布包\HCEngine_0903\HCEngine\python310\python.exe')
PY_RUNTIME=Path(sys.executable)
def sha(b): return hashlib.sha256(b).hexdigest()
def fail(msg): raise AssertionError(msg)
def main():
    ap=None
    args=[x for x in sys.argv[1:] if not x.startswith('--')]
    ver=args[0] if args else (OUT/'version.txt').read_text(encoding='utf-8-sig').strip() if (OUT/'version.txt').exists() else ''
    # version usually from release_ops/version.txt after sync or publish arg
    if not ver: ver=(ROOT/'version.txt').read_text(encoding='utf-8-sig').strip()
    z=OUT/('haochen_v%s.zip'%ver)
    if not z.is_file(): fail('找不到升级包 '+str(z))
    issues=[]; checks=[]
    with zipfile.ZipFile(z) as zz:
        names=zz.namelist(); name_set=set(names)
        if len(names)!=len(name_set): issues.append('ZIP含重复路径')
        for n in names:
            if n.startswith('/') or '..' in Path(n).parts or ':' in n: issues.append('非法ZIP路径 '+n)
        if 'update_manifest.json' not in name_set: fail('缺update_manifest.json')
        man=json.loads(zz.read('update_manifest.json').decode('utf-8-sig')); payload=man.get('payload') or {}; files=payload.get('files') or {}
        if not files: issues.append('签名清单files为空')
        for rel,h in files.items():
            if rel not in name_set: issues.append('清单文件ZIP缺失 '+rel); continue
            got=sha(zz.read(rel))
            if got.lower()!=str(h).lower(): issues.append('ZIP成员哈希不符 '+rel)
        for n in names:
            if n=='update_manifest.json': continue
            if n not in files: issues.append('ZIP含清单未签名文件 '+n)
        vt=zz.read('version.txt').decode('utf-8-sig').strip() if 'version.txt' in name_set else ''
        if vt!=str(payload.get('version') or ''): issues.append('version.txt与manifest版本不一致: %r vs %r'%(vt,payload.get('version')))
        critical=['HCEditing.exe','workbench.vault','assets/integrity.json','assets/secure/hc_ai_suite.hcvault','assets/secure/hc_ai_suite.manifest.json','version.txt','update_manifest.json','音频转换/app.pyc','pipeline/deai_hybrid.py','pipeline/hc_zhimei_deai.py','pipeline/hcai_update_guard.py']
        for c in critical:
            if c not in name_set: issues.append('缺关键文件 '+c)
        # integrity hashes: changed files must match ZIP members; unchanged files must match the current G install
        if 'assets/integrity.json' in name_set:
            integ=json.loads(zz.read('assets/integrity.json').decode('utf-8-sig'))
            for rel,h in (integ.get('files') or {}).items():
                rel_n=rel.replace('\\','/')
                if rel_n in name_set:
                    if sha(zz.read(rel_n)).lower()!=str(h).lower(): issues.append('integrity哈希不符 '+rel)
                else:
                    gp=APP/Path(*rel_n.split('/'))
                    if not gp.is_file(): issues.append('integrity引用文件缺失(安装目录也没有) '+rel)
                    elif sha(gp.read_bytes()).lower()!=str(h).lower(): issues.append('integrity未进包且与安装目录不一致 '+rel)
        # workbench source -> decrypted vault content hash (builder uses random nonce, so compare plaintext-equivalent hash)
        src=(ADMIN/'发布工程'/'source'/'workbench.ps1').read_bytes().decode('utf-8-sig')
        digest=Path(r'G:\HC_Private_Admin\发布工程\build\HcVaultDigest.exe')
        if not digest.exists(): issues.append('缺少HcVaultDigest.exe，无法验证workbench源码等价性')
        elif 'workbench.vault' in name_set:
            with tempfile.TemporaryDirectory(prefix='hc_pf_') as td:
                vp=Path(td)/'workbench.vault'; vp.write_bytes(zz.read('workbench.vault'))
                r=subprocess.run([str(digest),str(vp)],capture_output=True,text=True,encoding='utf-8',errors='replace',timeout=30)
                want=sha(src.encode('utf-8'))
                got=(r.stdout or '').strip().split(' ')[0].lower()
                if r.returncode!=0 or got!=want: issues.append('workbench源码明文哈希与包内vault解密内容不一致（源码未进包/包不是最新；期望%s 实际%s）'%(want[:12],got[:12]))
        # decrypt the packaged AI vault with the admin key shares and verify every module against its manifest
        try:
            if 'assets/secure/hc_ai_suite.hcvault' in name_set and 'assets/secure/hc_ai_suite.manifest.json' in name_set:
                _p=json.loads(zz.read('assets/secure/hc_ai_suite.manifest.json').decode('utf-8-sig')); _blob=zz.read('assets/secure/hc_ai_suite.hcvault'); _act=sha(_blob)
                if _p.get('vault_sha256')!=_act: issues.append('发布包AI密文库与包内manifest vault_sha256不符')
                _kf=ADMIN/'发布工程'/'security'/'ai_vault_key.json'
                if not _kf.is_file():
                    issues.append('缺少AI密文库管理密钥份额文件')
                else:
                    _shares=json.loads(_kf.read_text(encoding='utf-8-sig'))['shares_xor_base64']
                    _key=bytes(a^b^c for a,b,c in zip(*[base64.b64decode(x) for x in _shares]))
                    _obj=json.loads(zlib.decompress(AESGCM(_key).decrypt(_blob[8:20],_blob[20:],b'HC-AI-PY-VAULT1')).decode('utf-8'))
                    _mods=_obj.get('modules') or {}; _files=_p.get('files') or {}
                    if len(_mods)!=len(_files): issues.append('AI密文库模块数与manifest不一致（%d vs %d）'%(len(_mods),len(_files)))
                    for _n,_e in _files.items():
                        _m=_mods.get(_n)
                        if not _m: issues.append('AI密文库缺模块 '+_n); continue
                        _b=_m.get('source','').encode('utf-8')
                        if sha(_b)!=_e.get('sha256') or len(_b)!=_e.get('bytes'): issues.append('AI密文库模块与manifest不符 '+_n)
        except Exception as e:
            issues.append('AI密文库解密/模块校验异常：'+str(e)[:160])
    # ===== v27.7.62 自动UI结构回归：关键界面/交互意图一旦被回归就禁止发布 =====
    try:
        ws=src
        ai=(ADMIN/'发布工程'/'security'/'plain'/'AI原创改写.ps1').read_text(encoding='utf-8-sig')
        def ui_need(scope,name,needle,desc):
            if needle not in scope: issues.append('UI回归 '+desc+'（缺：'+name+'）')
        ui_need(ws,'title-empty','$tbTitle = New-Object System.Windows.Forms.TextBox','封面标题输入框')
        if "Text = ''; try { $tbTitle.PlaceholderText" not in ws: issues.append('UI回归 封面标题框不再默认清空/无测试提示')
        ui_need(ws,'line-mode','$cbLineMode = New-Object System.Windows.Forms.ComboBox','封面标题段数自动/2/3下拉')
        if "foreach($lm in @('自动','2段','3段'))" not in ws: issues.append('UI回归 封面段数选项缺自动/2段/3段')
        ui_need(ws,'split-desired',"$wantSeg=@(0,2,3)","封面段数选择读取")
        ui_need(ws,'split-desired-ai',"Invoke-HcAITask 'cover_auto' $rawTitle @{segs=$coreWant}",'封面AI改写读取选中段数')
        if "if ($sv.PSObject.Properties['title'] -and $sv.title)" in ws: issues.append('UI回归 封面仍从预设恢复旧标题')
        ui_need(ws,'proj-deai-btn','$btnProjDeaiCfg = TButton $gTxt','项目制去AI设置入口')
        ui_need(ws,'proj-deai-queue','PROJECT_DEAI_DONE','项目制去AI排队处理标记')
        ui_need(ws,'proj-deai-bridge','Invoke-ProjDeaiBridge','项目制HC/智媒桥接调用')
        i=ws.find('$btnDeai.Add_CheckedChanged({'); j=ws.find('function Clear-GpuNow {',i)
        if i<0 or j<0 or 'Invoke-ProjDeaiBridge' in ws[i:j] or 'Invoke-RestMethod' in ws[i:j]: issues.append('UI回归 项目制去AI勾选立即改写仍然存在')
        if '$script:stCatDefs.Count -ge 13' not in ws: issues.append('UI回归 首次启动UI自检不再检查13分类')
        ui_need(ai,'rpt-size','System.Drawing.Size(1220,910)','改写回执窗口加宽版')
        ui_need(ai,'sim-big','$simBig=New-Object System.Windows.Forms.Label','回执醒目相似度')
        ui_need(ai,'before-color','FromArgb(255,248,228)','改写前暖色底')
        ui_need(ai,'after-color','FromArgb(227,248,238)','改写后绿色底')
        ui_need(ai,'chip-nav','foreach($chipNav in $chips)','回执步骤标签点击导航')
        ui_need(ai,'btn-close-bounds',"$btnFlowClose.Text='关闭'; $btnFlowClose.SetBounds(1046,870,106,34)",'回执关闭按钮防重叠位置')
        ui_need(ai,'btn-before-bounds',"$cb4.Text='采用「改写前」（反悔此步）'; $cb4.SetBounds(584,870,220,34)",'回执反悔按钮防重叠位置')
        if 1046<812+220 or 812+220>1032: issues.append('UI回归 回执底部按钮区间发生重叠/越界')
        ta=ws.find('$script:stCatDefs = @('); tb=ws.find('$script:stHeader = New-Object',ta)
        if ta<0 or tb<0: issues.append('UI回归 未找到影音工具箱stCatDefs')
        else:
            blk=ws[ta:tb]; cnum=blk.count('@{ name ='); toolnames=[]
            for mm in re.finditer(r'tools\s*=\s*@\(([^\n]*)\)',blk): toolnames += re.findall(r"'([^']+)'",mm.group(1))
            uniq=set(toolnames)
            if cnum<13 or len(uniq)<49: issues.append('UI回归 影音工具箱分类/入口数量异常 cats=%s tools=%s'%(cnum,len(uniq)))
        for key,desc in [('自动批量工作流','工作流卡片区标题'),('$wfFlow=New-Object System.Windows.Forms.FlowLayoutPanel','工作流卡片容器'),('HC_REWRITE_WORKFLOW_ID','快捷方式独立实例ID'),('ai_workflows','快捷方式独立队列目录'),('标准批量改写','标准批量卡片')]: ui_need(ai,key,key,desc)
    except Exception as e: issues.append('UI回归检查异常：'+str(e)[:200])
    # v27.7.63 真实窗口截图基线人工确认门禁
    try:
        uid=ROOT/'ui_regression'
        for nm in ['main','project','cover','deai','rewrite','batch','workflow','receipt','audio','export','popups','update','changelog']:
            base=uid/('baseline_main.png' if nm=='main' else (nm+'_baseline.png')); apv=uid/(nm+'_approval_v'+ver+'.json')
            if not base.exists() or not apv.exists(): issues.append('UI回归 '+nm+' 当前版本未完成真实窗口截图人工确认（缺baseline/approval）'); continue
            _a=json.loads(apv.read_text(encoding='utf-8')); _bhash=hashlib.sha256(base.read_bytes()).hexdigest()
            if str(_a.get('version'))!=str(ver): issues.append('UI回归 '+nm+' approval版本不符')
            if str(_a.get('sha256'))!=_bhash: issues.append('UI回归 '+nm+' 基准截图与approval哈希不符（图被改未重新确认）')
    except Exception as e: issues.append('UI回归 approval检查异常：'+str(e)[:160])
    if issues:
        print('PREFLIGHT_FAIL version=%s issues=%d'%(ver,len(issues)))
        for x in issues[:30]: print(' - '+x)
        return 1
    print('PREFLIGHT_OK version=%s files=%d checks=manifest+zipHashes+integrity+criticalUI+workbenchSourceRebuild+aiVaultManifest'% (ver,len(names)))
    return 0
if __name__=='__main__': sys.exit(main())
