# Graph Report - RAG  (2026-10-13)

## Corpus Check
- Large corpus: 1831 files · ~2,924,225 words. Semantic extraction will be expensive (many Claude tokens). Consider running on a subfolder.

## Summary
- 1474 nodes · 3314 edges · 46 communities (38 shown, 8 thin omitted)
- Extraction: 98% EXTRACTED · 2% INFERRED · 0% AMBIGUOUS · INFERRED: 61 edges (avg confidence: 0.85)
- Token cost: 0 input · 0 output

## Community Hubs (Navigation)
- Community 0
- Community 1
- Community 2
- Community 3
- Community 4
- Community 5
- Community 6
- Community 7
- Community 8
- Community 9
- Community 10
- Community 11
- Community 12
- Community 13
- Community 14
- Community 15
- Community 16
- Community 17
- Community 18
- Community 19
- Community 20
- Community 21
- Community 22
- Community 23
- Community 24
- Community 25
- Community 26
- Community 27
- Community 28
- Community 29
- Community 30
- Community 31
- Community 32
- Community 33
- Community 34
- Community 35
- Community 36
- Community 37
- Community 39
- Community 40
- Community 41
- Community 42
- Community 43

## God Nodes (most connected - your core abstractions)
1. `_run()` - 66 edges
2. `_run()` - 66 edges
3. `_json()` - 53 edges
4. `_json()` - 53 edges
5. `_write_fixture()` - 26 edges
6. `_write_fixture()` - 26 edges
7. `_json()` - 25 edges
8. `_json()` - 25 edges
9. `_proc()` - 24 edges
10. `_proc()` - 24 edges

## Surprising Connections (you probably didn't know these)
- `main()` --uses--> `ConfigError`  [INFERRED]
  _bmad/scripts/render_skill.py → _bmad/scripts/config_utils.py
- `main()` --uses--> `ConfigError`  [INFERRED]
  _bmad/scripts/resolve_config.py → _bmad/scripts/config_utils.py
- `main()` --uses--> `ConfigError`  [INFERRED]
  _bmad/scripts/resolve_customization.py → _bmad/scripts/config_utils.py
- `render()` --calls--> `load_toml()`  [EXTRACTED]
  _bmad/scripts/render_skill.py → _bmad/scripts/config_utils.py
- `render()` --calls--> `load_central_config()`  [EXTRACTED]
  _bmad/scripts/render_skill.py → _bmad/scripts/config_utils.py

## Import Cycles
- None detected.

## Communities (46 total, 8 thin omitted)

### Community 0 - "Community 0"
Cohesion: 0.07
Nodes (77): _json(), _load(), _module(), _run(), test_action_items_updated_is_always_reported(), test_action_status_vocabulary_is_exactly_the_three(), test_appended_items_carry_id_and_ref(), test_atomic_write_failure_leaves_target_byte_identical() (+69 more)

### Community 1 - "Community 1"
Cohesion: 0.07
Nodes (77): _json(), _load(), _module(), _run(), test_action_items_updated_is_always_reported(), test_action_status_vocabulary_is_exactly_the_three(), test_appended_items_carry_id_and_ref(), test_atomic_write_failure_leaves_target_byte_identical() (+69 more)

### Community 2 - "Community 2"
Cohesion: 0.08
Nodes (40): ConfigError, _detect_keyed_merge_field(), load_central_config(), load_customization(), load_toml(), _merge_arrays(), merge_layers(), structural_merge() (+32 more)

### Community 3 - "Community 3"
Cohesion: 0.06
Nodes (48): lib(), rows(), run(), test_categories_counts_sorted(), test_cli_bad_extra_and_missing_file(), test_cli_categories(), test_cli_extra_inline_json(), test_cli_json_output() (+40 more)

### Community 4 - "Community 4"
Cohesion: 0.10
Nodes (46): _accented_repo(), _assert_accented_path(), _binary_repo(), _fake_git(), _git(), _git_env(), _git_unchecked(), _json() (+38 more)

### Community 5 - "Community 5"
Cohesion: 0.10
Nodes (46): _accented_repo(), _assert_accented_path(), _binary_repo(), _fake_git(), _git(), _git_env(), _git_unchecked(), _json() (+38 more)

### Community 6 - "Community 6"
Cohesion: 0.06
Nodes (25): CitationsTest, EscapeSourcesTest, run(), SlugTest, StalenessTest, TallyTest, ack(), add_target() (+17 more)

