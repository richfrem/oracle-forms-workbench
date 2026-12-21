-- 19_fix_document_digest_chunk.sql  (Wave 7, ISS-043)
-- Owns ONLY: PACKAGE BODY jf_api.jf_document_api (spec, grants and every other package unchanged).
-- Defect: sha256_blob concatenated a 64-char accumulator with the hex of a 2000-byte chunk (4064 chars), so any
-- document over 1968 bytes failed with ORA-01489; the smoke seeds were smaller. Fix: chunk size 1968 bytes.
-- The digest is a documented CHAIN, not a plain SHA-256: acc='0'; for each 1968-byte block:
--   acc = UPPER(HEX(SHA256(acc || UPPER(HEX(block))))); stored value = LOWER(acc). Documents of at most 1968 bytes
-- keep their existing digest. A plain SHA-256 of the whole BLOB needs EXECUTE on DBMS_CRYPTO (owner decision, not taken).
CREATE OR REPLACE PACKAGE BODY jf_api.jf_document_api AS

  FUNCTION sha256_blob(p_blob IN BLOB) RETURN VARCHAR2 IS
    v_len    INTEGER := NVL(DBMS_LOB.GETLENGTH(p_blob), 0);
    v_pos    INTEGER := 1;
    v_chunk  RAW(1968);
    v_acc    VARCHAR2(128) := '0';
  BEGIN
    WHILE v_pos <= v_len LOOP
      v_chunk := DBMS_LOB.SUBSTR(p_blob, 1968, v_pos);
      SELECT STANDARD_HASH(v_acc || RAWTOHEX(v_chunk), 'SHA256') INTO v_acc FROM dual;
      v_pos := v_pos + 1968;
    END LOOP;
    RETURN LOWER(SUBSTR(v_acc, 1, 64));
  END sha256_blob;

  -- JF-DOC-001, JF-SEC-008: allowlisted MIME, bounded size (10MB), sanitized name, parent scope check.
  PROCEDURE register_document_version(
    p_document_id    IN  NUMBER,
    p_file_name      IN  VARCHAR2,
    p_mime_type      IN  VARCHAR2,
    p_content_blob   IN  BLOB,
    o_doc_ver_id     OUT NUMBER,
    o_sha256         OUT VARCHAR2
  ) IS
    v_user   VARCHAR2(128) := UPPER(SYS_CONTEXT('USERENV', 'SESSION_USER'));
    v_pid    NUMBER;
    v_size   NUMBER;
    v_mime   VARCHAR2(80) := LOWER(TRIM(p_mime_type));
    v_name   VARCHAR2(180);
    v_vno    NUMBER;
    v_tier   VARCHAR2(4);
    v_corr   VARCHAR2(60);
  BEGIN
    SAVEPOINT sp_reg_docv;
    v_pid := jf_sec.jf_sec_pkg.get_principal_id(v_user);
    IF v_pid IS NULL THEN
      jf_sec.jf_sec_pkg.raise_public_denial(v_user, 'JF-SEC-002', 'DOC_NO_PRINCIPAL', 'DOCUMENT', 'REGISTER_VERSION', TO_CHAR(p_document_id));
    END IF;

    IF v_mime NOT IN ('application/pdf', 'text/plain', 'image/png', 'image/jpeg') THEN
      RAISE_APPLICATION_ERROR(-20138, 'JF-DOC-001: Unsupported MIME type');
    END IF;

    v_size := NVL(DBMS_LOB.GETLENGTH(p_content_blob), 0);
    IF v_size = 0 OR v_size > 10485760 THEN
      RAISE_APPLICATION_ERROR(-20138, 'JF-DOC-001: Document size out of bounds (1..10MB)');
    END IF;

    v_name := SUBSTR(REGEXP_REPLACE(NVL(TRIM(p_file_name), 'document.bin'), '[^A-Za-z0-9._-]', '_'), 1, 180);

    BEGIN
      SELECT d.active_version_no, d.sensitivity_tier, d.correlation_id
        INTO v_vno, v_tier, v_corr
        FROM jf_data.jf_document d
       WHERE d.document_id = p_document_id
       FOR UPDATE WAIT 5;
    EXCEPTION
      WHEN NO_DATA_FOUND THEN
        jf_sec.jf_sec_pkg.raise_public_denial(v_user, 'JF-SEC-008', 'DOC_NOT_IN_SCOPE', 'DOCUMENT', 'REGISTER_VERSION', TO_CHAR(p_document_id));
    END;

    IF v_tier = 'P4' AND jf_sec.jf_sec_pkg.can_access_p4_sealed(v_pid, v_corr) != 'Y' THEN
      jf_sec.jf_sec_pkg.raise_public_denial(v_user, 'JF-SEC-005', 'DOC_P4_DENIED', 'DOCUMENT', 'REGISTER_VERSION', v_corr);
    END IF;

    o_sha256 := sha256_blob(p_content_blob);

    INSERT INTO jf_data.jf_document_version (
      document_id, version_no, sanitized_name, mime_type, byte_size, content_sha256, content_blob, uploaded_by
    ) VALUES (
      p_document_id, v_vno + 1, v_name, v_mime, v_size, o_sha256, p_content_blob, v_pid
    )
    RETURNING document_version_id INTO o_doc_ver_id;

    UPDATE jf_data.jf_document
       SET active_version_no = v_vno + 1, row_version = row_version + 1
     WHERE document_id = p_document_id;
  EXCEPTION
    WHEN OTHERS THEN
      ROLLBACK TO sp_reg_docv;
      RAISE;
  END register_document_version;

  PROCEDURE get_document_meta(
    p_document_id    IN  NUMBER,
    o_category       OUT VARCHAR2,
    o_tier           OUT VARCHAR2,
    o_active_ver     OUT NUMBER,
    o_sanitized_name OUT VARCHAR2,
    o_sha256         OUT VARCHAR2
  ) IS
    v_user VARCHAR2(128) := UPPER(SYS_CONTEXT('USERENV', 'SESSION_USER'));
    v_pid  NUMBER;
    v_corr VARCHAR2(60);
  BEGIN
    v_pid := jf_sec.jf_sec_pkg.get_principal_id(v_user);
    IF v_pid IS NULL THEN
      jf_sec.jf_sec_pkg.raise_public_denial(v_user, 'JF-SEC-002', 'DOC_META_NO_PRINCIPAL', 'DOCUMENT', 'GET_META', TO_CHAR(p_document_id));
    END IF;

    BEGIN
      SELECT d.category, d.sensitivity_tier, d.active_version_no, d.correlation_id,
             v.sanitized_name, v.content_sha256
        INTO o_category, o_tier, o_active_ver, v_corr, o_sanitized_name, o_sha256
        FROM jf_data.jf_document d
        JOIN jf_data.jf_document_version v ON v.document_id = d.document_id AND v.version_no = d.active_version_no
       WHERE d.document_id = p_document_id;
    EXCEPTION
      WHEN NO_DATA_FOUND THEN
        jf_sec.jf_sec_pkg.raise_public_denial(v_user, 'JF-SEC-003', 'DOC_META_DENIED', 'DOCUMENT', 'GET_META', TO_CHAR(p_document_id));
    END;

    IF o_tier = 'P4' AND jf_sec.jf_sec_pkg.can_access_p4_sealed(v_pid, v_corr) != 'Y' THEN
      jf_sec.jf_sec_pkg.raise_public_denial(v_user, 'JF-SEC-005', 'DOC_META_P4_DENIED', 'DOCUMENT', 'GET_META', v_corr);
    END IF;
  END get_document_meta;

  -- JF-SEC-005, JF-SEC-006: validates active P3/P4 grant (including expiry) before returning BLOB.
  PROCEDURE download_document(
    p_document_id    IN  NUMBER,
    o_content_blob   OUT BLOB,
    o_mime_type      OUT VARCHAR2,
    o_sanitized_name OUT VARCHAR2
  ) IS
    v_user VARCHAR2(128) := UPPER(SYS_CONTEXT('USERENV', 'SESSION_USER'));
    v_pid  NUMBER;
    v_tier VARCHAR2(4);
    v_corr VARCHAR2(60);
  BEGIN
    v_pid := jf_sec.jf_sec_pkg.get_principal_id(v_user);
    IF v_pid IS NULL THEN
      jf_sec.jf_sec_pkg.raise_public_denial(v_user, 'JF-SEC-002', 'DOC_DL_NO_PRINCIPAL', 'DOCUMENT', 'DOWNLOAD', TO_CHAR(p_document_id));
    END IF;

    BEGIN
      SELECT d.sensitivity_tier, d.correlation_id, v.content_blob, v.mime_type, v.sanitized_name
        INTO v_tier, v_corr, o_content_blob, o_mime_type, o_sanitized_name
        FROM jf_data.jf_document d
        JOIN jf_data.jf_document_version v ON v.document_id = d.document_id AND v.version_no = d.active_version_no
       WHERE d.document_id = p_document_id;
    EXCEPTION
      WHEN NO_DATA_FOUND THEN
        jf_sec.jf_sec_pkg.raise_public_denial(v_user, 'JF-SEC-005', 'DOC_DL_DENIED', 'DOCUMENT', 'DOWNLOAD', TO_CHAR(p_document_id));
    END;

    IF v_tier = 'P4' AND jf_sec.jf_sec_pkg.can_access_p4_sealed(v_pid, v_corr) != 'Y' THEN
      jf_sec.jf_sec_pkg.raise_public_denial(v_user, 'JF-SEC-005', 'DOC_DL_P4_DENIED', 'DOCUMENT', 'DOWNLOAD', v_corr);
    END IF;

    jf_sec.jf_sec_pkg.log_access_audit(v_pid, v_user, 'DOCUMENT', TO_CHAR(p_document_id), 'DOWNLOAD', 'ALLOW', 'JF-DOC-001', 'DOWNLOAD_OK');
  END download_document;

  PROCEDURE release_document_version(
    p_doc_ver_id     IN  NUMBER,
    p_recipient_ctx  IN  VARCHAR2,
    p_release_class  IN  VARCHAR2,
    o_doc_release_id OUT NUMBER
  ) IS
    v_user VARCHAR2(128) := UPPER(SYS_CONTEXT('USERENV', 'SESSION_USER'));
    v_pid  NUMBER;
    v_did  NUMBER;
    v_tier VARCHAR2(10);
    v_corr VARCHAR2(40);
    v_cid  NUMBER;
  BEGIN
    SAVEPOINT sp_rel_doc;
    v_pid := jf_sec.jf_sec_pkg.get_principal_id(v_user);
    IF v_pid IS NULL THEN
      jf_sec.jf_sec_pkg.raise_public_denial(v_user, 'JF-SEC-002', 'DOC_REL_NO_PRINCIPAL', 'DOCUMENT', 'RELEASE', TO_CHAR(p_doc_ver_id));
    END IF;

    BEGIN
      SELECT d.document_id, d.sensitivity_tier, d.correlation_id
        INTO v_did, v_tier, v_corr
        FROM jf_data.jf_document_version v
        JOIN jf_data.jf_document d ON d.document_id = v.document_id
       WHERE v.document_version_id = p_doc_ver_id;
    EXCEPTION
      WHEN NO_DATA_FOUND THEN
        jf_sec.jf_sec_pkg.raise_public_denial(v_user, 'JF-SEC-008', 'DOC_VER_NOT_IN_SCOPE', 'DOCUMENT', 'RELEASE', TO_CHAR(p_doc_ver_id));
    END;

    -- JF-SEC-005, JF-SEC-008: fail closed under VPD - caller must have active case assignment, valid grant, or own-unit police report.
    IF v_tier = 'P4' AND jf_sec.jf_sec_pkg.can_access_p4_sealed(v_pid, v_corr) != 'Y' THEN
      jf_sec.jf_sec_pkg.raise_public_denial(v_user, 'JF-SEC-005', 'DOC_REL_P4_DENIED', 'DOCUMENT', 'RELEASE', v_corr);
    END IF;

    BEGIN
      SELECT c.case_id INTO v_cid
        FROM jf_data.jf_prosecution_case c
       WHERE c.correlation_id = v_corr;
      IF jf_sec.jf_sec_pkg.has_active_assignment(v_pid, v_cid) != 'Y'
         AND jf_sec.jf_sec_pkg.has_valid_grant(v_pid, v_corr, v_tier) != 'Y' THEN
        jf_sec.jf_sec_pkg.raise_public_denial(v_user, 'JF-SEC-008', 'DOC_REL_SCOPE_DENIED', 'DOCUMENT', 'RELEASE', v_corr);
      END IF;
    EXCEPTION
      WHEN NO_DATA_FOUND THEN
        -- Fail closed: only allow if caller has explicit grant or is in the owning police unit for an unreleased report.
        DECLARE
          v_rcnt PLS_INTEGER;
        BEGIN
          SELECT COUNT(*)
            INTO v_rcnt
            FROM jf_data.jf_police_report r
            JOIN jf_data.jf_org_unit u ON u.org_unit_id = r.org_unit_id
           WHERE r.correlation_id = v_corr
             AND u.unit_code = jf_sec.jf_sec_pkg.get_principal_unit(v_pid);
          IF v_rcnt = 0 AND jf_sec.jf_sec_pkg.has_valid_grant(v_pid, v_corr, v_tier) != 'Y' THEN
            jf_sec.jf_sec_pkg.raise_public_denial(v_user, 'JF-SEC-008', 'DOC_REL_CASE_HIDDEN', 'DOCUMENT', 'RELEASE', v_corr);
          END IF;
        END;
    END;

    INSERT INTO jf_data.jf_document_release (
      document_version_id, recipient_context, release_class, released_by
    ) VALUES (
      p_doc_ver_id, UPPER(TRIM(p_recipient_ctx)), UPPER(TRIM(p_release_class)), v_pid
    )
    RETURNING doc_release_id INTO o_doc_release_id;
  EXCEPTION
    WHEN OTHERS THEN
      ROLLBACK TO sp_rel_doc;
      RAISE;
  END release_document_version;

END jf_document_api;
/
