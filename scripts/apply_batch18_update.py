"""Batch18 原地更新：預設唯讀檢查，只更新列出之來源，保留本機設定。"""
from pathlib import Path
import argparse,hashlib,shutil,sys
from datetime import datetime
from check_release_manifest import verify_folder

SOURCE=Path(__file__).resolve().parents[1]
OLD_HASHES={'README.md': 'fa8d39c6a971abf937a96af9f623d790147fa02b7311232422cb4ad337fdfe34', 'frontend/admin.html': 'a5db974fd71746275224b855891d9aff549bb667d08f5548838c5c9d0d0bcd7e', 'frontend/index.html': 'aaca7c032641df02eab9bef64d0044b6bcba43f5c84ca020e6d477e9a8b52d10', 'frontend/src/market.ts': 'b821cf2291aa4e1c8d13289757c2432990be6639f0703164b8459f754fe1eef4', 'frontend/src/market_rules.ts': '597e8ff1d61a39c2a64e057dab844a407e6907959944dba9d5c2f607947cd29c', 'frontend/src/member.ts': '3e94622b79c400627bfba6c99f4a80649d6b31b968d0bd8fea2069ca80a2ebfd', 'frontend/src/shopping.ts': '5bb35c57d731ca04a60e70c792b6c800d2997992dec1e0c67348bea2d2aecae1', 'frontend/src/integration.css': 'e9e33a550b24e052bcb989c4a80cccbe21648dc17f67c1fc6f3e418366a0899f', 'scripts/check_frontend.py': 'c79336c7185f293c99c3e049dbbd5c9030d64201e865a9176ece978b00b0f2df', 'e2e/browser_workflow.py': 'dcf09c4e0e2e2bb24c3b8e15f933aea040109f632ac618a4d5db9588ae47e2b7', 'docs/BATCH18_SHOPPING.md': None, 'scripts/apply_batch18_update.py': None, 'RELEASE_MANIFEST.sha256': 'fb19162bc24e946d7bddb888ca7c22b4d5f4e882727a1d40bec45142729bbfe3'}

def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target",required=True,type=Path)
    parser.add_argument("--apply",action="store_true",help="確認後更新")
    args=parser.parse_args()
    target=args.target.resolve()
    if target==SOURCE or not (target/"backend/main.py").is_file():
        raise SystemExit("FAIL: target must be the separate existing Batch17 project")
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
            raise SystemExit("FAIL: local file differs from Batch17 baseline: "+rel)
        changes.append(rel)
    print(f"PASS: source manifest {count}; {len(changes)} files ready for update")
    for rel in changes:
        print(rel)
    if not args.apply or not changes:
        return
    backup=target/".local-data"/("batch18-backup-"+datetime.now().strftime("%Y%m%d-%H%M%S-%f"))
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
    print("PASS: Batch18 update and SHA256 verification")
    print("Backup:",backup)
    print("Local configuration, model and database untouched.")

if __name__=="__main__":
    main()
