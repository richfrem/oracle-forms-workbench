//! Purpose: Binary entrypoint and CLI/server bootstrap.
//! Key Input Dependencies: clap, oracle_forms_binary, oracle_forms_core, oracle_forms_xml
//! Index: Cli, Commands, ReportAction, parse_file, main

mod play;

use std::fs;
use std::path::{Path, PathBuf};
use clap::{Parser, Subcommand};
use oracle_forms_binary::BinaryFmbParser;
use oracle_forms_core::error::{FormsError, Result};
use oracle_forms_core::model::{ModuleIndex, ModuleKey, ModuleType};
use oracle_forms_xml::{FormsXmlParser, PldParser};

#[derive(Parser)]
#[command(name = "oracle-forms-cli")]
#[command(version = "0.1.0")]
#[command(about = "Pure native Rust toolkit for Oracle Forms (.fmb, .mmb, .olb, XML, PLD)")]
struct Cli {
    #[command(subcommand)]
    command: Commands,
}

#[derive(Subcommand)]
enum Commands {
    /// Inspect an Oracle Forms module (.fmb, .xml, .pld) and display summary or JSON
    Inspect {
        /// Path to the module file (.fmb, .xml, .pld, .mmb, .olb)
        file: PathBuf,

        /// Output full ModuleIndex as formatted JSON
        #[arg(long)]
        json: bool,
    },

    /// Extract and dump all PL/SQL blocks (triggers, program units) into a directory
    DumpSql {
        /// Path to the module file
        file: PathBuf,

        /// Output directory to write extracted SQL sidecars
        #[arg(short, long, default_value = "./dumped-plsql")]
        output: PathBuf,
    },

    /// Query the database for a form's data blocks and display live records
    Query {
        /// Path to the module file (.fmb, .xml)
        file: PathBuf,

        /// Specific block to query (defaults to first database block)
        #[arg(short, long)]
        block: Option<String>,

        /// Database backend: 'oracle', 'oracle-thin', 'sqlite', or 'mock'
        #[arg(long, default_value = "oracle")]
        backend: String,

        /// Maximum records to fetch
        #[arg(short, long, default_value_t = 10)]
        limit: usize,
    },

    /// Compare two Oracle Forms modules and output visual and structural diffs
    Diff {
        /// Base module file
        file1: PathBuf,

        /// Modified module file
        file2: PathBuf,

        /// Output full diff as JSON
        #[arg(long)]
        json: bool,
    },

    /// Export an Oracle Forms module to Forms2XML XML format
    ExportXml {
        /// Path to the module file (.fmb, .xml, .pld)
        file: PathBuf,

        /// Output file path (defaults to stdout if not specified)
        #[arg(short, long)]
        output: Option<PathBuf>,
    },

    /// Build a native ROS.60050 binary (.fmb, .mmb, .olb) from Forms XML or PLD
    ExportBinary {
        /// Path to source XML or PLD file
        file: PathBuf,

        /// Destination path for generated binary (.fmb, .mmb, .olb)
        #[arg(short, long)]
        output: PathBuf,
    },

    /// Parse, evaluate, and render Oracle Reports (.xml) to HTML5
    Report {
        #[command(subcommand)]
        action: ReportAction,
    },

    /// Static preflight audit of all triggers, program units, and attached libraries in one pass
    Preflight {
        /// Path to the entry form file (.fmb, .xml)
        file: PathBuf,

        /// Additional directories to search for attached libraries (.pld, .txt, .pll)
        #[arg(long = "lib-dir")]
        lib_dirs: Vec<PathBuf>,

        /// Library alias mapping (e.g. base_lib=base_lib_v2)
        #[arg(long = "alias")]
        aliases: Vec<String>,

        /// Output full PreflightReport as JSON
        #[arg(long)]
        json: bool,
    },

