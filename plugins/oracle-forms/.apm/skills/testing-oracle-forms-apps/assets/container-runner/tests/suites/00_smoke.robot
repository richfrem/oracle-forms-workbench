*** Settings ***
Documentation     Smoke test: FSAL starts headless, logs on, and the first form is really on screen (its ready
...               anchor is found). Saves a screenshot of the virtual screen every run. Before any anchor exists
...               (a new app), run with  --variable READY:NONE  to just wait and capture the first screen to crop.
Resource          ../resources/forms_keywords.resource
Test Teardown     Close Forms

*** Variables ***
${READY}          fel_request/search_ready.png

*** Test Cases ***
Search Form Opens Headless
    Open Form As    fel_search.fmx    fel_clerk_a    ${READY}
    Process Should Be Running    fsal
    Capture Evidence Screenshot    00_search_form
