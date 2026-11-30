<?php
/** 成员 A | 为已安装数据库发布本次提交材料，可重复执行。 */
if (PHP_SAPI !== 'cli') {
    http_response_code(403);
    exit;
}
require __DIR__ . '/../src/bootstrap.php';
require __DIR__ . '/../src/Model.php';
$files = require __DIR__ . '/../src/files.php';
$model = new Model();
try {
    $items = json_decode(file_get_contents(__DIR__ . '/../data/team/submission-materials.json'), true, 512, JSON_THROW_ON_ERROR);
    foreach ($items as $item) {
        $path = $files[$item['file_key']] ?? null;
        if ($path === null || !is_file(__DIR__ . '/../data/' . $path)) {
            throw new RuntimeException('材料缺失：' . $item['file_key']);
        }
    }
    $model->db->beginTransaction();
    foreach ($items as $item) {
        $row = $model->row('SELECT id FROM assignments WHERE file_key=?', [$item['file_key']]);
        if ($row) {
            $model->q('UPDATE assignments SET title=?,member_id=? WHERE id=?', [$item['title'], $item['member_id'], $row['id']]);
        } else {
            $model->q('INSERT INTO assignments(member_id,title,file_key) VALUES(?,?,?)', [$item['member_id'], $item['title'], $item['file_key']]);
        }
    }
    $model->db->commit();
    echo "OK：提交材料已发布。\n";
} catch (Throwable $error) {
    if ($model->db->inTransaction()) {
        $model->db->rollBack();
    }
    fwrite(STDERR, $error->getMessage() . "\n");
    exit(1);
}
