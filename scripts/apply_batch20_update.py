"""Batch20 原地更新：支援 Batch19；預設唯讀，不更新 DB 或模型。"""
from pathlib import Path
import argparse, hashlib, shutil, stat
from datetime import datetime
from check_release_manifest import verify_folder

SOURCE=Path(__file__).resolve().parents[1]
OLD_HASHES={'README.md': ('fca7977868364938f49f67878df1ca5f571de60acf5de6aeb87e420215ba0f4f',),
 'RELEASE_MANIFEST.sha256': ('12db050a47b4b05799b76a898ca87be17296822bc270c92fc80d5c8f1f4cdcfb',),
 'backend/batch03_recipes.py': ('71a8625ce008a2c747897fcba0170febc51b95d09718735c877622ae5cc6bc14',),
 'backend/main.py': ('b1b710d1c27d7810081566d5f97e1d811c5e66b95df5eabd2a8ace37d88b04ef',),
 'backend/meal_plan_rules.py': ('81b56a438abbf2baaabf231dc63e83c1dc5a0c7f5fb5600714fbd34c579e596b',),
 'backend/meal_plan_schemas.py': ('f68e40b1d018f68cc3dbd6227121214ef26298aeac973d202a822bf28cb188d3',),
 'backend/meal_plans.py': ('309ff30e64cd84ca8a152ceac47e55f2505351832e525a3a12f4ae6a0258d2c4',),
 'backend/preferences.py': (None,),
 'backend/recipe_rules.py': ('3216e3d365bd4dd3613c80e9a215011c59beaab6387eb3cd1870118221b92c15',),
 'backend/recipe_schemas.py': ('ad3432c13faa08ff19ab1da922eb0cf1d0fb02cdce720c1ff0c6fc07a902f9b9',),
 'backend/recipes.py': ('ea8247da663c5c8bd4f3da234ff661d6669dce73f04eda019e14a01aafdfea6f',),
 'deploy/api.Dockerfile': ('dab4a9290c6560d9cf3c754c9037210e1e04ec14bcf88093144e3e79584f2d2f',),
 'deploy/cloud.Dockerfile': ('8bddfcf0f5bdf6dcc757d8d4d1619b90000c58bff75f629090f5300a4a309c8c',),
 'deploy/nginx.conf': ('7e0f9b3eeedd505c142b28587b5f02e0fa4866785e42c03e4c0bd5f9f942993a',),
 'docs/BATCH20_PREFERENCES.md': (None,),
 'docs/FreshChef_API_V1.3.6_Batch20.yaml': (None,),
 'e2e/browser_workflow.py': ('cb9536c5843c3925ae75934b11ab0a62cbaff612b92745f931532bec0b9f5c63',),
 'frontend/admin.html': ('c40ed32aefbf85b9786694ec44ba97d48f832fa860ff9b825089bfc92fec466d',),
 'frontend/index.html': ('27fd907518242eebdd6b73c0e05faf63e5a72bea5a065a1d1094671216e12fb1',),
 'frontend/src/meal_plans.ts': ('95f015b8bcbd9f4bf44970168239299a6a8d1732f54471cae5f9ea7a94c06f1d',),
 'frontend/src/recipes.ts': ('a9c2236b2ce8c6831d1579d0013aa5a877e0a62209d7c1041097313d9ab08854',),
 'postman/FreshChef_Modern_Batch20.postman_collection.json': (None,),
 'scripts/apply_batch20_update.py': (None,),
 'scripts/check_docker.py': ('df84ff2b762851ac0b98e26d7ec0d1349357063596d9a8fd58de9d969c831130',),
 'scripts/check_frontend.py': ('04ef8c3df68d0ff948856e7d6df2d13933ed4a4ce943b45b2dc1e0c4432593a7',),
 'scripts/check_release_manifest.py': ('4e2b714593d6f5bb7e372f64521024700925b99394e9ff320909d7a21240f4ff',),
 'scripts/check_repository.py': ('258f0c7eba1b366b2ea427a82f77615ca48e5be6205979b6f1d755e4b9a0acd9',),
 'scripts/check_structure.py': ('8c9936bbfd380124b2c7dfea35c0860c2f804c4d458ff0ac8ba4501ca46a8932',),
 'tests/test_pg_recipes.py': ('ec3e8a751921310e3236967f49880388c64ae57fce7c7c30a26a1e90a19bc14a',),
 'tests/test_preferences.py': (None,),
 'tests/test_recipe_classifications.py': ('c52d8174a862bfb774d937935760ce1b79c12626a0ec469a44f0cc013bc37569',)}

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
        raise SystemExit("FAIL: target must be the separate existing Batch19 project")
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
            raise SystemExit("FAIL: local file differs from Batch19 baseline: "+rel)
        changes.append(rel)
    print(f"PASS: source manifest {count}; {len(changes)} files ready for update")
    for rel in changes:
        print(rel)
    if not args.apply or not changes:
        return
    backup=safe_target(target,Path(".local-data")/("batch20-backup-"+datetime.now().strftime("%Y%m%d-%H%M%S-%f")))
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
    print("PASS: Batch20 update and SHA256 verification")
    print("Backup:",backup)
    print("Local configuration, model and database untouched. No database migration in Batch20.")

if __name__=="__main__":
    main()
