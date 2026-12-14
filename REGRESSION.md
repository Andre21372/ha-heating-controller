# Isolated regression environment

Run Python unit tests, npm test (built-in Node test runner), then npm install and npx playwright install chromium and npm run test:browser. CI runs on pushes, pull requests and manual dispatch. The browser fixture imports the real dev.6 preview frontend and uses synthetic virtual entities and fake service calls only. It never connects to a real HA instance. Desktop 1280x800 and mobile 390x844 are tested.

Legacy production dashboard and new integration are separate. Existing legacy findings F01–F11 were corrected in HA, with recorded component-level and structural tests; interactive live/mobile verification remains outstanding. The new browser suite does not certify the legacy cards or physical heating. Port equivalent regression scenarios to the new integration as features are implemented. Keep missing-data risks open without marking them functional failures. No credentials or household-specific identifiers belong in fixtures.

CI results are pending until an actual workflow run reports its conclusion. Do not equate adding tests with passing them.

CI uses an explicit Ubuntu 24.04 runner because Playwright 1.58.2 does not support the Ubuntu 26.04 runner selected by ubuntu-latest. Keep browser install and test failures blocking; do not skip them.
