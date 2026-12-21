<?php

declare(strict_types=1);
// Synthetic harness only. Dedicated fresh datadir/socket and marker required.
ini_set('display_errors', '0');
ini_set('log_errors', '0');
$c = json_decode(file_get_contents($argv[1]), true, 32, JSON_THROW_ON_ERROR);
$root = realpath($c['root']);
if (!$root || !str_starts_with($root, '/tmp/dla-fingerprint-validation.')
    || !is_file($root . '/owned-test-instance') || $c['socket'] !== $root . '/db.sock') {
    throw new RuntimeException('Unsafe lab settings');
}
$spec = json_decode(stream_get_contents(STDIN), true, 64, JSON_THROW_ON_ERROR);
$db = $spec['db'] ?? 'mysql';
if (!in_array($db, ['mysql', 'library', 'fp_migrated_test', 'fp_types_test', 'fp_perf_test'], true)) {
    throw new RuntimeException('Unsafe synthetic schema');
}
$dsn = ($spec['tcp'] ?? false)
    ? 'mysql:host=127.0.0.1;port=' . $c['port']
    : 'mysql:unix_socket=' . $c['socket'];
$p = new PDO($dsn . ';dbname=' . $db . ';charset=utf8mb4',
    $spec['user'] ?? 'root', file_get_contents($root . '/' . ($spec['secret'] ?? 'admin-password')),
    [PDO::ATTR_ERRMODE => PDO::ERRMODE_EXCEPTION, PDO::ATTR_STRINGIFY_FETCHES => true]);
$r = $p->query('SELECT @@datadir, @@port, VERSION(), @@server_id')->fetch(PDO::FETCH_NUM);
if (rtrim($r[0], '/') !== $root . '/db' || $r[1] !== (string) $c['port']
    || !in_array($r[2], ['11.4.13-MariaDB', '11.4.13-MariaDB-log'], true) || $r[3] !== '891741') {
    throw new RuntimeException('Wrong lab identity');
}
$p->exec("SET time_zone = '+00:00'");
$p->exec("SET SESSION sql_mode = 'STRICT_ALL_TABLES,NO_ZERO_IN_DATE,NO_ZERO_DATE,ERROR_FOR_DIVISION_BY_ZERO,NO_ENGINE_SUBSTITUTION,ONLY_FULL_GROUP_BY'");
if (($spec['action'] ?? '') === 'migrate') {
    if ($spec['old'] ?? false) { require $root . '/old-Migrator.php'; }
    require $c['repository'] . '/vendor/autoload.php';
    $m = new DigitalLibrary\Database\Migrator($p, $spec['old'] ? $root . '/old-migrations' : $c['repository'] . '/database/migrations');
    echo json_encode($m->migrate(), JSON_THROW_ON_ERROR);
} else {
    $out = [];
    foreach ($spec['statements'] as $s) {
        $q = $p->prepare($s['sql']);
        $q->execute($s['args'] ?? []);
        $out[] = $q->columnCount() ? $q->fetchAll(PDO::FETCH_ASSOC) : $q->rowCount();
    }
    echo json_encode($out, JSON_THROW_ON_ERROR | JSON_INVALID_UTF8_SUBSTITUTE);
}
