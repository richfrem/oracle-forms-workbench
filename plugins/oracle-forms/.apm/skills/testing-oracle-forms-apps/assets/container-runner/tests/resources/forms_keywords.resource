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
# Forms function -> key, per key resource file. fmrweb = 14c default (formsweb.cfg term= empty);
# fmrpcweb = PC-style (term=fmrpcweb.res). Check yours with Help > Keys.
&{KEYS_fmrweb}        NEXT_FIELD=Key.TAB    PREVIOUS_FIELD=Key.SHIFT+Key.TAB    ENTER_QUERY=Key.F11
...                   EXECUTE_QUERY=Key.CTRL+Key.F11    COMMIT=Key.CTRL+s    EXIT=Key.F4    LIST_OF_VALUES=Key.CTRL+l
...                   ACCEPT=Key.ENTER
&{KEYS_fmrpcweb}      NEXT_FIELD=Key.TAB    PREVIOUS_FIELD=Key.SHIFT+Key.TAB    ENTER_QUERY=Key.F7
...                   EXECUTE_QUERY=Key.F8    COMMIT=Key.F10    EXIT=Key.CTRL+q    LIST_OF_VALUES=Key.F9
...                   ACCEPT=Key.ENTER

*** Keywords ***
Open Form As
    [Documentation]    Start FSAL on the Forms server as a database user; wait for the form's ready anchor.
    ...                The connect string (FORMS_DB_CONNECT, default DB_SERVICE) is resolved by the Forms server with
    ...                its own tnsnames.ora, not by this runner. With ready_anchor NONE it waits a fixed time instead.
    [Arguments]    ${form}    ${user}    ${ready_anchor}    ${password}=%{TEST_DB_PASSWORD}
    ImagePath Add    ${ASSETS}
    Settings Set    MinSimilarity    ${0.9}
    ${connect}=    Get Environment Variable    FORMS_DB_CONNECT    %{DB_SERVICE}
    ${logon}=    Evaluate    urllib.parse.quote($user + '/' + $password + '@' + $connect, safe='@/:')    modules=urllib.parse
    ${screen}=    Get Environment Variable    XVFB_SCREEN    1280x1024x24
    ${size}=    Evaluate    $screen.split('x')
    ${url}=    Set Variable
    ...    http://%{FORMS_HOST}:%{FORMS_PORT}/forms/frmservlet?config=%{FORMS_CONFIG}&form=${form}&width=${size}[0]&height=${size}[1]&userid=${logon}
    Start Process    java    -jar    ${FSAL_JAR}    -url    ${url}    alias=fsal    stdout=/work/results/fsal.log    stderr=STDOUT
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
    ${key}=    Get From Dictionary    ${map}    ${function}
    Region Type    text=${key}

Fill Field After Anchor
    [Documentation]    Click the field next to a prompt anchor (offset in pixels), replace its text, then Tab on.
    [Arguments]    ${anchor}    ${text}    ${dx}=0    ${dy}=0
    Region Click    ${anchor}    ${dx}    ${dy}
    Region Type    text=Key.END
    Region Type    text=Key.HOME    modifier=Key.SHIFT
    Region Type    text=${text}
    Press Forms Key    NEXT_FIELD

Type Then Next Field
    [Arguments]    ${text}
    Region Type    text=${text}
    Press Forms Key    NEXT_FIELD

Screen Should Show
    [Documentation]    UI confirmation: an anchor image (a status-line message, a dialog) is on screen.
    [Arguments]    ${anchor}    ${timeout}=${SCREEN_TIMEOUT}
    Region Wait    ${anchor}    ${timeout}

Connect To Test Database
    [Arguments]    ${user}    ${password}=%{TEST_DB_PASSWORD}
    Connect To Database    oracledb    db_name=%{DB_SERVICE}    db_user=${user}    db_password=${password}
    ...    db_host=%{DB_HOST}    db_port=%{DB_PORT}

Database Should Return
    [Documentation]    Backend proof: the first column of the first row equals the expected text.
    [Arguments]    ${sql}    ${expected}
    ${rows}=    Query    ${sql}
    Should Not Be Empty    ${rows}    No row for: ${sql}
    Should Be Equal As Strings    ${rows}[0][0]    ${expected}
