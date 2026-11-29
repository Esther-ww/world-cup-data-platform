-- A/B/C集成历史版 SQLite18表；正式MySQL见install.sql。
PRAGMA foreign_keys = ON;



CREATE TABLE competitions (
  id         INTEGER PRIMARY KEY,
  year INTEGER NOT NULL UNIQUE,
  edition INTEGER NOT NULL,
  points_per_win INTEGER NOT NULL DEFAULT 3 CHECK(points_per_win IN (2,3)),
  name       VARCHAR(100) NOT NULL,
  start_date DATE NOT NULL,
  end_date   DATE NOT NULL
);

CREATE TABLE matches (
  id             INTEGER PRIMARY KEY,
  competition_id INTEGER NOT NULL REFERENCES competitions(id) ON DELETE RESTRICT,
  group_id INTEGER NULL REFERENCES tournament_groups(id) ON DELETE RESTRICT,
  stage          VARCHAR(40) NOT NULL,
  kickoff_utc    VARCHAR(19) NULL,
  match_date DATE NOT NULL,
  local_time VARCHAR(5) NULL,
  time_note VARCHAR(200) NOT NULL DEFAULT '',
  extra_time INTEGER NOT NULL DEFAULT 0,
  home_penalties INTEGER NULL,
  away_penalties INTEGER NULL,
  source_url VARCHAR(500) NOT NULL DEFAULT '',
  home_team_id   INTEGER NOT NULL REFERENCES teams(id) ON DELETE RESTRICT,
  away_team_id   INTEGER NOT NULL REFERENCES teams(id) ON DELETE RESTRICT,
  home_score     INTEGER NULL,
  away_score     INTEGER NULL,
  status         VARCHAR(16) NOT NULL,
  venue          VARCHAR(120) NOT NULL DEFAULT '',
  CHECK (home_team_id <> away_team_id)
);

CREATE TABLE teams (
  id           INTEGER PRIMARY KEY,
  name         VARCHAR(80) NOT NULL,
  name_en      VARCHAR(80) NOT NULL DEFAULT '',
  country_code CHAR(3) NOT NULL UNIQUE
);

CREATE TABLE players (
  id          INTEGER PRIMARY KEY,
  name        VARCHAR(100) NOT NULL,
  name_en     VARCHAR(100) NOT NULL DEFAULT '',
  birth_date  DATE NULL,
  nationality VARCHAR(60) NOT NULL,
  position    VARCHAR(2) NOT NULL CHECK (position IN ('GK','DF','MF','FW','UN'))
);

CREATE INDEX idx_players_name ON players(name);
CREATE INDEX idx_players_position ON players(position);

CREATE TABLE squads (
  competition_id INTEGER NOT NULL REFERENCES competitions(id) ON DELETE CASCADE,
  team_id        INTEGER NOT NULL REFERENCES teams(id) ON DELETE RESTRICT,
  player_id      INTEGER NOT NULL REFERENCES players(id) ON DELETE RESTRICT,
  shirt_number   INTEGER NULL CHECK (shirt_number BETWEEN 1 AND 99),
  PRIMARY KEY (competition_id, team_id, player_id),
  UNIQUE (competition_id, team_id, shirt_number),
  UNIQUE (competition_id, player_id)
);

CREATE TABLE lineups (
  id         INTEGER PRIMARY KEY,
  match_id   INTEGER NOT NULL REFERENCES matches(id) ON DELETE CASCADE,
  team_id    INTEGER NOT NULL REFERENCES teams(id) ON DELETE RESTRICT,
  formation  VARCHAR(16) NOT NULL,
  created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  UNIQUE (match_id, team_id)
);

CREATE TABLE lineup_players (
  lineup_id  INTEGER NOT NULL REFERENCES lineups(id) ON DELETE CASCADE,
  player_id  INTEGER NOT NULL REFERENCES players(id) ON DELETE RESTRICT,
  is_starter INTEGER NOT NULL DEFAULT 1 CHECK (is_starter IN (0,1)),
  position   VARCHAR(2) NOT NULL CHECK (position IN ('GK','DF','MF','FW','UN')),
  x          INTEGER NULL CHECK (x BETWEEN 0 AND 100),
  y          INTEGER NULL CHECK (y BETWEEN 0 AND 100),
  PRIMARY KEY (lineup_id, player_id)
);