### Community 7 - "Community 7"
Cohesion: 0.10
Nodes (32): add_months(), appendix_rows(), cell_html(), cmd_citations(), cmd_escape_sources(), cmd_slug(), cmd_staleness(), cmd_tally() (+24 more)

### Community 8 - "Community 8"
Cohesion: 0.11
Nodes (42): load(), out_json(), run_generate(), run_status(), run_validate(), test_action_items_carried_verbatim(), test_argument_errors_emit_json(), test_dry_run_in_sync_after_generate() (+34 more)

### Community 9 - "Community 9"
Cohesion: 0.11
Nodes (42): load(), out_json(), run_generate(), run_status(), run_validate(), test_action_items_carried_verbatim(), test_argument_errors_emit_json(), test_dry_run_in_sync_after_generate() (+34 more)

### Community 10 - "Community 10"
Cohesion: 0.08
Nodes (24): blank_fences(), find_ad_issues(), find_frontmatter_placeholders(), find_placeholders(), find_unpinned_stack(), line_of(), lint(), main() (+16 more)

### Community 11 - "Community 11"
Cohesion: 0.05
Nodes (5): _cp1252_stream(), extra(), lib(), test_extra_technique_prints_when_stdout_encoding_is_cp1252(), test_missing_technique_name_reports_when_stderr_encoding_is_cp1252()

### Community 12 - "Community 12"
Cohesion: 0.05
Nodes (5): _cp1252_stream(), extra(), lib(), test_extra_technique_prints_when_stdout_encoding_is_cp1252(), test_missing_technique_name_reports_when_stderr_encoding_is_cp1252()

### Community 13 - "Community 13"
Cohesion: 0.10
Nodes (35): activeRules(), blank(), commentIndex(), crypto, DEFAULT_CONFIG, DEFERRED, expandBraces(), EXTENSION_KIND (+27 more)

### Community 14 - "Community 14"
Cohesion: 0.10
Nodes (23): _card(), categories(), category_style(), filter_cats(), find(), fmt_categories(), fmt_list(), fmt_show() (+15 more)

### Community 15 - "Community 15"
Cohesion: 0.06
Nodes (8): TestAlias, TestBuildCollective, TestCodeMap, TestGroupDetail, TestGroups, TestInstalledCodesIsDefaultRoom, TestResolveMembers, TestResolverInvocation

### Community 16 - "Community 16"
Cohesion: 0.06
Nodes (8): TestAlias, TestBuildCollective, TestCodeMap, TestGroupDetail, TestGroups, TestInstalledCodesIsDefaultRoom, TestResolveMembers, TestResolverInvocation

### Community 17 - "Community 17"
Cohesion: 0.12
Nodes (20): build_parser(), build_status(), classify_key(), cmd_generate(), cmd_status(), cmd_validate(), _counts(), _dump_bytes() (+12 more)

### Community 18 - "Community 18"
Cohesion: 0.11
Nodes (18): _atomic_write(), build_parser(), cmd_detect_epic(), cmd_update(), _fail(), _comment_counts(), _dump_bytes(), _emit() (+10 more)

### Community 19 - "Community 19"
Cohesion: 0.12
Nodes (20): build_parser(), build_status(), classify_key(), cmd_generate(), cmd_status(), cmd_validate(), _counts(), _dump_bytes() (+12 more)

### Community 20 - "Community 20"
Cohesion: 0.12
Nodes (18): _atomic_write(), build_parser(), cmd_detect_epic(), cmd_update(), _fail(), _comment_counts(), _dump_bytes(), _emit() (+10 more)

### Community 21 - "Community 21"
Cohesion: 0.11
Nodes (30): activeRules(), commentIndex(), crypto, DEFAULT_CONFIG, DEFERRED, expandBraces(), EXTENSION_KIND, fragmentsFromPayload() (+22 more)

### Community 22 - "Community 22"
Cohesion: 0.09
Nodes (15): cats(), test_duplicate_ad_id_caught(), test_fenced_stack_heading_not_live(), test_fenced_stack_rows_not_parsed(), test_mermaid_braces_not_flagged(), test_missing_spine_file_reports_error(), test_no_frontmatter_body_still_scanned(), test_no_stack_section_ok() (+7 more)

