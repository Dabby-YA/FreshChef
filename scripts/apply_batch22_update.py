"""Batch22 自 Batch21 安全升級；預設唯讀，不更新 DB 或模型。"""
from pathlib import Path
import argparse, hashlib, shutil, stat
from datetime import datetime
from check_release_manifest import verify_folder

SOURCE=Path(__file__).resolve().parents[1]
OLD_HASHES={'.dockerignore': ('6ec888f7a482ed58c12291b3e55c079200615f2e76ed51569e2038f1df9c2900',),
 '.env.example': ('2f90d3505310c5e50349d5f98d04e104f9956fba2dc8956c9824a501c6a580a8',),
 'README.md': ('a3b146aa410f99f2fc4c692b03fe388c27a51004b7c8de3b302dc5b2fe928af7',),
 'RELEASE_MANIFEST.sha256': ('971b9a0b5b22ee31ac73c829ca154904c12883c7e6554987d7b4851eb091a14b',),
 'backend/ai_provider.py': ('61def18dbbccaf93ceff26de76d77625c1a39b8bdc89255def204229a7e8cf64',),
 'backend/main.py': ('f467f9bebc63ea77572f5651dd4c6b868411d106c0427b3aa03b5e9ce650ec22',),
 'backend/recognition.py': ('3d07228c81341907a315859f0fd5e3fccdadb276db796e4498c89eabe7cce55c',),
 'backend/recognition_rules.py': ('c10f337d6258119b7aed37808d3bb7d064814a7fc517612267bd668dc5bbc822',),
 'compose.full.yaml': ('3de7e468057ac845dd22d12843edc1daf55584fb08d906eba37a530f29cf0f74',),
 'deploy/api.Dockerfile': ('e9c9d27ab5285d943e41da9a198f8ebc73e4fc1abb19ad232f3f68d1a6bf94d3',),
 'deploy/cloud.Dockerfile': ('6ba37b85b4135529888bc16d02922bb4f6c7d80a0bee63cf09334fc76f3cf737',),
 'deploy/nginx.conf': ('52e7043ab88df17625e513c4e75094111234c6402a6d555c83d91fe7d2924db0',),
 'docs/BATCH22_VLM.md': (None,),
 'docs/FreshChef_API_V1.3.6_Batch22.yaml': (None,),
 'e2e/browser_fixture.py': ('6c6bbd936352c85b9b234788efc8ceeb93ee2e4cbdb61b777deead981f2c8b8d',),
 'e2e/browser_workflow.py': ('6631aec3db56b7301cfe57d322d0c9feda5bf16b407cff0f6712393522d72dae',),
 'e2e/postgres_server.py': ('b384198bab7445d560c40c1920ba6364f462e3c17e1aefb220e053c8874bb1f8',),
 'frontend/admin.html': ('077f5c4368aadbee33619e917ea80ac4f2954e13639ab1a540287f05a3955954',),
 'frontend/index.html': ('9bf8350feea556d047caba9565ea7a76efd35d25bafaf894dd941b91a5a3bc59',),
 'frontend/src/inventory.ts': ('74e6395cecd0b256047a344356806fc06212ea0d1067cdf414ac9ba27991e199',),
 'frontend/src/member.ts': ('33dbd798e57c00b4cec06500a0e606ff7b54da19c82df778758d7a57937d7c77',),
 'frontend/src/recognition.ts': ('b2d24d769f6b6d0f41218562ad7290d9ee16533e4fbcc84c79385c1535123b87',),
 'postman/FreshChef_Modern_Batch22.postman_collection.json': (None,),
 'scripts/apply_batch22_update.py': (None,),
 'scripts/check_docker.py': ('cfdf170437d500508fd19ec00f60f9bfaefd5eba045d641dcee923339b0c7c83',),
 'scripts/check_frontend.py': ('72374a7bcbc52361aaabfb7e385b62cd37610aab1d1f5fb79a84cda38eb8d148',),
 'scripts/check_release_manifest.py': ('da11c25a5a94fdb620c2cb397c46869c50c173cc6a0d7a01da3dbee07fbd7ca7',),
 'scripts/check_repository.py': ('28f6006175c1ca272035be92272a6d6ef7785d777d0f648a757027eff2367add',),
 'scripts/check_structure.py': ('abe3f1141b2e16494cad133de9e35ed5745129265c5235c37451af0f2eaf5092',),
 'tests/test_batch22_vision.py': (None,),
 'tests/test_pg_recipes.py': ('dfd8a4bac88a9b46c5a9a828bcc8c85c1572507d2cb62dea4e821c057ba0a0ec',)}

def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def safe_target(root, rel):
    path=root/rel
    if not path.resolve().is_relative_to(root):
        raise SystemExit("FAIL: unsafe target path: "+str(rel))
    child=root
    for part in Path(rel).parts:
        child=child/part
        if child.exists() or child.is_symlink():
            info=child.lstat()
            if stat.S_ISLNK(info.st_mode) or getattr(info,"st_file_attributes",0)&getattr(stat,"FILE_ATTRIBUTE_REPARSE_POINT",0x400):
                raise SystemExit("FAIL: link or junction in target path: "+str(rel))
    return path

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target",required=True,type=Path)
    parser.add_argument("--apply",action="store_true",help="確認後更新來源（不升級 DB）")
    args=parser.parse_args()
    target=args.target.resolve()
    if target==SOURCE or not (target/"backend/main.py").is_file():
        raise SystemExit("FAIL: target must be the separate existing Batch21 project")
    count=verify_folder(SOURCE)
    changes=[]
    for rel,old in OLD_HASHES.items():
        src,dst=SOURCE/rel,safe_target(target,rel)
        if dst.exists() and not dst.is_file():
            raise SystemExit("FAIL: non-file target: "+rel)
        current=sha(dst) if dst.exists() else None
        if current==sha(src):
            continue
        if current not in old:
            raise SystemExit("FAIL: local file differs from Batch21 baseline: "+rel)
        changes.append(rel)
    print(f"PASS: source manifest {count}; {len(changes)} files ready for update")
    for rel in changes:
        print(rel)
    if not args.apply or not changes:
        return
    backup=safe_target(target,Path(".local-data")/("batch22-backup-"+datetime.now().strftime("%Y%m%d-%H%M%S-%f")))
    backup.mkdir(parents=True,exist_ok=False)
    existing=set()
    for rel in changes:
        dst=target/rel
        if dst.exists():
            out=backup/rel
            out.parent.mkdir(parents=True,exist_ok=True)
            shutil.copy2(dst,out)
            existing.add(rel)
    done=[]
    try:
        for rel in changes:
            done.append(rel)
            dst=target/rel
            dst.parent.mkdir(parents=True,exist_ok=True)
            shutil.copy2(SOURCE/rel,dst)
            if sha(dst)!=sha(SOURCE/rel):
                raise OSError("SHA256 mismatch: "+rel)
    except Exception:
        for rel in reversed(done):
            dst=target/rel
            if rel in existing:
                shutil.copy2(backup/rel,dst)
            else:
                dst.unlink(missing_ok=True)
        raise
    print("PASS: Batch22 update and SHA256 verification")
    print("Backup:",backup)
    print("Local configuration, model and database untouched. No database migration in Batch22.")

if __name__=="__main__":
    main()
