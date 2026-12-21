# Production fingerprint preparation — NOT EXECUTED

Prepared 2026-11-16; synthetic functional validation subsequently completed.
See [functional results](FUNCTIONAL_VALIDATION.md): 135 named checks passed after
correcting metadata sorting and incomplete-evidence validation. This directory
supplies reviewed tools, not permission to
access production. During initial preparation, no source fingerprint, Docker command, DB query, migration,
backup, restore, privilege operation or activation was executed. Household
activation remains prohibited. The owner alone runs any later server procedure.

## Assessment and scope

Appendix B of `docs/FINAL_H1_H4_AUDIT.md` dynamically discovers columns/PKs and
therefore does not require household columns or the new attempt journal. Its
NULL/hex/JSON framing distinguishes NULL, empty and arbitrary bytes; its UTC
session, string fetches, PK ordering and PK-bound per-column digests are sound
for the supported engine/driver. It invokes no application services, DDL or DML.
However, default PDO buffering can hold an entire table, connection/schema
identity is not verified, baseline mode ignores extra objects, exceptions can
leak diagnostics, and audit additions change whole-table digests. It also lacks
an executable cover procedure. Do not use that snippet unchanged on source.

The replacement is standalone PHP 8.3/8.4, PDO/mysql only. It discovers actual
columns, checks the exact configured table set (including views/unexpected
objects), requires InnoDB/PKs, and pins migration versions/checksums **before
hashing domain tables**. Neither `migrate:status` nor Console is used: newer
status code can CREATE bookkeeping tables. Absent `schema_migration_attempts`
is normal on the 23-table source. The source guard also requires library,
MariaDB 11.4.13, 10 migrations, 52 distinct PKs spanning 1–52 and owner 2.
211 audit rows is a historical observation, never an identity invariant.

Templates derive the 10/19 ordered migrations with the MariaDB wishlist override;
all first-10 SQL bytes were statically compared with aee3f3d. They are expected
manifests, not observations of production. Source has 23 tables; complete target
has 29, including both migration bookkeeping tables. Wrong/extra/missing tables,
unknown histories and checksum mismatches fail closed. A wrong-owner/copy-count
failure requires owner investigation and a separately reviewed baseline change,
not weakening a guard to get a successful run.

## Safety and identity prerequisites — stop until satisfied

* Owner approves execution/window, private evidence retention and resource budgets.
  Confirm image provenance is aee3f3d (full Git SHA/image content ID separately),
  PHP CLI/PDO support and the existing MariaDB 11.4.13 server. An image tag alone
  is insufficient. No image pull/build/install is proposed.
* Record the exact local Docker socket, running application and DB container IDs,
  immutable application image ID, existing **internal backend network**, DB DNS
  name/port, runtime account and matched account host. Verify the host mount
  `/opt/digital-library-data/mysql` maps to the DB's reported container datadir
  (typically `/var/lib/mysql/`; do not put the host path in SQL identity).
* Privately inspect existing effective grants/roles with the runtime account;
  confirm SELECT covers **all** library objects, including schema_migrations and
  metadata visibility. Information_schema cannot detect objects hidden from this
  user. Owner must establish completeness independently. Use an existing SELECT-only
  account if already provisioned with the necessary visibility/connectivity;
  otherwise use the existing non-root **runtime** account under READ ONLY.
  Runtime may possess DML; this script never invokes it. Never use ops, root,
  migration credentials, or alter DB permissions. Stop if existing accounts lack
  access. Confirm effective identity is not a migration/admin account; refusing
  username `root` alone does not prove least privilege.
* Establish exact identity values using an already approved private read-only
  client/inspection, not new root access. The query is:

  ```sql
  SELECT DATABASE() AS db, @@port AS port, @@datadir AS datadir,
         @@hostname AS hostname, VERSION() AS version,
         CURRENT_USER() AS account, @@server_id AS server_id;
  ```

  Populate `expected_identity` in its template key order with **string** values.
  Checks are performed on the same connection later used for collection. The
  container name/IP, datadir string and server_id alone are not authentication;
  owner-controlled daemon/network/container/mount and secret provenance complete
  the identity check. Keep endpoint stable; repeat after replacement/restart.
