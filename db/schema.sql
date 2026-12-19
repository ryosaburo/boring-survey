-- ボーリング調査データベース（SQLite）。作り方: uv run python scripts/build_db.py
-- この DB は元のファイルから毎回作り直す。直接書き換えず、修正は db/corrections.csv に足す。

CREATE TABLE sources (
  source_id   TEXT PRIMARY KEY,          -- city / kuni / kuni_wide
  name        TEXT NOT NULL,
  attribution TEXT NOT NULL              -- 配るときに表示する出典
);

CREATE TABLE boreholes (
  borehole_id      TEXT PRIMARY KEY,     -- city_… / kuni_… / kuniw_…
  source_id        TEXT NOT NULL REFERENCES sources,
  name             TEXT,                 -- 元の資料名、または調査名とボーリング名
  source_url       TEXT,                 -- 元の PDF（福岡市のみ）
  project_key      TEXT NOT NULL,        -- 同じ工事の孔をまとめる鍵
  lat              REAL,
  lon              REAL,
  pos_quality      TEXT,                 -- written / written_tokyo_converted / address / manual
  coord_dms_ok     INTEGER CHECK (coord_dms_ok IN (0,1)),     -- 元の資料の分・秒が 60 未満か（度分秒の記載が無ければ NULL）
  in_fukuoka_city  INTEGER CHECK (in_fukuoka_city IN (0,1)),  -- lat, lon が 7 区の境界の内側か（位置が無ければ NULL）
  in_city          INTEGER NOT NULL CHECK (in_city IN (0,1)),  -- 学習での区分（境界の判定は in_fukuoka_city）
  survey_year      INTEGER,              -- KuniJiban: 調査開始の年
  fiscal_year      TEXT,                 -- 福岡市: 年度（書いてあるまま）
  elevation_m      REAL,                 -- 学習に使う値（補正後）
  elevation_written_m REAL,              -- 柱状図に書かれた値
  dem_m            REAL,                 -- 国土地理院の 5 m 標高
  total_depth_m    REAL,
  groundwater_m    REAL,                 -- 今は福岡市のみ
  pdf_class        TEXT,                 -- A / B / C
  read_by          TEXT,
  check_status     TEXT,                 -- text_match / text_partial / consistency_only
  low_confidence   INTEGER,
  use_for_model    INTEGER NOT NULL CHECK (use_for_model IN (0,1)),
  exclude_reason   TEXT,
  flag_elev        INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX boreholes_latlon ON boreholes (lat, lon);
CREATE INDEX boreholes_project ON boreholes (project_key);

CREATE TABLE layers (
  borehole_id TEXT NOT NULL REFERENCES boreholes,
  kind        TEXT NOT NULL,             -- soil（土質）/ engineering（工学的地質区分）
  seq         INTEGER NOT NULL,          -- kind ごとに上から 1, 2, …（元の並び）
  top_m       REAL,
  bottom_m    REAL,
  soil        TEXT,
  color       TEXT,
  note        TEXT,
  PRIMARY KEY (borehole_id, kind, seq)
);

CREATE TABLE spt (
  borehole_id    TEXT NOT NULL REFERENCES boreholes,
  seq            INTEGER NOT NULL,
  depth_m        REAL,
  blows_10cm_1   REAL,
  blows_10cm_2   REAL,
  blows_10cm_3   REAL,
  n_value        REAL,                   -- KuniJiban は合計打撃回数（今の学習と同じ扱い）
  penetration_cm REAL,
  note           TEXT,
  PRIMARY KEY (borehole_id, seq)
);

CREATE TABLE support_layer (
  borehole_id  TEXT NOT NULL REFERENCES boreholes,
  definition   TEXT NOT NULL,            -- n50_first / n50_cont3m
  depth_m      REAL,                     -- 届いていなければ NULL
  reached      INTEGER NOT NULL CHECK (reached IN (0,1)),
  max_spt_m    REAL,
  soft_below   INTEGER,                  -- n50_first のより下に N<30 があるか
  PRIMARY KEY (borehole_id, definition)
);

CREATE TABLE corrections (
  correction_id INTEGER PRIMARY KEY,
  borehole_id   TEXT NOT NULL REFERENCES boreholes,
  table_name    TEXT NOT NULL,
  kind          TEXT,                    -- layers のときだけ
  seq           INTEGER,                 -- layers と spt のときだけ
  column_name   TEXT NOT NULL,
  old_value     TEXT,
  new_value     TEXT,
  reason        TEXT NOT NULL,
  corrected_by  TEXT,
  corrected_at  TEXT
);

CREATE TABLE model_versions (
  model_version TEXT PRIMARY KEY,
  created_at    TEXT,
  description   TEXT,
  n_train       INTEGER
);

CREATE TABLE grid_predictions (
  model_version TEXT NOT NULL REFERENCES model_versions,
  lat           REAL NOT NULL,
  lon           REAL NOT NULL,
  ward          TEXT,
  pred_m        REAL NOT NULL,
  lo_m          REAL NOT NULL,
  hi_m          REAL NOT NULL,
  dmin_km       REAL NOT NULL,
  PRIMARY KEY (model_version, lat, lon)
);

-- 液状化の簡易判定（地点ごと。地点の間は補間しない）。計算は未実装で、今は空。
CREATE TABLE liquefaction (
  borehole_id    TEXT NOT NULL REFERENCES boreholes,
  method         TEXT NOT NULL,          -- 計算方法と版の名前
  kh             REAL NOT NULL CHECK (kh > 0),  -- 想定した揺れ（地表の水平震度）
  applicable     INTEGER NOT NULL CHECK (applicable IN (0,1)),  -- 判定する層が無い（岩盤・粘性土が主体など）なら 0
  pl             REAL CHECK (pl >= 0),
  min_fl         REAL CHECK (min_fl >= 0),
  min_fl_depth_m REAL,
  groundwater_m  REAL,                   -- 計算に使った地下水位
  assumptions    TEXT NOT NULL,          -- 仮定の内容（細粒分含有率、単位体積重量など）。画面にも出す
  calculated_at  TEXT,
  PRIMARY KEY (borehole_id, method, kh),
  CHECK (applicable = 1 OR (pl IS NULL AND min_fl IS NULL AND min_fl_depth_m IS NULL))
);
