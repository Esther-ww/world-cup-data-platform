<?php
/** 成员B | 统一入口：分发 A/B/C，只有 public 目录对外开放。 */
require dirname(__DIR__).'/src/bootstrap.php';
$p=$_GET['p']??'matches';$tab=$_GET['tab']??'';
if($_SERVER['REQUEST_METHOD']==='POST'){
 $action=$_POST['action']??'';
 if(in_array($action,['register','login','logout','favorite','message','approve','delete','updateTeam','updateMember','publish','unpublish'],true)){require dirname(__DIR__).'/src/Controller.php';exit;}
 if(in_array($action,['teamSave','teamDelete','playerSave','playerDelete','squadAdd','squadDelete','lineupSave','lineupDelete','import'],true)){require dirname(__DIR__).'/src/PlayerController.php';exit;}
}
if(in_array($p,['about','auth','profile','account_admin','catalog','downloads','file'],true))require dirname(__DIR__).'/src/Controller.php';
elseif(in_array($p,['teams','team','players','player','lineup'],true)||($p==='admin'&&in_array($tab,['','team','player','squad','lineup','import'],true)))require dirname(__DIR__).'/src/PlayerController.php';
else require dirname(__DIR__).'/src/MatchController.php';
