import glob
import json
import os
import re
import shutil
import subprocess
import tempfile
import time
import unittest

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
AMASE_BIN = os.path.join(REPO_ROOT, "amase")


class TestCliAndRoutingWiring(unittest.TestCase):
    def test_amase_help_documents_project_manager_task(self):
        res = subprocess.run(
            [AMASE_BIN, "--help"],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(res.returncode, 0)
        task_lines = [line for line in res.stdout.splitlines() if "amase task" in line]
        self.assertTrue(task_lines, "amase --help missing task command documentation")
        self.assertIn("Project Manager", task_lines[0])

    def test_amase_task_dry_run_invokes_pm_and_preserves_backlog(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            amase_dir = os.path.join(tmpdir, ".amase")
            os.makedirs(amase_dir, exist_ok=True)
            backlog_path = os.path.join(tmpdir, "BACKLOG.md")
            original_backlog = "- [x] **TASK-14: Existing task**\n"
            with open(backlog_path, "w") as f:
                f.write(original_backlog)
            with open(os.path.join(amase_dir, "scope.md"), "w") as f:
                f.write("Allowed: scripts/\n")

            res = subprocess.run(
                [AMASE_BIN, "task", "--dry-run", "Add webhook retry queue"],
                cwd=tmpdir,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(res.returncode, 0, res.stderr)
            # pm.py assigns TASK-15 (unlike legacy scout.py hardcoded TASK-99)
            self.assertIn("- [ ] **TASK-15: Add webhook retry queue**", res.stdout)
            self.assertIn("- **Goal:**", res.stdout)
            self.assertIn("- **Files:**", res.stdout)
            self.assertIn("- **Criteria:**", res.stdout)
            with open(backlog_path, "r") as f:
                self.assertEqual(f.read(), original_backlog)

    def test_amase_task_without_objective_fails_cleanly(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            backlog_path = os.path.join(tmpdir, "BACKLOG.md")
            with open(backlog_path, "w") as f:
                f.write("- [x] **TASK-01: Init**\n")
            res = subprocess.run(
                [AMASE_BIN, "task"],
                cwd=tmpdir,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertNotEqual(res.returncode, 0)
            with open(backlog_path, "r") as f:
                self.assertEqual(f.read(), "- [x] **TASK-01: Init**\n")

    def test_amase_task_remove_forwards_to_pm_and_removes_pending_task(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            backlog_path = os.path.join(tmpdir, "BACKLOG.md")
            with open(backlog_path, "w") as f:
                f.write(
                    "- [x] **TASK-01: Init**\n\n"
                    "- [ ] **TASK-02: Remove me**\n"
                    "  - **Goal:** Temporary task\n\n"
                    "- [ ] **TASK-03: Keep me**\n"
                )

            dry_res = subprocess.run(
                [AMASE_BIN, "task", "--remove", "TASK-02", "--dry-run"],
                cwd=tmpdir,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(dry_res.returncode, 0, dry_res.stderr)
            self.assertIn("TASK-02", dry_res.stdout)
            with open(backlog_path, "r") as f:
                self.assertIn("TASK-02", f.read())

            res = subprocess.run(
                [AMASE_BIN, "task", "--remove", "TASK-02"],
                cwd=tmpdir,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(res.returncode, 0, res.stderr)
            self.assertIn("Removed pending task TASK-02", res.stdout)
            with open(backlog_path, "r") as f:
                updated = f.read()
            self.assertNotIn("TASK-02", updated)
            self.assertIn("TASK-01", updated)
            self.assertIn("TASK-03", updated)

            done_res = subprocess.run(
                [AMASE_BIN, "task", "--remove", "TASK-01"],
                cwd=tmpdir,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertNotEqual(done_res.returncode, 0)

            missing_arg_res = subprocess.run(
                [AMASE_BIN, "task", "--remove"],
                cwd=tmpdir,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertNotEqual(missing_arg_res.returncode, 0)

    def test_repo_config_registers_pm_routing(self):
        cfg_path = os.path.join(REPO_ROOT, ".amase", "config.json")
        with open(cfg_path, "r") as f:
            cfg = json.load(f)
        routing = cfg.get("persona_routing", {})
        self.assertIn("pm", routing)
        self.assertIsInstance(routing["pm"], list)
        self.assertGreater(len(routing["pm"]), 0)

    def test_init_project_scaffolds_and_heals_pm_routing(self):
        init_script = os.path.join(REPO_ROOT, "scripts", "init-project.sh")
        with tempfile.TemporaryDirectory() as tmpdir:
            res = subprocess.run(
                ["bash", init_script, tmpdir],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(res.returncode, 0, res.stderr)
            self.assertIn("AMASE initialized in", res.stdout)
            self.assertIn("(schema v3)", res.stdout)
            self.assertNotIn("schema v2", res.stdout)
            cfg_path = os.path.join(tmpdir, ".amase", "config.json")
            with open(cfg_path, "r") as f:
                cfg = json.load(f)
            self.assertEqual(cfg.get("schema_version"), 3)
            self.assertIn("routing", cfg)
            self.assertIn("models", cfg)
            self.assertIn("pm", cfg.get("persona_routing", {}))
            self.assertEqual(cfg.get("persona_routing", {}).get("builder", []), [])
            self.assertEqual(cfg.get("routing", {}).get("prefer"), "free")

            # Simulate v3 config missing persona_routing.pm and verify --heal adds it without overwriting user models
            del cfg["persona_routing"]["pm"]
            cfg["persona_routing"]["builder"] = ["custom/model"]
            with open(cfg_path, "w") as f:
                json.dump(cfg, f)

            heal_res = subprocess.run(
                ["bash", init_script, tmpdir, "--heal"],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(heal_res.returncode, 0, heal_res.stderr)
            self.assertIn("AMASE governance healed in", heal_res.stdout)
            self.assertIn("(schema v3)", heal_res.stdout)
            self.assertNotIn("schema v2", heal_res.stdout)
            with open(cfg_path, "r") as f:
                healed = json.load(f)
            self.assertIn("pm", healed.get("persona_routing", {}))
            self.assertEqual(healed["persona_routing"]["builder"], ["custom/model"])

    def test_init_project_rejects_v2_config_with_backup_guidance(self):
        init_script = os.path.join(REPO_ROOT, "scripts", "init-project.sh")
        with tempfile.TemporaryDirectory() as tmpdir:
            amase_dir = os.path.join(tmpdir, ".amase")
            os.makedirs(amase_dir, exist_ok=True)
            cfg_path = os.path.join(amase_dir, "config.json")
            with open(cfg_path, "w") as f:
                json.dump({"schema_version": 2, "model_tier": "free"}, f)
            res = subprocess.run(
                ["bash", init_script, tmpdir],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertNotEqual(res.returncode, 0)
            self.assertIn("Unsupported config schema v2", res.stderr)
            with open(cfg_path, "r") as f:
                self.assertEqual(json.load(f).get("schema_version"), 2)

    def test_generate_agent_supports_all_decoupled_personas(self):
        gen_script = os.path.join(REPO_ROOT, "scripts", "generate-agent.sh")
        expected_headers = {
            "builder": "BUILDER BOUNDARIES",
            "pm": "PROJECT MANAGER BOUNDARIES",
            "scout": "SCOUT BOUNDARIES",
            "sentinel": "SENTINEL BOUNDARIES",
            "designer": "DESIGNER BOUNDARIES",
            "reviewer": "REVIEWER BOUNDARIES",
            "coordinator": "COORDINATOR BOUNDARIES",
        }
        with tempfile.TemporaryDirectory() as tmpdir:
            os.makedirs(os.path.join(tmpdir, ".amase"), exist_ok=True)
            with open(os.path.join(tmpdir, ".amase", "scope.md"), "w") as f:
                f.write("Allowed: scripts/\n")

            for role, expected_section in expected_headers.items():
                res = subprocess.run(
                    [
                        "bash",
                        gen_script,
                        "--repo", tmpdir,
                        "--role", role,
                        "--task", "Verify persona compatibility",
                    ],
                    capture_output=True,
                    text=True,
                    check=False,
                )
                self.assertEqual(res.returncode, 0, f"{role} failed: {res.stderr}")
                self.assertIn(f"# AMASE Scoped Agent: {role}", res.stdout)
                self.assertIn("PROJECT SCOPE BOUNDARIES", res.stdout)
                self.assertIn(expected_section, res.stdout)

    def test_generate_agent_prefix_cache_ordering_and_compact_dsl(self):
        gen_script = os.path.join(REPO_ROOT, "scripts", "generate-agent.sh")
        with tempfile.TemporaryDirectory() as tmpdir:
            os.makedirs(os.path.join(tmpdir, ".amase"), exist_ok=True)
            with open(os.path.join(tmpdir, ".amase", "scope.md"), "w") as f:
                f.write("Allowed: scripts/\n")

            res1 = subprocess.run(
                ["bash", gen_script, "--repo", tmpdir, "--role", "builder", "--task", "TASK-A"],
                capture_output=True,
                text=True,
                check=False,
            )
            res2 = subprocess.run(
                ["bash", gen_script, "--repo", tmpdir, "--role", "builder", "--task", "TASK-B"],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(res1.returncode, 0, res1.stderr)
            self.assertEqual(res2.returncode, 0, res2.stderr)

            out1 = res1.stdout
            out2 = res2.stdout

            # Static prefix must precede dynamic sections
            scope_idx = out1.index("## PROJECT SCOPE BOUNDARIES")
            role_idx = out1.index("## ROLE DIRECTIVES (builder):")
            bounds_idx = out1.index("## BUILDER BOUNDARIES:")
            ts_idx = out1.index("Timestamp:")
            target_idx = out1.index("Target Project:")
            task_idx = out1.index("ACTIVE TASK TO IMPLEMENT:")

            self.assertLess(scope_idx, role_idx)
            self.assertLess(role_idx, bounds_idx)
            self.assertLess(bounds_idx, ts_idx)
            self.assertLess(ts_idx, target_idx)
            self.assertLess(target_idx, task_idx)

            # Prefix up to Timestamp: must be byte-identical across different tasks
            self.assertEqual(out1[:ts_idx], out2[: out2.index("Timestamp:")])

            # Compact DSL preserves ONLY/NEVER/paths without verbose duplicates
            bounds_section = out1[bounds_idx:ts_idx]
            self.assertIn("ONLY:", bounds_section)
            self.assertIn("NEVER:", bounds_section)
            self.assertIn(".amase/scope.md", bounds_section)
            self.assertIn(".amase/test-gate.sh", bounds_section)
            self.assertNotIn("MANDATORY EXHAUSTIVENESS:", bounds_section)
            self.assertNotIn("MANDATORY FUNCTIONAL EDITS:", bounds_section)

    def test_generate_agent_adaptive_guardrails_scoped_to_local_retrospectives(self):
        gen_script = os.path.join(REPO_ROOT, "scripts", "generate-agent.sh")
        with tempfile.TemporaryDirectory() as home_dir, tempfile.TemporaryDirectory() as repo_dir:
            os.makedirs(os.path.join(home_dir, ".amase"), exist_ok=True)
            with open(os.path.join(home_dir, ".amase", "retrospectives.jsonl"), "w") as f:
                f.write('{"failure_signature": "CONTEXT_BLOAT"}\n')
                f.write('{"failure_signature": "COMPILER_ERROR"}\n')

            os.makedirs(os.path.join(repo_dir, ".amase"), exist_ok=True)
            with open(os.path.join(repo_dir, ".amase", "scope.md"), "w") as f:
                f.write("Allowed: scripts/\n")

            env = os.environ.copy()
            env["HOME"] = home_dir

            # Global retrospectives alone must NOT trigger adaptive guardrails
            res_no_local = subprocess.run(
                ["bash", gen_script, "--repo", repo_dir, "--role", "builder", "--task", "TASK-138"],
                capture_output=True,
                text=True,
                env=env,
                check=False,
            )
            self.assertEqual(res_no_local.returncode, 0, res_no_local.stderr)
            self.assertNotIn("ADAPTIVE EXPERIENCE GUARDRAILS", res_no_local.stdout)

            # Local repo retrospectives.jsonl triggers only matching local signatures
            with open(os.path.join(repo_dir, ".amase", "retrospectives.jsonl"), "w") as f:
                f.write('{"failure_signature": "COMPILER_ERROR"}\n')

            res_local = subprocess.run(
                ["bash", gen_script, "--repo", repo_dir, "--role", "builder", "--task", "TASK-138"],
                capture_output=True,
                text=True,
                env=env,
                check=False,
            )
            self.assertEqual(res_local.returncode, 0, res_local.stderr)
            self.assertIn("ADAPTIVE EXPERIENCE GUARDRAILS", res_local.stdout)
            self.assertIn("COMPILER_ERROR", res_local.stdout)
            self.assertNotIn("CONTEXT_BLOAT", res_local.stdout)

    def test_generate_agent_dynamically_filters_ast_by_target_files_and_module_stem(self):
        gen_script = os.path.join(REPO_ROOT, "scripts", "generate-agent.sh")
        with tempfile.TemporaryDirectory() as repo_dir:
            os.makedirs(os.path.join(repo_dir, ".amase"), exist_ok=True)
            os.makedirs(os.path.join(repo_dir, "src"), exist_ok=True)
            with open(os.path.join(repo_dir, ".amase", "scope.md"), "w") as f:
                f.write("Allowed: src/\n")
            for mod in ("alpha_mod", "beta_mod", "gamma_mod"):
                with open(os.path.join(repo_dir, "src", f"{mod}.py"), "w") as f:
                    f.write(f"def {mod}_fn():\n    return True\n")

            # 1. File path in TASK_DESC -> --target-files
            res_path = subprocess.run(
                ["bash", gen_script, "--repo", repo_dir, "--role", "builder", "--task", "Update src/beta_mod.py"],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(res_path.returncode, 0, res_path.stderr)
            ast_path_section = res_path.stdout.split("## CODEBASE AST SYMBOL MAP", 1)[1].split("ACTIVE TASK TO IMPLEMENT:", 1)[0]
            self.assertIn("beta_mod_fn", ast_path_section)
            self.assertNotIn("alpha_mod_fn", ast_path_section)
            self.assertNotIn("gamma_mod_fn", ast_path_section)

            # 2. Module stem in TASK_DESC -> --filter
            res_stem = subprocess.run(
                ["bash", gen_script, "--repo", repo_dir, "--role", "builder", "--task", "Refactor gamma_mod handling"],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(res_stem.returncode, 0, res_stem.stderr)
            ast_stem_section = res_stem.stdout.split("## CODEBASE AST SYMBOL MAP", 1)[1].split("ACTIVE TASK TO IMPLEMENT:", 1)[0]
            self.assertIn("gamma_mod_fn", ast_stem_section)
            self.assertNotIn("alpha_mod_fn", ast_stem_section)
            self.assertNotIn("beta_mod_fn", ast_stem_section)

            # 3. Missing/non-matching target -> falls back to unfiltered AST
            res_fallback = subprocess.run(
                ["bash", gen_script, "--repo", repo_dir, "--role", "builder", "--task", "Update src/nonexistent_mod.py"],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(res_fallback.returncode, 0, res_fallback.stderr)
            ast_fallback_section = res_fallback.stdout.split("## CODEBASE AST SYMBOL MAP", 1)[1].split("ACTIVE TASK TO IMPLEMENT:", 1)[0]
            self.assertIn("alpha_mod_fn", ast_fallback_section)
            self.assertIn("beta_mod_fn", ast_fallback_section)
            self.assertIn("gamma_mod_fn", ast_fallback_section)

    def test_generate_agent_caps_ast_to_80_lines_by_default(self):
        gen_script = os.path.join(REPO_ROOT, "scripts", "generate-agent.sh")
        with tempfile.TemporaryDirectory() as repo_dir:
            os.makedirs(os.path.join(repo_dir, ".amase"), exist_ok=True)
            os.makedirs(os.path.join(repo_dir, "src"), exist_ok=True)
            with open(os.path.join(repo_dir, ".amase", "scope.md"), "w") as f:
                f.write("Allowed: src/\n")
            with open(os.path.join(repo_dir, "src", "big_module.py"), "w") as f:
                for i in range(120):
                    f.write(f"def fn_{i:03d}():\n    return {i}\n")

            res_default = subprocess.run(
                ["bash", gen_script, "--repo", repo_dir, "--role", "builder", "--task", "TASK-147"],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(res_default.returncode, 0, res_default.stderr)
            ast_section = res_default.stdout.split("## CODEBASE AST SYMBOL MAP\n", 1)[1].split("\nACTIVE TASK TO IMPLEMENT:", 1)[0]
            ast_lines = [line for line in ast_section.splitlines() if line.strip()]
            self.assertEqual(len(ast_lines), 80)

            # With CONTEXT_BLOAT retrospective, cap remains 50 lines
            with open(os.path.join(repo_dir, ".amase", "retrospectives.jsonl"), "w") as f:
                f.write('{"failure_signature": "CONTEXT_BLOAT"}\n')
            res_bloat = subprocess.run(
                ["bash", gen_script, "--repo", repo_dir, "--role", "builder", "--task", "TASK-147"],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(res_bloat.returncode, 0, res_bloat.stderr)
            ast_bloat_section = res_bloat.stdout.split("## CODEBASE AST SYMBOL MAP\n", 1)[1].split("\n## ADAPTIVE EXPERIENCE GUARDRAILS", 1)[0]
            ast_bloat_lines = [line for line in ast_bloat_section.splitlines() if line.strip()]
            self.assertEqual(len(ast_bloat_lines), 50)

    def test_init_project_writes_and_heals_agents_md_invariants(self):
        init_script = os.path.join(REPO_ROOT, "scripts", "init-project.sh")
        with tempfile.TemporaryDirectory() as tmpdir:
            res = subprocess.run(
                ["bash", init_script, tmpdir],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(res.returncode, 0, res.stderr)
            agents_path = os.path.join(tmpdir, "AGENTS.md")
            with open(agents_path, "r") as f:
                content = f.read()
            for expected in (
                "amase status",
                "amase task",
                "amase run",
                "Orchestrator Invariants",
                "CAVEMAN",
                "PONYTAIL",
                "CHISLE",
            ):
                self.assertIn(expected, content)

            # Simulate pre-existing AGENTS.md without AMASE protocol and verify --heal prepends it
            with open(agents_path, "w") as f:
                f.write("# Custom Project Rules\n")
            heal_res = subprocess.run(
                ["bash", init_script, tmpdir, "--heal"],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(heal_res.returncode, 0, heal_res.stderr)
            with open(agents_path, "r") as f:
                healed = f.read()
            self.assertIn("amase status", healed)
            self.assertIn("amase task", healed)
            self.assertIn("# Custom Project Rules", healed)

    def test_readme_documents_all_cli_commands_and_flags(self):
        help_res = subprocess.run(
            [AMASE_BIN, "--help"],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(help_res.returncode, 0)
        readme_path = os.path.join(REPO_ROOT, "README.md")
        with open(readme_path, "r") as f:
            readme = f.read()

        # Dynamically verify every core command in `amase --help` appears in README.md
        core_section = re.search(
            r"CORE COMMANDS:\n(.*?)(?:\n\n|\Z)", help_res.stdout, re.DOTALL
        )
        self.assertIsNotNone(core_section, "CORE COMMANDS section missing from amase --help")
        help_commands = re.findall(
            r"^\s+amase\s+([a-z][a-z0-9-]*)",
            core_section.group(1),
            re.MULTILINE,
        )
        self.assertGreater(len(help_commands), 0, "No commands parsed from amase --help")
        for subcmd in help_commands:
            cmd = f"amase {subcmd}"
            self.assertIn(cmd, readme, f"{cmd} missing from README.md")

        # Dynamically verify every option flag in `amase --help` appears in README.md
        options_section = re.search(
            r"OPTIONS:\n(.*?)(?:\n\n|\Z)", help_res.stdout, re.DOTALL
        )
        self.assertIsNotNone(options_section, "OPTIONS section missing from amase --help")
        help_flags = re.findall(r"--[a-z0-9-]+", options_section.group(1))
        self.assertGreater(len(help_flags), 0, "No option flags parsed from amase --help")
        for flag in help_flags:
            self.assertIn(flag, readme, f"{flag} missing from README.md")

        for config_flag in (
            "--show",
            "--mode",
            "--set-mode",
            "--concurrency",
            "--set-concurrency",
            "--routing",
            "--set-prefer",
            "--set-allow-tiers",
            "--set-allow-providers",
            "--set-max-cost",
            "--set-role-models",
            "--validate",
            "--discovery",
        ):
            self.assertIn(config_flag, readme, f"{config_flag} missing from README.md")

        for section_token in ("Project Manager", "Researcher", "schema_version", "persona_routing"):
            self.assertIn(section_token, readme, f"{section_token} missing from README.md")

        self.assertNotIn("/home/joao/dev/orchestrator", readme)
        self.assertNotIn("litellm", readme.lower())
        self.assertNotIn(":4000", readme)
        self.assertLessEqual(len(readme.splitlines()), 220)
        self.assertTrue(os.path.isfile(os.path.join(REPO_ROOT, "LICENSE")))

    def test_amase_sentinel_routes_to_sentinel_script(self):
        help_res = subprocess.run(
            [AMASE_BIN, "sentinel", "--help"],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(help_res.returncode, 0, help_res.stderr)
        self.assertIn("AMASE Sentinel Persona Runner", help_res.stdout)

        with tempfile.TemporaryDirectory() as tmpdir:
            dry_res = subprocess.run(
                [AMASE_BIN, "sentinel", "--repo", tmpdir, "--dry-run"],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(dry_res.returncode, 0, dry_res.stderr)

    def test_amase_review_routes_to_reviewer_script(self):
        help_res = subprocess.run(
            [AMASE_BIN, "review", "--help"],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(help_res.returncode, 0, help_res.stderr)
        self.assertIn("AMASE Reviewer Persona Runner", help_res.stdout)

        with tempfile.TemporaryDirectory() as tmpdir:
            dry_res = subprocess.run(
                [AMASE_BIN, "review", "--repo", tmpdir, "--dry-run"],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(dry_res.returncode, 0, dry_res.stderr)

    def test_amase_scout_routes_to_scout_script(self):
        help_res = subprocess.run(
            [AMASE_BIN, "scout", "--help"],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(help_res.returncode, 0, help_res.stderr)
        self.assertIn("Scout Persona Discovery", help_res.stdout)

        dry_res = subprocess.run(
            [AMASE_BIN, "scout", "--objective", "Verify CLI routing", "--dry-run"],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(dry_res.returncode, 0, dry_res.stderr)
        self.assertIn("TASK-99: Verify CLI routing", dry_res.stdout)

    def test_amase_help_documents_release_and_no_release(self):
        res = subprocess.run(
            [AMASE_BIN, "--help"],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertIn("amase release", res.stdout)
        self.assertIn("--no-release", res.stdout)

    def test_amase_release_subcommand_routes_to_release_py(self):
        help_res = subprocess.run(
            [AMASE_BIN, "release", "--help"],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(help_res.returncode, 0, help_res.stderr)
        self.assertIn("AMASE SemVer Release Helper", help_res.stdout)

        with tempfile.TemporaryDirectory() as tmpdir:
            with open(os.path.join(tmpdir, "VERSION"), "w") as f:
                f.write("1.2.3\n")
            with open(os.path.join(tmpdir, "CHANGELOG.md"), "w") as f:
                f.write("# Changelog\n\n## [Unreleased]\n\n### Added\n- New feature\n")

            auto_dry = subprocess.run(
                [AMASE_BIN, "release", "--repo", tmpdir, "--dry-run"],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(auto_dry.returncode, 0, auto_dry.stderr)
            self.assertIn("1.2.3 -> 1.3.0 (minor)", auto_dry.stdout)

            patch_dry = subprocess.run(
                [AMASE_BIN, "release", "patch", "--repo", tmpdir, "--dry-run"],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(patch_dry.returncode, 0, patch_dry.stderr)
            self.assertIn("1.2.3 -> 1.2.4 (patch)", patch_dry.stdout)

            with open(os.path.join(tmpdir, "VERSION"), "r") as f:
                self.assertEqual(f.read(), "1.2.3\n")

    def _init_completed_backlog_repo(self, tmpdir):
        subprocess.run(["git", "init", tmpdir], capture_output=True, check=True)
        subprocess.run(["git", "-C", tmpdir, "config", "user.name", "Test"], capture_output=True, check=True)
        subprocess.run(["git", "-C", tmpdir, "config", "user.email", "test@example.com"], capture_output=True, check=True)

        amase_dir = os.path.join(tmpdir, ".amase")
        os.makedirs(amase_dir, exist_ok=True)
        with open(os.path.join(amase_dir, "config.json"), "w") as f:
            json.dump(
                {
                    "schema_version": 3,
                    "mode": "manual",
                    "discovery": {"enabled": False},
                    "concurrency": "sequential",
                },
                f,
            )
        with open(os.path.join(amase_dir, "scope.md"), "w") as f:
            f.write("Allowed: scripts/\n")
        with open(os.path.join(amase_dir, "test-gate.sh"), "w") as f:
            f.write("#!/usr/bin/env bash\nexit 0\n")

        with open(os.path.join(tmpdir, "BACKLOG.md"), "w") as f:
            f.write("# Backlog\n\n- [x] **TASK-01: Completed task**\n")
        with open(os.path.join(tmpdir, "VERSION"), "w") as f:
            f.write("0.1.0\n")
        with open(os.path.join(tmpdir, "CHANGELOG.md"), "w") as f:
            f.write(
                "# Changelog\n\n## [Unreleased]\n\n### Added\n"
                "- Implement feature X (TASK-01)\n"
            )

        subprocess.run(["git", "-C", tmpdir, "add", "."], capture_output=True, check=True)
        subprocess.run(
            ["git", "-C", tmpdir, "commit", "-m", "feat: complete TASK-01"],
            capture_output=True,
            check=True,
        )

    def test_amase_loop_does_not_auto_release_on_completed_backlog(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            self._init_completed_backlog_repo(tmpdir)
            env = os.environ.copy()
            env.pop("AMASE_ONCE", None)
            res = subprocess.run(
                [AMASE_BIN, "--no-inhibit", tmpdir],
                capture_output=True,
                text=True,
                env=env,
                check=False,
            )
            self.assertEqual(res.returncode, 0, res.stderr + res.stdout)
            self.assertNotIn("Running automatic SemVer release", res.stdout)
            self.assertNotIn("Bumped version:", res.stdout)
            with open(os.path.join(tmpdir, "VERSION"), "r") as f:
                self.assertEqual(f.read().strip(), "0.1.0")

        with tempfile.TemporaryDirectory() as tmpdir_no_rel:
            self._init_completed_backlog_repo(tmpdir_no_rel)
            env = os.environ.copy()
            env.pop("AMASE_ONCE", None)
            res_skip = subprocess.run(
                [AMASE_BIN, "--no-release", "--no-inhibit", tmpdir_no_rel],
                capture_output=True,
                text=True,
                env=env,
                check=False,
            )
            self.assertEqual(res_skip.returncode, 0, res_skip.stderr + res_skip.stdout)
            self.assertNotIn("Running automatic SemVer release", res_skip.stdout)
            with open(os.path.join(tmpdir_no_rel, "VERSION"), "r") as f:
                self.assertEqual(f.read().strip(), "0.1.0")

    def test_readme_documents_cli_flags_and_license(self):
        readme_path = os.path.join(REPO_ROOT, "README.md")
        with open(readme_path, "r") as f:
            readme = f.read()

        for token in (
            "amase release",
            "amase defer",
            "--no-release",
            "--headless",
            "--no-gui",
            "--pro",
            "--once",
            "--no-inhibit",
            "--help",
            "--version",
            "## License",
        ):
            self.assertIn(token, readme, f"README.md missing {token}")

    def test_amase_help_documents_defer_subcommand(self):
        res = subprocess.run(
            [AMASE_BIN, "--help"],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(res.returncode, 0, res.stderr)
        defer_lines = [line for line in res.stdout.splitlines() if "amase defer" in line]
        self.assertTrue(defer_lines, "amase --help missing defer command documentation")
        self.assertIn("DEFER-XX", defer_lines[0])

    def test_amase_defer_subcommand_routes_to_defer_py(self):
        help_res = subprocess.run(
            [AMASE_BIN, "defer", "--help"],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(help_res.returncode, 0, help_res.stderr)
        self.assertIn("Manage DEFER-XX items", help_res.stdout)
        for subcmd in ("add", "list", "promote", "check"):
            self.assertIn(subcmd, help_res.stdout)

        with tempfile.TemporaryDirectory() as tmpdir:
            os.makedirs(os.path.join(tmpdir, ".amase"), exist_ok=True)
            with open(os.path.join(tmpdir, ".amase", "scope.md"), "w") as f:
                f.write("Allowed: scripts/\n")

            list_empty = subprocess.run(
                [AMASE_BIN, "defer", "list", "--repo", tmpdir],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(list_empty.returncode, 0, list_empty.stderr)
            self.assertIn("No deferred items.", list_empty.stdout)

            add_res = subprocess.run(
                [
                    AMASE_BIN,
                    "defer",
                    "add",
                    "Defer billing",
                    "--paths",
                    "src/billing/",
                    "--reason",
                    "Out of scope",
                    "--repo",
                    tmpdir,
                ],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(add_res.returncode, 0, add_res.stderr)
            self.assertIn("Added DEFER-01: Defer billing", add_res.stdout)

            list_json = subprocess.run(
                [AMASE_BIN, "defer", "list", "--json", "--repo", tmpdir],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(list_json.returncode, 0, list_json.stderr)
            items = json.loads(list_json.stdout)
            self.assertEqual(len(items), 1)
            self.assertEqual(items[0]["id"], "DEFER-01")

            blocked_res = subprocess.run(
                [AMASE_BIN, "defer", "check", "src/billing/invoice.py", "--repo", tmpdir],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(blocked_res.returncode, 1)
            self.assertIn("BLOCKED: src/billing/invoice.py", blocked_res.stdout)

            allowed_res = subprocess.run(
                [AMASE_BIN, "defer", "check", "scripts/app.py", "--repo", tmpdir],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(allowed_res.returncode, 0, allowed_res.stderr)
            self.assertIn("ALLOWED: scripts/app.py", allowed_res.stdout)

            promote_res = subprocess.run(
                [AMASE_BIN, "defer", "promote", "DEFER-01", "--repo", tmpdir],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(promote_res.returncode, 0, promote_res.stderr)
            self.assertIn("Promoted DEFER-01: Defer billing -> [PROPOSED]", promote_res.stdout)

            unblocked_res = subprocess.run(
                [AMASE_BIN, "defer", "check", "src/billing/invoice.py", "--repo", tmpdir],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(unblocked_res.returncode, 0, unblocked_res.stderr)
            self.assertIn("ALLOWED: src/billing/invoice.py", unblocked_res.stdout)

    def test_readme_line_count_under_limit(self):
        readme_path = os.path.join(REPO_ROOT, "README.md")
        with open(readme_path, "r") as f:
            line_count = sum(1 for _ in f)
        self.assertLessEqual(line_count, 220, f"README.md has {line_count} lines, expected <= 220")

    def test_readme_documents_provider_agnostic_model_registry(self):
        readme_path = os.path.join(REPO_ROOT, "README.md")
        with open(readme_path, "r", encoding="utf-8") as f:
            readme = f.read()
        self.assertNotIn("1–3 atomic", readme)
        self.assertNotIn("`agy` Pro models", readme)
        for token in ("model_registry.py", "OpenCode", "agy", "Ollama", "routing", "schema_version"):
            self.assertIn(token, readme)

    def _init_temp_worktree(self, base_dir: str, task_id: str) -> str:
        worktree = os.path.join(base_dir, ".worktrees", task_id)
        os.makedirs(worktree, exist_ok=True)
        for cmd in (
            ["git", "init"],
            ["git", "config", "user.email", "test@example.com"],
            ["git", "config", "user.name", "Test"],
        ):
            subprocess.run(cmd, cwd=worktree, check=True, capture_output=True)
        with open(os.path.join(worktree, "README.md"), "w", encoding="utf-8") as f:
            f.write("init\n")
        subprocess.run(["git", "add", "README.md"], cwd=worktree, check=True, capture_output=True)
        init_env = os.environ.copy()
        init_env["GIT_AUTHOR_DATE"] = "2020-01-01T00:00:00Z"
        init_env["GIT_COMMITTER_DATE"] = "2020-01-01T00:00:00Z"
        subprocess.run(["git", "commit", "-m", "init"], cwd=worktree, env=init_env, check=True, capture_output=True)
        return worktree

    def test_dispatch_worker_prints_three_line_task_header_from_prompt(self):
        dispatch_script = os.path.join(REPO_ROOT, "scripts", "dispatch-worker.sh")
        with tempfile.TemporaryDirectory() as tmpdir:
            worktree = self._init_temp_worktree(tmpdir, "TASK-132")
            mock_opencode = os.path.join(tmpdir, "mock-opencode")
            with open(mock_opencode, "w", encoding="utf-8") as f:
                f.write(
                    "#!/usr/bin/env bash\n"
                    "echo 'done' > work.txt\n"
                    "git add work.txt && git commit -m 'feat(TASK-132): mock commit' >/dev/null 2>&1\n"
                )
            os.chmod(mock_opencode, 0o755)

            prompt = (
                "- [ ] **TASK-132: Print task description header in worker terminal**\n"
                "  - **Goal:** Extract Title, Goal, and Files from .amase-task-prompt.txt.\n"
                "  - **Files:** `scripts/dispatch-worker.sh`, `tests/test_cli_wiring.py`"
            )
            env = os.environ.copy()
            env["AMASE_GUI_TAB"] = "0"
            env["OPENCODE_BIN"] = mock_opencode

            res = subprocess.run(
                ["bash", dispatch_script, worktree, prompt, "opencode/beam-free"],
                capture_output=True,
                text=True,
                env=env,
                timeout=30,
                check=False,
            )
            self.assertEqual(res.returncode, 0, res.stdout + res.stderr)

            header_path = os.path.join(worktree, ".amase-task-header.txt")
            self.assertTrue(os.path.exists(header_path))
            with open(header_path, "r", encoding="utf-8") as f:
                header_lines = f.read().splitlines()
            self.assertEqual(len(header_lines), 3, header_lines)
            self.assertEqual(header_lines[0], "Title: Print task description header in worker terminal")
            self.assertEqual(header_lines[1], "Goal:  Extract Title, Goal, and Files from .amase-task-prompt.txt.")
            self.assertEqual(header_lines[2], "Files: scripts/dispatch-worker.sh, tests/test_cli_wiring.py")

            log_path = os.path.join(worktree, ".amase-worker.log")
            with open(log_path, "r", encoding="utf-8") as f:
                log_text = f.read()
            for line in header_lines:
                self.assertIn(line, log_text)

    def test_dispatch_worker_sets_short_terminal_tab_title_and_fallback_header(self):
        dispatch_script = os.path.join(REPO_ROOT, "scripts", "dispatch-worker.sh")
        with tempfile.TemporaryDirectory() as tmpdir:
            worktree = self._init_temp_worktree(tmpdir, "TASK-999")
            mock_opencode = os.path.join(tmpdir, "mock-opencode")
            with open(mock_opencode, "w", encoding="utf-8") as f:
                f.write(
                    "#!/usr/bin/env bash\n"
                    "echo 'done' > work.txt\n"
                    "git add work.txt && git commit -m 'feat(TASK-999): mock commit' >/dev/null 2>&1\n"
                )
            os.chmod(mock_opencode, 0o755)

            term_args_log = os.path.join(tmpdir, "term-args.txt")
            mock_ptyxis = os.path.join(tmpdir, "ptyxis")
            with open(mock_ptyxis, "w", encoding="utf-8") as f:
                f.write(
                    "#!/usr/bin/env bash\n"
                    f"printf '%s\\n' \"$@\" > {term_args_log!r}\n"
                    "while [[ $# -gt 0 && \"$1\" != \"--\" ]]; do shift; done\n"
                    "shift\n"
                    "exec \"$@\" >/dev/null 2>&1\n"
                )
            os.chmod(mock_ptyxis, 0o755)

            prompt = (
                "Read .amase-rules.md and implement task TASK-999: "
                "**TASK-999: Very long task description that should be truncated cleanly in the terminal tab title**. "
                "Verify all tests pass with exit code 0. When finished, commit your changes with git."
            )
            env = os.environ.copy()
            env.pop("AMASE_GUI_TAB", None)
            env["DISPLAY"] = ":0"
            env["AMASE_TERMINAL"] = mock_ptyxis
            env["OPENCODE_BIN"] = mock_opencode

            res = subprocess.run(
                ["bash", dispatch_script, worktree, prompt, "opencode/beam-free"],
                capture_output=True,
                text=True,
                env=env,
                timeout=30,
                check=False,
            )
            self.assertEqual(res.returncode, 0, res.stdout + res.stderr)

            with open(term_args_log, "r", encoding="utf-8") as f:
                term_args = f.read().splitlines()
            title_args = [a for a in term_args if a.startswith("--title=")]
            self.assertTrue(title_args, f"Expected --title= arg in {term_args}")
            tab_title = title_args[0].split("=", 1)[1]
            self.assertTrue(tab_title.startswith("AMASE: TASK-999 - "), tab_title)
            self.assertTrue(tab_title.endswith("..."), tab_title)
            self.assertLessEqual(len(tab_title), 60)

            with open(os.path.join(worktree, ".amase-task-header.txt"), "r", encoding="utf-8") as f:
                header_lines = f.read().splitlines()
            self.assertEqual(len(header_lines), 1, header_lines)
            self.assertEqual(
                header_lines[0],
                "Title: Very long task description that should be truncated cleanly in the terminal tab title",
            )

    def test_dispatch_worker_extracts_goal_and_files_from_backlog_and_prompt_paths(self):
        dispatch_script = os.path.join(REPO_ROOT, "scripts", "dispatch-worker.sh")
        with tempfile.TemporaryDirectory() as tmpdir:
            worktree = self._init_temp_worktree(tmpdir, "TASK-998")
            with open(os.path.join(worktree, "BACKLOG.md"), "w", encoding="utf-8") as f:
                f.write(
                    "- [ ] **TASK-998: Fix worker header**\n"
                    "  - **Goal:** Extract real Goal and Files from BACKLOG.md.\n"
                    "  - **Files:** `scripts/dispatch-worker.sh`, `tests/test_cli_wiring.py`\n"
                )
            mock_opencode = os.path.join(tmpdir, "mock-opencode")
            with open(mock_opencode, "w", encoding="utf-8") as f:
                f.write(
                    "#!/usr/bin/env bash\n"
                    "echo 'done' > work.txt\n"
                    "git add work.txt && git commit -m 'feat(TASK-998): mock commit' >/dev/null 2>&1\n"
                )
            os.chmod(mock_opencode, 0o755)

            env = os.environ.copy()
            env["AMASE_GUI_TAB"] = "0"
            env["OPENCODE_BIN"] = mock_opencode

            prompt = (
                "Read .amase-rules.md and implement task TASK-998: "
                "**TASK-998: Fix worker header**. Verify all tests pass with exit code 0."
            )
            res = subprocess.run(
                ["bash", dispatch_script, worktree, prompt, "opencode/beam-free"],
                capture_output=True,
                text=True,
                env=env,
                timeout=30,
                check=False,
            )
            self.assertEqual(res.returncode, 0, res.stdout + res.stderr)

            with open(os.path.join(worktree, ".amase-task-header.txt"), "r", encoding="utf-8") as f:
                header_lines = f.read().splitlines()
            self.assertEqual(
                header_lines,
                [
                    "Title: Fix worker header",
                    "Goal:  Extract real Goal and Files from BACKLOG.md.",
                    "Files: scripts/dispatch-worker.sh, tests/test_cli_wiring.py",
                ],
            )

            # Fallback to prompt file paths when BACKLOG.md has no entry for task
            worktree2 = self._init_temp_worktree(os.path.join(tmpdir, "w2"), "TASK-997")
            prompt2 = (
                "Read .amase-rules.md and implement task TASK-997: "
                "**TASK-997: Update scripts/foo.py and tests/test_foo.py**. "
                "Verify all tests pass with exit code 0."
            )
            res2 = subprocess.run(
                ["bash", dispatch_script, worktree2, prompt2, "opencode/beam-free"],
                capture_output=True,
                text=True,
                env=env,
                timeout=30,
                check=False,
            )
            self.assertEqual(res2.returncode, 0, res2.stdout + res2.stderr)
            with open(os.path.join(worktree2, ".amase-task-header.txt"), "r", encoding="utf-8") as f:
                header_lines2 = f.read().splitlines()
            self.assertEqual(
                header_lines2,
                [
                    "Title: Update scripts/foo.py and tests/test_foo.py",
                    "Files: scripts/foo.py, tests/test_foo.py",
                ],
            )

    def _setup_mock_amase_loop_env(self, tmpdir: str, tasks: list[str], fail_tasks: dict[str, str] | None = None):
        fail_tasks = fail_tasks or {}
        runner_dir = os.path.join(tmpdir, "runner")
        scripts_dir = os.path.join(runner_dir, "scripts")
        os.makedirs(scripts_dir, exist_ok=True)
        runner_amase = os.path.join(runner_dir, "amase")
        shutil.copy2(AMASE_BIN, runner_amase)
        os.chmod(runner_amase, 0o755)

        with open(os.path.join(scripts_dir, "run-task.sh"), "w", encoding="utf-8") as f:
            f.write(
                "#!/usr/bin/env bash\n"
                "set -euo pipefail\n"
                "REPO=\"\"; TASK=\"\"\n"
                "while [[ $# -gt 0 ]]; do\n"
                "  case \"$1\" in\n"
                "    --repo) REPO=\"$2\"; shift 2 ;;\n"
                "    --task) TASK=\"$2\"; shift 2 ;;\n"
                "    --failure-output|--retry-count) shift 2 ;;\n"
                "    *) shift ;;\n"
                "  esac\n"
                "done\n"
                "mkdir -p \"$REPO/.worktrees/$TASK\"\n"
            )
        with open(os.path.join(scripts_dir, "dispatch-worker.sh"), "w", encoding="utf-8") as f:
            f.write("#!/usr/bin/env bash\nexit 0\n")
        with open(os.path.join(scripts_dir, "abort-task.sh"), "w", encoding="utf-8") as f:
            f.write("#!/usr/bin/env bash\nexit 0\n")

        fail_cases = "\n".join(
            f"  {tid}) REASON={reason!r} ;;" for tid, reason in fail_tasks.items()
        )
        with open(os.path.join(scripts_dir, "settle-task.sh"), "w", encoding="utf-8") as f:
            f.write(
                "#!/usr/bin/env bash\n"
                "set -euo pipefail\n"
                "REPO=\"\"; TASK=\"\"\n"
                "while [[ $# -gt 0 ]]; do\n"
                "  case \"$1\" in\n"
                "    --repo) REPO=\"$2\"; shift 2 ;;\n"
                "    --task) TASK=\"$2\"; shift 2 ;;\n"
                "    *) shift ;;\n"
                "  esac\n"
                "done\n"
                "REASON=\"\"\n"
                "case \"$TASK\" in\n"
                f"{fail_cases}\n"
                "esac\n"
                "if [[ -n \"$REASON\" ]]; then\n"
                "  mkdir -p \"$REPO/.amase/failures\"\n"
                "  printf '%s\\n' \"$REASON\" > \"$REPO/.amase/failures/$TASK.reason\"\n"
                "  exit 1\n"
                "fi\n"
                "python3 -c \"import pathlib, sys; p = pathlib.Path(sys.argv[1]); "
                "p.write_text(p.read_text().replace(f'- [ ] **{sys.argv[2]}:', f'- [x] **{sys.argv[2]}:'))\" "
                "\"$REPO/BACKLOG.md\" \"$TASK\"\n"
            )

        for name in ("run-task.sh", "dispatch-worker.sh", "abort-task.sh", "settle-task.sh"):
            os.chmod(os.path.join(scripts_dir, name), 0o755)

        project_dir = os.path.join(tmpdir, "project")
        amase_dir = os.path.join(project_dir, ".amase")
        os.makedirs(amase_dir, exist_ok=True)
        for cmd in (
            ["git", "init"],
            ["git", "config", "user.email", "test@example.com"],
            ["git", "config", "user.name", "Test"],
        ):
            subprocess.run(cmd, cwd=project_dir, check=True, capture_output=True)

        with open(os.path.join(amase_dir, "config.json"), "w", encoding="utf-8") as f:
            json.dump({"schema_version": 3, "mode": "manual", "discovery": {"enabled": False}}, f)
        with open(os.path.join(amase_dir, "scope.md"), "w", encoding="utf-8") as f:
            f.write("Allowed: scripts/\n")
        with open(os.path.join(amase_dir, "test-gate.sh"), "w", encoding="utf-8") as f:
            f.write("#!/usr/bin/env bash\nexit 0\n")
        os.chmod(os.path.join(amase_dir, "test-gate.sh"), 0o755)

        backlog_lines = "\n".join(f"- [ ] **{tid}: Mock task {tid}**" for tid in tasks) + "\n"
        with open(os.path.join(project_dir, "BACKLOG.md"), "w", encoding="utf-8") as f:
            f.write(backlog_lines)

        subprocess.run(["git", "add", "."], cwd=project_dir, check=True, capture_output=True)
        init_env = os.environ.copy()
        init_env["GIT_AUTHOR_DATE"] = "2020-01-01T00:00:00Z"
        init_env["GIT_COMMITTER_DATE"] = "2020-01-01T00:00:00Z"
        subprocess.run(["git", "commit", "-m", "init"], cwd=project_dir, env=init_env, check=True, capture_output=True)

        bin_dir = os.path.join(tmpdir, "bin")
        os.makedirs(bin_dir, exist_ok=True)
        notify_log = os.path.join(tmpdir, "notify-send.log")
        mock_notify = os.path.join(bin_dir, "notify-send")
        with open(mock_notify, "w", encoding="utf-8") as f:
            f.write(
                "#!/usr/bin/env bash\n"
                f"printf '%s\\n' \"$@\" > {notify_log!r}\n"
            )
        os.chmod(mock_notify, 0o755)
        return runner_amase, project_dir, bin_dir, notify_log

    def test_amase_run_prints_summary_without_notify_send_on_completion(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            runner_amase, project_dir, bin_dir, notify_log = self._setup_mock_amase_loop_env(
                tmpdir, ["TASK-01", "TASK-02"]
            )
            env = os.environ.copy()
            env.pop("AMASE_ONCE", None)
            env["PATH"] = f"{bin_dir}:{env.get('PATH', '')}"

            res = subprocess.run(
                [runner_amase, "--no-inhibit", "--no-release", project_dir],
                capture_output=True,
                text=True,
                env=env,
                timeout=30,
                check=False,
            )
            self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
            self.assertIn("AMASE Run Summary (COMPLETED)", res.stdout)
            self.assertIn("Settled (2): TASK-01, TASK-02", res.stdout)
            self.assertIn("Failed  (0): none", res.stdout)

            self.assertFalse(os.path.exists(notify_log))

    def test_amase_run_prints_summary_with_failure_reason_without_notify_send_on_halt(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            runner_amase, project_dir, bin_dir, notify_log = self._setup_mock_amase_loop_env(
                tmpdir,
                ["TASK-01", "TASK-02"],
                fail_tasks={"TASK-02": "TEST_GATE_FAILED_UNIT_TEST"},
            )
            env = os.environ.copy()
            env.pop("AMASE_ONCE", None)
            env["PATH"] = f"{bin_dir}:{env.get('PATH', '')}"

            res = subprocess.run(
                [runner_amase, "--no-inhibit", "--no-release", project_dir],
                capture_output=True,
                text=True,
                env=env,
                timeout=30,
                check=False,
            )
            self.assertEqual(res.returncode, 1, res.stdout + res.stderr)
            self.assertIn("AMASE Run Summary (HALTED)", res.stdout)
            self.assertIn("Settled (1): TASK-01", res.stdout)
            self.assertIn("Failed  (1):", res.stdout)
            self.assertIn("TASK-02: TEST_GATE_FAILED_UNIT_TEST", res.stdout)

            self.assertFalse(os.path.exists(notify_log))

    def test_abort_during_active_attempt_prevents_coordinator_retry(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            runner_amase, project_dir, bin_dir, _ = self._setup_mock_amase_loop_env(
                tmpdir, ["TASK-01"]
            )
            scripts_dir = os.path.join(os.path.dirname(runner_amase), "scripts")
            shutil.copy2(os.path.join(REPO_ROOT, "scripts", "abort-task.sh"), os.path.join(scripts_dir, "abort-task.sh"))

            with open(os.path.join(scripts_dir, "run-task.sh"), "w", encoding="utf-8") as f:
                f.write(
                    "#!/usr/bin/env bash\n"
                    "set -euo pipefail\n"
                    "REPO=\"\"; TASK=\"\"\n"
                    "while [[ $# -gt 0 ]]; do\n"
                    "  case \"$1\" in\n"
                    "    --repo) REPO=\"$2\"; shift 2 ;;\n"
                    "    --task) TASK=\"$2\"; shift 2 ;;\n"
                    "    *) shift ;;\n"
                    "  esac\n"
                    "done\n"
                    "echo \"$TASK\" >> \"$REPO/run-task-calls\"\n"
                    "mkdir -p \"$REPO/.worktrees/$TASK\"\n"
                    "printf 'preserve me\\n' > \"$REPO/.worktrees/$TASK/probe.txt\"\n"
                )
            with open(os.path.join(scripts_dir, "dispatch-worker.sh"), "w", encoding="utf-8") as f:
                f.write(
                    "#!/usr/bin/env bash\n"
                    "set -euo pipefail\n"
                    "REPO=\"${1%%/.worktrees/*}\"\n"
                    "TASK=\"$(basename \"$1\")\"\n"
                    "touch \"$REPO/worker-ready\"\n"
                    "while [[ ! -f \"$REPO/.amase/failures/$TASK.cancelled\" ]]; do sleep 0.05; done\n"
                    "exit 1\n"
                )
            for name in ("run-task.sh", "dispatch-worker.sh"):
                os.chmod(os.path.join(scripts_dir, name), 0o755)

            env = os.environ.copy()
            env["PATH"] = f"{bin_dir}:{env.get('PATH', '')}"
            process = subprocess.Popen(
                [runner_amase, "--no-inhibit", "--no-release", project_dir],
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                env=env,
            )
            ready_file = os.path.join(project_dir, "worker-ready")
            for _ in range(200):
                if os.path.isfile(ready_file):
                    break
                if process.poll() is not None:
                    self.fail("AMASE exited before starting the active worker attempt")
                time.sleep(0.05)
            else:
                process.kill()
                self.fail("worker attempt did not start")

            abort = subprocess.run(
                [runner_amase, "abort", "TASK-01", project_dir],
                capture_output=True,
                text=True,
                env=env,
                timeout=10,
                check=False,
            )
            self.assertEqual(abort.returncode, 0, abort.stdout + abort.stderr)
            output, _ = process.communicate(timeout=30)

            self.assertEqual(process.returncode, 1, output)
            self.assertIn("ABORTED_BY_USER", output)
            self.assertNotIn("attempt 2/", output)
            with open(os.path.join(project_dir, "run-task-calls"), encoding="utf-8") as f:
                self.assertEqual(f.read().splitlines(), ["TASK-01"])
            self.assertTrue(os.path.isfile(os.path.join(project_dir, ".amase", "failures", "TASK-01.cancelled")))
            self.assertFalse(os.path.exists(os.path.join(project_dir, ".worktrees", "TASK-01")))
            archived = glob.glob(os.path.join(project_dir, ".amase", "recovered-worktrees", "TASK-01-*"))
            self.assertEqual(len(archived), 1)
            with open(os.path.join(archived[0], "probe.txt"), encoding="utf-8") as f:
                self.assertEqual(f.read(), "preserve me\n")

    def test_amase_run_succeeds_when_notify_send_is_not_installed(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            runner_amase, project_dir, _, _ = self._setup_mock_amase_loop_env(
                tmpdir, ["TASK-01"]
            )
            no_notify_bin = os.path.join(tmpdir, "no-notify-bin")
            os.makedirs(no_notify_bin, exist_ok=True)
            for tool in ("bash", "dirname", "env", "git", "grep", "sed", "head", "date", "basename", "tr", "wc", "cat", "jq", "python3", "readlink", "mkdir", "printf"):
                tool_path = shutil.which(tool)
                if tool_path:
                    os.symlink(tool_path, os.path.join(no_notify_bin, tool))

            env = os.environ.copy()
            env["PATH"] = no_notify_bin

            res = subprocess.run(
                [runner_amase, "--no-inhibit", "--no-release", "--once", project_dir],
                capture_output=True,
                text=True,
                env=env,
                timeout=30,
                check=False,
            )
            self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
            self.assertIn("AMASE Run Summary (COMPLETED)", res.stdout)
            self.assertIn("Settled (1): TASK-01", res.stdout)
            self.assertIn("Failed  (0): none", res.stdout)

    def test_dispatch_worker_defaults_to_detached_tmux(self):
        dispatch_script = os.path.join(REPO_ROOT, "scripts", "dispatch-worker.sh")
        with tempfile.TemporaryDirectory() as tmpdir:
            worktree = self._init_temp_worktree(tmpdir, "TASK-153")
            mock_opencode = os.path.join(tmpdir, "mock-opencode")
            with open(mock_opencode, "w", encoding="utf-8") as f:
                f.write(
                    "#!/usr/bin/env bash\n"
                    "echo 'done' > work.txt\n"
                    "git add work.txt && git commit -m 'feat(TASK-153): mock commit' >/dev/null 2>&1\n"
                )
            os.chmod(mock_opencode, 0o755)

            tmux_args_log = os.path.join(tmpdir, "tmux-args.txt")
            bin_dir = os.path.join(tmpdir, "bin")
            os.makedirs(bin_dir, exist_ok=True)
            mock_tmux = os.path.join(bin_dir, "tmux")
            with open(mock_tmux, "w", encoding="utf-8") as f:
                f.write(
                    "#!/usr/bin/env bash\n"
                    "if [[ \"$1\" == \"kill-session\" ]]; then exit 0; fi\n"
                    f"printf '%s\\n' \"$@\" > {tmux_args_log!r}\n"
                    "while [[ $# -gt 0 && \"$1\" != \"-c\" ]]; do shift; done\n"
                    "shift 2\n"
                    "exec \"$@\" >/dev/null 2>&1 &\n"
                )
            os.chmod(mock_tmux, 0o755)

            env = os.environ.copy()
            env.pop("AMASE_GUI_TAB", None)
            env.pop("DISPLAY", None)
            env.pop("WAYLAND_DISPLAY", None)
            env["PATH"] = f"{bin_dir}:{env.get('PATH', '')}"
            env["OPENCODE_BIN"] = mock_opencode

            res = subprocess.run(
                ["bash", dispatch_script, worktree, "Implement TASK-153", "opencode/beam-free"],
                capture_output=True,
                text=True,
                env=env,
                timeout=30,
                check=False,
            )
            self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
            self.assertIn("detached tmux session: amase-TASK-153", res.stdout)

            with open(tmux_args_log, "r", encoding="utf-8") as f:
                tmux_args = f.read().splitlines()
            self.assertEqual(tmux_args[:5], ["new-session", "-d", "-s", "amase-TASK-153", "-c"])
            self.assertEqual(tmux_args[5], worktree)

    def test_dispatch_worker_falls_back_to_detached_tmux_without_gui(self):
        dispatch_script = os.path.join(REPO_ROOT, "scripts", "dispatch-worker.sh")
        with tempfile.TemporaryDirectory() as tmpdir:
            worktree = self._init_temp_worktree(tmpdir, "TASK-169")
            mock_opencode = os.path.join(tmpdir, "mock-opencode")
            with open(mock_opencode, "w", encoding="utf-8") as f:
                f.write(
                    "#!/usr/bin/env bash\n"
                    "echo 'done' > work.txt\n"
                    "git add work.txt && git commit -m 'feat(TASK-169): mock commit' >/dev/null 2>&1\n"
                )
            os.chmod(mock_opencode, 0o755)

            tmux_args_log = os.path.join(tmpdir, "tmux-args.txt")
            bin_dir = os.path.join(tmpdir, "bin")
            os.makedirs(bin_dir, exist_ok=True)
            mock_tmux = os.path.join(bin_dir, "tmux")
            with open(mock_tmux, "w", encoding="utf-8") as f:
                f.write(
                    "#!/usr/bin/env bash\n"
                    "if [[ \"$1\" == \"kill-session\" ]]; then exit 0; fi\n"
                    f"printf '%s\\n' \"$@\" > {tmux_args_log!r}\n"
                    "while [[ $# -gt 0 && \"$1\" != \"-c\" ]]; do shift; done\n"
                    "shift 2\n"
                    "exec \"$@\" >/dev/null 2>&1 &\n"
                )
            os.chmod(mock_tmux, 0o755)

            env = os.environ.copy()
            env["AMASE_GUI_TAB"] = "1"
            env.pop("DISPLAY", None)
            env.pop("WAYLAND_DISPLAY", None)
            env["PATH"] = f"{bin_dir}:{env.get('PATH', '')}"
            env["OPENCODE_BIN"] = mock_opencode

            res = subprocess.run(
                ["bash", dispatch_script, worktree, "Implement TASK-169", "opencode/beam-free"],
                capture_output=True,
                text=True,
                env=env,
                timeout=30,
                check=False,
            )
            self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
            self.assertIn("detached tmux session: amase-TASK-169", res.stdout)

            with open(tmux_args_log, "r", encoding="utf-8") as f:
                tmux_args = f.read().splitlines()
            self.assertEqual(tmux_args[:5], ["new-session", "-d", "-s", "amase-TASK-169", "-c"])
            self.assertEqual(tmux_args[5], worktree)

    def test_scripts_have_no_hardcoded_master_key_or_user_paths(self):
        """Verify CLI wiring scripts contain no hardcoded sk-amase-master-key or user home paths."""
        targets = [
            os.path.join(REPO_ROOT, "scripts", "designer.py"),
            os.path.join(REPO_ROOT, "scripts", "test-wiring.sh"),
            os.path.join(REPO_ROOT, "scripts", "run-task.sh"),
            os.path.join(REPO_ROOT, "scripts", "settle-task.sh"),
        ]
        user_path_re = re.compile(r"(?:/home/[a-zA-Z0-9._-]+|/Users/[a-zA-Z0-9._-]+)")
        for path in targets:
            with open(path, "r", encoding="utf-8") as f:
                content = f.read()
            self.assertNotIn("sk-amase-master-key", content, f"Hardcoded key in {path}")
            self.assertIsNone(user_path_re.search(content), f"Hardcoded user path in {path}")

    def test_dispatch_worker_runners_match_fleet_yaml_fixture(self):
        """Invoke dispatch-worker.sh with opencode and agy runners against a temp fleet.yaml fixture."""
        dispatch_script = os.path.join(REPO_ROOT, "scripts", "dispatch-worker.sh")
        with tempfile.TemporaryDirectory() as tmpdir:
            fleet_yaml = os.path.join(tmpdir, "fleet.yaml")
            with open(fleet_yaml, "w", encoding="utf-8") as f:
                f.write(
                    "model_list:\n"
                    "  - model_name: coding-fleet\n"
                    "    litellm_params:\n"
                    "      model: opencode/fixture-coding-free\n"
                    "  - model_name: pro-fleet\n"
                    "    litellm_params:\n"
                    "      model: agy/gemini-4-hydrogen-low\n"
                )

            bin_dir = os.path.join(tmpdir, "bin")
            os.makedirs(bin_dir, exist_ok=True)
            mock_tmux = os.path.join(bin_dir, "tmux")
            with open(mock_tmux, "w", encoding="utf-8") as f:
                f.write(
                    "#!/usr/bin/env bash\n"
                    "if [[ \"$1\" == \"kill-session\" ]]; then exit 0; fi\n"
                    "while [[ $# -gt 0 && \"$1\" != \"-c\" ]]; do shift; done\n"
                    "shift 2\n"
                    "exec \"$@\" >/dev/null 2>&1 &\n"
                )
            os.chmod(mock_tmux, 0o755)

            # 1. Test opencode runner
            opencode_worktree = self._init_temp_worktree(tmpdir, "TASK-165-OC")
            opencode_log = os.path.join(tmpdir, "opencode-models.log")
            mock_opencode = os.path.join(tmpdir, "mock-opencode")
            with open(mock_opencode, "w", encoding="utf-8") as f:
                f.write(
                    "#!/usr/bin/env bash\n"
                    f"printf '%s\\n' \"$@\" >> {opencode_log!r}\n"
                    "echo 'done' > work.txt\n"
                    "git add work.txt && git commit -m 'test(TASK-165): opencode mock commit' >/dev/null 2>&1\n"
                )
            os.chmod(mock_opencode, 0o755)

            env = os.environ.copy()
            env["AMASE_GUI_TAB"] = "0"
            env["AMASE_FLEET_CONFIG"] = fleet_yaml
            env["PATH"] = f"{bin_dir}:{env.get('PATH', '')}"
            env["OPENCODE_BIN"] = mock_opencode

            res_oc = subprocess.run(
                ["bash", dispatch_script, opencode_worktree, "Test opencode runner", "opencode/fixture-coding-free"],
                capture_output=True,
                text=True,
                env=env,
                timeout=30,
                check=False,
            )
            self.assertEqual(res_oc.returncode, 0, res_oc.stdout + res_oc.stderr)
            with open(opencode_log, "r", encoding="utf-8") as f:
                oc_models = f.read().splitlines()
            self.assertIn("opencode/fixture-coding-free", oc_models)

            # 2. Test agy runner (pro tier)
            agy_worktree = self._init_temp_worktree(tmpdir, "TASK-165-AGY")
            os.makedirs(os.path.join(agy_worktree, ".amase"), exist_ok=True)
            with open(os.path.join(agy_worktree, ".amase", "config.json"), "w", encoding="utf-8") as f:
                json.dump(
                    {
                        "schema_version": 3,
                        "routing": {"prefer": "paid", "allow_tiers": ["paid"], "allow_fallbacks": False},
                        "persona_routing": {"builder": ["agy/gemini-4-hydrogen-low"]},
                        "models": {"agy/gemini-4-hydrogen-low": {"runner": "agy", "tier": "paid"}},
                    },
                    f,
                )

            agy_log = os.path.join(tmpdir, "agy-models.log")
            mock_agy = os.path.join(bin_dir, "agy")
            with open(mock_agy, "w", encoding="utf-8") as f:
                f.write(
                    "#!/usr/bin/env bash\n"
                    f"printf '%s\\n' \"$@\" >> {agy_log!r}\n"
                    "echo 'done' > work.txt\n"
                    "git add work.txt && git commit -m 'test(TASK-165): agy mock commit' >/dev/null 2>&1\n"
                )
            os.chmod(mock_agy, 0o755)

            res_agy = subprocess.run(
                ["bash", dispatch_script, agy_worktree, "Test agy runner"],
                capture_output=True,
                text=True,
                env=env,
                timeout=30,
                check=False,
            )
            self.assertEqual(res_agy.returncode, 0, res_agy.stdout + res_agy.stderr)
            with open(agy_log, "r", encoding="utf-8") as f:
                agy_models = f.read().splitlines()
            self.assertIn("gemini-4-hydrogen-low", agy_models)


if __name__ == "__main__":
    unittest.main()
