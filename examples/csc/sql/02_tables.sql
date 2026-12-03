-- CSC example app: tables, sequences and indexes in CSC_OWNER. Run as an administrator.
ALTER SESSION SET CURRENT_SCHEMA = csc_owner;

CREATE SEQUENCE csc_case_seq START WITH 5000 NOCACHE;
CREATE SEQUENCE csc_note_seq START WITH 5000 NOCACHE;
CREATE SEQUENCE csc_event_seq START WITH 5000 NOCACHE;

CREATE TABLE csc_office (
  office_id    NUMBER(10)   NOT NULL,
  office_code  VARCHAR2(10) NOT NULL,
  office_name  VARCHAR2(80) NOT NULL,
  active_flag  CHAR(1)      DEFAULT 'Y' NOT NULL,
  CONSTRAINT csc_office_pk PRIMARY KEY (office_id),
  CONSTRAINT csc_office_code_uk UNIQUE (office_code),
  CONSTRAINT csc_office_active_ck CHECK (active_flag IN ('Y','N'))
);

-- One row per application role a database account holds (CSC_DUAL_A holds two). One office per account.
CREATE TABLE csc_user_access (
  db_username  VARCHAR2(128) NOT NULL,
  role_code    VARCHAR2(12)  NOT NULL,
  office_id    NUMBER(10)    NOT NULL,
  display_name VARCHAR2(80)  NOT NULL,
  active_flag  CHAR(1)       DEFAULT 'Y' NOT NULL,
  CONSTRAINT csc_ua_pk PRIMARY KEY (db_username, role_code),
  CONSTRAINT csc_ua_upper_ck CHECK (db_username = UPPER(db_username)),
  CONSTRAINT csc_ua_role_ck CHECK (role_code IN ('INTAKE','COORDINATOR','OFFICER','SUPERVISOR','REVIEWER')),
  CONSTRAINT csc_ua_active_ck CHECK (active_flag IN ('Y','N')),
  CONSTRAINT csc_ua_office_fk FOREIGN KEY (office_id) REFERENCES csc_office (office_id)
);
CREATE INDEX csc_ua_office_ix ON csc_user_access (office_id, role_code);

CREATE TABLE csc_category (
  category_code VARCHAR2(12) NOT NULL,
  label         VARCHAR2(60) NOT NULL,
  active_flag   CHAR(1)      DEFAULT 'Y' NOT NULL,
  CONSTRAINT csc_category_pk PRIMARY KEY (category_code),
  CONSTRAINT csc_category_active_ck CHECK (active_flag IN ('Y','N'))
);

