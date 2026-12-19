"""Batch19 累積原地更新：支援 Batch18 / 18.1；預設唯讀，不執行資料庫 migration。"""
from pathlib import Path
import argparse, hashlib, shutil, stat
from datetime import datetime
from check_release_manifest import verify_folder

SOURCE=Path(__file__).resolve().parents[1]
OLD_HASHES={'README.md': ('65b0778fe92d02c9ace6992423fb55326a0c514ef88a4980f603459a60fc15b3', 'e9ba630055896adc492532fcd5811403ad5b6292ddca680d767a338cebfb3fe7'), 'RELEASE_MANIFEST.sha256': ('5ad8a1b3e5b0dd65d5df6bc6f88434e6f724ef141cf3529a92aba8916333fbac', 'f2ce172bf47e7266228939a0d0179d589450b081c833b8d71fe697276379b9eb'), 'alembic/versions/0003_cooking_rating.py': (None,), 'backend/main.py': ('ac56984e209f8e37f914b73eb2a6dfad8ec0bc232e0dc8a749083f51a6080a22',), 'backend/models.py': ('e3ed11c1048690f0f9fa0b9ae81900a8116be6840d015fa893c6119d9932c02c',), 'backend/ops.py': ('97f4baf72f0df0d3cd51a1539b157600ae20a6a93f61df2efa95df7267e54f6c',), 'backend/recipe_rules.py': ('6de37bcdc2dc4d8b9405010b24ad6bb647d1f27f670e4aa21c721295c16402e8',), 'backend/recipe_schemas.py': ('9f87efebd7e15e9d4d739398373c913c0ee4c43a62506bf61e15963dd5074165',), 'backend/recipes.py': ('49227c023a44f80c0be7e3e4f8c11d4fd4df4a0e80974e876a77f4f348ea4312',), 'database/003_cooking_rating.sql': (None,), 'deploy/api.Dockerfile': ('38e3e1e35ee6c94134ce5837321d5be1fc8aa8359bf4322da3f04d7116acd96b',), 'deploy/cloud.Dockerfile': ('a89be48fb0a248427682ae99135c0b9590b290ede12d735fc7c33655a2906003',), 'deploy/nginx.conf': ('0bbf31fcf44ccdcd654609aa5ed1b096efc4a07a5f3455a3735e32d2e6382c73',), 'docs/BATCH18_1_UNITS.md': (None, 'c42260c18735d48cdcd457938e23bad0f989e85f6aadf9c95de1cfe8601faf31'), 'docs/BATCH19_RATINGS.md': (None,), 'docs/FreshChef_API_V1.3.6_Batch19.yaml': (None,), 'e2e/browser_fixture.py': ('f3ec621f0e10919fed8112867d7648d5abb9244272ecddb7da7f9c7c4665a14b',), 'e2e/browser_workflow.py': ('6b116c58a336665b7164721d62cb17c41510cc9e1ff03c6b50abb34128c58418', '85bcabb1abb3a9931e5a4ca18b4c7cef706f2b62870f3ac55e7c841ac62e83a2'), 'frontend/admin.html': ('ac1eef10ef8a97be21ef77349095daba1e776821622ae9fdfd0b1adb0d15a7dd', '8789d59a3f0770721afe327fd6ed4a1bdb10614974c6ddc5de05693b1bf9f17e'), 'frontend/index.html': ('f63c9b3b236597fc09a4cd58a3158ab5d4f1b487a53f46f9cf1c57f8f43f6b25', '39056e6e3f22b378c7fd93ed9e63bbf98766776551fc295637808ea6dfb8b5ae'), 'frontend/src/integration.css': ('0d7e2a5c76404dfbb5a4a6286ababf76b61e70674036376e1cdcb094579c5f7a',), 'frontend/src/market.ts': ('1355cf7f50707f7b56926d7d572aeabda97fa08dab91f631dded768a70164f18', '22d67364701bd0b138e4404177013221965735dd1797313a5ccffc7febb72141'), 'frontend/src/market_rules.ts': ('65ef6882f89f13a26f65e604df157a1d99caa1d03b4bd1bc1dacac8e3e114e3b', '6afbd1bac4c34deeebcf2baf6659eb64707849783dc15bada76eff61a949641d'), 'frontend/src/recipes.ts': ('34940ac8c91d3c41b52e941d0c63fbfa63b2620db17d7fac68a09b0062b00f6e',), 'postman/FreshChef_Modern_Batch19.postman_collection.json': (None,), 'scripts/apply_batch181_update.py': (None, 'de232a62280007dc1668fdeaa7d57e511869f16b45739b282608e151048d90a3'), 'scripts/apply_batch19_update.py': (None,), 'scripts/backup_restore.py': ('df62d69c0dcd1ead25daf7600fa476a726a33dcebde4c1b534528a2d2e5bda72',), 'scripts/check_db.py': ('3c787ce772d56799c7f1eb83d32c97d533ba70c6332856bcc76a41308214d9f1',), 'scripts/check_docker.py': ('d5c777c12e285ab995bebda77afdf3d6ccf8f389845175902e1c9ee67f8ff1fa',), 'scripts/check_frontend.py': ('6a4c190a7b6fa2dd2a85d10b9fca9210c2677c6b4eb6241c3d706f580d04e389', 'ceab45ea915ded170eab27b539ca79b83fc6532fff6bae33d17cce2ef4043488'), 'scripts/check_release_manifest.py': ('3307035b5cf74c28857d28eb5188652d81b6d230983869220a9b61a4648d48a1',), 'scripts/check_repository.py': ('4ea8034b84d343881ca85f30b294b8cda6fbf0a80e3d8c3803e9c11bd6b1c478',), 'scripts/check_structure.py': ('178e7160a47857a073643786e8e84f44cf8ab153a4aa29624906697d71449ea0',), 'tests/test_api.py': ('60b3e11e340a756a96df93e935b452311e31f8a19d2b1be4047b0809c8e81bf1',), 'tests/test_cooking_rating.py': (None,), 'tests/test_observability.py': ('f8d4eee63a2b3ee94d46cce436264fc9970aeb373afddb80cc2b6ff49dc81618',), 'tests/test_password_policy_batch17.py': ('dcb4f36f7bcbda8cecca9a169bcf582373cc5e526fee488b604e7952cc08131f',), 'tests/test_pg_recipes.py': ('cf4bdfb392784f3dce664cf5b1bbeb5421527623a75cfba03c2f9f155d8aa5ef',)}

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
        raise SystemExit("FAIL: target must be the separate existing Batch18/18.1 project")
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
            raise SystemExit("FAIL: local file differs from Batch18/18.1 baseline: "+rel)
        changes.append(rel)
    print(f"PASS: source manifest {count}; {len(changes)} files ready for update")
    for rel in changes:
        print(rel)
    if not args.apply or not changes:
        return
    backup=safe_target(target,Path(".local-data")/("batch19-backup-"+datetime.now().strftime("%Y%m%d-%H%M%S-%f")))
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
    print("PASS: Batch19 update and SHA256 verification")
    print("Backup:",backup)
    print("Local configuration, model and database untouched. Run DB migration separately after a verified DB backup.")

if __name__=="__main__":
    main()
