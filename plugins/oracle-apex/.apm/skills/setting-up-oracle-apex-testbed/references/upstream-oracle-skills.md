# Upstream Oracle Skills (`oracle/skills`)

Pinned upstream repository (inspected **2026-12-21**, not vendored into this plugin):
- **Repo:** `https://github.com/oracle/skills`
- **Pinned commit:** `c49153f27308b7cfafa2eb8c583bf22b18d20b88` (`2026-12-14`)
- **License:** **UPL 1.0** (`LICENSE.txt`)
- **Local research clone:** `temp/repos/oracle-skills/` (git-ignored)

## Real Skill Layout Under `apex/` (Verified)

There is **no** `apex/apexlang/SKILL.md` at this commit — use these versioned sub-skills:

| Sub-skill | Purpose |
|---|---|
| `apex/apexlang-router/SKILL.md` | Routes by `mmdVersion` in `.apex/apexlang.json` (defaults to `26.2`) |
| `apex/apexlang-26-2-inventory/SKILL.md` | Authoritative APEXlang `26.2.0+3479` component catalog, grammar, `componentType`, `appliesWhen`, `filePath` |
| `apex/apexlang-26-2-example-applications/SKILL.md` | Working `.apx` example applications |
| `apex/apexlang-compile/scripts/validate-apex-app.sh` | Offline `apex validate` wrapper (checks `"Validation successful"` because SQLcl can exit `0` on errors!) |
| `apex/apexlang-deploy/scripts/deploy-apex-app.sh` | `apex import` wrapper (calls `set_auto_install_sup_obj(true)`) |

Also note: `oracle/skills` contains **no** Forms-to-APEX migration skill. Oracle's separate blog ZIPs (`agent.zip`, `modernize-oracle-forms-to-apex.zip`) have now been inspected read-only (Markdown prompts only, zero scripts, no license file in archive — do **not** redistribute; see `UPSTREAM-ORACLE-CAPABILITY-REVIEW.md` in `modernizing-oracle-forms-to-apex`).

## Usage Rules

1. Always consult `apexlang-router` → `apexlang-26-2-inventory` before authoring or editing `.apx` files.
2. Put every APEXlang property, array value, group member, and nested component on its own physical line.
3. Do not copy or vendor upstream UPL files into this plugin; keep them pinned externally.
4. Keep Oracle-Forms migration governance (pooled-session VPD, capability completeness, caller contracts, BCDS, visual parity, HPBPT) inside this plugin.
