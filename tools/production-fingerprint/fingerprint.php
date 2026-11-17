<?php

declare(strict_types=1);

// Standalone owner tool: no autoloader, application boot, .env or Console.
// CLI: php fingerprint.php CONFIG [BASELINE | --covers]
ini_set('display_errors', '0');
ini_set('log_errors', '0');
error_reporting(E_ALL);
set_error_handler(static function (): never { throw new RuntimeException('I/O failure'); });
function need(bool $ok): void
{
    if (!$ok) { throw new RuntimeException('Validation failed'); }
}
function jsonFile(string $path): array
{
    need(is_file($path) && !is_link($path) && (fileperms($path) & 0077) === 0);
    $v = json_decode(file_get_contents($path), true, 64, JSON_THROW_ON_ERROR);
    need(is_array($v));
    return $v;
}
function ident(string $s): string
{
    need((bool) preg_match('/^[A-Za-z0-9_]+$/D', $s));
    return '`' . $s . '`';
}
function rows(PDO $p, string $sql, array $args = []): array
{
    $q = $p->prepare($sql);
    $q->execute($args);
    $r = $q->fetchAll(PDO::FETCH_ASSOC); // metadata only, never domain rows
    $q->closeCursor();
    return $r;
}
function frame(mixed $v): string
{
    return $v === null ? 'N;' : 'V' . strlen((string) $v) . ':' . (string) $v . ';';
}
function digestTable(PDO $p, string $t, array $s, string $where = '', array $args = []): array
{
    $contexts = [];
    foreach ($s['columns'] as $c) { $contexts[$c] = hash_init('sha256'); }
    $keys = hash_init('sha256');
    $q = $p->prepare('SELECT ' . implode(',', array_map('ident', $s['columns']))
        . ' FROM ' . ident($t) . $where . ' ORDER BY ' . implode(',', array_map('ident', $s['pk'])));
    $q->execute($args);
    $n = 0;
    while (($r = $q->fetch(PDO::FETCH_ASSOC)) !== false) {
        $key = '';
        foreach ($s['pk'] as $c) { $key .= frame($r[$c]); }
        hash_update($keys, frame($key));
        foreach ($contexts as $c => $h) { hash_update($h, frame($key) . frame($r[$c])); }
        ++$n;
    }
    $q->closeCursor();
    return ['count' => $n, 'pk_sha256' => hash_final($keys),
        'columns_sha256' => array_map(static fn ($h) => hash_final($h), $contexts)];
}
function fileDigest(string $root, string $relative): array
{
    $path = $root;
    foreach (explode('/', $relative) as $part) {
        need($part !== '' && $part !== '.' && $part !== '..');
        $path .= '/' . $part;
        need(!is_link($path));
    }
    need(is_file($path) && is_readable($path));
    $f = fopen($path, 'rb');
    $a = fstat($f);
    need(($a['mode'] & 0170000) === 0100000);
    $h = hash_init('sha256');
    hash_update_stream($h, $f);
    $b = fstat($f);
    fclose($f);
    need($a['dev'] === $b['dev'] && $a['ino'] === $b['ino'] && $a['size'] === $b['size']
        && $a['mtime'] === $b['mtime'] && $a['ctime'] === $b['ctime']);
    return ['bytes' => $b['size'], 'sha256' => hash_final($h)];
}
function coverEvidence(PDO $p, string $root): void
{
    need(str_starts_with($root, '/') && realpath($root) === $root && !is_link($root));
    $path = '';
    foreach (explode('/', substr($root, 1)) as $part) {
        $path .= '/' . $part;
        need(!is_link($path) && is_dir($path));
    }
    $q = $p->query('SELECT storage_key, byte_size, sha256 FROM covers ORDER BY id');
    $count = 0;
    while (($r = $q->fetch(PDO::FETCH_ASSOC)) !== false) {
        $key = $r['storage_key'];
        need((bool) preg_match('#^([0-9a-f]{2})/\1[0-9a-f]{30}\.jpg$#D', $key));
        $original = fileDigest($root, $key);
        need((string) $original['bytes'] === $r['byte_size'] && $original['sha256'] === $r['sha256']);
        fileDigest($root, substr($key, 0, -4) . '.thumb.jpg'); // no application fallback
        ++$count;
    }
    $q->closeCursor();
    // JSONL inventory includes unreferenced files too. Owner sorts by hashed path.
    $it = new RecursiveIteratorIterator(new RecursiveDirectoryIterator($root, FilesystemIterator::SKIP_DOTS));
    $files = 0;
    foreach ($it as $file) {
        need(!$file->isLink() && $file->isFile());
        $relative = substr($file->getPathname(), strlen($root) + 1);
        $d = fileDigest($root, $relative);
        echo json_encode(['path_sha256' => hash('sha256', $relative), ...$d], JSON_THROW_ON_ERROR), "\n";
        ++$files;
    }
    echo json_encode(['referenced_covers' => $count, 'inventory_files' => $files,
        'referenced_originals_and_thumbnails_verified' => true], JSON_THROW_ON_ERROR), "\n";
}
$p = null;
$transaction = false;
try {
    need(PHP_SAPI === 'cli' && ($argc === 2 || $argc === 3));
    $cfg = jsonFile($argv[1]);
    $required = ['host', 'port', 'database', 'username', 'password_file', 'expected_identity',
        'expected_tables', 'expected_migrations', 'source', 'cover_root'];
    need(!array_diff($required, array_keys($cfg)) && !array_diff(array_keys($cfg), $required));
    foreach (['host', 'database', 'username', 'password_file', 'cover_root'] as $k) { need(is_string($cfg[$k]) && $cfg[$k] !== ''); }
    need((bool) preg_match('/^[A-Za-z0-9_.-]+$/D', $cfg['host']));
    need(is_int($cfg['port']) && $cfg['port'] > 0 && $cfg['port'] <= 65535);
    ident($cfg['database']);
    need((bool) preg_match('/^[A-Za-z0-9_]+$/D', $cfg['username']) && strtolower($cfg['username']) !== 'root');
    need(is_bool($cfg['source']) && is_array($cfg['expected_tables']) && is_array($cfg['expected_migrations']));
    // Existing runtime secret may be world-readable inside a container's secret mount.
    // Do not change its permissions; owner checks host-side protection instead.
    need(is_file($cfg['password_file']) && !is_link($cfg['password_file']));
    $password = rtrim(file_get_contents($cfg['password_file']), "\r\n");
    need($password !== '');
    $p = new PDO(sprintf('mysql:host=%s;port=%d;dbname=%s;charset=utf8mb4',
        $cfg['host'], $cfg['port'], $cfg['database']), $cfg['username'], $password, [
        PDO::ATTR_ERRMODE => PDO::ERRMODE_EXCEPTION, PDO::ATTR_EMULATE_PREPARES => false,
        PDO::ATTR_STRINGIFY_FETCHES => true, PDO::ATTR_DEFAULT_FETCH_MODE => PDO::FETCH_ASSOC,
        PDO::ATTR_TIMEOUT => 5, PDO::MYSQL_ATTR_USE_BUFFERED_QUERY => false,
        PDO::MYSQL_ATTR_MULTI_STATEMENTS => false,
    ]);
    unset($password);
    $actual = rows($p, 'SELECT DATABASE() AS db, @@port AS port, @@datadir AS datadir,
        @@hostname AS hostname, VERSION() AS version, CURRENT_USER() AS account, @@server_id AS server_id')[0];
    need(array_keys($cfg['expected_identity']) === array_keys($actual));
    foreach ($actual as $k => $v) { need(is_string($cfg['expected_identity'][$k]) && $v === $cfg['expected_identity'][$k]); }
    need($actual['db'] === $cfg['database'] && str_contains($actual['version'], 'MariaDB')
        && explode('@', $actual['account'], 2)[0] === $cfg['username']);
    $p->exec("SET SESSION time_zone = '+00:00'");
    $p->exec("SET SESSION sql_mode = 'STRICT_ALL_TABLES,NO_ZERO_IN_DATE,NO_ZERO_DATE,ERROR_FOR_DIVISION_BY_ZERO,NO_ENGINE_SUBSTITUTION,ONLY_FULL_GROUP_BY'");
    $p->exec("SET SESSION character_set_results = binary");
    $p->exec('SET SESSION max_statement_time = 60');
    $p->exec('SET SESSION lock_wait_timeout = 5');
    $p->exec('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ');
    $p->exec('START TRANSACTION WITH CONSISTENT SNAPSHOT, READ ONLY');
    $transaction = true;
    $session = rows($p, 'SELECT @@session.sql_mode AS sql_mode, @@session.time_zone AS time_zone,
        @@session.character_set_results AS character_set_results')[0];
    $objects = rows($p, 'SELECT TABLE_NAME, TABLE_TYPE, ENGINE FROM information_schema.TABLES
        WHERE TABLE_SCHEMA=DATABASE() ORDER BY TABLE_NAME');
    // information_schema's collation can ignore underscores. Match the manifest's
    // byte ordering, independent of server metadata collation.
    usort($objects, static fn (array $a, array $b): int => strcmp($a['TABLE_NAME'], $b['TABLE_NAME']));
    $names = array_column($objects, 'TABLE_NAME');
    $expected = $cfg['expected_tables'];
    sort($expected, SORT_STRING);
    need($names === $expected);
    $schema = [];
    foreach ($objects as $o) {
        need($o['TABLE_TYPE'] === 'BASE TABLE' && $o['ENGINE'] === 'InnoDB');
        $t = $o['TABLE_NAME'];
        $cols = rows($p, 'SELECT COLUMN_NAME, COLUMN_TYPE, IS_NULLABLE, CHARACTER_SET_NAME,
            COLLATION_NAME, EXTRA, GENERATION_EXPRESSION FROM information_schema.COLUMNS
            WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME=? ORDER BY ORDINAL_POSITION', [$t]);
        $pk = array_column(rows($p, "SELECT COLUMN_NAME FROM information_schema.STATISTICS
            WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME=? AND INDEX_NAME='PRIMARY' ORDER BY SEQ_IN_INDEX", [$t]), 'COLUMN_NAME');
        need($pk !== []);
        $schema[$t] = ['columns' => array_column($cols, 'COLUMN_NAME'), 'pk' => $pk, 'definition' => $cols];
    }
    $migrations = rows($p, 'SELECT version, checksum FROM schema_migrations ORDER BY version');
    need($migrations === $cfg['expected_migrations']);
    $auditMax = rows($p, 'SELECT COALESCE(MAX(id),0) AS high_water FROM audit_log')[0]['high_water'];
    if ($cfg['source']) {
        need($actual['db'] === 'library' && str_starts_with($actual['version'], '11.4.13-MariaDB')
            && count($schema) === 23 && count($migrations) === 10);
        $copy = rows($p, 'SELECT COUNT(*) AS n, MIN(id) AS lo, MAX(id) AS hi,
            SUM(owner_user_id <> 2 OR owner_user_id IS NULL) AS wrong_owner FROM copies')[0];
        need($copy === ['n' => '52', 'lo' => '1', 'hi' => '52', 'wrong_owner' => '0']);
    }
    $mode = $argv[2] ?? '';
    if ($mode === '--covers') {
        coverEvidence($p, $cfg['cover_root']);
        $p->exec('ROLLBACK');
        $transaction = false;
        exit(0);
    }
    $baseline = $mode === '' ? null : jsonFile($mode);
    if ($baseline !== null) { need(($baseline['format'] ?? null) === 'dla-fingerprint-v2'); }
    $projection = $baseline['schema'] ?? $schema;
    $delta = ['added_tables' => array_values(array_diff(array_keys($schema), array_keys($projection))), 'added_columns' => []];
    foreach ($projection as $t => $s) {
        need(isset($schema[$t]) && $schema[$t]['pk'] === $s['pk']
            && !array_diff($s['columns'], $schema[$t]['columns']));
        $added = array_values(array_diff($schema[$t]['columns'], $s['columns']));
        if ($added !== []) { $delta['added_columns'][$t] = $added; }
    }
    $all = [];
    foreach ($schema as $t => $s) { $all[$t] = digestTable($p, $t, $s); }
    $original = [];
    foreach ($projection as $t => $s) {
        $where = '';
        $args = [];
        if ($baseline !== null && $t === 'audit_log') {
            need((bool) preg_match('/^[0-9]+$/D', $baseline['audit_high_water']));
            $where = ' WHERE id <= ?';
            $args = [$baseline['audit_high_water']];
        }
        if ($baseline !== null && $t === 'schema_migrations') {
            $args = array_column($baseline['migrations'], 'version');
            need($args !== []);
            $where = ' WHERE version IN (' . implode(',', array_fill(0, count($args), '?')) . ')';
        }
        $original[$t] = $baseline === null ? $all[$t] : digestTable($p, $t, $s, $where, $args);
    }
    $p->exec('ROLLBACK');
    $transaction = false;
    echo json_encode(['format' => 'dla-fingerprint-v2', 'captured_utc' => gmdate('c'),
        'identity' => $actual, 'session' => $session,
        'php_version' => PHP_VERSION, 'pdo_client_version' => $p->getAttribute(PDO::ATTR_CLIENT_VERSION),
        'encoding' => 'length-framed-binary-result-utc-v2',
        'schema' => $schema, 'projection_schema' => $projection, 'schema_delta' => $delta,
        'migrations' => $migrations, 'audit_high_water' => $auditMax,
        'all_tables' => $all, 'original_tables' => $original], JSON_PRETTY_PRINT | JSON_THROW_ON_ERROR), "\n";
} catch (Throwable $e) {
    if ($p !== null && $transaction) {
        try { $p->exec('ROLLBACK'); } catch (Throwable) { /* disconnect ends read transaction */ }
    }
    // Never print exception text, SQL, DSNs, paths, values or a stack trace.
    fwrite(STDERR, "Fingerprint failed; discard partial evidence. Check private configuration, identity, schema and prerequisites.\n");
    exit(1);
}
