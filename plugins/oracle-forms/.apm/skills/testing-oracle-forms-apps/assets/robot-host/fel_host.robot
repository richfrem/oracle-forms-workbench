*** Settings ***
Documentation     FEL loan requests on macOS through the verified host driver (accessibility + Robot + trace + SQL).
...               Run:  set -a; source .env; set +a; robot --outputdir $OFW_WORK_DIR/robot-results fel_host.robot
Library           ../../scripts/FsalHostLibrary.py    trace_file=\${OFW_WORK_DIR}/fel/ui-trace.log
Test Teardown     Finish Test

*** Variables ***
${DATE}           Date as YYYY-MM-DD; loans last at most 14 days

*** Test Cases ***
Quantity Over The Equipment Limit Is Refused
    [Documentation]    UI shows the rule; the database proves nothing was saved.
    Open Form As    fel_search.fmx    fel_clerk_a    FEL_TEST_PASSWORD
    Click Button    New request
    Trace Should Show    START Loan request
    Fill Field    Why the equipment is needed    Robot host: too many wheels
    Fill Field    ${DATE}    2027-04-01    1
    Fill Field    ${DATE}    2027-04-03    2
    Fill Field    Choose equipment from the list    2
    Fill Field    Quantity    9
    Click Button    Save draft
    Trace Should Show    Quantity must be between 1 and 4
    Query Should Return    fel_clerk_a    FEL_TEST_PASSWORD
    ...    SELECT 'count=' || COUNT(*) FROM fel_owner.fel_request WHERE purpose = 'Robot host: too many wheels'
    ...    ^count=0$

A Reviewer Can Search But Not Create
    Open Form As    fel_search.fmx    fel_review_a    FEL_TEST_PASSWORD
    Button Should Be Enabled    Search
    Button Should Be Disabled    New request

*** Keywords ***
Finish Test
    Run Keyword If Test Failed    Run Keyword And Ignore Error    Take Evidence Screenshot    ${TEST NAME}
    Close Forms