    /// Headless scripted session runner (no browser/server) for form startup, triggers, and navigation
    Play {
        /// Path to the entry form file (.fmb, .xml)
        file: PathBuf,
        /// Additional directories to search for attached libraries (.pld, .txt, .pll) and child forms
        #[arg(long = "lib-dir")]
        lib_dirs: Vec<PathBuf>,
        /// Library alias mapping (e.g. base_lib=base_lib_v2)
        #[arg(long = "alias")]
        aliases: Vec<String>,
        /// Form parameter (NAME=VALUE), repeatable
        #[arg(long = "param")]
        params: Vec<String>,
        /// Database backend: 'none', 'mock', 'sqlite', or 'oracle-thin'
        #[arg(long, default_value = "none")]
        backend: String,
        #[arg(long)]
        host: Option<String>,
        #[arg(long)]
        port: Option<u16>,
        #[arg(long)]
        service: Option<String>,
        #[arg(long)]
        user: Option<String>,
        /// Allow DML/role/procedure writes in the session
        #[arg(long)]
        allow_writes: bool,
        /// Scripted actions: 'set:BLOCK.ITEM=VAL', 'press:BLOCK.BTN', 'select:BLOCK=ROW', 'alert:1', 'key:KEY'
        #[arg(long = "step")]
        steps: Vec<String>,
        /// Print full runtime trace log
        #[arg(long)]
        trace: bool,
    },
}

#[derive(Subcommand)]
enum ReportAction {
    /// Inspect an Oracle Report XML definition (queries, groups, summaries)
    Inspect {
        /// Path to report XML file
        file: PathBuf,

        /// Output full definition as JSON
        #[arg(long)]
        json: bool,
    },

    /// Run report against a database backend and render paged HTML5
    Run {
        /// Path to report XML file
        file: PathBuf,

        /// Database backend: 'oracle', 'oracle-thin', 'sqlite', or 'mock'
        #[arg(long, default_value = "mock")]
        backend: String,

        /// Destination path for generated HTML report (defaults to stdout if omitted)
        #[arg(short, long)]
        output: Option<PathBuf>,
    },
}

/// Parses a form XML with inherited properties and trigger code resolved from parent modules next to it.
fn parse_xml(key: &ModuleKey, path: &Path, cache_dir: &Path) -> oracle_forms_core::error::Result<ModuleIndex> {
    let dir = path.parent().map(Path::to_path_buf).unwrap_or_default();
    let find = |q: &oracle_forms_xml::ParentQuery| {
        let raw = q.file.or(q.module)?;
        let stem = Path::new(raw.trim()).file_stem()?.to_string_lossy().to_ascii_lowercase();
        ["olb", "fmb", "mmb"].iter().map(|e| dir.join(format!("{stem}_{e}.xml"))).find(|p| p.is_file())
    };
    if let Ok(text) = fs::read_to_string(path) {
        if let Ok(index) = oracle_forms_xml::effective_xml(&text, &find)
            .and_then(|x| FormsXmlParser::parse_bytes(key, x.as_bytes(), path, cache_dir))
        {
            return Ok(index);
        }
    }
    FormsXmlParser::parse(key, path, cache_dir)
}

fn parse_file(file: &Path, cache_dir: &Path) -> Result<ModuleIndex> {
    if !file.is_file() {
        return Err(FormsError::NotFound(format!("File '{}' not found", file.display())));
    }

    let file_name = file.file_name().and_then(|n| n.to_str()).unwrap_or("module");
    let key = ModuleKey::from_file_name(file_name)
        .unwrap_or_else(|| ModuleKey::new("MODULE", ModuleType::Form));

    let lower = file_name.to_ascii_lowercase();
    if lower.ends_with(".pld") {
        PldParser::parse(&key, file, cache_dir)
    } else if lower.ends_with(".xml") {
        parse_xml(&key, file, cache_dir)
    } else {
        // Binary form (.fmb, .mmb, .olb)
        // Check for sibling XML if present
        let base_name = &key.name;
        let ext_type = key.module_type.extension();
        let candidates = [
            format!("{}_{}.xml", base_name.to_ascii_lowercase(), ext_type),
            format!("{}_{}.xml", base_name.to_ascii_uppercase(), ext_type.to_ascii_uppercase()),
            format!("{}.xml", base_name.to_ascii_lowercase()),
            format!("{}.xml", base_name.to_ascii_uppercase()),
        ];
        let mut found_xml = None;
        if let Some(parent) = file.parent() {
            for c in &candidates {
                let p = parent.join(c);
                if p.is_file() {
                    found_xml = Some(p);
                    break;
                }
            }
        }
        if let Some(xml_path) = found_xml {
            parse_xml(&key, &xml_path, cache_dir)
        } else {
            BinaryFmbParser::parse(&key, file, cache_dir)
        }
    }
}