CREATE TABLE csc_case (
  case_id                  NUMBER(10)     NOT NULL,
  office_id                NUMBER(10)     NOT NULL,
  title                    VARCHAR2(100),
  description              VARCHAR2(1000),
  location                 VARCHAR2(100),
  status                   VARCHAR2(12)   DEFAULT 'DRAFT' NOT NULL,
  category_code            VARCHAR2(12),
  priority                 VARCHAR2(6),
  priority_reason          VARCHAR2(400),
  assignee                 VARCHAR2(128),
  work_summary             VARCHAR2(1000),
  resolution_code          VARCHAR2(12),
  resolution_text          VARCHAR2(1000),
  resolution_submitted_by  VARCHAR2(128),
  return_reason            VARCHAR2(400),
  review_comment           VARCHAR2(400),
  closed_by                VARCHAR2(128),
  closed_at                TIMESTAMP,
  created_by               VARCHAR2(128)  NOT NULL,
  created_at               TIMESTAMP      DEFAULT SYSTIMESTAMP NOT NULL,
  updated_by               VARCHAR2(128)  NOT NULL,
  updated_at               TIMESTAMP      DEFAULT SYSTIMESTAMP NOT NULL,
  version_no               NUMBER(10)     DEFAULT 1 NOT NULL,
  CONSTRAINT csc_case_pk PRIMARY KEY (case_id),
  CONSTRAINT csc_case_office_uk UNIQUE (case_id, office_id),
  CONSTRAINT csc_case_office_fk FOREIGN KEY (office_id) REFERENCES csc_office (office_id),
  CONSTRAINT csc_case_category_fk FOREIGN KEY (category_code) REFERENCES csc_category (category_code),
  CONSTRAINT csc_case_status_ck CHECK (status IN ('DRAFT','TRIAGE','ASSIGNED','IN_PROGRESS','REVIEW','CLOSED')),
  CONSTRAINT csc_case_priority_ck CHECK (priority IN ('LOW','MEDIUM','HIGH')),
  CONSTRAINT csc_case_resolution_ck CHECK (resolution_code IN ('FIXED','WORKAROUND','NO_FAULT','REFERRED')),
  CONSTRAINT csc_case_assigned_ck CHECK (status IN ('DRAFT','TRIAGE') OR
                                         (assignee IS NOT NULL AND category_code IS NOT NULL AND priority IS NOT NULL)),
  CONSTRAINT csc_case_closed_ck CHECK ((status = 'CLOSED' AND closed_by IS NOT NULL AND closed_at IS NOT NULL)
                                       OR (status <> 'CLOSED' AND closed_by IS NULL AND closed_at IS NULL)),
  CONSTRAINT csc_case_four_eyes_ck CHECK (closed_by IS NULL OR closed_by <> resolution_submitted_by),
  CONSTRAINT csc_case_version_ck CHECK (version_no >= 1)
);
CREATE INDEX csc_case_search_ix ON csc_case (office_id, status);
CREATE INDEX csc_case_assignee_ix ON csc_case (assignee);
CREATE INDEX csc_case_category_ix ON csc_case (category_code);

-- Append-only: application accounts get SELECT only; CSC_API inserts.
CREATE TABLE csc_note (
  note_id     NUMBER(10)     NOT NULL,
  case_id     NUMBER(10)     NOT NULL,
  office_id   NUMBER(10)     NOT NULL,
  author      VARCHAR2(128)  NOT NULL,
  created_at  TIMESTAMP      DEFAULT SYSTIMESTAMP NOT NULL,
  note_text   VARCHAR2(1000) NOT NULL,
  CONSTRAINT csc_note_pk PRIMARY KEY (note_id),
  CONSTRAINT csc_note_case_fk FOREIGN KEY (case_id, office_id) REFERENCES csc_case (case_id, office_id)
);
CREATE INDEX csc_note_case_ix ON csc_note (case_id, office_id);

CREATE TABLE csc_case_event (
  event_id        NUMBER(10)    NOT NULL,
  case_id         NUMBER(10)    NOT NULL,
  office_id       NUMBER(10)    NOT NULL,
  event_type      VARCHAR2(20)  NOT NULL,
  from_status     VARCHAR2(12),
  to_status       VARCHAR2(12),
  actor           VARCHAR2(128) NOT NULL,
  occurred_at     TIMESTAMP     DEFAULT SYSTIMESTAMP NOT NULL,
  case_version    NUMBER(10)    NOT NULL,
  reason          VARCHAR2(400),
  change_summary  VARCHAR2(400),
  CONSTRAINT csc_event_pk PRIMARY KEY (event_id),
  CONSTRAINT csc_event_case_fk FOREIGN KEY (case_id, office_id) REFERENCES csc_case (case_id, office_id)
);
CREATE INDEX csc_event_case_ix ON csc_case_event (case_id, office_id);

COMMENT ON TABLE csc_case IS 'A workplace service case (fictional example app); changed only through CSC_API';
COMMENT ON TABLE csc_case_event IS 'Append-only history: one row per successful CSC_API change (CSC-BR-022)';
COMMENT ON TABLE csc_user_access IS 'Office and application roles per database account; administrators only';
