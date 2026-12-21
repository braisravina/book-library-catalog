#!/usr/bin/env python3
"""Synthetic lab only. Requires a freshly initialized, separately started private instance.
No defaults/environment DB settings, remote endpoints, Docker or system services.
"""
import argparse
import copy
import hashlib
import json
import os
from pathlib import Path
import stat
import subprocess
import time

TOOLS = Path(__file__).resolve().parents[1]
REPO = TOOLS.parents[1]
RESULTS = []
METRICS = []


def check(name, condition, detail=''):
    if not condition:
        raise AssertionError(name + ': ' + detail)
    RESULTS.append(name)
    print('PASS', name, flush=True)


def private(path, value):
    path.write_text(json.dumps(value, indent=2) if not isinstance(value, str) else value)
    path.chmod(0o600)
    return path


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('root', type=Path)
    a = ap.parse_args()
    root = a.root.resolve()
    assert str(root).startswith('/tmp/dla-fingerprint-validation.')
    assert (root / 'owned-test-instance').is_file()
    assert stat.S_IMODE(root.stat().st_mode) == 0o700
    lab_config = root / 'lab.json'
    lab = json.loads(lab_config.read_text())
    assert lab['root'] == str(root) and lab['repository'] == str(REPO)
    assert lab['port'] != 3306 and lab['socket'] == str(root / 'db.sock')

    def sql(*statements, db='library', user='root', secret='admin-password', action=None, **extra):
        spec = {'db': db, 'user': user, 'secret': secret,
                'statements': [{'sql': s} if isinstance(s, str) else {'sql': s[0], 'args': s[1]} for s in statements], **extra}
        if action:
            spec['action'] = action
        p = subprocess.run(['php', str(TOOLS / 'tests/lab.php'), str(lab_config)],
                           input=json.dumps(spec), text=True, capture_output=True)
        if p.returncode:
            raise RuntimeError('Lab SQL action failed: ' + p.stderr[:2000])
        return json.loads(p.stdout)

    identity = sql('SELECT @@datadir AS datadir, @@port AS port, VERSION() AS version, @@server_id AS server_id', db='mysql')[0][0]
    check('fresh exact MariaDB identity', identity == {'datadir': str(root / 'db') + '/', 'port': str(lab['port']), 'version': identity['version'], 'server_id': '891741'})
    sql('CREATE DATABASE library CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci',
        'CREATE DATABASE fp_migrated_test CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci',
        'CREATE DATABASE fp_types_test CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci',
        'CREATE DATABASE fp_perf_test CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci', db='mysql')
    reader_password = (root / 'reader-password').read_text()
    migrator_password = (root / 'migrator-password').read_text()
    sql(('CREATE USER fp_reader@localhost IDENTIFIED BY ?', [reader_password]),
        ("CREATE USER fp_reader@'127.0.0.1' IDENTIFIED BY ?", [reader_password]),
        ('CREATE USER fp_migrator@localhost IDENTIFIED BY ?', [migrator_password]), db='mysql')
    for db in ['library', 'fp_migrated_test', 'fp_types_test', 'fp_perf_test']:
        sql(f'GRANT SELECT ON `{db}`.* TO fp_reader@localhost',
            f"GRANT SELECT ON `{db}`.* TO fp_reader@'127.0.0.1'",
            f'GRANT ALL PRIVILEGES ON `{db}`.* TO fp_migrator@localhost', db='mysql')
    applied = sql(db='library', user='fp_migrator', secret='migrator-password', action='migrate', old=True)
    check('normal deployed migrator applies first ten unchanged files', len(applied) == 10)
    seed = [
        "INSERT INTO users (id,email,display_name,password_hash,role_id,is_active,last_login_at,created_at,updated_at) VALUES (1,'inactive@example.invalid','SYNTHETIC_INACTIVE','SYNTHETIC_HASH',1,0,NULL,'2026-01-01','2026-01-01'),(2,'owner@example.invalid','SYNTHETIC_所有者_🦉','SYNTHETIC_HASH',2,1,'2026-01-02','2026-01-01','2026-01-01')",
        "INSERT INTO authors (id,name,sort_name,birth_year,notes,created_by,created_at,updated_at) VALUES (1,'SYNTHETIC_作者','作者',-100,NULL,2,'2026-01-01','2026-01-01')",
        "INSERT INTO publishers VALUES (1,'SYNTHETIC_EDITORIAL','2026-01-01','2026-01-01')",
        "INSERT INTO works (id,title,subtitle,description,created_by,updated_by,created_at,updated_at) VALUES (1,'SYNTHETIC_雪_📚',NULL,'',2,2,'2026-01-01','2026-01-01')",
        "INSERT INTO work_authors VALUES (1,1,'author',1),(1,1,'editor',2)",
        "INSERT INTO metadata_records VALUES (1,'open_library','9780000000001','{\"label\":\"SYNTHETIC_雪\",\"null\":null,\"n\":123.450}',2,'2026-01-01')",
        "INSERT INTO editions (id,work_id,title,publisher_id,publication_year,page_count,format,isbn_13,metadata_record_id,created_by,updated_by,created_at,updated_at) VALUES (1,1,'SYNTHETIC_EDITION',1,2026,123,'hardcover','9780000000001',1,2,2,'2026-01-01','2026-01-01')",
        "INSERT INTO edition_contributors VALUES (1,1,'translator',3)",
        "INSERT INTO categories VALUES (1,NULL,'SYNTHETIC_CATEGORY','synthetic',NULL,'2026-01-01','2026-01-01')",
        "INSERT INTO work_categories VALUES (1,1)",
        "INSERT INTO locations VALUES (1,NULL,'SYNTHETIC_SITE','site',NULL,2,'2026-01-01','2026-01-01'),(2,1,'SYNTHETIC_SHELF','shelf','',2,'2026-01-01','2026-01-01')",
        "INSERT INTO collections VALUES (1,2,'SYNTHETIC_SHARED',NULL,'shared','2026-01-01','2026-01-01'),(2,2,'SYNTHETIC_PRIVATE','','private','2026-01-01','2026-01-01')",
        "INSERT INTO collection_items VALUES (1,1,1,2,'2026-01-01'),(2,1,2,2,'2026-01-01')",
        "INSERT INTO invitations (email,role_id,token_hash,invited_by,expires_at,created_at) VALUES ('invite@example.invalid',3,REPEAT('a',64),2,'2027-01-01','2026-01-01')",
        "INSERT INTO login_attempts (identifier_hash,ip_address,succeeded,attempted_at) VALUES (REPEAT('b',64),'192.0.2.1',0,'2026-01-01')",
        "INSERT INTO wishlist_items (user_id,edition_id,work_id,title,isbn_13,notes,created_at,updated_at) VALUES (2,1,1,'SYNTHETIC_WISH','9780000000001',NULL,'2026-01-01','2026-01-01')",
    ]
    for i in range(1, 53):
        seed.append(("INSERT INTO copies (id,edition_id,owner_user_id,location_id,inventory_code,purchase_price_cents,currency,notes,created_at,updated_at) VALUES (?,1,2,2,?,?,'EUR',NULL,'2026-01-01','2026-01-01')", [i, f'SYNTHETIC-{i:03}', 4294967295 if i == 52 else i]))
    seed.append("INSERT INTO loans (copy_id,borrower_name,loaned_on,returned_on,notes,created_by,returned_by,created_at,updated_at) VALUES (1,'SYNTHETIC_BORROWER','2026-01-01','2026-01-02',NULL,2,2,'2026-01-01','2026-01-02')")
    for i in range(1, 212):
        seed.append(("INSERT INTO audit_log (id,user_id,action,details,created_at) VALUES (?,2,'synthetic.event',?,'2026-01-01')", [i, json.dumps({'synthetic': '雪', 'n': i})]))
    covers = root / 'covers'
    (covers / 'aa').mkdir(parents=True, mode=0o700)
    key = 'aa/' + 'a' * 32 + '.jpg'
    original = covers / key
    thumb = covers / (key[:-4] + '.thumb.jpg')
    # Actual tiny JPEGs; generated only from an embedded public test pixel.
    import base64
    image = base64.b64decode('/9j/4AAQSkZJRgABAQAAAQABAAD/2wBDAP//////////////////////////////////////////////////////////////////////////////////////2wBDAf//////////////////////////////////////////////////////////////////////////////////////wAARCAABAAEDASIAAhEBAxEB/8QAFQABAQAAAAAAAAAAAAAAAAAAAAX/xAAUEAEAAAAAAAAAAAAAAAAAAAAA/8QAFQEBAQAAAAAAAAAAAAAAAAAABAX/xAAUEQEAAAAAAAAAAAAAAAAAAAAA/9oADAMBAAIRAxEAPwCwAB//2Q==')
    original.write_bytes(image)
    thumb.write_bytes(image)
    seed.append(("INSERT INTO covers (edition_id,storage_key,mime_type,width,height,byte_size,sha256,uploaded_by,created_at) VALUES (1,?,'image/jpeg',1,1,?,?,2,'2026-01-01')", [key, len(image), hashlib.sha256(image).hexdigest()]))
    sql(*seed)

    def config(db='library', source=False, template='source-config.example.json'):
        v = json.loads((TOOLS / template).read_text())
        v.update(host='127.0.0.1', port=lab['port'], database=db, username='fp_reader',
                 password_file=str(root / 'reader-password'), source=source, cover_root=str(covers))
        v['expected_identity'] = sql('SELECT DATABASE() AS db, @@port AS port, @@datadir AS datadir, @@hostname AS hostname, VERSION() AS version, CURRENT_USER() AS account, @@server_id AS server_id', db=db, user='fp_reader', secret='reader-password', tcp=True)[0][0]
        return v

    def capture(name, cfg, baseline=None, mode=None, expected=0, memory='32M'):
        cfg_file = private(root / (name + '-config.json'), cfg)
        output = root / (name + '.json' if mode != '--covers' else name + '.jsonl')
        args = ['php', '-d', 'memory_limit=' + memory, '-d', 'auto_prepend_file=' + str(TOOLS / 'tests/memory.php'), str(TOOLS / 'fingerprint.php'), str(cfg_file)]
        if baseline is not None:
            args.append(str(baseline))
        if mode:
            args.append(mode)
        metric_file = root / (name + '.time')
        start = time.monotonic()
        p = subprocess.run(['python3', str(TOOLS / 'tests/measure.py'), str(metric_file), *args], capture_output=True)
        private(root / (name + '.stderr'), p.stderr.decode(errors='replace'))
        output.write_bytes(p.stdout)
        output.chmod(0o600)
        elapsed = time.monotonic() - start
        METRICS.append({'name': name, 'elapsed_s': round(elapsed, 4), 'resource': json.loads(metric_file.read_text()), 'php_peak_bytes': int(p.stderr.decode().split('TEST_PHP_PEAK_BYTES=')[-1].strip()) if b'TEST_PHP_PEAK_BYTES=' in p.stderr else None, 'exit': p.returncode})
        if expected == 0:
            check(name, p.returncode == 0, p.stderr.decode(errors='replace'))
        else:
            check(name, p.returncode != 0 and b'Fingerprint failed;' in p.stderr)
            if mode != '--covers':
                check(name + ' no evidence emitted', not p.stdout)
            else:
                check(name + ' no completion marker', b'referenced_originals_and_thumbnails_verified' not in p.stdout)
        return output

    def compare(name, before, after, expected=0):
        p = subprocess.run(['python3', str(TOOLS / 'compare.py'), str(before), str(after)], capture_output=True, text=True)
        private(root / (name + '.comparison'), p.stdout + p.stderr)
        check(name, p.returncode == expected, p.stdout + p.stderr)
        return p.stdout

    cfg = config(source=True)
    source = capture('source', cfg)
    old = json.loads(source.read_text())
    check('all original tables nonempty', len(old['schema']) == 23 and all(t['count'] > 0 for t in old['all_tables'].values()))
    check('every original column fingerprinted', all(set(s['columns']) == set(old['all_tables'][t]['columns_sha256']) for t, s in old['schema'].items()))
    before_state = old['all_tables']
    same = capture('repeat', cfg, source)
    compare('same original exact match', source, same)
    check('collection leaves all database records unchanged', json.loads(same.read_text())['all_tables'] == before_state)
    grants = sql('SHOW GRANTS', user='fp_reader', secret='reader-password')[0]
    check('reader privileges SELECT only', all('ALL PRIVILEGES' not in next(iter(g.values())) for g in grants))
    for statement in ['UPDATE copies SET notes=notes WHERE 1=0', 'DELETE FROM copies WHERE 1=0', 'CREATE TABLE forbidden (id INT)']:
        try:
            sql(statement, user='fp_reader', secret='reader-password', tcp=True)
        except RuntimeError:
            check('SELECT-only account denies ' + statement.split()[0], True)
        else:
            check('SELECT-only account denies ' + statement.split()[0], False)
    bad_permission = private(root / 'public-config.json', cfg)
    bad_permission.chmod(0o644)
    denied = subprocess.run(['php', str(TOOLS / 'fingerprint.php'), str(bad_permission)], capture_output=True)
    check('nonprivate config refused without evidence', denied.returncode != 0 and not denied.stdout)
    bad_permission.chmod(0o600)
    # Same synthetic contents, exact dump clone including untouched history.
    bundle = Path(lab['bundle'])
    client = root / 'client.cnf'
    private(client, '[client]\nuser=root\npassword=' + (root / 'admin-password').read_text() + '\nsocket=' + str(root / 'db.sock') + '\n')
    dump = root / 'synthetic-clone.sql'
    with dump.open('wb') as f:
        subprocess.run([str(bundle / 'bin/mariadb-dump'), '--defaults-file=' + str(client), '--skip-lock-tables', '--skip-comments', 'library'], stdout=f, check=True)
    dump.chmod(0o600)
    with dump.open('rb') as f:
        subprocess.run([str(bundle / 'bin/mariadb'), '--defaults-file=' + str(client), 'fp_migrated_test'], stdin=f, check=True)
    restored_cfg = config('fp_migrated_test')
    restored = capture('clone-before-migrations', restored_cfg, source)
    compare('separate clone preserves every original cell', source, restored)
    applied = sql(db='fp_migrated_test', user='fp_migrator', secret='migrator-password', action='migrate', old=False)
    check('normal current migrator applies nine pending versions', len(applied) == 9)
    check('normal current migrator second run no-op', sql(db='fp_migrated_test', user='fp_migrator', secret='migrator-password', action='migrate', old=False) == [])
    mc = config('fp_migrated_test', template='migrated-config.example.json')
    migrated = capture('migrated-source-projection', mc, source)
    migrated_data = json.loads(migrated.read_text())
    check('migrated original columns and primary keys exactly preserved', migrated_data['original_tables'] == old['all_tables'])
    check('all 29 target tables inventoried', len(migrated_data['schema']) == 29)
    text = compare('migration additions require explicit reconciliation', source, migrated, 1)
    check('no original count key or cell mismatches after migrations', not any(f'{t} {c}\n' in text for t, d in old['all_tables'].items() for c in ['count', 'pk_sha256', *d['columns_sha256']]))
    expected_household = sql("SELECT id FROM households WHERE system_key='default'", db='fp_migrated_test')[0][0]['id']
    semantic = sql("SELECT COUNT(*) AS n FROM copies WHERE household_id=(SELECT id FROM households WHERE system_key='default')",
                   "SELECT user_id FROM household_members ORDER BY user_id",
                   "SELECT id, household_id FROM collections ORDER BY id",
                   'SELECT COUNT(*) AS n FROM schema_migration_attempts', db='fp_migrated_test')
    check('approved synthetic inventory membership collection backfills', semantic == [[{'n': '52'}], [{'user_id': '2'}], [{'id': '1', 'household_id': expected_household}, {'id': '2', 'household_id': None}], [{'n': '0'}]])
    approved = capture('approved-migrated-full', mc)
    approved_repeat = capture('approved-migrated-repeat', mc, approved)
    compare('approved migrated reference exact match', approved, approved_repeat)

    broken = copy.deepcopy(json.loads(approved.read_text()))
    broken['all_tables'].pop('copies')
    broken_file = private(root / 'incomplete-evidence.json', broken)
    compare('incomplete evidence refused', approved, broken_file, 2)
    truncated = private(root / 'truncated-evidence.json', '{"format":')
    compare('truncated evidence refused', approved, truncated, 2)
    # DML failures on old schema. Undo data only; history/checksums never edited.
    cases = [
        ('user-account-status', 'UPDATE users SET is_active=0 WHERE id=2', 'UPDATE users SET is_active=1 WHERE id=2'),
        ('user-role-change', 'UPDATE users SET role_id=3 WHERE id=2', 'UPDATE users SET role_id=2 WHERE id=2'),
        ('deleted-record', 'DELETE FROM login_attempts WHERE id=1', "INSERT INTO login_attempts VALUES (1,REPEAT('b',64),'192.0.2.1',0,'2026-01-01')"),
        ('unexpected-record', "INSERT INTO publishers VALUES (99,'SYNTHETIC_EXTRA','2026-01-01','2026-01-01')", 'DELETE FROM publishers WHERE id=99'),
        ('changed-value', "UPDATE copies SET purchase_price_cents=999 WHERE id=2", 'UPDATE copies SET purchase_price_cents=2 WHERE id=2'),
        ('null-empty', "UPDATE copies SET notes='' WHERE id=2", 'UPDATE copies SET notes=NULL WHERE id=2'),
        ('unicode-change', "UPDATE works SET title='SYNTHETIC_雨_📚' WHERE id=1", "UPDATE works SET title='SYNTHETIC_雪_📚' WHERE id=1"),
        ('primary-key-change', 'UPDATE login_attempts SET id=99 WHERE id=1', 'UPDATE login_attempts SET id=1 WHERE id=99'),
        ('audit-modified', "UPDATE audit_log SET action='synthetic.modified' WHERE id=2", "UPDATE audit_log SET action='synthetic.event' WHERE id=2"),
        ('audit-removed', 'DELETE FROM audit_log WHERE id=211', ("INSERT INTO audit_log (id,user_id,action,details,created_at) VALUES (211,2,'synthetic.event',?,'2026-01-01')", [json.dumps({'synthetic': '雪', 'n': 211})])),
        ('audit-unexpected', "INSERT INTO audit_log (id,user_id,action,created_at) VALUES (999,2,'synthetic.unexpected','2026-01-01')", 'DELETE FROM audit_log WHERE id=999'),
    ]
    relaxed = config(source=False)
    for name, change, undo in cases:
        sql(change)
        evidence = capture(name, relaxed, source)
        compare(name + ' detected', source, evidence, 1)
        sql(undo)
    for name, change, undo in [
        ('missing-assignment', 'UPDATE copies SET household_id=NULL WHERE id=2', f'UPDATE copies SET household_id={expected_household} WHERE id=2'),
        ('wrong-assignment', "INSERT INTO households (id,name,created_at,updated_at) VALUES (99,'SYNTHETIC_OTHER','2026-01-01','2026-01-01')", 'DELETE FROM households WHERE id=99'),
    ]:
        sql(change, db='fp_migrated_test')
        if name == 'wrong-assignment':
            sql('UPDATE copies SET household_id=99 WHERE id=2', db='fp_migrated_test')
        evidence = capture(name, mc, approved)
        compare(name + ' detected against approved reference', approved, evidence, 1)
        if name == 'wrong-assignment':
            sql(f'UPDATE copies SET household_id={expected_household} WHERE id=2', db='fp_migrated_test')
        sql(undo, db='fp_migrated_test')
    # Preserve the exact approved membership row (including its creation time).
    membership = sql('SELECT household_id,user_id,added_by,created_at FROM household_members', db='fp_migrated_test')[0][0]
    sql('DELETE FROM household_members WHERE user_id=2', db='fp_migrated_test')
    missing_member = capture('missing-membership', mc, approved)
    compare('missing approved membership detected', approved, missing_member, 1)
    sql(('INSERT INTO household_members (household_id,user_id,added_by,created_at) VALUES (?,?,?,?)', list(membership.values())), db='fp_migrated_test')

    # Inventory/identity/config fail closed, no valid JSON emitted.
    for field in cfg['expected_identity']:
        bad = copy.deepcopy(cfg)
        bad['expected_identity'][field] += '_WRONG'
        capture('wrong-identity-' + field, bad, expected=1)
    for name, modify in [
        ('unknown-config', lambda v: v.update(DB_MIGRATION_PASSWORD='SYNTHETIC_SECRET_MARKER')),
        ('wrong-history-manifest', lambda v: v['expected_migrations'].pop()),
        ('missing-config', lambda v: v.pop('username')),
        ('root-refused', lambda v: v.update(username='root')),
        ('no-secret-fallback', lambda v: v.update(password_file=str(root / 'missing-secret'))),
    ]:
        bad = copy.deepcopy(cfg)
        modify(bad)
        capture(name, bad, expected=1)
    sql('CREATE TABLE unexpected_table (id INT PRIMARY KEY) ENGINE=InnoDB')
    capture('unexpected-table', relaxed, source, expected=1)
    sql('DROP TABLE unexpected_table')
    sql('RENAME TABLE login_attempts TO missing_table')
    capture('missing-table', relaxed, source, expected=1)
    sql('RENAME TABLE missing_table TO login_attempts')
    sql('ALTER TABLE login_attempts DROP COLUMN succeeded')
    capture('missing-column', relaxed, source, expected=1)
    sql('ALTER TABLE login_attempts ADD COLUMN succeeded TINYINT(1) NOT NULL DEFAULT 0 AFTER ip_address')

    # Cover collection never writes files; source manifest comparison detects file changes.
    def file_state():
        return {str(p.relative_to(covers)): (p.stat().st_mode, p.stat().st_size, p.stat().st_mtime_ns, hashlib.sha256(p.read_bytes()).hexdigest()) for p in covers.rglob('*') if p.is_file() and not p.is_symlink()}

    files_before = file_state()
    cover_base = capture('covers-valid', cfg, mode='--covers')
    check('cover helper leaves content permissions mtime unchanged', files_before == file_state())
    cover_repeat = capture('covers-repeat', cfg, mode='--covers')
    check('cover inventories deterministic after sorting', sorted(cover_base.read_text().splitlines()) == sorted(cover_repeat.read_text().splitlines()))
    for name, path in [('missing-original', original), ('missing-thumbnail', thumb)]:
        saved = path.read_bytes()
        path.unlink()
        capture(name, cfg, mode='--covers', expected=1)
        path.write_bytes(saved)
    original.write_bytes(image + b'changed')
    capture('modified-original', cfg, mode='--covers', expected=1)
    original.write_bytes(image)
    thumb.write_bytes(image + b'changed')
    modified = capture('modified-thumbnail', cfg, mode='--covers')
    check('modified thumbnail detected by source inventory', sorted(modified.read_text().splitlines()) != sorted(cover_base.read_text().splitlines()))
    thumb.write_bytes(image)
    extra = covers / 'unexpected-file'
    extra.write_bytes(b'SYNTHETIC_EXTRA_FILE')
    extra_evidence = capture('unexpected-file', cfg, mode='--covers')
    check('unexpected added file appears in inventory', sorted(extra_evidence.read_text().splitlines()) != sorted(cover_base.read_text().splitlines()))
    extra.unlink()
    removed = capture('file-removed', cfg, mode='--covers')
    check('file removal restores source inventory', sorted(removed.read_text().splitlines()) == sorted(cover_base.read_text().splitlines()))
    link = covers / 'unexpected-symlink'
    link.symlink_to(original)
    capture('symlink-file', cfg, mode='--covers', expected=1)
    link.unlink()
    link.symlink_to(covers / 'aa', target_is_directory=True)
    capture('symlink-directory', cfg, mode='--covers', expected=1)
    link.unlink()
    root_link = root / 'covers-link'
    root_link.symlink_to(covers, target_is_directory=True)
    bad_root = copy.deepcopy(cfg)
    bad_root['cover_root'] = str(root_link)
    capture('symlink-cover-root', bad_root, mode='--covers', expected=1)
    root_link.unlink()
    original.unlink()
    original.symlink_to(thumb)
    capture('symlink-referenced', cfg, mode='--covers', expected=1)
    original.unlink()
    original.write_bytes(image)
    sql("UPDATE covers SET storage_key='../outside.jpg' WHERE id=1")
    capture('traversal-reference', cfg, mode='--covers', expected=1)
    sql(('UPDATE covers SET storage_key=? WHERE id=1', [key]))
    try:
        sql(('INSERT INTO covers (edition_id,storage_key,mime_type,width,height,byte_size,sha256,created_at) VALUES (1,?,\'image/jpeg\',1,1,?,?,\'2026-01-01\')', [key, len(image), hashlib.sha256(image).hexdigest()]))
    except RuntimeError:
        check('duplicate cover reference rejected by original unique constraint', True)
    else:
        check('duplicate cover reference rejected by original unique constraint', False)

    # Additional type table is isolated from the unchanged original-schema test.
    sql('CREATE TABLE audit_log (id BIGINT UNSIGNED PRIMARY KEY) ENGINE=InnoDB',
        'CREATE TABLE schema_migrations (version VARCHAR(191) PRIMARY KEY, checksum CHAR(64), applied_at DATETIME) ENGINE=InnoDB',
        'CREATE TABLE type_probe (id INT PRIMARY KEY, nullable_value BLOB NULL, binary_value VARBINARY(32), big_value BIGINT UNSIGNED, decimal_value DECIMAL(30,10), float_value DOUBLE, ts TIMESTAMP(6), dt DATETIME(6), text_value TEXT, json_value JSON) ENGINE=InnoDB', db='fp_types_test')
    sql("INSERT INTO type_probe VALUES (2,NULL,UNHEX('00FF800041'),18446744073709551615,12345678901234567890.1234567890,1.23456789,'2026-01-02 03:04:05.123456','2026-01-02 03:04:05.654321','SYNTHETIC_雪_🦉', '{\"a\":null,\"b\":\"雪\"}'),(1,'',UNHEX('0000'),0,-0.0000000001,-1e-90,'2026-01-01 00:00:00.000001','2026-01-01 00:00:00.999999','', '{}')", db='fp_types_test')
    tc = config('fp_types_test')
    tc['expected_tables'] = ['audit_log', 'schema_migrations', 'type_probe']
    tc['expected_migrations'] = []
    types = capture('types-original', tc)
    types_repeat = capture('types-repeat', tc)
    # Empty migration history cannot be projected with the current helper; compare full deterministic hashes.
    check('binary bigint decimal fractional timestamp JSON deterministic', json.loads(types.read_text())['all_tables'] == json.loads(types_repeat.read_text())['all_tables'])
    sql("UPDATE type_probe SET binary_value=UNHEX('00FF800042') WHERE id=2", db='fp_types_test')
    changed = capture('binary-change', tc)
    check('binary mutation changes per-column digest', json.loads(types.read_text())['all_tables']['type_probe']['columns_sha256']['binary_value'] != json.loads(changed.read_text())['all_tables']['type_probe']['columns_sha256']['binary_value'])
    compare('binary change comparator detects mismatch', types, changed, 1)

    def frame(v):
        if v is None:
            return b'N;'
        if isinstance(v, str):
            v = v.encode()
        return b'V' + str(len(v)).encode() + b':' + v + b';'
    known = {
        'nullable_value': [b'', None],
        'binary_value': [bytes.fromhex('0000'), bytes.fromhex('00ff800041')],
        'big_value': ['0', '18446744073709551615'],
        'decimal_value': ['-0.0000000001', '12345678901234567890.1234567890'],
        'ts': ['2026-01-01 00:00:00.000001', '2026-01-02 03:04:05.123456'],
        'dt': ['2026-01-01 00:00:00.999999', '2026-01-02 03:04:05.654321'],
        'text_value': ['', 'SYNTHETIC_雪_🦉'],
    }
    for column, values in known.items():
        stream = b''.join(frame(frame(str(i))) + frame(value) for i, value in enumerate(values, 1))
        check('independent known-byte digest ' + column, hashlib.sha256(stream).hexdigest() == json.loads(types.read_text())['all_tables']['type_probe']['columns_sha256'][column])
    # Increasing payload size proves helper succeeds below result-set size memory limit.
    sql('CREATE TABLE audit_log (id BIGINT UNSIGNED PRIMARY KEY) ENGINE=InnoDB',
        'CREATE TABLE schema_migrations (version VARCHAR(191) PRIMARY KEY, checksum CHAR(64), applied_at DATETIME) ENGINE=InnoDB',
        'CREATE TABLE payloads (id INT PRIMARY KEY, payload MEDIUMBLOB) ENGINE=InnoDB', db='fp_perf_test')
    pc = config('fp_perf_test')
    pc['expected_tables'] = ['audit_log', 'payloads', 'schema_migrations']
    pc['expected_migrations'] = []
    sql('INSERT INTO payloads VALUES (1,REPEAT(\'x\',8192))', db='fp_perf_test')
    capture('perf-one-row', pc, memory='16M')
    for count in [1, 2, 4, 8, 16, 32, 64, 128, 256, 512, 1024, 2048, 4096]:
        sql(f'INSERT INTO payloads SELECT id+{count},payload FROM payloads', db='fp_perf_test')
    large = capture('perf-8192-rows-64MiB', pc, memory='16M')
    check('64MiB result streamed under 16MiB PHP limit', json.loads(large.read_text())['all_tables']['payloads']['count'] == 8192)

    control = root / 'buffered-control.php'
    private(control, (TOOLS / 'fingerprint.php').read_text().replace('PDO::MYSQL_ATTR_USE_BUFFERED_QUERY => false', 'PDO::MYSQL_ATTR_USE_BUFFERED_QUERY => true'))
    control_result = subprocess.run(['php', '-d', 'memory_limit=16M', str(control), str(root / 'perf-8192-rows-64MiB-config.json')], capture_output=True)
    check('buffered positive control exceeds 16MiB limit', control_result.returncode != 0 and not control_result.stdout)
    # General log is test-instance-local; trace only reader connections for read-only SQL.
    log_text = (root / 'general.log').read_text(errors='replace')
    reader_ids = set()
    reader_queries = []
    for line in log_text.splitlines():
        import re
        m = re.search(r'\s(\d+)\s+(Connect|Query|Prepare|Execute|Close stmt|Quit)\s*(.*)', line)
        if not m:
            continue
        thread, command, query = m.groups()
        if command == 'Connect' and query.startswith('fp_reader@'):
            reader_ids.add(thread)
        elif thread in reader_ids and command in ('Query', 'Prepare', 'Execute'):
            reader_queries.append(query)
    check('reader SQL trace captured', len(reader_queries) > 100)
    denial_probes = {'UPDATE copies SET notes=notes WHERE 1=0', 'DELETE FROM copies WHERE 1=0', 'CREATE TABLE forbidden (id INT)'}
    reader_queries = [q for q in reader_queries if q not in denial_probes]
    allowed = ('SELECT ', 'SET ', 'START TRANSACTION ', 'ROLLBACK', 'SHOW GRANTS')
    check('reader SQL trace contains no DDL DML migration commands', all(q.upper().startswith(allowed) for q in reader_queries))
    check('collector never opens migrator root connection', all('fp_migrator' not in q and 'IDENTIFIED BY' not in q for q in reader_queries))
    # All evidence output is synthetic hashes/metadata, with no sentinel records/secrets.
    forbidden = [reader_password.encode(), migrator_password.encode(), b'SYNTHETIC_HASH', 'SYNTHETIC_所有者'.encode(), 'SYNTHETIC_雪_📚'.encode(), b'owner@example.invalid', b'SYNTHETIC_SECRET_MARKER']
    artifacts = [p for p in root.iterdir() if p.suffix in ('.json', '.jsonl', '.stderr', '.comparison') and not p.name.endswith('-config.json') and p.name != 'lab.json']
    check('no credentials or raw synthetic personal cells in evidence', all(not any(token in p.read_bytes() for token in forbidden) for p in artifacts))
    check('all evidence files private', all(stat.S_IMODE(p.stat().st_mode) == 0o600 for p in artifacts))
    private(root / 'results.json', {'passed': RESULTS, 'metrics': METRICS, 'identity': identity})
    print('TOTAL PASS', len(RESULTS), flush=True)


if __name__ == '__main__':
    os.umask(0o077)
    main()
