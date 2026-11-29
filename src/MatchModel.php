<?php
/** 成员B | 世界杯数据平台；姓名、学号待填写。 */

require_once __DIR__.'/PlayerModel.php';
class MatchModel extends PlayerModel {
 const TABLES = [
 'competitions'=>['year','edition','points_per_win','name','start_date','end_date'],
 'tournament_groups'=>['competition_id','name','stage_number','stage_name'],
 'matches'=>['competition_id','group_id','stage','kickoff_utc','match_date','local_time','time_note','home_team_id','away_team_id','home_score','away_score','status','venue','extra_time','home_penalties','away_penalties','source_url'],
 'match_team_stats'=>['match_id','team_id','possession','shots','shots_on_target','corners','fouls','source_url'],
 'match_events'=>['match_id','team_id','player_id','event_type','minute','stoppage_minute','related_player_id','note','source_url'],
 'standings'=>['group_id','team_id','rank_position','played','won','drawn','lost','goals_for','goals_against','points','source_url']];
 function filter(array $f): array {
  $w=[];$p=[];foreach(['competition'=>'competition_id','stage'=>'stage'] as $k=>$c){if(($f[$k]??'')!==''){$w[]='m.'.$c.'=?';$p[]=$f[$k];}}
  if(($f['team']??'')!==''){$w[]='(m.home_team_id=? OR m.away_team_id=?)';$p[]=$f['team'];$p[]=$f['team'];}
  if(($f['date']??'')!==''){$w[]='COALESCE(DATE(m.kickoff_utc),m.match_date)=?';$p[]=$f['date'];}
  $where=$w?' WHERE '.implode(' AND ',$w):'';$total=(int)$this->scalar('SELECT COUNT(*) FROM matches m'.$where,$p);$pages=max(1,(int)ceil($total/10));$page=min($pages,max(1,(int)($f['page']??1)));$offset=($page-1)*10;
  return ['total'=>$total,'pages'=>$pages,'page'=>$page,'rows'=>$this->rows('SELECT m.*,c.year,c.name competition_name,h.name home_name,a.name away_name FROM matches m JOIN competitions c ON c.id=m.competition_id JOIN teams h ON h.id=m.home_team_id JOIN teams a ON a.id=m.away_team_id'.$where.' ORDER BY m.kickoff_utc,m.id LIMIT 10 OFFSET '.$offset,$p)];
 }
 function stats(int $id): array {return $this->rows('SELECT s.*,t.name team_name FROM match_team_stats s JOIN teams t ON t.id=s.team_id WHERE s.match_id=? ORDER BY s.id',[$id]);}
 function events(int $id): array {return $this->rows('SELECT e.*,t.name team_name,p.name player_name,r.name related_name FROM match_events e JOIN teams t ON t.id=e.team_id LEFT JOIN players p ON p.id=e.player_id LEFT JOIN players r ON r.id=e.related_player_id WHERE e.match_id=? ORDER BY e.minute,e.stoppage_minute,e.id',[$id]);}
 function standingList(int $comp): array {return $this->rows('SELECT s.*,g.name group_name,t.name team_name FROM standings s JOIN tournament_groups g ON g.id=s.group_id JOIN teams t ON t.id=s.team_id WHERE g.competition_id=? ORDER BY g.name,s.rank_position',[$comp]);}
 function table(string $t): string {if(!isset(self::TABLES[$t]))throw new DomainException('未知数据表');return $t;}
 function findRecord(string $t,int $id): ?array {return $this->row('SELECT * FROM '.$this->table($t).' WHERE id=?',[$id]);}
 function number($v,string $k,int $max=2147483647): int {if(!is_string($v)&&!is_int($v))throw new DomainException($k.'格式错误');$n=filter_var($v,FILTER_VALIDATE_INT,['options'=>['min_range'=>0,'max_range'=>$max]]);if($n===false)throw new DomainException($k.'须为0至'.$max.'的整数');return $n;}
 function validate(string $t,array $input): array {
  $this->table($t);$v=[];$nullable=['kickoff_utc','local_time','rank_position','home_penalties','away_penalties','group_id','home_score','away_score','possession','shots','shots_on_target','corners','fouls','player_id','related_player_id'];$text=['local_time','time_note','stage_name','match_date','name','start_date','end_date','stage','kickoff_utc','status','venue','event_type','note','source_url'];
  foreach(self::TABLES[$t] as $k){$raw=$input[$k]??'';if(!is_string($raw)&&!is_int($raw))throw new DomainException($k.'格式错误');$raw=trim((string)$raw);if(in_array($k,$nullable,true)&&$raw===''){$v[$k]=null;continue;}if(in_array($k,$text,true)){if(mb_strlen($raw)>500)throw new DomainException($k.'过长');$v[$k]=$raw;}else{if($k==='possession'){if(!is_numeric($raw)||(float)$raw<0||(float)$raw>100)throw new DomainException('控球率必须为0至100');$v[$k]=(float)$raw;}else $v[$k]=$this->number($raw,$k);}}
  foreach(['competition_id'=>'competitions','group_id'=>'tournament_groups','home_team_id'=>'teams','away_team_id'=>'teams','team_id'=>'teams','match_id'=>'matches','player_id'=>'players','related_player_id'=>'players'] as $k=>$target){if(array_key_exists($k,$v)&&$v[$k]!==null&&!$this->row('SELECT id FROM '.$target.' WHERE id=?',[$v[$k]]))throw new DomainException($k.'所引用的记录不存在');}
  foreach(['start_date','end_date','match_date','kickoff_utc'] as $k){if(isset($v[$k])){$fmt=$k==='kickoff_utc'?'Y-m-d H:i:s':'Y-m-d';$d=DateTime::createFromFormat('!'.$fmt,$v[$k]);if(!$d||$d->format($fmt)!==$v[$k])throw new DomainException($k.'日期格式错误');}}
  if(isset($v['name'])&&$v['name']==='')throw new DomainException('名称不能为空');
  if($t==='competitions'&&(!in_array($v['points_per_win'],[2,3],true)||$v['year']<1930||$v['year']>2100||$v['edition']<1))throw new DomainException('年份、届次或胜场积分无效');
  if($t==='competitions'&&$v['start_date']>$v['end_date'])throw new DomainException('结束日期不能早于开始日期');
  if($t==='matches'){
   if($v['home_team_id']===$v['away_team_id'])throw new DomainException('主客队不能相同');
   if(($v['home_penalties']===null)!==($v['away_penalties']===null))throw new DomainException('点球大战双方比分必须同时填写或留空');
   if($v['extra_time']>1)throw new DomainException('extra_time只能是0或1');
   if($v['local_time']!==null&&!preg_match('/^([01][0-9]|2[0-3]):[0-5][0-9]$/D',$v['local_time']))throw new DomainException('当地时间须为HH:MM或留空');
   if($v['stage']===''||!in_array($v['status'],['scheduled','live','finished'],true))throw new DomainException('阶段或状态无效');
   if($v['status']==='scheduled'&&($v['home_score']!==null||$v['away_score']!==null))throw new DomainException('未开赛比分必须留空');
   if($v['status']!=='scheduled'&&($v['home_score']===null||$v['away_score']===null))throw new DomainException('进行中及完赛必须填写比分');
   if($v['group_id']&&!$this->row('SELECT id FROM tournament_groups WHERE id=? AND competition_id=?',[$v['group_id'],$v['competition_id']]))throw new DomainException('小组不属于所选届次');
  }
  if(in_array($t,['match_events','match_team_stats'],true)){
   $match=$this->matchFind($v['match_id']);if(!in_array($v['team_id'],[(int)$match['home_team_id'],(int)$match['away_team_id']],true))throw new DomainException('球队不参加本场比赛');
   if($t==='match_team_stats'){if(($v['possession']??0)>100||($v['shots']!==null&&$v['shots_on_target']!==null&&$v['shots_on_target']>$v['shots']))throw new DomainException('控球率或射正数无效');}
   else {
    if(!in_array($v['event_type'],['goal','own_goal','penalty','yellow','red','substitution'],true))throw new DomainException('事件类型无效');
    if($v['minute']>150||$v['stoppage_minute']>30)throw new DomainException('分钟或补时超出范围');
    foreach(['player_id','related_player_id'] as $k)if($v[$k]&&!$this->row('SELECT 1 FROM squads WHERE competition_id=? AND team_id=? AND player_id=?',[$match['competition_id'],$v['team_id'],$v[$k]]))throw new DomainException('球员不属于该届次球队');
    if($v['event_type']==='substitution'&&(!$v['player_id']||!$v['related_player_id']||$v['player_id']===$v['related_player_id']))throw new DomainException('换人需填写两名不同球员（球员为换下，关联球员为换上）');
   }
  }
  if($t==='standings'){
   $g=$this->row('SELECT g.*,c.points_per_win FROM tournament_groups g JOIN competitions c ON c.id=g.competition_id WHERE g.id=?',[$v['group_id']]);
   if(($v['rank_position']!==null&&$v['rank_position']<1)||$v['played']!==$v['won']+$v['drawn']+$v['lost']||$v['points']!==(int)$g['points_per_win']*$v['won']+$v['drawn'])throw new DomainException('排名、场次或积分不合法');
   if(!$this->row('SELECT 1 FROM squads WHERE competition_id=? AND team_id=?',[$g['competition_id'],$v['team_id']]))throw new DomainException('球队不在该届次名单');
  }
  if(isset($v['source_url'])&&$v['source_url']!==''&&!preg_match('~^https?://[^\s]+$~D',$v['source_url']))throw new DomainException('来源必须为http(s)网址');
  return $v;
 }
 function save(string $t,int $id,array $input): int {
  $v=$this->validate($t,$input);if($id&&!$this->findRecord($t,$id))throw new DomainException('记录不存在');
  if($t==='matches'&&$id){$old=$this->findRecord($t,$id);if($old['competition_id']!=$v['competition_id']||$old['home_team_id']!=$v['home_team_id']||$old['away_team_id']!=$v['away_team_id']){foreach(['lineups','match_events','match_team_stats','favorite_matches'] as $ref){if($this->scalar('SELECT COUNT(*) FROM '.$ref.' WHERE match_id=?',[$id]))throw new DomainException('比赛已有阵容、事件、统计或收藏，禁止更改参赛关系');}}}
  if($t==='tournament_groups'&&$id){$old=$this->findRecord($t,$id);if($old['competition_id']!=$v['competition_id']&&($this->scalar('SELECT COUNT(*) FROM matches WHERE group_id=?',[$id])||$this->scalar('SELECT COUNT(*) FROM standings WHERE group_id=?',[$id])))throw new DomainException('小组存在关联记录，禁止更改届次');}
  $cols=array_keys($v);$args=array_values($v);if($id){$sql='UPDATE '.$t.' SET '.implode(',',array_map(fn($k)=>$k.'=?',$cols)).' WHERE id=?';$args[]=$id;}else{$sql='INSERT INTO '.$t.' ('.implode(',',$cols).') VALUES ('.implode(',',array_fill(0,count($cols),'?')).')';}
  try{$this->q($sql,$args);}catch(PDOException $e){throw new DomainException('保存失败：请检查重复记录、外键及数值范围');}return $id?: (int)$this->db->lastInsertId();
 }
 function deleteRecord(string $t,int $id): void {
  $this->table($t);if(!$this->findRecord($t,$id))throw new DomainException('记录不存在');
  $refs=match($t){'competitions'=>[['matches','competition_id'],['squads','competition_id'],['tournament_groups','competition_id']],'tournament_groups'=>[['matches','group_id'],['standings','group_id']],'matches'=>[['lineups','match_id'],['match_team_stats','match_id'],['match_events','match_id'],['favorite_matches','match_id']],default=>[]};
  foreach($refs as [$ref,$key])if($this->scalar('SELECT COUNT(*) FROM '.$ref.' WHERE '.$key.'=?',[$id]))throw new DomainException('存在关联数据，禁止删除');
  $this->q('DELETE FROM '.$t.' WHERE id=?',[$id]);
 }
 function importCsv(string $t,string $path,bool $dry=false): int {
  $this->table($t);if(!is_file($path)||filesize($path)>16777216)throw new DomainException('CSV不存在或超过16MB');
  $f=fopen($path,'rb');try{$head=fgetcsv($f,0,',','"','');if(!$head)throw new DomainException('CSV为空');$head[0]=preg_replace('/^\xEF\xBB\xBF/','',$head[0]);if($head!==array_merge(['id'],self::TABLES[$t]))throw new DomainException('表头不匹配');$this->db->beginTransaction();$n=0;try{while(($r=fgetcsv($f,0,',','"',''))!==false){if($r===[null])continue;$line=$n+2;if(count($r)!==count($head))throw new DomainException('第'.$line.'行列数错误');$v=array_combine($head,$r);$id=$this->number($v['id'],'id');if($id<1||$this->findRecord($t,$id))throw new DomainException('第'.$line.'行ID已存在或无效');$clean=$this->validate($t,$v);$this->q('INSERT INTO '.$t.' (id,'.implode(',',array_keys($clean)).') VALUES ('.implode(',',array_fill(0,count($clean)+1,'?')).')',array_merge([$id],array_values($clean)));$n++;}if(!$n)throw new DomainException('CSV没有数据行');if($dry)$this->db->rollBack();else $this->db->commit();return $n;}catch(Throwable $e){if($this->db->inTransaction())$this->db->rollBack();throw new DomainException('CSV整批回滚：'.$e->getMessage());}}finally{fclose($f);}
 }
}
