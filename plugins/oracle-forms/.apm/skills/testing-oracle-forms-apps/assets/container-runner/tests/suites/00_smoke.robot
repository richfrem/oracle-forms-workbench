*** Settings ***
Documentation     Smoke test, no anchors needed: FSAL starts headless and the search form appears. Saves a screenshot
...               of the virtual screen every run (use it to crop anchors for the other suites).
Resource          ../resources/forms_keywords.resource
Test Teardown     Close Forms

*** Test Cases ***
Search Form Opens Headless
    Open Form As    fel_search.fmx    fel_clerk_a    NONE
    Process Should Be Running    fsal
    Capture Evidence Screenshot    00_search_form
