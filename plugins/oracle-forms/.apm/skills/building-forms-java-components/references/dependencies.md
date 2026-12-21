# Dependencies

| Dependency | Version | Needed for | Where from |
|---|---|---|---|
| JDK (`javac`, `jar`, `java`) | 17 or later (verified 25.0.1; 17.0.12 on Windows/WSL) | build, preview | Host package manager or the platform JDK; must be on PATH. **WSL without sudo:** the Oracle Home bundles one: `export PATH=$OFW_ORACLE_HOME/oracle_common/jdk/bin:$PATH` |
| `frmall.jar` | Forms 14.1.2 (Java 17 bytecode, Oracle-signed) | compile time only (`-cp`) | `$OFW_ORACLE_HOME/forms/java/frmall.jar`; never copied into the component jar or the repository |
| Oracle Forms classes used | `oracle.forms.ui.VBean`, `CustomEvent`, `oracle.forms.handler.IHandler`, `oracle.forms.properties.ID` | the bean | `frmall.jar` |
| Java SE APIs | `java.awt`, `java.awt.geom`, `javax.imageio` | painter, preview | JDK |
| Fonts | BC Sans (falls back to the Java default sans) | look | Installed on the client (bc-gov-design-system skill) |
| Forms 14c testbed | `oracle-forms-14c` container, AdminServer :7001 | deploy check, running | setting-up-oracle-testbed |
| Writable `forms/java` and `formsweb.cfg` | host files under `$OFW_ORACLE_HOME` | deploy | The Oracle Home host folder |
| FSAL client | `frmsal.jar` 14.1.2 on Java 17+ | running the form | compiling-and-running-oracle-forms (`launch_fsal.py`) |
| Python | 3.8+, standard library only (`argparse`, `json`, `re`, `shutil`, `string`, `subprocess`, `urllib`) | the scripts | System Python; no mandatory third-party packages, so no lockfile. Optional: `jinja2>=3.1.6` (strict Jinja2 renderer automatically used when present; see [../DEPENDENCIES.md](../DEPENDENCIES.md)) |
| Environment | `OFW_ORACLE_HOME`, `OFW_WORK_DIR` from `.env` | paths | setting-up-oracle-testbed `create_env.py` |

Not needed: Oracle JDeveloper, a signing certificate (FSAL accepted an unsigned jar; JNLP launches need one, not verified).
