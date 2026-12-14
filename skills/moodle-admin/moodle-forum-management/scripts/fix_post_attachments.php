<?php
// Reusable fix for "flyer not attached / markdown not rendered" on forum posts.
// Usage: php fix_post_attachments.php <postid,cmid;postid,cmid;...> <imagepath>
//   e.g. php fix_post_attachments.php 96,103;97,4 /path/to/flyer.png
// Does: re-attach image into filearea 'attachment' (visible box), delete stray
// filearea 'post' copies, set messageformat=4 (Markdown), then re-render via
// \core_external\util::format_text + list attachments, printing a verify line.
// Finish with: cd /var/www/html/public && moosh -n cache-clear
error_reporting(E_ALL & ~E_DEPRECATED);
define('CLI_SCRIPT', true); define('MOODLE_INTERNAL', true);
require '/var/www/html/public/config.php'; require_once('/var/www/html/public/lib/setup.php');
require '/var/www/html/public/lib/external/classes/util.php';
global $DB, $USER;
$USER = get_admin();

$specs = explode(';', $argv[1]);
$image = $argv[2];
$content = file_get_contents($image) ?: exit("cannot read $image\n");
$fs = get_file_storage();

foreach ($specs as $spec) {
    [$postid, $cmid] = array_map('intval', explode(',', $spec));
    $ctx = context_module::instance($cmid);

    // 1) visible attachments box = filearea 'attachment'
    $fs->delete_area_files($ctx->id, 'mod_forum', 'attachment', $postid);
    $rec = (object)[
        'contextid' => $ctx->id, 'component' => 'mod_forum', 'filearea' => 'attachment',
        'itemid' => $postid, 'filepool' => 0,
        'filename' => '/' . basename($image), 'filepath' => '/', 'author' => (int)($USER->id),
        'license' => null, 'mimetype' => mime_content_type($image) ?: 'image/png',
        'filesize' => strlen($content),
    ];
    $fs->create_file_from_string($rec, $content);

    // 2) remove stray inline copies (filearea 'post' shows nowhere without in-body ref)
    $fs->delete_area_files($ctx->id, 'mod_forum', 'post', $postid);

    // 3) markdown render fix: 0 (plain-ish) -> 4 (Markdown)
    $DB->set_field('forum_posts', 'messageformat', 4, ['id' => $postid]);

    // 4) verify via the page's own pipeline
    $p = $DB->get_record('forum_posts', ['id' => $postid]);
    $res = \core_external\util::format_text($p->message, $p->messageformat,
        ['context' => $ctx, 'escape' => false, 'component' => 'mod_forum', 'fileitemid' => $postid]);
    $h = is_array($res) ? $res[0] : $res;
    $att = $fs->get_area_files($ctx->id, 'mod_forum', 'attachment', $postid, '', '', false);
    fwrite(STDOUT, sprintf(
        "post %d: fmt=%d strong=%d litstar=%d ol=%d bq=%d attachment=[%s]\n",
        $postid, $p->messageformat,
        substr_count($h, '<strong'), substr_count($h, '**'),
        substr_count($h, '<ol'), substr_count($h, '<blockquote'),
        implode(',', array_map(fn($x) => $x->get_filename(), $att))));
}
fwrite(STDOUT, "DONE — now run: cd /var/www/html/public && moosh -n cache-clear\n");
