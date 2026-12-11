*** Settings ***
Documentation     Reusable keywords for testing Oracle Forms in FSAL on a headless 1280x1024 Xvfb screen.
...               Keyboard first: anchors (cropped PNGs in tests/assets/<form>/) only find a starting field or
...               confirm what the screen shows; navigation and actions use the Forms keys of FORMS_KEYMAP.
...               Every data-changing test must check the UI confirmation AND the database row.
Library           Process
Library           OperatingSystem
Library           Collections
Library           SikuliXLibrary    sikuli_path=%{SIKULI_PATH}
Library           DatabaseLibrary

*** Variables ***
${FSAL_JAR}           /opt/fsal/frmsal.jar
${ASSETS}             ${CURDIR}/../assets
${SCREEN_TIMEOUT}     30
# Forms function -> "KEY|MODIFIER" per key resource file, in SikuliXLibrary's notation (special keys must be written
# SikuliXJClass.Key.NAME; a modifier goes in a separate argument, so Ctrl+S is "s|SikuliXJClass.Key.CTRL").
# fmrweb = 14c default (formsweb.cfg term= empty); fmrpcweb = PC style (term=fmrpcweb.res). Check yours with Help > Keys.
${K}                  SikuliXJClass.Key
&{KEYS_fmrweb}        NEXT_FIELD=${K}.TAB|    PREVIOUS_FIELD=${K}.TAB|${K}.SHIFT    ENTER_QUERY=${K}.F11|
...                   EXECUTE_QUERY=${K}.F11|${K}.CTRL    COMMIT=s|${K}.CTRL    EXIT=${K}.F4|    LIST_OF_VALUES=l|${K}.CTRL
...                   ACCEPT=${K}.ENTER|
&{KEYS_fmrpcweb}      NEXT_FIELD=${K}.TAB|    PREVIOUS_FIELD=${K}.TAB|${K}.SHIFT    ENTER_QUERY=${K}.F7|
...                   EXECUTE_QUERY=${K}.F8|    COMMIT=${K}.F10|    EXIT=q|${K}.CTRL    LIST_OF_VALUES=${K}.F9|
...                   ACCEPT=${K}.ENTER|

*** Keywords ***
Open Form As
    [Documentation]    Start FSAL on the Forms server as a database user and wait for the form's ready anchor.
    ...                fsal-launch.sh builds the URL from the password in the environment variable ${password_env},
    ...                so no secret passes through Robot variables or logs. The logon is resolved by the Forms
    ...                server (FORMS_DB_CONNECT, default DB_SERVICE). With ready_anchor NONE it waits a fixed time.
    [Arguments]    ${form}    ${user}    ${ready_anchor}    ${password_env}=TEST_DB_PASSWORD
    ImagePath Add    ${ASSETS}
    Settings Set    MinSimilarity    ${0.9}
    # Click offsets (dx, dy) from the anchor's centre; the library's default is its top-left corner.
    Set OffsetCenterMode    ${True}
    Start Process    /usr/local/bin/fsal-launch.sh    ${form}    ${user}    ${password_env}
    ...    alias=fsal    stdout=/work/results/fsal.log    stderr=STDOUT
    IF    '${ready_anchor}' == 'NONE'
        Sleep    30s
    ELSE
        Region Wait    ${ready_anchor}    ${SCREEN_TIMEOUT}
    END

Close Forms
    [Documentation]    Stop FSAL without answering any save dialog (nothing unsaved is kept).
    Terminate All Processes    kill=True

Finish Forms Test
    [Documentation]    Test teardown: on failure keep a screenshot of the virtual screen as evidence
    ...                (the Xvfb screen is the runner's own: no host permission needed), then close FSAL.
    Run Keyword If Test Failed    Capture Evidence Screenshot    ${TEST NAME}
    Close Forms

Capture Evidence Screenshot
    [Arguments]    ${name}
    ${file}=    Evaluate    re.sub(r'[^A-Za-z0-9_.-]', '_', $name)    modules=re
    Create Directory    /work/results/screenshots
    ${r}=    Run Process    scrot    --overwrite    /work/results/screenshots/${file}.png
    Should Be Equal As Integers    ${r.rc}    0    scrot failed: ${r.stderr}
    File Should Exist    /work/results/screenshots/${file}.png
    Log    <img src="screenshots/${file}.png" width="640">    html=True

Press Forms Key
    [Documentation]    Press the key bound to a Forms function (NEXT_FIELD, COMMIT, ENTER_QUERY ...).
    [Arguments]    ${function}
    ${map}=    Get Variable Value    ${KEYS_%{FORMS_KEYMAP}}
    ${entry}=    Get From Dictionary    ${map}    ${function}
    ${key}    ${modifier}=    Evaluate    $entry.split('|')
    IF    '${modifier}' == ''
        Region Type    text=${key}
    ELSE
        Region Type    text=${key}    modifier=${modifier}
    END
    Sleep    0.3s

Fill Field After Anchor
    [Documentation]    Click the field next to a prompt anchor (offset in pixels), replace its text, then Tab on.
    [Arguments]    ${anchor}    ${text}    ${dx}=0    ${dy}=0
    Region Click    ${anchor}    ${dx}    ${dy}
    Sleep    0.3s
    Type Then Next Field    ${text}

Type Then Next Field
    [Documentation]    Replace the current item's text (Forms ignores select-all: End, then Shift+Home), type, Tab on.
    [Arguments]    ${text}
    Region Type    text=${K}.END
    Region Type    text=${K}.HOME    modifier=${K}.SHIFT
    Region Type    text=${text}
    Press Forms Key    NEXT_FIELD

Screen Should Show
    [Documentation]    UI confirmation: an anchor image (a status-line message, a dialog) is on screen.
    [Arguments]    ${anchor}    ${timeout}=${SCREEN_TIMEOUT}
    Region Wait    ${anchor}    ${timeout}

Connect To Test Database
    [Documentation]    Direct connection from the runner to the database (DB_HOST:DB_PORT/DB_SERVICE, oracledb thin).
    ...                The password is taken from the environment inside the call, never assigned to a variable.
    [Arguments]    ${user}
    Connect To Database    oracledb    db_name=%{DB_SERVICE}    db_user=${user}    db_password=%{TEST_DB_PASSWORD}
    ...    db_host=%{DB_HOST}    db_port=%{DB_PORT}

Database Should Return
    [Documentation]    Backend proof: the first column of the first row equals the expected text.
    [Arguments]    ${sql}    ${expected}
    ${rows}=    Query    ${sql}
    Should Not Be Empty    ${rows}    No row for: ${sql}
    Should Be Equal As Strings    ${rows}[0][0]    ${expected}

Screen Should Not Show A Forms Error
    [Documentation]    Read the screen with OCR (tesseract) and fail on any FRM- or ORA- message, whatever the test
    ...                was checking. Found FRM-41033 on a status line that the visible run had not noticed.
    ${r}=    Run Process    bash    -c    scrot --overwrite /tmp/err.png \&\& tesseract /tmp/err.png stdout 2>/dev/null
    Should Not Match Regexp    ${r.stdout}    (FRM|ORA)-\\d+    Forms error on screen: ${r.stdout}
