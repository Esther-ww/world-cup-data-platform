<?php
/** 成员B | 集成配置：所有模块使用同一个数据库，兼容原 A/C 环境变量。 */
$dsn=getenv('DB_DSN') ?: getenv('B_DSN') ?: getenv('A_DSN') ?: getenv('C_DSN') ?: 'sqlite:'.dirname(__DIR__).'/var/demo.sqlite';
foreach(['A','B','C'] as $prefix){putenv($prefix.'_DSN='.$dsn);foreach(['USER','PASS'] as $key){$v=getenv('DB_'.$key);if($v!==false)putenv($prefix.'_DB_'.$key.'='.$v);}}
date_default_timezone_set('UTC');
