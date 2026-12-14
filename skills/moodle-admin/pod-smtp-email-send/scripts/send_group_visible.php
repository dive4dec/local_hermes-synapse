<?php
// One VISIBLE group email: all group addresses in To: (members see each other,
// Reply-All works), optional Cc: for instructor copies.
// One SMTP conversation, one RCPT TO per recipient (deduped).
// Usage: php send_group_visible.php <bodyfile> <subject> <from> <cc1>[,<cc2>...] <addr1> [addr2 ...]
error_reporting(E_ALL);
$host = getenv('SMTP_HOST') ?: 'smtp.cs.<domain>.edu.hk';
$port = (int)(getenv('SMTP_PORT') ?: 587);
$ehloName = getenv('EHLO_HOST') ?: '<coursecode>.<domain>.local';
$args = array_slice($argv, 1);
if (count($args) < 5) { fwrite(STDERR, "Usage: php send_group_visible.php <bodyfile> <subject> <from> <cc1>[,<cc2>...] <addr1> [addr2...]\n"); exit(2); }
list($bodyfile, $subject, $from, $ccList) = array_splice($args, 0, 4);
$toAddrs = $args;
$ccAddrs = array_values(array_filter(array_map('trim', explode(',', $ccList))));
if (!is_file($bodyfile)) { fwrite(STDERR, "Body file missing: $bodyfile\n"); exit(2); }
$body = file_get_contents($bodyfile);
$toHeader = implode(', ', $toAddrs);
$ccHeader = implode(', ', $ccAddrs);

function rd($c) {
    $out = '';
    while (($line = fgets($c, 1024)) !== false) { $out .= $line; if (isset($line[3]) && $line[3] === ' ') break; }
    return $out;
}
function cmd($c, $l) { fwrite($c, $l . "\r\n"); $r = rd($c); echo "> $l\n" . $r; return $r; }

$attempts = 0;
while ($attempts < 2) {
    $err = 0; $errstr = '';
    $conn = @stream_socket_client("tcp://$host:$port", $err, $errstr, 10);
    if (!$conn) { fwrite(STDERR, "CONNECT FAIL: $err $errstr\n"); $attempts++; usleep(1500000); continue; }
    stream_set_timeout($conn, 15);
    if (strpos(rd($conn), '220') !== 0) { fwrite(STDERR, "No 220 greeting\n"); fclose($conn); $attempts++; usleep(1500000); continue; }
    if (strpos(cmd($conn, 'EHLO ' . $ehloName), '250') !== 0) { fwrite(STDERR, "EHLO failed\n"); fclose($conn); $attempts++; usleep(1500000); continue; }
    if (strpos(cmd($conn, "MAIL FROM:<$from>"), '250') !== 0) { fwrite(STDERR, "MAIL FROM failed\n"); fclose($conn); $attempts++; usleep(1500000); continue; }
    foreach (array_unique(array_merge($toAddrs, $ccAddrs)) as $r) {
        if (strpos(cmd($conn, "RCPT TO:<$r>"), '250') !== 0) { fwrite(STDERR, "RCPT TO $r failed\n"); fclose($conn); $attempts++; continue 2; }
    }
    if (strpos(cmd($conn, 'DATA'), '354') !== 0) { fwrite(STDERR, "DATA failed\n"); fclose($conn); $attempts++; usleep(1500000); continue; }
    $lines = preg_split('/\r\n|\r|\n/', $body);
    foreach ($lines as &$ln) { if (strncmp($ln, '.', 1) === 0) { $ln = '.' . $ln; } }
    $headers = ['From: ' . $from, 'To: ' . $toHeader];
    if ($ccHeader !== '') $headers[] = 'Cc: ' . $ccHeader;
    $headers = array_merge($headers, [
        'Subject: ' . $subject,
        'Message-ID: <' . uniqid('hermes', true) . '@' . $ehloName . '>',
        'Date: ' . gmdate('D, d M Y H:i:s ') . (new DateTime())->format('P'),
        'MIME-Version: 1.0',
        'Content-Type: text/plain; charset=UTF-8',
        'Content-Transfer-Encoding: 8bit',
        '',
    ]);
    fwrite($conn, implode("\r\n", $headers) . implode("\r\n", $lines) . "\r\n.\r\n");
    $resp = rd($conn);
    echo "DATA\n" . $resp;
    if (strpos($resp, '250') === 0 && preg_match('/250 2\.0\.0 ([0-9A-Za-z]+)/', $resp, $m)) {
        echo "SENT OK queueid=" . $m[1] . "\n";
        cmd($conn, 'QUIT'); fclose($conn); exit(0);
    }
    fwrite(STDERR, "DATA rejected, retrying\n"); fclose($conn); $attempts++; usleep(1500000);
}
fwrite(STDERR, "FAILED after 2 attempts\n"); exit(1);
