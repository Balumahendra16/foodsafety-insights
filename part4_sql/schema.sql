-- SQLite and MySQL 8 compatible schema. In SQLite, enable PRAGMA foreign_keys=ON
-- on the connection before running this file; MySQL enforces foreign keys by default.
DROP TABLE IF EXISTS violations;
DROP TABLE IF EXISTS inspections;
DROP TABLE IF EXISTS violation_codes;
DROP TABLE IF EXISTS establishments;

CREATE TABLE establishments (
    est_id INTEGER PRIMARY KEY,
    name VARCHAR(160) NOT NULL,
    address VARCHAR(200) NOT NULL,
    borough VARCHAR(40) NOT NULL CHECK (borough IN ('Harbor Heights','Old Quarter','Northfield','Southgate','Westbrook','Unknown')),
    zip_code VARCHAR(5),
    cuisine VARCHAR(60) NOT NULL,
    group_outlets INTEGER CHECK (group_outlets IS NULL OR group_outlets > 0),
    size_band VARCHAR(20) NOT NULL CHECK (size_band IN ('Independent','Small group','Chain','Unknown')),
    permit_date VARCHAR(10),
    zip_borough_mismatch INTEGER NOT NULL CHECK (zip_borough_mismatch IN (0,1)),
    CHECK (zip_code IS NULL OR length(zip_code) = 5)
);

CREATE TABLE violation_codes (
    violation_code VARCHAR(8) PRIMARY KEY,
    description VARCHAR(200) NOT NULL,
    category VARCHAR(60) NOT NULL,
    is_critical INTEGER NOT NULL CHECK (is_critical IN (0,1)),
    points INTEGER NOT NULL CHECK (points >= 0)
);

CREATE TABLE inspections (
    inspection_id INTEGER PRIMARY KEY,
    est_id INTEGER NOT NULL,
    inspection_date VARCHAR(10) NOT NULL,
    inspection_year INTEGER NOT NULL CHECK (inspection_year BETWEEN 2022 AND 2025),
    inspection_month INTEGER NOT NULL CHECK (inspection_month BETWEEN 1 AND 12),
    inspection_type VARCHAR(40) NOT NULL CHECK (inspection_type IN ('Cycle / Initial','Cycle / Re-inspection','Pre-permit / Initial','Unknown')),
    action VARCHAR(40) NOT NULL,
    score REAL CHECK (score IS NULL OR score BETWEEN 0 AND 100),
    recorded_score REAL,
    recomputed_score INTEGER NOT NULL CHECK (recomputed_score BETWEEN 0 AND 100),
    score_source VARCHAR(40) NOT NULL,
    grade VARCHAR(12) NOT NULL CHECK (grade IN ('A','B','C','Pending','N','Missing')),
    grade_was_missing INTEGER NOT NULL CHECK (grade_was_missing IN (0,1)),
    risk_label VARCHAR(20) NOT NULL,
    violation_count INTEGER NOT NULL CHECK (violation_count >= 0),
    critical_count INTEGER NOT NULL CHECK (critical_count >= 0),
    FOREIGN KEY (est_id) REFERENCES establishments(est_id)
);

CREATE TABLE violations (
    violation_id INTEGER PRIMARY KEY,
    inspection_id INTEGER NOT NULL,
    violation_code VARCHAR(8) NOT NULL,
    category VARCHAR(60) NOT NULL,
    is_critical INTEGER NOT NULL CHECK (is_critical IN (0,1)),
    points INTEGER NOT NULL CHECK (points >= 0),
    critical_known INTEGER NOT NULL CHECK (critical_known IN (0,1)),
    unknown_code_flag INTEGER NOT NULL CHECK (unknown_code_flag IN (0,1)),
    FOREIGN KEY (inspection_id) REFERENCES inspections(inspection_id),
    FOREIGN KEY (violation_code) REFERENCES violation_codes(violation_code)
);

CREATE INDEX idx_inspections_est_id ON inspections(est_id);
CREATE INDEX idx_violations_inspection_id ON violations(inspection_id);
CREATE INDEX idx_violations_code ON violations(violation_code);
