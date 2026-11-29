<?php
/** 成员B | CLI CSV导入，失败回滚；支持 --dry-run。 */
if(PHP_SAPI!=='cli')exit(1);require dirname(__DIR__).'/src/bootstrap.php';require dirname(__DIR__).'/src/MatchModel.php';
try{$m=new MatchModel;$table=$m->table($argv[1]??'');$path=$argv[2]??'';if(!$path)throw new DomainException('用法 php bin/b_import.php 表名 CSV路径 [--dry-run]');$dry=in_array('--dry-run',$argv,true);echo $m->importCsv($table,$path,$dry).'行'.($dry?'校验通过，未写入':'已导入')."\n";}catch(Throwable $e){fwrite(STDERR,$e->getMessage()."\n");exit(1);}