### Community 23 - "Community 23"
Cohesion: 0.09
Nodes (15): cats(), test_duplicate_ad_id_caught(), test_fenced_stack_heading_not_live(), test_fenced_stack_rows_not_parsed(), test_mermaid_braces_not_flagged(), test_missing_spine_file_reports_error(), test_no_frontmatter_body_still_scanned(), test_no_stack_section_ok() (+7 more)

### Community 24 - "Community 24"
Cohesion: 0.11
Nodes (12): default_skills_root(), load_customize(), main(), parse_args(), read_frontmatter_description(), scan_skills(), default_skills_root(), load_customize() (+4 more)

### Community 25 - "Community 25"
Cohesion: 0.07
Nodes (5): TestAlias, TestBuildPool, TestOverrideMergeFallback, TestResolveParties, TestResolverInvocation

### Community 26 - "Community 26"
Cohesion: 0.07
Nodes (5): TestAlias, TestBuildPool, TestOverrideMergeFallback, TestResolveParties, TestResolverInvocation

### Community 27 - "Community 27"
Cohesion: 0.12
Nodes (13): _alias(), build_collective(), register(), code_map(), _emit(), find_group(), group_detail(), group_menu() (+5 more)

### Community 28 - "Community 28"
Cohesion: 0.12
Nodes (13): _alias(), build_collective(), register(), code_map(), _emit(), find_group(), group_detail(), group_menu() (+5 more)

### Community 29 - "Community 29"
Cohesion: 0.15
Nodes (13): _alias(), _brief(), build_pool(), register(), _emit(), find_party_skill(), load_agents(), load_party_overrides() (+5 more)

### Community 30 - "Community 30"
Cohesion: 0.15
Nodes (13): _alias(), _brief(), build_pool(), register(), _emit(), find_party_skill(), load_agents(), load_party_overrides() (+5 more)

### Community 31 - "Community 31"
Cohesion: 0.18
Nodes (13): categories(), filter_cats(), find(), fmt_categories(), fmt_list(), fmt_show(), load(), load_extra() (+5 more)

### Community 32 - "Community 32"
Cohesion: 0.16
Nodes (11): categories(), exclude(), filter_cats(), find(), fmt_categories(), fmt_rows(), load(), load_extra() (+3 more)

### Community 33 - "Community 33"
Cohesion: 0.17
Nodes (11): categories(), exclude(), filter_cats(), find(), fmt_categories(), fmt_rows(), load(), load_extra() (+3 more)

### Community 36 - "Community 36"
Cohesion: 0.21
Nodes (10): blank_fences(), find_ad_issues(), find_frontmatter_placeholders(), find_placeholders(), find_unpinned_stack(), line_of(), lint(), main() (+2 more)

### Community 37 - "Community 37"
Cohesion: 0.16
Nodes (10): _card(), category_style(), _good_for_label(), _hsl_hex(), html_doc(), add_section(), _invent_card(), pretty() (+2 more)

### Community 39 - "Community 39"
Cohesion: 0.23
Nodes (8): main(), metrics(), section_metrics(), word_count(), main(), metrics(), section_metrics(), word_count()

### Community 43 - "Community 43"
Cohesion: 0.60
Nodes (5): blank(), stripCLike(), stripNoise(), stripPython(), stripYaml()

## Knowledge Gaps
- **8 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `ScannerTest` connect `Community 34` to `Community 38`?**
  _High betweenness centrality (0.020) - this node is a cross-community bridge._
- **Should `Community 0` be split into smaller, more focused modules?**
  _Cohesion score 0.07441860465116279 - nodes in this community are weakly interconnected._
- **Why does `_make_skill()` connect `Community 34` to `Community 38`?**
  _High betweenness centrality (0.018) - this node is a cross-community bridge._
- **Should `Community 1` be split into smaller, more focused modules?**
  _Cohesion score 0.07441860465116279 - nodes in this community are weakly interconnected._
- **Why does `ScannerTest` connect `Community 35` to `Community 38`?**
  _High betweenness centrality (0.016) - this node is a cross-community bridge._
- **Should `Community 2` be split into smaller, more focused modules?**
  _Cohesion score 0.07692307692307693 - nodes in this community are weakly interconnected._
- **Should `Community 3` be split into smaller, more focused modules?**
  _Cohesion score 0.06078316773816481 - nodes in this community are weakly interconnected._