* Inspect actual old-schema metadata against the 10 released SQL files, and
  confirm no partial DDL/unexplained changes. Fingerprints also retain column
  type/nullability/charset/collation/generated-expression metadata. They do not
  prove complete index/FK/default/check/trigger definitions; separately retain
  private SHOW CREATE TABLE results and routine/trigger/event inventory using
  the existing approved read-only client. Resolve unexplained objects first.
* Confirm all web/CLI/cron/queue/metadata/cover/old-release writers are quiescent,
  and no DDL runs, using the separately approved owner procedure. This document
  does not stop/restart services or create maintenance files. A repeatable-read
  snapshot alone does not align DB evidence, files and a later backup. Do not
  invoke backup:create as part of this preparation.
* Native synthetic functional validation passed on a fresh isolated MariaDB
  11.4.13 instance; see [results and limits](FUNCTIONAL_VALIDATION.md). This clears
  the earlier native functional-test prerequisite. Live production identity,
  grants, secret permissions, capacity/window and the proposed Docker execution
  route remain owner checks; no Docker or production execution was performed.

## Owner-only execution on the existing Docker server

Safest proposed container-only route: create a disposable restricted CLI container
from the **already installed, verified deployed image ID**, override its entrypoint
with PHP, attach only the existing internal backend network, and bind only reviewed
helper/config, the existing runtime secret and covers read-only. This changes no
running container configuration, deployed file, DB permission or application code.
It does create/remove a temporary Docker container and reads production. It must
be reviewed/authorized; its actual container behavior remains untested. Native
helper behavior has been validated on the isolated synthetic lab. Do not use `compose run ops`
(which mounts migration secrets), `docker cp` into a deployed container, application
boot, or its default entrypoint. A verified existing native PHP CLI with approved
connectivity is an alternative; do not install tooling or publish the DB port.

All commands below are **for the owner on the Docker server, not this workstation**.
Place the reviewed artifacts there through the owner's normal manual process.
Do not run this document as one unattended script: prerequisites are stop gates.
Commands assume Bash, local Docker daemon, no user-namespace remapping (verify it),
existing runtime secret readable as 82:82, and existing host tools. Never print
full inspect/config/environment output, passwords, source rows or secret files.

