# -*- coding: utf-8 -*-
"""HC release preflight: hard gate before any publish. Read-only checks on produced zip + source/private tree."""
import sys,os,json,hashlib,zipfile,tempfile,subprocess,shutil,re
from pathlib import Path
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
        # integrity hashes match zip members
        if 'assets/integrity.json' in name_set:
            integ=json.loads(zz.read('assets/integrity.json').decode('utf-8-sig'))
            for rel,h in (integ.get('files') or {}).items():
                if rel not in name_set: issues.append('integrity引用文件缺失 '+rel); continue
                if sha(zz.read(rel)).lower()!=str(h).lower(): issues.append('integrity哈希不符 '+rel)
        # workbench source -> decrypted vault content hash (builder uses random nonce, so compare plaintext-equivalent hash)
        src=(ADMIN/'发布工程'/'source'/'workbench.ps1').read_text(encoding='utf-8-sig')
        digest=Path(r'G:\HC_Private_Admin\发布工程\build\HcVaultDigest.exe')
        if not digest.exists(): issues.append('缺少HcVaultDigest.exe，无法验证workbench源码等价性')
        elif 'workbench.vault' in name_set:
            with tempfile.TemporaryDirectory(prefix='hc_pf_') as td:
                vp=Path(td)/'workbench.vault'; vp.write_bytes(zz.read('workbench.vault'))
                r=subprocess.run([str(digest),str(vp)],capture_output=True,text=True,encoding='utf-8',errors='replace',timeout=30)
                want=sha(src.encode('utf-8'))
                got=(r.stdout or '').strip().split(' ')[0].lower()
                if r.returncode!=0 or got!=want: issues.append('workbench源码明文哈希与包内vault解密内容不一致（源码未进包/包不是最新；期望%s 实际%s）'%(want[:12],got[:12]))
        # rebuild AI vault manifest from private plaintext and compare module hashes to packaged manifest
        with tempfile.TemporaryDirectory(prefix='hc_pfa_') as td:
            t=Path(td); v=t/'suite.hcvault';mf=t/'suite.manifest.json';packer=Path(r'G:\HC_Private_Admin\发布工程\release_ops\..\..\_placeholder')
            # packer lives in working tools; use installed copy? invoke canonical workspace packer
            pack=Path(r'D:\Users\Administrator\Documents\deepseek-harness\default-workspace\_hc_membership_work\pack_ai_vault.py')
            if not pack.exists(): issues.append('找不到AI密文库重建工具')
            else:
                r=subprocess.run([str(PY_ENGINE),'-X','utf8',str(pack),str(v),str(mf)],capture_output=True,text=True,encoding='utf-8',errors='replace',timeout=180)
                if r.returncode!=0 or not mf.exists(): issues.append('私有源码重建AI密文库失败')
                elif 'assets/secure/hc_ai_suite.manifest.json' in name_set:
                    a=json.loads(mf.read_text(encoding='utf-8')); b=json.loads(zz.read('assets/secure/hc_ai_suite.manifest.json').decode('utf-8-sig'))
                    if 'assets/secure/hc_ai_suite.hcvault' in name_set:
                        _p=json.loads(zz.read('assets/secure/hc_ai_suite.manifest.json').decode('utf-8-sig')); _act=sha(zz.read('assets/secure/hc_ai_suite.hcvault'))
                        if _p.get('vault_sha256')!=_act: issues.append('发布包AI密文库与包内manifest vault_sha256不符')
                        if (a.get('files') or {})!=((_p.get('files') or {})): issues.append('私有源码与发布包AI密文库模块哈希不一致')
    if issues:
        print('PREFLIGHT_FAIL version=%s issues=%d'%(ver,len(issues)))
        for x in issues[:30]: print(' - '+x)
        return 1
    print('PREFLIGHT_OK version=%s files=%d checks=manifest+zipHashes+integrity+criticalUI+workbenchSourceRebuild+aiVaultManifest'% (ver,len(names)))
    return 0
if __name__=='__main__': sys.exit(main())
