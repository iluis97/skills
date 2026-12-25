import importlib.util
import json
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = REPO_ROOT / "skills/zh-CN/workflow/agent-team/scripts/generate_subagents.py"

spec = importlib.util.spec_from_file_location("generate_subagents", SCRIPT)
generate_subagents = importlib.util.module_from_spec(spec)
spec.loader.exec_module(generate_subagents)


def make_project() -> Path:
    return Path(tempfile.mkdtemp(prefix="agent-team-gen-"))


def _run(args: tuple[str, ...]) -> int:
    saved = sys.argv
    sys.argv = ["generate_subagents.py", *args]
    try:
        return generate_subagents.main()
    finally:
        sys.argv = saved


def generated_files(project: Path) -> set[str]:
    return {
        p.relative_to(project).as_posix()
        for p in project.glob("**/*")
        if p.is_file()
    }


class GenerateSubagentsTests(unittest.TestCase):
    def test_generates_both_hosts_and_default_roles(self) -> None:
        project = make_project()
        self.assertEqual(_run(["--project", str(project)]), 0)
        files = generated_files(project)
        for role in generate_subagents.ROLES:
            self.assertIn(f".codex/agents/{role}.toml", files)
            self.assertIn(f".claude/agents/{role}.md", files)
        self.assertIn(".agent-team/roles.json", files)
        claude_designer = (project / ".claude/agents/designer.md").read_text(encoding="utf-8")
        self.assertIn("model: opus", claude_designer)
        self.assertIn("effort: high", claude_designer)
        codex_builder = (project / ".codex/agents/builder.toml").read_text(encoding="utf-8")
        self.assertIn('model = "gpt-6-luna"', codex_builder)
        self.assertIn('model_reasoning_effort = "medium"', codex_builder)

    def test_second_run_is_idempotent(self) -> None:
        project = make_project()
        _run(["--project", str(project)])
        before = {p: p.read_text(encoding="utf-8") for p in project.glob("**/*") if p.is_file()}
        self.assertEqual(_run(["--project", str(project)]), 0)
        after = {p: p.read_text(encoding="utf-8") for p in project.glob("**/*") if p.is_file()}
        self.assertEqual({str(k): v for k, v in before.items()}, {str(k): v for k, v in after.items()})

    def test_conflicting_file_is_skipped_without_force(self) -> None:
        project = make_project()
        _run(["--project", str(project)])
        target = project / ".claude/agents/reviewer.md"
        target.write_text("---\nname: reviewer\n---\n手改内容\n", encoding="utf-8")
        self.assertEqual(_run(["--project", str(project)]), 1)
        self.assertIn("手改内容", target.read_text(encoding="utf-8"))
        self.assertEqual(_run(["--project", str(project), "--force"]), 0)
        self.assertNotIn("手改内容", target.read_text(encoding="utf-8"))

    def test_existing_roles_json_is_not_overwritten(self) -> None:
        project = make_project()
        roles_path = project / ".agent-team" / "roles.json"
        roles_path.parent.mkdir(parents=True)
        custom = {
            "version": 2,
            "model_aliases": {"inherit": {"codex": None, "claude": None}},
            "roles": {role: {"model": "inherit", "effort": "low"} for role in generate_subagents.ROLES},
        }
        roles_path.write_text(json.dumps(custom), encoding="utf-8")
        self.assertEqual(_run(["--project", str(project)]), 0)
        self.assertEqual(json.loads(roles_path.read_text(encoding="utf-8")), custom)
        codex_designer = (project / ".codex/agents/designer.toml").read_text(encoding="utf-8")
        self.assertIn('model_reasoning_effort = "low"', codex_designer)
        self.assertNotIn("model =", codex_designer)

    def test_missing_explicit_roles_file_fails(self) -> None:
        project = make_project()
        self.assertEqual(_run(["--project", str(project), "--roles", str(project / "nope.json")]), 2)

    def test_unknown_model_alias_is_reported(self) -> None:
        project = make_project()
        roles_path = project / ".agent-team" / "roles.json"
        roles_path.parent.mkdir(parents=True)
        broken = {
            "version": 2,
            "model_aliases": {"inherit": {"codex": None, "claude": None}},
            "roles": {role: {"model": "nope", "effort": None} for role in generate_subagents.ROLES},
        }
        roles_path.write_text(json.dumps(broken), encoding="utf-8")
        self.assertEqual(_run(["--project", str(project)]), 1)

    def test_dry_run_writes_nothing(self) -> None:
        project = make_project()
        self.assertEqual(_run(["--project", str(project), "--dry-run"]), 0)
        self.assertEqual(generated_files(project), set())


if __name__ == "__main__":
    unittest.main()