```bash
set -euo pipefail
set +x
umask 077
# Owner fills these from private, verified inventory; no topology defaults.
: "${FP_SOCKET:?verified local Docker socket path}"
: "${FP_APP_CONTAINER:?verified deployed application container ID}"
: "${FP_DB_CONTAINER:?verified existing database container ID}"
: "${FP_BACKEND_NETWORK:?verified existing internal backend network name}"
: "${FP_RUNTIME_SECRET:?verified existing runtime password host file}"
: "${FP_REVIEWED_DIR:?private directory containing reviewed helper and templates}"
test -S "$FP_SOCKET"
test -f "$FP_RUNTIME_SECRET"
fp_docker() {
  env -u DOCKER_CONTEXT -u DOCKER_HOST -u DOCKER_TLS_VERIFY -u DOCKER_CERT_PATH \
    docker --host "unix://$FP_SOCKET" "$@"
}
# Restricted inspect fields only; owner checks these privately.
fp_docker inspect --format '{{.Id}} {{.Image}} {{.Config.User}}' "$FP_APP_CONTAINER"
fp_docker inspect --format '{{range .Mounts}}{{.Source}} -> {{.Destination}}{{println}}{{end}}' "$FP_DB_CONTAINER"
fp_docker network inspect --format '{{.Name}} internal={{.Internal}}' "$FP_BACKEND_NETWORK"
FP_IMAGE_ID="$(fp_docker inspect --format '{{.Image}}' "$FP_APP_CONTAINER")"
# STOP: prove this image is aee3f3d, network is the correct internal backend,
# DB mount is /opt/digital-library-data/mysql, and no userns remap is in effect.

# Private host evidence, outside /opt/digital-library, Git, and public directories.
# Owner verifies HOME is private and not inside a checkout or web directory.
FP_EVIDENCE="$(mktemp -d "$HOME/dla-fingerprint.XXXXXXXX")"
chmod 0700 "$FP_EVIDENCE"
install -m 0600 "$FP_REVIEWED_DIR/fingerprint.php" "$FP_EVIDENCE/fingerprint.review.php"
install -m 0600 "$FP_REVIEWED_DIR/source-config.example.json" "$FP_EVIDENCE/source-config.json"
install -m 0600 "$FP_REVIEWED_DIR/compare.py" "$FP_EVIDENCE/compare.py"
# Edit only this private JSON using the owner's editor. Replace every REPLACE
# value, preserve the expected source inventories, set host/port and exact identity.
# password_file stays /run/secrets/db_password; no password in JSON or arguments.
"${EDITOR:-vi}" "$FP_EVIDENCE/source-config.json"
# Private bind inputs readable by the confirmed container UID; outputs stay host-owned.
# These new files alone change ownership; never chown deployed files or secrets.
sudo install -o 82 -g 82 -m 0400 "$FP_EVIDENCE/fingerprint.review.php" "$FP_EVIDENCE/fingerprint.php"
sudo install -o 82 -g 82 -m 0400 "$FP_EVIDENCE/source-config.json" "$FP_EVIDENCE/run-config.json"
sha256sum "$FP_EVIDENCE/fingerprint.review.php" "$FP_EVIDENCE/source-config.json" \
  > "$FP_EVIDENCE/reviewed-inputs.sha256"
# File binds permit UID 82 to read inputs without opening the owner-only host parent.
fp_capture() {
  fp_docker run --rm --pull=never --read-only --user 82:82 \
    --cap-drop=ALL --security-opt=no-new-privileges:true \
    --pids-limit=32 --memory=192m --memory-swap=192m --cpus=0.5 \
    --network "$FP_BACKEND_NETWORK" --entrypoint php \
    --mount "type=bind,src=$FP_EVIDENCE/fingerprint.php,dst=/review/fingerprint.php,readonly" \
    --mount "type=bind,src=$FP_EVIDENCE/run-config.json,dst=/review/config.json,readonly" \
    --mount "type=bind,src=$FP_RUNTIME_SECRET,dst=/run/secrets/db_password,readonly" \
    --mount 'type=bind,src=/mnt/bravina-shared/digital-library/covers,dst=/covers,readonly' \
    "$FP_IMAGE_ID" -d memory_limit=128M -d display_errors=0 -d log_errors=0 \
    /review/fingerprint.php /review/config.json "$@"
}
# Optional compatibility-only CLI probe: no DB connection, no application startup.
fp_docker run --rm --pull=never --network none --read-only --user 82:82 \
  --cap-drop=ALL --security-opt=no-new-privileges:true --entrypoint php \
  "$FP_IMAGE_ID" -r 'exit(PHP_VERSION_ID >= 80300 && extension_loaded("pdo_mysql") ? 0 : 1);'
# STOP: approved window, all writers quiescent, functional lab checks and budgets done.
if fp_capture > "$FP_EVIDENCE/source.json.partial" 2> "$FP_EVIDENCE/source.stderr"; then
  mv "$FP_EVIDENCE/source.json.partial" "$FP_EVIDENCE/source.json"
else
  printf '%s\n' 'Capture failed; partial output is not evidence.' >&2
  exit 1
fi
# Separate cover-file capture, same quiescent window. Never regenerate thumbnails.
if fp_capture --covers > "$FP_EVIDENCE/covers.jsonl.partial" 2> "$FP_EVIDENCE/covers.stderr"; then
  LC_ALL=C sort -T "$FP_EVIDENCE" "$FP_EVIDENCE/covers.jsonl.partial" \
    > "$FP_EVIDENCE/covers.sorted.jsonl"
else
  printf '%s\n' 'Cover validation failed; partial output is not evidence.' >&2
  exit 1
fi
sha256sum "$FP_EVIDENCE/source.json" "$FP_EVIDENCE/covers.sorted.jsonl" \
  > "$FP_EVIDENCE/evidence.sha256"
```

The numeric limits above are conservative **proposed lab starting limits**, not
measured safe production capacity. Owner must approve adequate headroom on the
old CPU/shared server. Do not invoke Docker with an inherited remote context.
Existing secret bind visibility/permissions and `--memory-swap` support must be
verified; stop on failure, never relax protections reflexively. No DB datadir,
backups, migration secret, Docker socket or application storage is mounted in the
helper. No host PHP, Composer, Docker install, image pull or Compose change occurs.
Host sudo above is used only to prepare new private input files; DB root is never
used. Docker daemon access itself is privileged and owner-only. Use the owner's
existing approved local Docker access, not new group/permission changes.

## Output, encoding, memory and performance

