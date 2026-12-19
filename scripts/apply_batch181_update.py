"""Batch18.1 原地更新：預設唯讀檢查，只更新列出之來源，保留本機設定。"""
from pathlib import Path
import argparse,hashlib,shutil,sys
from datetime import datetime
from check_release_manifest import verify_folder

SOURCE=Path(__file__).resolve().parents[1]
OLD_HASHES={'README.md': '65b0778fe92d02c9ace6992423fb55326a0c514ef88a4980f603459a60fc15b3', 'frontend/admin.html': 'ac1eef10ef8a97be21ef77349095daba1e776821622ae9fdfd0b1adb0d15a7dd', 'frontend/index.html': 'f63c9b3b236597fc09a4cd58a3158ab5d4f1b487a53f46f9cf1c57f8f43f6b25', 'frontend/src/market.ts': '1355cf7f50707f7b56926d7d572aeabda97fa08dab91f631dded768a70164f18', 'frontend/src/market_rules.ts': '65ef6882f89f13a26f65e604df157a1d99caa1d03b4bd1bc1dacac8e3e114e3b', 'scripts/check_frontend.py': '6a4c190a7b6fa2dd2a85d10b9fca9210c2677c6b4eb6241c3d706f580d04e389', 'e2e/browser_workflow.py': '6b116c58a336665b7164721d62cb17c41510cc9e1ff03c6b50abb34128c58418', 'docs/BATCH18_1_UNITS.md': None, 'scripts/apply_batch181_update.py': None, 'RELEASE_MANIFEST.sha256': '5ad8a1b3e5b0dd65d5df6bc6f88434e6f724ef141cf3529a92aba8916333fbac'}

def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target",required=True,type=Path)
    parser.add_argument("--apply",action="store_true",help="確認後更新")
    args=parser.parse_args()
    target=args.target.resolve()
    if target==SOURCE or not (target/"backend/main.py").is_file():
        raise SystemExit("FAIL: target must be the separate existing Batch18 project")
    count=verify_folder(SOURCE)
    changes=[]
    for rel,old in OLD_HASHES.items():
        src,dst=SOURCE/rel,target/rel
        resolved=dst.resolve()
        if not resolved.is_relative_to(target) or dst.is_symlink() or (dst.exists() and not dst.is_file()):
            raise SystemExit("FAIL: unsafe target path: "+rel)
        current=sha(dst) if dst.exists() else None
        if current==sha(src):
            continue
        if current!=old:
            raise SystemExit("FAIL: local file differs from Batch18 baseline: "+rel)
        changes.append(rel)
    print(f"PASS: source manifest {count}; {len(changes)} files ready for update")
    for rel in changes:
        print(rel)
    if not args.apply or not changes:
        return
    backup=target/".local-data"/("batch181-backup-"+datetime.now().strftime("%Y%m%d-%H%M%S-%f"))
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
                raise OSError("SHA256 mismatch")
    except Exception:
        for rel in reversed(done):
            dst=target/rel
            if rel in existing:
                shutil.copy2(backup/rel,dst)
            else:
                dst.unlink(missing_ok=True)
        raise
    print("PASS: Batch18.1 update and SHA256 verification")
    print("Backup:",backup)
    print("Local configuration, model and database untouched.")

if __name__=="__main__":
    main()
