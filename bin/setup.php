<?php
/** 成员B | 集成安装与管理员创建；不覆盖已有数据。 */
if(PHP_SAPI!=='cli')exit(1);
require dirname(__DIR__).'/src/bootstrap.php';require dirname(__DIR__).'/src/MatchModel.php';
$r=dirname(__DIR__);$cmd=$argv[1]??'';
try{
 if($cmd==='demo'){
  if(!str_starts_with(getenv('A_DSN'),'sqlite:'))throw new DomainException('demo只支持SQLite；MySQL请使用mysql子命令');
  $file=substr(getenv('A_DSN'),7);if(!is_dir(dirname($file)))mkdir(dirname($file),0700,true);
  $lock=fopen($file.'.lock','c');if(!$lock||!flock($lock,LOCK_EX|LOCK_NB))throw new DomainException('另一个初始化正在执行');
  $m=new MatchModel;if($m->scalar("SELECT COUNT(*) FROM sqlite_master WHERE type='table'"))throw new DomainException('数据库已初始化，未覆盖');
  $m->db->beginTransaction();try{$m->db->exec(file_get_contents($r.'/data/history/schema.sql'));$m->db->exec(file_get_contents($r.'/data/history/seed.sql'));$m->db->commit();}catch(Throwable $e){if($m->db->inTransaction())$m->db->rollBack();throw $e;}echo "OK：历届世界杯历史库已安装，覆盖统计见data/history/coverage.json。\n";
 }elseif($cmd==='mysql'){
  $m=new MatchModel;if($m->db->getAttribute(PDO::ATTR_DRIVER_NAME)!=='mysql')throw new DomainException('请先设置DB_DSN为mysql连接串');
  if($m->rows('SHOW TABLES'))throw new DomainException('数据库非空，未覆盖');
  $m->db->exec(file_get_contents($r.'/data/install.sql'));echo "OK：MySQL安装成功。\n";
 }elseif($cmd==='admin'){
  $pw=getenv('APP_ADMIN_PASSWORD')?:getenv('C_ADMIN_PASSWORD')?:getenv('A_ADMIN_PASSWORD');$name=getenv('APP_ADMIN_USER')?:'admin';if(!$pw||strlen($pw)<10||strlen($pw)>72)throw new DomainException('请设置10至72字节APP_ADMIN_PASSWORD');
  $m=new MatchModel;if($m->row('SELECT id FROM users WHERE username=?',[$name]))throw new DomainException('用户名已存在，未覆盖');
  $m->q("INSERT INTO users(username,password_hash,role) VALUES(?,?,'admin')",[$name,password_hash($pw,PASSWORD_DEFAULT)]);echo "OK：管理员已创建。\n";
 }else throw new DomainException('用法 php bin/setup.php demo | mysql | admin');
}catch(Throwable $e){fwrite(STDERR,$e->getMessage()."\n");exit(1);}