`source.json` contains format/encoding version, UTC completion time, private
server identity, actual schema column metadata, migration versions/checksums,
audit high-water ID, full-table and original-projection counts/PK SHA-256/per-column
SHA-256. It contains no raw PK lists, cells, passwords, storage keys or personal
records. Count + ordered PK digest is evidence of the exact PK sequence, not an
export of IDs. Empty tables have the SHA-256 of the empty stream. Hashes/counts
and schema metadata remain confidential; low-entropy fields can be guessed from
unkeyed hashes. Do not publish evidence or send it to Codex.

Protocol v2 intentionally differs from Appendix B's hex/JSON digests: recapture
both sides with exactly this reviewed helper/PHP/PDO/engine protocol. NULL is
`N;`; non-NULL bytes are `V<byte-length>:<bytes>;`; keys and key/value streams
are length-framed. `character_set_results=binary` avoids text transcoding;
stringified fetches avoid PHP numeric rounding; decimal/bigint remain strings,
binary/NUL/invalid UTF-8 are hashed directly, timestamps are read in UTC, and
composite PK order is the server's PRIMARY index order under its original
collations. FLOAT/DOUBLE evidence is the server's returned text, not raw on-disk
IEEE bytes; pin the engine/driver/session behavior for reproducibility. Record
PHP/PDO versions privately (also recorded in DB evidence and required to match
by the comparator). SQL mode is pinned to the application's explicit mode list;
session mode/time zone/result encoding are recorded and compared. CHAR padding
follows MariaDB's SQL retrieval semantics with PAD_CHAR_TO_FULL_LENGTH off;
these are logical cell fingerprints, not physical page/record hashes.
Changed column types/collations are reported and
must be reviewed; a matching cell hash is not proof of equivalent schema.

PDO buffering and multi-statements are disabled. Only one row plus column hash
contexts and small metadata/results are held. Metadata fetchAll is intentional;
no domain table is fetched wholesale. A huge single BLOB still uses row-sized
memory: prove maximum row size/headroom on the lab. Full and projection reads
may scan tables twice. PK ordering should use the primary index; DB sorts/temp
space are still possible. No CHECKSUM TABLE, GROUP_CONCAT, OFFSET pagination,
locks, exports or temporary schema objects are used.

Only SELECT (including metadata), session SET, START TRANSACTION READ ONLY and
ROLLBACK are issued. SET changes connection-local state; this is data/schema
read-only, not literally a SELECT-only session. It does not eliminate normal
server logging/metrics/cache work or filesystem access-time updates. MariaDB
max_statement_time=60 and lock_wait_timeout=5 bound individual statements/metadata
waits; PDO's 5-second connect timeout is not a total-runtime deadline. Long
snapshots retain undo versions and metadata locks and can delay DDL. Owner must
set a total wall-time/IO/CPU/space budget, monitor and cancel if exceeded; cancellation
ends the connection/snapshot and invalidates partial output. CPU cgroups limit PHP,
not MariaDB IO or CPU. Cover hashing streams files without image decoding; sorting
uses private host scratch space. Never raise limits before resolving the reason
for an abort. Errors are deliberately generic; don't enable trace/error display
on production to debug a failed draft.

Cover JSONL contains SHA-256(relative path), byte size and file SHA-256 for **every
file**, plus one summary with reference/file counts and successful reference
validation. Originals must match covers.byte_size/sha256. Derived `.thumb.jpg`
files must exist/read successfully; they have no stored authoritative DB digest,
so source-to-restored manifest equality is the integrity check. No fallback,
image processing, directory creation or file rewriting occurs. Symlinks,
unreadable/missing originals/thumbnails and changing file stat identity fail.
Existing missing thumbnails are a finding requiring a separate owner decision,
not permission to repair. Read-only bind plus quiescent writers is mandatory:
stat checks cannot prove absence of malicious concurrent same-size rewrites.
Unreferenced files remain in the inventory and must be reconciled, not deleted.
Path hashing keeps filenames out of output; it binds each digest to the same
relative file path across source/restore. Empty directories are not fingerprinted.

## Later restored/migrated comparison — read-only commands only

No restore or migration is supplied/authorized here. Once a separately approved,
isolated same-engine target exists, use its own private config/secret, identity,
network and files. Set `source=false`; source-copy guards then do not apply.
For an unmigrated restore use the 23-table/10-version manifest; after approved
migrations use the 29-table/19-version template. Update exact target identity;
never reuse source credentials or endpoints. Tables beyond that target inventory
are rejected, and added columns are explicitly reported in schema_delta.

