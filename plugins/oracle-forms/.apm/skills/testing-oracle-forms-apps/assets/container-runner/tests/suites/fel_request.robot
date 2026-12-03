*** Settings ***
Documentation     FEL loan requests, written as business rules. Each data-changing test checks the screen
...               (status-line anchor) and the database (as the same user: row-level security applies).
...               FEL is designed 1400 px wide: run with XVFB_SCREEN=1440x1024x24.
Resource          ../resources/forms_keywords.resource
Suite Setup       Start Suite
Suite Teardown    Disconnect From Database
Test Teardown     Finish Forms Test

*** Variables ***
${RUN}              ${EMPTY}

*** Test Cases ***
Clerk Saves A Draft Loan Request
    Given Clerk A Has The Loan Requests Form Open
    When They Start A New Request For    Robot ${RUN}: culvert survey    2027-04-01    2027-04-03
    And They Ask For Measuring Wheels    2
    And They Save The Draft
    Then The Screen Shows    fel_request/msg_draft_saved.png
    And Exactly One Request With Purpose Has Status    Robot ${RUN}: culvert survey    DRAFT

Quantity Over The Equipment Limit Is Refused
    Given Clerk A Has The Loan Requests Form Open
    When They Start A New Request For    Robot ${RUN}: too many wheels    2027-04-01    2027-04-03
    And They Ask For Measuring Wheels    9
    And They Save The Draft
    Then The Screen Shows    fel_request/msg_quantity_limit.png
    And No Request Was Saved With Purpose    Robot ${RUN}: too many wheels

*** Keywords ***
Start Suite
    [Documentation]    A run id makes every purpose unique, so the database checks prove this run's rows only.
    ${stamp}=    Get Time    epoch
    Set Suite Variable    ${RUN}    ${stamp}
    Connect To Test Database    fel_clerk_a

Clerk A Has The Loan Requests Form Open
    Open Form As    fel_search.fmx    fel_clerk_a    fel_request/search_ready.png

They Start A New Request For
    [Arguments]    ${purpose}    ${start}    ${end}
    Region Click    fel_request/btn_new_request.png
    Screen Should Show    fel_request/request_ready.png
    # The cursor starts in Purpose (its prompt changes colour when focused, so it is no anchor): type and Tab on.
    Type Then Next Field    ${purpose}
    Type Then Next Field    ${start}
    Type Then Next Field    ${end}

They Ask For Measuring Wheels
    [Arguments]    ${quantity}
    Fill Field After Anchor    fel_request/prompt_equipment_no.png    2    dy=27
    Fill Field After Anchor    fel_request/prompt_quantity.png    ${quantity}    dy=27

They Save The Draft
    Press Forms Key    COMMIT

The Screen Shows
    [Arguments]    ${anchor}
    Screen Should Show    ${anchor}

Exactly One Request With Purpose Has Status
    [Arguments]    ${purpose}    ${status}
    Database Should Return
    ...    SELECT COUNT(*) || ' ' || MAX(status) FROM fel_owner.fel_request WHERE purpose = '${purpose}'
    ...    1 ${status}

No Request Was Saved With Purpose
    [Arguments]    ${purpose}
    Database Should Return    SELECT COUNT(*) FROM fel_owner.fel_request WHERE purpose = '${purpose}'    0
