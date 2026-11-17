# Synthetic functional validation — 2026-11-16

**Result: 135 named harness checks passed after corrections.** These are dedicated
checks, not a PHPUnit count. No production server, normal native database,
production credential/backup/environment, Docker, SSH or Cloudflare was accessed.
No application/migration file changed, household feature was activated, or Git
commit/staging/branch/worktree operation performed. The nine migrations ran only
on the disposable synthetic clone; no application was started.

## Exact isolated environment

| Item | Used |
|---|---|
| Native MariaDB | Official portable `mariadb-11.4.13-linux-systemd-x86_64` bundle |
| Archive SHA-256 | `3cebf63914df3154b7cb6d548337eb2be42c773aeb641110446b72e2746cfed7`, matched official HTTPS checksum list |
| Private root | `/tmp/dla-fingerprint-validation.AeTcHaLh`, mode 0700 |
| Fresh datadir | `/tmp/dla-fingerprint-validation.AeTcHaLh/db` |
| Listener | `127.0.0.1:33974` only, skip-name-resolve; no normal DB port |
| Unix socket / PID file | Private root's `db.sock` / `db.pid` |
| Identity | Exact datadir/port, `server_id=891741`, MariaDB `11.4.13-MariaDB-log`; `-log` is the general-log suffix |
| Client | PHP 8.4.27, PDO mysqlnd 8.4.27; Python 3.13 |
| Schemas | `library` (synthetic source), `fp_migrated_test`, `fp_types_test`, `fp_perf_test`, all on the fresh instance |
| Credentials | Fresh random admin, `fp_migrator`, and `fp_reader` passwords; collector uses only SELECT reader at 127.0.0.1 |
| DB resources | 64 MiB InnoDB pool, 32 MiB redo log, max 12 connections, performance_schema off |
| Configuration | Explicit `--no-defaults`, basedir/datadir/socket/PID/log paths and private JSON; no .env files |
| Storage | Workstation `/tmp` is tmpfs; performance is not production disk/CPU evidence |

The initial sandbox startup stalled before its listener appeared. The scoped
network-capable startup then succeeded; DB-connected tests ran with the necessary
sandbox approval and exact endpoint guards. A diagnostic second startup attempt
was unsuccessful; no alternate/normal DB was used. Normal SQL shutdown and the
server process's exit 0 were verified before removing test resources.
The earlier test directories contained logs but no reusable binaries. A fresh
bundle was downloaded and extracted privately, without package installation or
system service changes. These setup issues are not fingerprint failures.

## Original and migrated schemas

The deployed `aee3f3d` normal Migrator was materialized into the private lab and
used with byte-identical first-ten migration files and MariaDB override. This
creates the genuine 23-table old schema without the later attempt journal;
no manual migration-history insertions/checksum changes were used.

All 23 tables were populated, and every one of their **196 columns** was included
in per-column fingerprints. Synthetic fixtures included two users (inactive ID 1,
active signed-in owner ID 2), all three seeded roles, 52 copies owned by ID 2,
211 audit events, bibliography/contributors/categories/metadata, collections and
items, invitations, login attempts, locations, returned loan history, wishlist,
settings, and a cover. NULL, empty and Unicode strings, numeric/date fields,
JSON and generated fields were represented. Counts, ordered PKs and all original
column digests matched repeat captures.

A logical dump of this **synthetic database only** was restored to the separate
`fp_migrated_test` schema, preserving history and applied_at exactly. It matched
source before upgrading. The current normal migrator then applied exactly the
nine remaining versions; a second invocation applied none. All original PKs and
columns matched the source projection, while all 29 target tables and added
columns were inventoried. The attempt journal was empty.

Independent read-only synthetic assertions verified all 52 copies assigned to
the default household, only active previously-signed-in user 2 added as member,
shared collection assigned and private collection left NULL. An approved full
migrated capture matched a second capture exactly. Source→migrated comparison
exits **1**, explicitly reports schema/additions, and confirms original PKs/columns
match. It never silently treats new household contents as approved.

A separate type-probe schema exercised BLOB/VARBINARY with NUL/0xff/0x80, unsigned
BIGINT max, DECIMAL(30,10), DOUBLE, TIMESTAMP(6), DATETIME(6), Unicode and JSON.
Independent Python known-byte digests matched NULL/empty, binary, bigint, decimal,
fractional timestamps and Unicode. Repeated full type fingerprints were stable;
binary mutation caused a per-column mismatch and comparator failure.

## Deliberate-failure and cover results

| Test | Result |
|---|---|
| Account status/role changes; ordinary value/numeric changes | Comparator exit 1 |
| Deleted/inserted records; changed PK | Comparator exit 1 |
| NULL→empty; Unicode and binary mutation | Comparator exit 1 |
| Modified/deleted original audit event; unexpected appended event | Comparator exit 1; appended events remain visible in full evidence |
| Missing/wrong household assignment; missing approved membership | Comparator exit 1 against approved migrated reference |
| Missing/extra table; missing projected column | Collection nonzero, no DB evidence emitted |
| Wrong db/port/datadir/hostname/version/account/server ID | Collection nonzero, no DB evidence emitted |
| Missing/unknown config, root username, missing secret, wrong history manifest | Nonzero with generic diagnostic; no DB evidence emitted |
| Config mode 0644 | Refused without evidence |
| Truncated/incomplete evidence | Comparator exit 2 |
| Valid original JPEG and derived thumbnail | References validated, repeated sorted inventories identical |
| Missing original/thumbnail; changed original content | Nonzero, no completion marker |
| Changed thumbnail content | Inventory differs; no authoritative DB thumbnail digest exists |
| Extra file, addition/removal | Every file inventoried; source manifest comparison detects the change |
| File/directory/root/referenced symlinks; traversal storage_key | Nonzero, no completion marker |
| Duplicate storage_key reference | Rejected by original schema's unique constraint; this is not a claim of independent duplicate detection on an unconstrained schema |
| Cover collection mutation | Content, mode, size and mtime unchanged; no deletion/rewriting by helper |