#[tokio::main]
async fn main() -> std::result::Result<(), Box<dyn std::error::Error>> {
    let cli = Cli::parse();

    match cli.command {
        Commands::Inspect { file, json } => {
            let temp_cache = std::env::temp_dir().join("forms-cli-cache");
            let _ = fs::create_dir_all(&temp_cache);
            let index = parse_file(&file, &temp_cache)?;

            if json {
                println!("{}", serde_json::to_string_pretty(&index)?);
            } else {
                let summary = index.to_summary();
                println!("============================================================");
                println!("  Oracle Forms Module Summary: {}", summary.module_name);
                println!("============================================================");
                println!("  Module Type:     {}", summary.module_type);
                println!("  Title:           {}", summary.title.as_deref().unwrap_or("None"));
                println!("  Forms Version:   {}", summary.forms_version.as_deref().unwrap_or("Unknown"));
                println!("  Blocks:          {}", summary.block_count);
                println!("  Items:           {}", summary.item_count);
                println!("  Canvases:        {}", summary.canvas_count);
                println!("  Windows:         {}", summary.window_count);
                println!("  Triggers:        {}", summary.trigger_count);
                println!("  Program Units:   {}", summary.program_unit_count);
                println!("============================================================");

                if !index.blocks.is_empty() {
                    println!("\n  [Blocks]");
                    for b in &index.blocks {
                        println!("    - {} ({} items)", b.name, b.items.len());
                    }
                }

                if !index.triggers.is_empty() {
                    println!("\n  [Triggers (sample)]");
                    for t in index.triggers.iter().take(10) {
                        println!("    - {:<6} {:<30} (lines: {})", format!("{:?}", t.level), t.name, t.line_count);
                    }
                    if index.triggers.len() > 10 {
                        println!("      ... and {} more triggers", index.triggers.len() - 10);
                    }
                }

                if !index.program_units.is_empty() {
                    println!("\n  [Program Units]");
                    for pu in &index.program_units {
                        println!("    - {:<12} {:<30} (lines: {})", format!("{:?}", pu.unit_type), pu.name, pu.line_count);
                    }
                }
            }
        }
        Commands::DumpSql { file, output } => {
            fs::create_dir_all(&output)?;
            let index = parse_file(&file, &output)?;
            println!("Extracted PL/SQL from {} into {}", file.display(), output.display());
            println!("  Triggers:      {}", index.triggers.len());
            println!("  Program Units: {}", index.program_units.len());
        }
        Commands::Query { file, block, backend, limit } => {
            let temp_cache = std::env::temp_dir().join("forms-cli-cache");
            let _ = fs::create_dir_all(&temp_cache);
            let index = parse_file(&file, &temp_cache)?;

            if index.blocks.is_empty() {
                eprintln!("Error: Module contains no blocks to query.");
                return Ok(());
            }

            let target_block = match block {
                Some(b_name) => index.blocks.into_iter().find(|b| b.name.eq_ignore_ascii_case(&b_name))
                    .ok_or_else(|| format!("Block '{}' not found in module", b_name))?,
                None => {
                    // Default to first block with items or data source
                    index.blocks.into_iter().find(|b| b.query_data_source_name.is_some() || !b.items.is_empty())
                        .unwrap()
                }
            };

            let backend_type = oracle_forms_db::DbBackend::parse(&backend)?;

            // The CLI is run by the user on their own machine, so it may read
            // OFW_DB_USER / OFW_DB_PASSWORD. It never falls back to mock data.
            let config = oracle_forms_db::DbConfig {
                backend: backend_type,
                ..Default::default()
            }
            .with_env_credentials();

            let driver = oracle_forms_db::create_driver(&config)?;
            driver.test_connection().await?;

            println!("============================================================");
            println!("  Executing Query on Block: {} (Backend: {:?})", target_block.name, driver.backend());
            println!("============================================================");

            let res = driver.query_block(&target_block, Some(limit)).await?;
            println!("  Generated SQL:   {}", res.sql_statement);
            println!("  Table Name:      {}", res.table_name);
            println!("  Execution Time:  {} ms", res.execution_time_ms);
            println!("  Records Fetched: {}", res.records.len());
            println!("============================================================");

            if res.records.is_empty() {
                println!("  No records returned.");
            } else {
                for (idx, record) in res.records.iter().enumerate() {
                    println!("\n  [Record #{}]", idx + 1);
                    for (k, v) in &record.values {
                        println!("    {:<20} = {}", k, v);
                    }
                }
            }
        }

        Commands::Diff { file1, file2, json } => {
            let cache_dir = std::env::temp_dir().join("forms_diff_cache");
            let mod1 = parse_file(&file1, &cache_dir)?;
            let mod2 = parse_file(&file2, &cache_dir)?;

            let diff = oracle_forms_core::diff::FormDiffer::diff(&mod1, &mod2);
            if json {
                let serialized = serde_json::to_string_pretty(&diff)
                    .map_err(|e| FormsError::Internal(e.to_string()))?;
                println!("{}", serialized);
            } else {
                print!("{}", diff.to_text_report());
            }
        }

        Commands::ExportXml { file, output } => {
            let ext_lower = file
                .extension()
                .and_then(|e| e.to_str())
                .map(|s| s.to_ascii_lowercase())
                .unwrap_or_default();
            let cache_dir = std::env::temp_dir().join("forms_export_cache");
            let is_xml_source = ext_lower == "xml";
            let (module_name, xml) = if ext_lower == "rdf" {
                let report = oracle_forms_binary::parse_rdf_report(&file)?;
                (report.name.clone(), oracle_forms_binary::report_to_xml(&report))
            } else {
                let module = parse_file(&file, &cache_dir)?;
                let out_is_pld = output
                    .as_ref()
                    .and_then(|p| p.extension())
                    .and_then(|e| e.to_str())
                    .map(|s| s.eq_ignore_ascii_case("pld"))
                    .unwrap_or(false);
                let body = if is_xml_source {
                    fs::read_to_string(&file).map_err(|e| FormsError::Internal(format!("Failed to read {}: {}", file.display(), e)))?
                } else if ext_lower == "pll" || out_is_pld {
                    module
                        .program_units
                        .iter()
                        .filter_map(|pu| pu.source_text.as_deref())
                        .collect::<Vec<_>>()
                        .join("\n\n")
                } else {
                    eprintln!(
                        "WARNING: summary export. The XML is regenerated from the parsed model and omits \
                         properties the Workbench does not model. Use Oracle's frmf2xml (oracle-reference-stack) \
                         for a complete conversion."
                    );
                    let raw = oracle_forms_xml::FormsXmlWriter::write_string(&module);
                    let note = "<!-- SUMMARY EXPORT: regenerated from the Workbench's parsed model; unmodelled properties are omitted. -->\n";
                    match raw.find("?>") {
                        Some(i) => format!("{}\n{}{}", &raw[..i + 2], note, raw[i + 2..].trim_start()),
                        None => format!("{}{}", note, raw),
                    }
                };
                (module.key.name.clone(), body)
            };

            if let Some(out_path) = output {
                if let Some(parent) = out_path.parent() {
                    fs::create_dir_all(parent)
                        .map_err(|e| FormsError::Internal(format!("Failed to create parent dir: {}", e)))?;
                }
                fs::write(&out_path, &xml)
                    .map_err(|e| FormsError::Internal(format!("Failed to write export XML: {}", e)))?;
                println!("Exported module '{}' to {}", module_name, out_path.display());
            } else {
                println!("{}", xml);
            }
        }

        Commands::ExportBinary { file, output } => {
            let out_ext = output
                .extension()
                .and_then(|e| e.to_str())
                .map(|s| s.to_ascii_lowercase())
                .unwrap_or_default();
            if out_ext == "rdf" {
                let report = oracle_forms_xml::ReportsXmlParser::parse_file(&file)?;
                let bin = oracle_forms_binary::write_rdf_report(&report);
                if let Some(parent) = output.parent() {
                    fs::create_dir_all(parent)?;
                }
                fs::write(&output, bin)?;
                println!("Built ROS.60050 report binary for '{}' -> {}", report.name, output.display());
            } else {
                let cache_dir = std::env::temp_dir().join("forms_export_bin_cache");
                let module = parse_file(&file, &cache_dir)?;
                oracle_forms_binary::RosBinaryWriter::write_to_file(&module, &output)
                    .map_err(|e| FormsError::Internal(format!("Failed to write binary: {}", e)))?;
                println!("Built ROS.60050 binary for '{}' -> {}", module.key.name, output.display());
            }
        }

        Commands::Report { action } => match action {
            ReportAction::Inspect { file, json } => {
                let report = oracle_forms_xml::ReportsXmlParser::parse_file(&file)?;
                if json {
                    println!("{}", serde_json::to_string_pretty(&report)?);
                } else {
                    println!("============================================================");
                    println!("  Oracle Report Definition: {}", report.name);
                    println!("============================================================");
                    println!("  Title:       {}", report.title.as_deref().unwrap_or("None"));
                    println!("  DTD Version: {}", report.dtd_version.as_deref().unwrap_or("Unknown"));
                    println!("  Units:       {}", report.unit_of_measurement.as_deref().unwrap_or("inch"));
                    println!("  Queries:     {}", report.data.data_sources.len());
                    println!("  Links:       {}", report.data.links.len());
                    println!("  Sections:    {}", report.layout.sections.len());
                    println!("============================================================");

                    for ds in &report.data.data_sources {
                        println!("\n  [Data Source: {}]", ds.name);
                        println!("    SQL: {}", ds.select_sql);
                        for grp in &ds.groups {
                            println!("    Group: {} (Items: {}, Summaries: {}, Formulas: {})",
                                grp.name, grp.data_items.len(), grp.summaries.len(), grp.formulas.len());
                            for item in &grp.data_items {
                                println!("      - Column: {} ({})", item.name, item.datatype);
                            }
                            for sum in &grp.summaries {
                                println!("      - Summary: {} (Func: {:?}, Source: {}, Reset: {:?})",
                                    sum.name, sum.function, sum.source, sum.reset);
                            }
                            for form in &grp.formulas {
                                println!("      - Formula: {} ({:?})", form.name, form.source);
                            }
                        }
                    }

                    for link in &report.data.links {
                        println!("\n  [Data Link: {}]", link.name.as_deref().unwrap_or("UNNAMED"));
                        println!("    Parent: {}.{} -> Child: {}.{}",
                            link.parent_group, link.parent_column, link.child_query, link.child_column);
                    }
                }
            }

            ReportAction::Run { file, backend, output } => {
                let report = oracle_forms_xml::ReportsXmlParser::parse_file(&file)?;

                let backend_type = oracle_forms_db::DbBackend::parse(&backend)?;

                let config = oracle_forms_db::DbConfig {
                    backend: backend_type,
                    ..Default::default()
                }
                .with_env_credentials();

                let driver = oracle_forms_db::create_driver(&config)?;
                driver.test_connection().await?;

                println!("============================================================");
                println!("  Executing Oracle Report: {} (Backend: {:?})", report.name, driver.backend());
                println!("============================================================");

                let eval_result = oracle_forms_runtime::ReportDataEvaluator::evaluate(
                    &report,
                    &*driver,
                    &std::collections::HashMap::new(),
                ).await?;

                println!("  Root Groups:     {:?}", eval_result.root_groups);
                for (grp, recs) in &eval_result.group_records {
                    println!("  Group records:   {} ({} rows)", grp, recs.len());
                }
                println!("  Summaries:       {}", eval_result.report_summaries.len());
                for (sum_name, sum_val) in &eval_result.report_summaries {
                    println!("    - {}: {:.2}", sum_name, sum_val);
                }
                println!("============================================================");

                let html = oracle_forms_runtime::ReportRenderer::render_html(&report, &eval_result);

                if let Some(out_path) = output {
                    if let Some(parent) = out_path.parent() {
                        let _ = fs::create_dir_all(parent);
                    }
                    fs::write(&out_path, &html)?;
                    println!("Rendered HTML report saved to: {}", out_path.display());
                } else {
                    let out_path = std::env::temp_dir().join(format!("{}.html", report.name.to_ascii_lowercase()));
                    fs::write(&out_path, &html)?;
                    println!("Rendered HTML report written to: {}", out_path.display());
                }
            }
        },

        Commands::Preflight { file, lib_dirs, aliases, json } => {
            let temp_cache = std::env::temp_dir().join("forms-cli-cache");
            let _ = fs::create_dir_all(&temp_cache);
            let module = parse_file(&file, &temp_cache)?;

            let mut search_dirs = Vec::new();
            if let Some(p) = file.parent() {
                search_dirs.push(p.to_path_buf());
            }
            search_dirs.extend(lib_dirs);

            let mut alias_map = std::collections::HashMap::new();
            for pair in aliases {
                if let Some((k, v)) = pair.split_once('=') {
                    alias_map.insert(k.trim().to_ascii_lowercase(), v.trim().to_string());
                }
            }

            let mut libraries = Vec::new();
            let mut seen = std::collections::HashSet::new();
            let mut queue: Vec<String> = module.attached_libraries.iter().map(|l| l.name.clone()).collect();
            let mut missing_libs = Vec::new();

            while let Some(lib_name) = queue.pop() {
                let base = Path::new(&lib_name).file_stem().and_then(|s| s.to_str()).unwrap_or(&lib_name).to_string();
                let key_upper = base.to_ascii_uppercase();
                if !seen.insert(key_upper.clone()) {
                    continue;
                }
                let stem = alias_map.get(&base.to_ascii_lowercase()).cloned().unwrap_or(base);
                let mut found = None;
                'outer: for dir in &search_dirs {
                    for ext in ["pld", "txt", "pll"] {
                        for v in [stem.to_ascii_lowercase(), stem.to_ascii_uppercase(), stem.clone()] {
                            let cand = dir.join(format!("{v}.{ext}"));
                            if cand.is_file() {
                                if let Ok(idx) = parse_file(&cand, &temp_cache) {
                                    found = Some(idx);
                                    break 'outer;
                                }
                            }
                        }
                    }
                }
                if let Some(lib_idx) = found {
                    for sub in &lib_idx.attached_libraries {
                        queue.push(sub.name.clone());
                    }
                    libraries.push(lib_idx);
                } else {
                    missing_libs.push(key_upper);
                }
            }

            let report = oracle_forms_runtime::preflight::preflight_module(&module, &libraries);
            if json {
                println!("{}", serde_json::to_string_pretty(&report)?);
            } else {
                println!("============================================================");
                println!("  Preflight Audit: {}", report.module_name);
                println!("============================================================");
                println!("  Triggers checked:       {}", report.triggers_checked);
                println!("  Routines checked:       {}", report.routines_checked);
                println!("  Loaded libraries ({}):   {}", report.loaded_libraries.len(), report.loaded_libraries.join(", "));
                if !missing_libs.is_empty() {
                    println!("  Missing libraries ({}):  {}", missing_libs.len(), missing_libs.join(", "));
                }
                println!("  Parse errors:           {}", report.parse_errors.len());
                for e in &report.parse_errors {
                    println!("    [PARSE] {}: {}", e.unit, e.message);
                }
                println!("  Opaque statements:      {}", report.opaque_statements.len());
                for o in &report.opaque_statements {
                    println!("    [OPAQUE] {} ({}): {}", o.unit, o.error.as_deref().unwrap_or("unrecognized"), o.raw);
                }
                println!("  Unsupported built-ins:  {}", report.unsupported_builtins.len());
                for u in &report.unsupported_builtins {
                    println!("    [UNSUPPORTED] {} ({}) -> {:?}", u.name, u.reason, u.sites);
                }
                println!("  Unresolved calls ({}):   (DB procs/packages or missing built-ins)", report.unresolved_calls.len());
                for c in &report.unresolved_calls {
                    println!("    [CALL] {} -> {:?}", c.name, c.sites);
                }
                println!("  Unresolved idents ({}):  (0-arg DB funcs, globals, or missing constants)", report.unresolved_identifiers.len());
                for i in &report.unresolved_identifiers {
                    println!("    [IDENT] {} -> {:?}", i.name, i.sites);
                }
                if !report.nav_targets.is_empty() {
                    println!("  Navigation targets:     {}", report.nav_targets.join(", "));
                }
                println!("============================================================");
            }
        }

        Commands::Play {
            file,
            lib_dirs,
            aliases,
            params,
            backend,
            host,
            port,
            service,
            user,
            allow_writes,
            steps,
            trace,
        } => {
            play::run_play(play::PlayConfig {
                file,
                lib_dirs,
                aliases,
                params,
                backend,
                host,
                port,
                service,
                user,
                allow_writes,
                steps,
                trace,
            })?;
        }
    }

    Ok(())
}
