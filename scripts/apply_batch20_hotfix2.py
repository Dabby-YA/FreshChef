"""Batch20 修補 2：只支援已升級 Batch20 Hotfix1；預設唯讀，不更新 DB 或模型。"""
from pathlib import Path
import argparse, hashlib, shutil, stat
from datetime import datetime
from check_release_manifest import verify_folder

SOURCE=Path(__file__).resolve().parents[1]
OLD_HASHES={'README.md': ('fafd225b64186ed4c912b9202510b0b3d573cac915df9d5b96e0bffcde248d05',),
 'RELEASE_MANIFEST.sha256': ('3d6f631d1dc5fbbdb797851df604031a52efef4af96f38d7cc561fbe2bc65e37',),
 'backend/batch03_recipes.py': ('ababd28d1df59a1780875fbe7f9654ea25e5feae669d3aeede3d61130d385865',),
 'docs/BATCH20_PREFERENCES.md': ('e5c4bb349863ccb08be08f90f446491b8bdae27e7898bb765b69ae62346fd96b',),
 'scripts/apply_batch20_hotfix2.py': (None,),
 'tests/test_batch03_ranking.py': ('6c1607c346ab5686ae03b0c0227d76e4534705f48886c24f67f2ad11cbb8476d',)}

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
        raise SystemExit("FAIL: target must be the separate existing Batch20 Hotfix1 project")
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
            raise SystemExit("FAIL: local file differs from Batch20 Hotfix1 baseline: "+rel)
        changes.append(rel)
    print(f"PASS: source manifest {count}; {len(changes)} files ready for update")
    for rel in changes:
        print(rel)
    if not args.apply or not changes:
        return
    backup=safe_target(target,Path(".local-data")/("batch20-hotfix2-backup-"+datetime.now().strftime("%Y%m%d-%H%M%S-%f")))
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
    print("PASS: Batch20 Hotfix2 update and SHA256 verification")
    print("Backup:",backup)
    print("Local configuration, model and database untouched. No database migration in Hotfix2.")

if __name__=="__main__":
    main()