CREATE TABLE users(id INTEGER PRIMARY KEY,username VARCHAR(48) NOT NULL UNIQUE,password_hash VARCHAR(255) NOT NULL,role VARCHAR(8) NOT NULL DEFAULT 'user');
CREATE TABLE team_profiles(id INTEGER PRIMARY KEY,name VARCHAR(80) NOT NULL,intro TEXT NOT NULL,contact VARCHAR(120) NOT NULL);
CREATE TABLE team_members(id INTEGER PRIMARY KEY,profile_id INTEGER NOT NULL,label VARCHAR(8) NOT NULL UNIQUE,intro TEXT NOT NULL,display_order INTEGER NOT NULL,FOREIGN KEY(profile_id) REFERENCES team_profiles(id));
CREATE TABLE messages(id INTEGER PRIMARY KEY,user_id INTEGER NOT NULL,body TEXT NOT NULL,status VARCHAR(10) NOT NULL DEFAULT 'pending',created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,FOREIGN KEY(user_id) REFERENCES users(id));
CREATE TABLE assignments(id INTEGER PRIMARY KEY,member_id INTEGER,title VARCHAR(100) NOT NULL,file_key VARCHAR(64) NOT NULL UNIQUE,FOREIGN KEY(member_id) REFERENCES team_members(id));
CREATE TABLE favorite_matches(user_id INTEGER NOT NULL,match_id INTEGER NOT NULL,PRIMARY KEY(user_id,match_id),FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE,FOREIGN KEY(match_id) REFERENCES matches(id) ON DELETE CASCADE);
CREATE TABLE favorite_teams(user_id INTEGER NOT NULL,team_id INTEGER NOT NULL,PRIMARY KEY(user_id,team_id),FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE,FOREIGN KEY(team_id) REFERENCES teams(id) ON DELETE CASCADE);
INSERT INTO team_profiles VALUES(1,'世界杯数据平台项目组','从赛程、球队与球员三个角度了解世界杯。','');
INSERT INTO team_members VALUES(1,1,'A','账号、收藏、团队主页与资料下载',1),(2,1,'B','赛程、比赛数据与积分榜',2),(3,1,'C','球队、球员与阵容',3);
INSERT INTO assignments(member_id,title,file_key) VALUES(NULL,'需求文档','requirements'),(NULL,'用户手册','manual');
INSERT INTO assignments(member_id,title,file_key) VALUES(1,'A：网页jQuery实验助手（实验一附件）','a_plugin');
INSERT INTO assignments(member_id,title,file_key) VALUES(3,'C：数据库工程作业（图书管理系统）','c_assignment');


CREATE TABLE tournament_groups(id INTEGER PRIMARY KEY,competition_id INTEGER NOT NULL REFERENCES competitions(id) ON DELETE RESTRICT,name VARCHAR(80) NOT NULL,stage_number INTEGER NOT NULL DEFAULT 1,stage_name VARCHAR(40) NOT NULL DEFAULT 'group stage',UNIQUE(competition_id,name));
CREATE TABLE match_team_stats(id INTEGER PRIMARY KEY,match_id INTEGER NOT NULL REFERENCES matches(id) ON DELETE RESTRICT,team_id INTEGER NOT NULL REFERENCES teams(id) ON DELETE RESTRICT,possession REAL NULL CHECK(possession BETWEEN 0 AND 100),shots INTEGER NULL CHECK(shots>=0),shots_on_target INTEGER NULL CHECK(shots_on_target>=0),corners INTEGER NULL CHECK(corners>=0),fouls INTEGER NULL CHECK(fouls>=0),source_url VARCHAR(500) NOT NULL DEFAULT '',UNIQUE(match_id,team_id));
CREATE TABLE match_events(id INTEGER PRIMARY KEY,match_id INTEGER NOT NULL REFERENCES matches(id) ON DELETE RESTRICT,team_id INTEGER NOT NULL REFERENCES teams(id) ON DELETE RESTRICT,player_id INTEGER NULL REFERENCES players(id) ON DELETE RESTRICT,event_type VARCHAR(20) NOT NULL CHECK(event_type IN ('goal','own_goal','penalty','yellow','red','substitution')),minute INTEGER NOT NULL CHECK(minute BETWEEN 0 AND 150),stoppage_minute INTEGER NOT NULL DEFAULT 0 CHECK(stoppage_minute BETWEEN 0 AND 30),related_player_id INTEGER NULL REFERENCES players(id) ON DELETE RESTRICT,note VARCHAR(500) NOT NULL DEFAULT '',source_url VARCHAR(500) NOT NULL DEFAULT '');
CREATE TABLE standings(id INTEGER PRIMARY KEY,group_id INTEGER NOT NULL REFERENCES tournament_groups(id) ON DELETE RESTRICT,team_id INTEGER NOT NULL REFERENCES teams(id) ON DELETE RESTRICT,rank_position INTEGER NULL CHECK(rank_position>0),played INTEGER NOT NULL CHECK(played>=0),won INTEGER NOT NULL CHECK(won>=0),drawn INTEGER NOT NULL CHECK(drawn>=0),lost INTEGER NOT NULL CHECK(lost>=0),goals_for INTEGER NOT NULL CHECK(goals_for>=0),goals_against INTEGER NOT NULL CHECK(goals_against>=0),points INTEGER NOT NULL CHECK(points>=0),source_url VARCHAR(500) NOT NULL DEFAULT '',UNIQUE(group_id,team_id),UNIQUE(group_id,rank_position));
CREATE INDEX idx_matches_filter ON matches(competition_id,kickoff_utc);
CREATE INDEX idx_events_time ON match_events(match_id,minute,stoppage_minute);
CREATE VIEW a_team_catalog AS SELECT id,name AS title FROM teams;
CREATE VIEW a_match_catalog AS SELECT m.id, h.name || ' vs ' || a.name AS title FROM matches m JOIN teams h ON h.id=m.home_team_id JOIN teams a ON a.id=m.away_team_id;
