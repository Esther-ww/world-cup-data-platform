<?php
/** 成员B | 控制器：路由、会话权限、CSRF与模型调用。 */

require_once __DIR__.'/MatchModel.php';
session_start(['use_strict_mode'=>1,'cookie_httponly'=>true,'cookie_samesite'=>'Lax','cookie_secure'=>!empty($_SERVER['HTTPS'])&&$_SERVER['HTTPS']!=='off']);
$_SESSION['csrf']??=bin2hex(random_bytes(32));
function c_h($v): string {return htmlspecialchars((string)($v??''),ENT_QUOTES|ENT_SUBSTITUTE,'UTF-8');}
function c_url(array $v): string {return '?'.http_build_query($v);}
function b_id($v): int {if(!is_scalar($v)||filter_var($v,FILTER_VALIDATE_INT,['options'=>['min_range'=>1]])===false)throw new DomainException('ID格式错误');return (int)$v;}
function b_redirect($p): never {header('Location: '.c_url($p),true,303);exit;}
function b_view($view,$data=[]): void {global $me,$admin,$page;extract($data);c_page_head('赛事中心',$me,$admin,$page);require dirname(__DIR__).'/views/match/'.$view.'.php';c_page_foot();}
require_once dirname(__DIR__).'/views/layout.php';
$m=new MatchModel;$me=$m->row('SELECT id,username,role FROM users WHERE id=?',[$_SESSION['uid']??0]);$admin=($me['role']??'')==='admin';$page=$_GET['p']??'matches';$GLOBALS['flash']=$_SESSION['flash']??'';unset($_SESSION['flash']);
try{
 if($_SERVER['REQUEST_METHOD']==='POST'){
  if(!$admin){http_response_code(403);throw new RuntimeException('需要管理员权限');}
  if(!is_string($_POST['csrf']??null)||!hash_equals($_SESSION['csrf'],$_POST['csrf'])){http_response_code(403);throw new RuntimeException('CSRF校验失败');}
  $table=$m->table(is_string($_POST['table']??null)?$_POST['table']:'');$action=$_POST['action']??'';
  if($action==='b_save')$m->save($table,($_POST['id']??'')===''?0:b_id($_POST['id']),$_POST);
  elseif($action==='b_delete')$m->deleteRecord($table,b_id($_POST['id']??0));
  elseif($action==='b_import'){if(!isset($_FILES['csv'])||$_FILES['csv']['error']!==UPLOAD_ERR_OK||!is_uploaded_file($_FILES['csv']['tmp_name']))throw new DomainException('请选择16MB以内的CSV文件');$dry=($_POST['dry']??'')==='1';$n=$m->importCsv($table,$_FILES['csv']['tmp_name'],$dry);$_SESSION['flash']='CSV '.$n.'行'.($dry?'校验通过，未写入':'导入成功');}
  else throw new DomainException('未知写操作');
  $_SESSION['flash']??='操作成功，前台数据已同步。积分榜采用独立维护的核验快照，修改赛果后请同步复核。';b_redirect(['p'=>'b_admin','table'=>$table,'competition'=>(int)($_POST['_competition']??2026)]);
 }
 if($page==='matches'){
  $f=[];foreach(['competition','team','date','stage','page'] as $k){$f[$k]=$_GET[$k]??($k==='competition'?'2026':'');if(!is_string($f[$k])||strlen($f[$k])>100)throw new DomainException('筛选参数格式错误');}
  foreach(['competition','team','page'] as $k)if($f[$k]!=='')b_id($f[$k]);if($f['date']!==''&&(!preg_match('/^\d{4}-\d{2}-\d{2}$/D',$f['date'])||!checkdate((int)substr($f['date'],5,2),(int)substr($f['date'],8,2),(int)substr($f['date'],0,4))))throw new DomainException('日期无效');
  b_view('schedule',['result'=>$m->filter($f),'f'=>$f,'teams'=>$m->adminTeamList(),'competitions'=>$m->rows('SELECT * FROM competitions ORDER BY start_date DESC'),'stages'=>$m->rows('SELECT DISTINCT stage FROM matches ORDER BY stage')]);
 }elseif($page==='match'){
  $match=$m->matchFind(b_id($_GET['id']??0));if(!$match){http_response_code(404);throw new RuntimeException('比赛不存在');}
  b_view('detail',['match'=>$match,'stats'=>$m->stats((int)$match['id']),'events'=>$m->events((int)$match['id'])]);
 }elseif($page==='standings'){
  $comp=isset($_GET['competition'])?b_id($_GET['competition']):2026;b_view('standings',['rows'=>$m->standingList($comp),'comp'=>$comp,'competitions'=>$m->rows('SELECT * FROM competitions ORDER BY year DESC')]);
 }elseif($page==='coverage'){b_view('coverage',['coverage'=>json_decode(file_get_contents(dirname(__DIR__).'/data/history/coverage.json'),true)]);
 }elseif($page==='b_admin'){
  if(!$admin){http_response_code(403);throw new RuntimeException('需要管理员权限');}$t=$m->table($_GET['table']??'matches');$edit=isset($_GET['edit'])?$m->findRecord($t,b_id($_GET['edit'])):null;
  $selectedCompetition=isset($_GET['competition'])?b_id($_GET['competition']):2026;
  if($edit){if(isset($edit['competition_id']))$selectedCompetition=(int)$edit['competition_id'];elseif(isset($edit['match_id']))$selectedCompetition=(int)$m->matchFind((int)$edit['match_id'])['competition_id'];elseif(isset($edit['group_id']))$selectedCompetition=(int)$m->findRecord('tournament_groups',(int)$edit['group_id'])['competition_id'];}
  $where='';$args=[];if(in_array($t,['matches','tournament_groups'])){$where=' WHERE competition_id=?';$args[]=$selectedCompetition;}elseif(in_array($t,['match_events','match_team_stats'])){$where=' WHERE match_id IN(SELECT id FROM matches WHERE competition_id=?)';$args[]=$selectedCompetition;}elseif($t==='standings'){$where=' WHERE group_id IN(SELECT id FROM tournament_groups WHERE competition_id=?)';$args[]=$selectedCompetition;}
  if(!empty($_GET['record'])){$where.=($where?' AND ':' WHERE ').'id=?';$args[]=b_id($_GET['record']);}
  $adminPage=max(1,(int)($_GET['page']??1));$total=(int)$m->scalar('SELECT COUNT(*) FROM '.$t.$where,$args);$adminPages=max(1,(int)ceil($total/30));$adminPage=min($adminPage,$adminPages);$offset=($adminPage-1)*30;
  b_view('admin',['table'=>$t,'fields'=>MatchModel::TABLES[$t],'edit'=>$edit,'rows'=>$m->rows('SELECT * FROM '.$t.$where.' ORDER BY id DESC LIMIT 30 OFFSET '.$offset,$args),'m'=>$m,'selectedCompetition'=>$selectedCompetition,'competitionChoices'=>$m->rows('SELECT * FROM competitions ORDER BY year DESC'),'adminPage'=>$adminPage,'adminPages'=>$adminPages,'adminTotal'=>$total]);
 }else{http_response_code(404);throw new RuntimeException('页面不存在');}
}catch(DomainException $e){http_response_code(422);c_page_head('输入校验未通过',$me,$admin,$page);echo '<h1>输入校验未通过</h1><p role="alert">'.c_h($e->getMessage()).'</p><a href="?p=b_admin">返回管理</a>';c_page_foot();}
catch(Throwable $e){if(http_response_code()<400)http_response_code(500);error_log('[B] '.$e->getMessage());c_page_head('操作未完成',$me,$admin,$page);echo '<p role="alert">'.c_h($e instanceof RuntimeException&&!($e instanceof PDOException)?$e->getMessage():'服务异常，请检查数据库与日志').'</p>';c_page_foot();}
