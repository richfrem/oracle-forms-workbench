-- FEL example app: tables, sequences and indexes in FEL_OWNER. Run as an administrator.
ALTER SESSION SET CURRENT_SCHEMA = fel_owner;

CREATE SEQUENCE fel_request_seq START WITH 1000 NOCACHE;
CREATE SEQUENCE fel_request_line_seq START WITH 1000 NOCACHE;

CREATE TABLE fel_office (
  office_id    NUMBER(10)    NOT NULL,
  office_code  VARCHAR2(10)  NOT NULL,
  office_name  VARCHAR2(80)  NOT NULL,
  CONSTRAINT fel_office_pk PRIMARY KEY (office_id),
  CONSTRAINT fel_office_code_uk UNIQUE (office_code)
);

CREATE TABLE fel_user_access (
  db_username   VARCHAR2(128) NOT NULL,
  office_id     NUMBER(10)    NOT NULL,
  access_level  VARCHAR2(12)  NOT NULL,
  active_flag   CHAR(1)       DEFAULT 'Y' NOT NULL,
  CONSTRAINT fel_ua_pk PRIMARY KEY (db_username),
  CONSTRAINT fel_ua_upper_ck CHECK (db_username = UPPER(db_username)),
  CONSTRAINT fel_ua_level_ck CHECK (access_level IN ('CLERK','SUPERVISOR','REVIEWER')),
  CONSTRAINT fel_ua_active_ck CHECK (active_flag IN ('Y','N')),
  CONSTRAINT fel_ua_office_fk FOREIGN KEY (office_id) REFERENCES fel_office (office_id)
);
CREATE INDEX fel_ua_office_ix ON fel_user_access (office_id);

CREATE TABLE fel_equipment (
  equipment_id     NUMBER(10)   NOT NULL,
  equipment_code   VARCHAR2(12) NOT NULL,
  equipment_name   VARCHAR2(80) NOT NULL,
  max_request_qty  NUMBER(3)    NOT NULL,
  active_flag      CHAR(1)      DEFAULT 'Y' NOT NULL,
  CONSTRAINT fel_equipment_pk PRIMARY KEY (equipment_id),
  CONSTRAINT fel_equipment_code_uk UNIQUE (equipment_code),
  CONSTRAINT fel_equipment_qty_ck CHECK (max_request_qty BETWEEN 1 AND 20),
  CONSTRAINT fel_equipment_active_ck CHECK (active_flag IN ('Y','N'))
);

CREATE TABLE fel_request (
  request_id     NUMBER(10)     NOT NULL,
  office_id      NUMBER(10)     NOT NULL,
  purpose        VARCHAR2(200)  NOT NULL,
  start_date     DATE           NOT NULL,
  end_date       DATE           NOT NULL,
  status         VARCHAR2(12)   DEFAULT 'DRAFT' NOT NULL,
  decision_note  VARCHAR2(400),
  decided_by     VARCHAR2(128),
  decided_at     TIMESTAMP,
  created_by     VARCHAR2(128)  NOT NULL,
  created_at     TIMESTAMP      NOT NULL,
  updated_by     VARCHAR2(128)  NOT NULL,
  updated_at     TIMESTAMP      NOT NULL,
  version_no     NUMBER(10)     DEFAULT 1 NOT NULL,
  CONSTRAINT fel_request_pk PRIMARY KEY (request_id),
  CONSTRAINT fel_request_office_fk FOREIGN KEY (office_id) REFERENCES fel_office (office_id),
  CONSTRAINT fel_request_creator_fk FOREIGN KEY (created_by) REFERENCES fel_user_access (db_username),
  CONSTRAINT fel_request_decider_fk FOREIGN KEY (decided_by) REFERENCES fel_user_access (db_username),
  CONSTRAINT fel_request_status_ck CHECK (status IN ('DRAFT','SUBMITTED','APPROVED','REJECTED')),
  CONSTRAINT fel_request_dates_ck CHECK (end_date >= start_date AND end_date <= start_date + 13),
  CONSTRAINT fel_request_whole_days_ck CHECK (start_date = TRUNC(start_date) AND end_date = TRUNC(end_date)),
  CONSTRAINT fel_request_decision_ck CHECK (
    (status IN ('DRAFT','SUBMITTED') AND decided_by IS NULL AND decided_at IS NULL)
    OR (status IN ('APPROVED','REJECTED') AND decided_by IS NOT NULL AND decided_at IS NOT NULL)),
  CONSTRAINT fel_request_reject_note_ck CHECK (status <> 'REJECTED' OR TRIM(decision_note) IS NOT NULL),
  CONSTRAINT fel_request_four_eyes_ck CHECK (decided_by IS NULL OR decided_by <> created_by),
  CONSTRAINT fel_request_version_ck CHECK (version_no >= 1)
);
CREATE INDEX fel_req_search_ix ON fel_request (office_id, status, start_date);
CREATE INDEX fel_req_creator_ix ON fel_request (created_by);
CREATE INDEX fel_req_decider_ix ON fel_request (decided_by);

CREATE TABLE fel_request_line (
  request_line_id  NUMBER(10) NOT NULL,
  request_id       NUMBER(10) NOT NULL,
  equipment_id     NUMBER(10) NOT NULL,
  quantity         NUMBER(3)  NOT NULL,
  CONSTRAINT fel_request_line_pk PRIMARY KEY (request_line_id),
  CONSTRAINT fel_line_request_fk FOREIGN KEY (request_id) REFERENCES fel_request (request_id),
  CONSTRAINT fel_line_equipment_fk FOREIGN KEY (equipment_id) REFERENCES fel_equipment (equipment_id),
  CONSTRAINT fel_line_qty_ck CHECK (quantity BETWEEN 1 AND 20),
  CONSTRAINT fel_line_uk UNIQUE (request_id, equipment_id)
);
CREATE INDEX fel_line_equip_ix ON fel_request_line (equipment_id);

COMMENT ON TABLE fel_request IS 'A loan request for field equipment (fictional example app)';
COMMENT ON TABLE fel_user_access IS 'Which office and access level each database account has; maintained by administrators only';
