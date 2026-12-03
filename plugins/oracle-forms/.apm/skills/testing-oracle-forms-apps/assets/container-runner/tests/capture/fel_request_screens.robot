*** Settings ***
Documentation     Anchor capture, not a test: opens screens and saves screenshots to crop anchors from.
...               Run on demand:  podman compose run --rm forms-ui-runner tests/capture
Resource          ../resources/forms_keywords.resource
Test Teardown     Close Forms

*** Test Cases ***
Request Form
    Open Form As    fel_search.fmx    fel_clerk_a    fel_request/search_ready.png
    Region Click    fel_request/btn_new_request.png
    Sleep    6s
    Capture Evidence Screenshot    01_request_form
