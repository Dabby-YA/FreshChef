"""Batch21 自 Batch20 Hotfix3 安全升級；預設唯讀，不更新 DB 或模型。"""
from pathlib import Path
import argparse, hashlib, shutil, stat
from datetime import datetime
from check_release_manifest import verify_folder

SOURCE=Path(__file__).resolve().parents[1]
OLD_HASHES={'.dockerignore': ('d2ee71c0faf80f6f2f9dc6d64018557468a45c859d59c756b3654504e84b65c7',),
 'README.md': ('181809ba9cbd53fa70443589a2671a89f94af9401e6ef651671d9c1292b7f22e',),
 'RELEASE_MANIFEST.sha256': ('ee4350df7e877ad446e4375f6711dad762d153bed95e943e719437bae32ad08b',),
 'backend/expiry_estimates.py': (None,),
 'backend/ingredients.py': ('bff98ba6467a3b1f65efb14d7ccf52fddc47e6f889c429ed2215ce5c9752cd28',),
 'backend/main.py': ('01412aee80571c4fe96a4cd8708726b790fc11df09c5f6a1a370dd61a04cb100',),
 'deploy/api.Dockerfile': ('64828a689193c9732bdf08b5177c095a8cbf71d8e7915f4f7cc6dffdba868f21',),
 'deploy/cloud.Dockerfile': ('594c17e2a0d0f7dd7075a0c4efc0a8025e683bcfea60f81d940c3a9eebcb1cf1',),
 'deploy/nginx.conf': ('52c6511183bf32373c589f435a1a8e9682d2ab20f82c0ff7943b03b408b8535d',),
 'docs/BATCH21_EXPIRY.md': (None,),
 'docs/FreshChef_API_V1.3.6_Batch21.yaml': (None,),
 'frontend/admin.html': ('b558dcb7de48f10ed29c23f7ec88c289e0f3c736407d8fbfd752884ae57c36ad',),
 'frontend/index.html': ('af0fb782c3ef8b6eba2b3824fd7f53f44d599fb0bf8cb7d18219a5cac8380fb5',),
 'frontend/src/dashboard.ts': ('fbccc451fb6e0d7b3df62f31362d11e80718c24a95b28320422a748ecb508101',),
 'frontend/src/inventory.ts': ('6075fa5dfc853572ffa295cbd50c3b37f6fd31ffab1b986f576baab4035c0e0a',),
 'frontend/src/recipes.ts': ('3ac6ad4023596531ef5bc7ada0a339d583569c2b7393407e567d0f41dac2ab19',),
 'postman/FreshChef_Modern_Batch21.postman_collection.json': (None,),
 'scripts/apply_batch21_update.py': (None,),
 'scripts/check_docker.py': ('b6577e9af6d8e19a09470724aaaf0606cd51f7459a874de227540fcf87160f10',),
 'scripts/check_frontend.py': ('c318165604fa3a160e939f6ce18e54d0b7a9573694eaba18313349a15eefc1e6',),
 'scripts/check_release_manifest.py': ('fb6e18998de3b9bc170cf725b1e2c98011bfa31bfb25dc26c35819855478ae06',),
 'scripts/check_repository.py': ('1ae474a529906a17d67293c61e47e969fc3fa2ae38d6bb15278afec29fb3e67d',),
 'scripts/check_structure.py': ('83a0735f785333f1d5701ea91db9cc7c9d615b2f4ee1819b54bdf805151a9772',),
 'tests/test_expiry_estimates.py': (None,),
 'tests/test_pg_inventory.py': ('e88b3f71e94b106c4a81e8ec6f81d2462b515a9803dadafaae07b590d9a0cb21',)}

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
        raise SystemExit("FAIL: target must be the separate existing Batch20 Hotfix3 project")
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
            raise SystemExit("FAIL: local file differs from Batch20 Hotfix3 baseline: "+rel)
        changes.append(rel)
    print(f"PASS: source manifest {count}; {len(changes)} files ready for update")
    for rel in changes:
        print(rel)
    if not args.apply or not changes:
        return
    backup=safe_target(target,Path(".local-data")/("batch21-backup-"+datetime.now().strftime("%Y%m%d-%H%M%S-%f")))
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
    print("PASS: Batch21 update and SHA256 verification")
    print("Backup:",backup)
    print("Local configuration, model and database untouched. No database migration in Batch21.")

if __name__=="__main__":
    main()
