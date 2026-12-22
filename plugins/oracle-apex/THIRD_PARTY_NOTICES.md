# Third-Party Notices — `oracle-apex` Plugin

This plugin does **not** vendor or redistribute Oracle source files. It references the following external upstream resources for version-pinned delegation and read-only design comparison:

## 1. `oracle/skills` (External Delegation Only)
- **Source:** `https://github.com/oracle/skills`
- **Pinned commit:** `c49153f27308b7cfafa2eb8c583bf22b18d20b88` (`2026-12-14`)
- **Copyright:** Copyright (c) 2025 Oracle and/or its affiliates.
- **License:** The Universal Permissive License (UPL), Version 1.0 (`https://oss.oracle.com/licenses/upl/`)
- **Usage:** External read-only reference / delegation target for `apex/apexlang-router`, `apex/apexlang-26-2-inventory`, `apex/apexlang-26-2-example-applications`, `apex/apexlang-compile`, and `apex/apexlang-deploy`.

## 2. Oracle APEX Blog Sample Archives (Inspected Read-Only; Not Redistributed)
- **`agent.zip`** (`https://blogs.oracle.com/apex/wp-content/uploads/sites/15/2026/10/agent.zip`)
  - **SHA-256:** `f6a46ded39efa0287bdf907652260d14aa9da9f94648baf2515bbd7674b7a909`
  - **Contains:** `.github/agents/oracle-forms-migration.agent.md` (`8,833` bytes)
  - **License status:** **No `LICENSE` file included in archive.** Do **not** copy or redistribute its text into this repository without explicit Oracle license confirmation; reference concepts externally only.
- **`modernize-oracle-forms-to-apex.zip`** (`https://blogs.oracle.com/apex/wp-content/uploads/sites/15/2026/10/modernize-oracle-forms-to-apex.zip`)
  - **SHA-256:** `e2c877a7284eb1024b183a91762f850775fd3b0f982bb121dfa3f1bfa2b82b5d`
  - **Contains:** `modernize-oracle-forms-to-apex/SKILL.md`, `agents/openai.yaml`, and 3 reference docs (`29,407` bytes total; zero scripts)
  - **License status:** **No `LICENSE` file included in archive.** Do **not** copy or redistribute its text into this repository without explicit Oracle license confirmation; reference concepts externally only.

## 3. Oracle Runtime Tools (Not Bundled)
- Oracle Database Free, Oracle APEX, ORDS, and SQLcl are downloaded separately by the user from Oracle's official download pages and remain subject to their respective Oracle license terms.
