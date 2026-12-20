"""Batch20 修補 1：只支援已升級 Batch20；預設唯讀，不更新 DB 或模型。"""
from pathlib import Path
import argparse, hashlib, shutil, stat
from datetime import datetime
from check_release_manifest import verify_folder

SOURCE=Path(__file__).resolve().parents[1]
OLD_HASHES={'README.md': ('baec8fcce251335a131d34b534a44e8be46c931f3636fcaad76f6c3ac0ab4c3c',),
 'RELEASE_MANIFEST.sha256': ('f701ed2830a7b2f4ec194400a8c0e0f4cf964f90d5c02d310bdd90eb5267bcee',),
 'backend/batch03_recipes.py': ('6252bffd267d0706c626d32b3cfcf9750949f76a5b256820f123da5904ad5b40',),
 'docs/BATCH20_PREFERENCES.md': ('ce4405d4f9d656b2210ba332942345dfbf507fac5f39fd265ef8409e3efcd38e',),
 'scripts/apply_batch20_hotfix.py': (None,),
 'tests/test_batch03_ranking.py': ('fec4a3120ffc268c3652455c43689b48c9ac5d207c99da73b45f15aa303c0066',)}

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
        raise SystemExit("FAIL: target must be the separate existing Batch20 project")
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
            raise SystemExit("FAIL: local file differs from Batch20 baseline: "+rel)
        changes.append(rel)
    print(f"PASS: source manifest {count}; {len(changes)} files ready for update")
    for rel in changes:
        print(rel)
    if not args.apply or not changes:
        return
    backup=safe_target(target,Path(".local-data")/("batch20-hotfix1-backup-"+datetime.now().strftime("%Y%m%d-%H%M%S-%f")))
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
    print("PASS: Batch20 Hotfix1 update and SHA256 verification")
    print("Backup:",backup)
    print("Local configuration, model and database untouched. No database migration in Hotfix1.")

if __name__=="__main__":
    main()