Cover streams can have partial lines before a late failure, but exit is nonzero,
a generic error is emitted and the success summary is absent. The runbook's
success-only `.partial` promotion remains mandatory. An unexpected unreferenced
file is inventoried rather than automatically deleted/rejected. File manifest
comparison and owner reconciliation are required; collection alone does not know
an approved expected file set.

## Read-only, privacy and credential boundaries

The reader has SELECT-only database privileges (plus normal account USAGE), no
DDL, DML or migration rights. Explicit UPDATE/DELETE/CREATE probes were denied.
The dedicated instance's general log was inspected for reader connections:
collector statements were SELECT/session SET/READ ONLY transaction/ROLLBACK.
Harness SHOW GRANTS and the three explicit denied permission probes were
identified separately. The helper did not open admin/migrator connections.
Source collection/repeat fingerprints matched every table, demonstrating no row
state changes; inventory stayed at 23 tables with no attempt journal creation.
The SQL trace supplies the independent statement-level check.

Admin/root and migration credentials were used only by the isolated **test
harness** to initialize, migrate and deliberately alter synthetic records, never
by collection. Root username and missing-secret cases failed without fallback.
No production secret or data was supplied to any process.

All capture outputs/configs used private files (0600) under the private directory.
Evidence/stderr/comparison outputs were checked for the random test credentials,
password-hash sentinel and synthetic personal record markers: none appeared.
Test setup logs/dump naturally contained synthetic fixture SQL and were not
production fingerprint evidence; they were removed with the test root.

## Measured performance

Elapsed values below measure the PHP child, including its startup and DB work,
using Python wait4/time.monotonic. PHP allocated peak was injected only by the
separate test auto_prepend module; production helper contains no instrumentation.
RSS includes PHP/shared native libraries, so it exceeds PHP allocated heap.
These are single-run observations on synthetic data, not a production SLA.

| Capture | PHP wall seconds | Peak PHP allocation | Peak process RSS KiB |
|---|---:|---:|---:|
| 23-table source | 0.087 | 2 MiB | 39,032 |
| 29-table source-column projection | 0.125 | 2 MiB | 38,960 |
| Cover validation/inventory | 0.099 | 2 MiB | 38,856 |
| One 8 KiB payload row | 0.071 | 2 MiB | 38,904 |
| 8,192 × 8 KiB payload rows (64 MiB) | 0.667 | 2 MiB | 38,864 |

The large capture succeeded at `memory_limit=16M`. A test-only copy with PDO
buffering enabled failed under the same limit, emitting no valid DB evidence.
This demonstrates that the shipping helper streams this workload rather than
retaining its 64 MiB result set. Memory remains proportional to the largest
single row plus metadata/hash contexts; arbitrarily large BLOBs are not certified.

## Corrections and files

* `fingerprint.php`: sort discovered table metadata with strcmp before comparing
  the byte-sorted manifest. MariaDB's metadata collation sorts underscores
  differently; the original code rejected a valid old schema. Hash protocol and
  row/PK ordering are unchanged.
* `compare.py`: validate complete schema/table/column digest inventories so a
  malformed evidence file cannot silently omit a table. Report original-column
  preservation explicitly when added schema still requires reconciliation.
* `README.md`: supersede pending-functional-test wording, link this evidence and
  retain owner-only live checks and container-route limitations.
* Dedicated tests: `tests/run.py`, `lab.php`, `measure.py`, `memory.php`,
  `shutdown.php`, and sanitized `validation-results.json`.
* Added this report. Both configuration templates are unchanged.

No existing application/test fixture/migration code was edited. Changes remain
unstaged/uncommitted. Final PHP syntax, Python syntax, JSON and whitespace checks
also passed. No PHPUnit or destructive application test fixtures were invoked.

## Readiness and remaining limits

**Native helper/comparator are functionally ready for owner-executed collection
with the documented gates.** This is not authorization to access production.
Owner still verifies live image/DB identity and complete SELECT visibility,
effective grants, existing secret readability as UID 82, stopped writers/no DDL,
private evidence location and measured resource budget. The disposable Docker
route was statically reviewed, **not run**: no Docker was used on the workstation.
Its image/UID/mount/network/container behavior remains an owner execution gate.
PHP 8.3, other PDO clients, production hardware/size and hostile concurrent
file/DDL replacement races were not functionally certified.

Source hashes cannot infer the correct value of newly introduced household
fields. Backfills need explicit semantic/ID-ledger review; subsequent captures
can then be compared to the approved full migrated reference. The comparator
keeps exit 1 for schema/addition differences even when old cells are preserved.
It does not claim an automatic migration approval policy. Whole-table digests
identify a mismatching column, not the exact offending row.

Schema metadata fingerprints do not certify all indexes/FKs/triggers/defaults;
retain the separate owner-reviewed definition checks. Filesystem atime/server
logging may change during reads. Unkeyed hashes/counts stay private. Household
activation remains prohibited; production deployment remains unchanged.

## Cleanup

The cleanup helper rechecked exact datadir, port, server ID, version, PID-file
path and loopback bind, and required no other clients. It issued SQL SHUTDOWN;
the server logged normal completion, its process returned 0, and the socket/PID
files disappeared. Only the test-created private root (bundle/archive, datadir,
credentials, covers, dump, logs and evidence) and generated test bytecode were
removed. Sanitized pass names and timing/RSS/heap evidence remain in
`tests/validation-results.json`. No earlier test directories or normal services
were cleaned up or modified.