Using a verified native lab PHP CLI (not a container-path config), command shapes
are exactly:

```bash
umask 077
: "${FP_LAB:?private authorized lab evidence directory}"
php -d memory_limit=128M "$FP_LAB/fingerprint.php" "$FP_LAB/restored-config.json" \
  "$FP_LAB/source.json" > "$FP_LAB/restored.json.partial"
mv "$FP_LAB/restored.json.partial" "$FP_LAB/restored.json"
# Only after the separately approved migration procedure, still stopped writers:
php -d memory_limit=128M "$FP_LAB/fingerprint.php" "$FP_LAB/migrated-config.json" \
  "$FP_LAB/source.json" > "$FP_LAB/migrated.json.partial"
mv "$FP_LAB/migrated.json.partial" "$FP_LAB/migrated.json"
python3 "$FP_LAB/compare.py" "$FP_LAB/source.json" "$FP_LAB/restored.json" \
  > "$FP_LAB/source-restored.differences.txt"
# Expected exceptions make compare exit 1; review privately, never use it as an
# unattended shell gate that skips the second comparison after an expected exit.
python3 "$FP_LAB/compare.py" "$FP_LAB/source.json" "$FP_LAB/migrated.json" \
  > "$FP_LAB/source-migrated.differences.txt"
php -d memory_limit=128M "$FP_LAB/fingerprint.php" "$FP_LAB/migrated-config.json" \
  --covers > "$FP_LAB/covers.jsonl.partial"
LC_ALL=C sort -T "$FP_LAB" "$FP_LAB/covers.jsonl.partial" > "$FP_LAB/covers.sorted.jsonl"
cmp "$FP_LAB/source-covers.sorted.jsonl" "$FP_LAB/covers.sorted.jsonl"
```

Run each lab capture with `set -euo pipefail`, or the same explicit success-only
promotion pattern as source; never promote a nonzero/partial capture. The
comparator exits 0 for exact data/schema equality, 1 for any difference including
expected additions, 2 for invalid/incompatible inputs. It reports identifiers
only. Always project from **source.json**, not from an output already projected
from another stage. Full-table evidence covers added household columns/tables;
original_tables restricts old tables to old columns. Missing columns/changed PKs
fail; added columns and definition changes are reported, never silently treated
as preserved data. New tables need separate semantic/FK/index/backfill checks;
matching old columns does not certify household correctness.

For audit_log, original_tables includes all IDs <= source audit_high_water;
counts/PKs/every original cell must match, even with appended restore/backup events.
All new events remain in all_tables; privately reconcile their exact IDs/actions
against the approved operation ledger. Do not accept merely 'count increased'.
The prefix does not authorize deletions or altered old rows. For schema_migrations,
original_tables selects only the source version list and compares all original
columns, including applied_at/checksum; new history rows remain in full evidence.
The new attempts table should be empty after successful approved migration.

login_attempts is fingerprinted without omission; the backup's documented omission
will be a reported difference. Record it explicitly; never suppress users, audit,
or unrelated tables. Sessions/file caches are outside these 23 DB tables and not
part of this DB fingerprint. Any unexpected transient DB table fails inventory.
R→M should retain transient rows when writers stay stopped. H1/H3 add household
fields/backfills and H4 adds location row_version; old source fields should stay
exact. Every expected schema/record exception needs an ID-keyed private ledger,
not an ignore-table/ignore-column switch. Aggregated hashes detect a mismatch but
cannot identify the changed row; an owner-reviewed bounded read-only diagnostic
on the isolated clone is a separate step if differences arise.

## Initial static preparation validation (historical)

PHP syntax lint; Python AST parse; JSON template parse; static 23/29-table and
10/19-migration inventory assertions; first-10 migration/override bytes compared
to aee3f3d; deployed cover naming/thumbnail behavior inspected through Git; Bash
fences syntax checked; whitespace checks. No helper mode or comparator was
functionally run against a DB or covers. Performance and production topology,
secret readability, grants and live identity remain owner/lab prerequisites.

Functional validation is now recorded in [FUNCTIONAL_VALIDATION.md](FUNCTIONAL_VALIDATION.md);
that report supersedes the initial pending-functional-test statements above.
