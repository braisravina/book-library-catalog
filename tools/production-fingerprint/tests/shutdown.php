<?php

declare(strict_types=1);
// Exact test-instance shutdown; never uses service management or PID guesses.
$c = json_decode(file_get_contents($argv[1]), true, 32, JSON_THROW_ON_ERROR);
$r = realpath($c['root']);
if (!$r || !str_starts_with($r, '/tmp/dla-fingerprint-validation.')
    || !is_file($r . '/owned-test-instance') || $c['socket'] !== $r . '/db.sock') {
    throw new RuntimeException('Unsafe cleanup target');
}
$p = new PDO('mysql:unix_socket=' . $c['socket'], 'root', file_get_contents($r . '/admin-password'),
    [PDO::ATTR_ERRMODE => PDO::ERRMODE_EXCEPTION, PDO::ATTR_STRINGIFY_FETCHES => true]);
$v = $p->query('SELECT @@datadir, @@port, @@server_id, VERSION(), @@pid_file, @@bind_address')->fetch(PDO::FETCH_NUM);
if (rtrim($v[0], '/') !== $r . '/db' || $v[1] !== (string) $c['port'] || $v[2] !== '891741'
    || !in_array($v[3], ['11.4.13-MariaDB', '11.4.13-MariaDB-log'], true)
    || $v[4] !== $r . '/db.pid' || $v[5] !== '127.0.0.1') {
    throw new RuntimeException('Cleanup identity mismatch');
}
$n = $p->query("SELECT COUNT(*) FROM information_schema.PROCESSLIST
    WHERE ID <> CONNECTION_ID() AND COMMAND <> 'Daemon'")->fetchColumn();
if ($n !== '0') { throw new RuntimeException('Other test clients still connected'); }
$p->exec('SHUTDOWN');
echo "Verified exact synthetic instance identity, loopback listener and no other clients; SQL SHUTDOWN issued.\n";
