<?php
/** 成员B | 对已有历史库更新中文队名，保留ID、收藏和英文检索。 */
if(PHP_SAPI!=='cli')exit(1);
require __DIR__.'/../src/bootstrap.php';require __DIR__.'/../src/MatchModel.php';
try{$m=new MatchModel;$map=json_decode(file_get_contents(__DIR__.'/../data/history/team_names_zh.json'),true,512,JSON_THROW_ON_ERROR);$m->db->beginTransaction();foreach($map as $en=>$zh){$m->q('UPDATE teams SET name=? WHERE name_en=?',[$zh,$en]);$m->q('UPDATE players SET nationality=? WHERE nationality=?',[$zh,$en]);$m->q('UPDATE match_events SET note=? WHERE note=?',['乌龙球受益球队：'.$zh,'乌龙球受益球队：'.$en]);}$m->q('UPDATE match_events SET note=? WHERE note=?',['乌龙球受益球队：美国','乌龙球受益球队：USA']);$m->db->commit();echo '中文队名更新完成。'.PHP_EOL;}catch(Throwable $e){if(isset($m)&&$m->db->inTransaction())$m->db->rollBack();fwrite(STDERR,$e->getMessage().PHP_EOL);exit(1);}
