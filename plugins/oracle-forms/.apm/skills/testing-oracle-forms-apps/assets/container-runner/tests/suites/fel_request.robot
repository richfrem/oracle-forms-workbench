*** Settings ***
Documentation     FEL loan requests, written as business rules. Each data-changing test checks the screen
...               (status-line anchor) and the database (as the same user: row-level security applies).
Resource          ../resources/forms_keywords.resource
Suite Setup       Connect To Test Database    fel_clerk_a
Suite Teardown    Disconnect From Database
Test Teardown     Finish Forms Test

*** Variables ***
${PURPOSE_OK}       Robot suite: culvert survey
${PURPOSE_BAD}      Robot suite: too many wheels

*** Test Cases ***
Clerk Saves A Draft Loan Request
    Given Clerk A Has The Loan Requests Form Open
    When They Start A New Request For    ${PURPOSE_OK}    2027-04-01    2027-04-03
    And They Ask For Measuring Wheels    2
    And They Save The Draft
    Then The Screen Shows    fel_request/msg_draft_saved.png
    And The Newest Request With Purpose Has Status    ${PURPOSE_OK}    DRAFT

Quantity Over The Equipment Limit Is Refused
    Given Clerk A Has The Loan Requests Form Open
    When They Start A New Request For    ${PURPOSE_BAD}    2027-04-01    2027-04-03
    And They Ask For Measuring Wheels    9
    And They Save The Draft
    Then The Screen Shows    fel_request/msg_quantity_limit.png
    And No Request Was Saved With Purpose    ${PURPOSE_BAD}

*** Keywords ***
Clerk A Has The Loan Requests Form Open
    Open Form As    fel_search.fmx    fel_clerk_a    fel_request/search_ready.png

They Start A New Request For
    [Arguments]    ${purpose}    ${start}    ${end}
    Region Click    fel_request/btn_new_request.png
    Screen Should Show    fel_request/request_ready.png
    Fill Field After Anchor    fel_request/prompt_purpose.png    ${purpose}    dy=24
    Type Then Next Field    ${start}
    Type Then Next Field    ${end}

They Ask For Measuring Wheels
    [Arguments]    ${quantity}
    Fill Field After Anchor    fel_request/prompt_equipment_no.png    2    dy=24
    Fill Field After Anchor    fel_request/prompt_quantity.png    ${quantity}    dy=24

They Save The Draft
    Press Forms Key    COMMIT

The Screen Shows
    [Arguments]    ${anchor}
    Screen Should Show    ${anchor}

The Newest Request With Purpose Has Status
    [Arguments]    ${purpose}    ${status}
    Database Should Return
    ...    SELECT status FROM fel_owner.fel_request WHERE purpose = '${purpose}' ORDER BY request_id DESC FETCH FIRST 1 ROWS ONLY
    ...    ${status}

No Request Was Saved With Purpose
    [Arguments]    ${purpose}
    Database Should Return    SELECT COUNT(*) FROM fel_owner.fel_request WHERE purpose = '${purpose}'    0
