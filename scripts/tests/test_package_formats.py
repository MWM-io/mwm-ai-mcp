import importlib.util
import json
import shutil
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]


def load_script(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


BUILDER = load_script("build-plugin-zip")
CLAUDE = load_script("check-claude-package")
EXPECTED_AUTH = {
    "type": "oauth",
    "authorizationServerBase": "https://prod.account.mwm-publishing-platform.mwmwebapis.com",
    "resource": "https://mcp.mwm.ai/mcp",
    "oidcEnabled": False,
    "authorizationUrl": "https://prod.account.mwm-publishing-platform.mwmwebapis.com/oauth/authorize",
    "tokenUrl": "https://prod.account.mwm-publishing-platform.mwmwebapis.com/oauth/token",
    "registrationUrl": "https://prod.account.mwm-publishing-platform.mwmwebapis.com/oauth/register",
    "client": {"mode": "dcr"},
    "defaultScopes": ["mcp:access"],
    "baseScopes": ["mcp:access", "offline_access"],
}


class ClaudeDirectoryTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="mwm-claude-fields-")
        self.addCleanup(self.temporary.cleanup)
        self.plugin = Path(self.temporary.name) / "plugin"
        shutil.copytree(ROOT / "plugins/mwm-ai", self.plugin)

    def test_unreferenced_codex_config_inside_claude_is_refused(self):
        CLAUDE.validate(self.plugin)
        shutil.copy(ROOT / "plugins/.mcp.codex.json", self.plugin)
        with self.assertRaisesRegex(ValueError, r"\.mcp\.codex\.json"):
            CLAUDE.validate(self.plugin)

    def test_inline_icon_path_in_readme_is_refused(self):
        path = self.plugin / "README.md"
        path.write_text(path.read_text() + "\n| `.claude-plugin/icon.png` | Icon |\n")
        with self.assertRaisesRegex(ValueError, "README.md.*icon"):
            CLAUDE.validate(self.plugin)

    def test_directory_checks_every_file_and_counts_only_text(self):
        for name in ("settings.json", "agents/helper.md", ".claude/rules/example.md",
                     "commands/helper.py", "package-lock.json", "nested/.mcp.json"):
            with self.subTest(name=name):
                path = self.plugin / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text("{}")
                with self.assertRaisesRegex(ValueError, "unexpected file"):
                    CLAUDE.validate(self.plugin)
                path.unlink()
        readme = self.plugin / "README.md"
        for data in (b"#!/bin/sh\n", b"a\0b", b"\xff"):
            with self.subTest(data=data):
                readme.write_bytes(data)
                with self.assertRaises(ValueError):
                    CLAUDE.validate(self.plugin)
        readme.write_bytes(b"x" * CLAUDE.DIRECTORY_TEXT_LIMIT)
        with self.assertRaisesRegex(ValueError, "500 KiB"):
            CLAUDE.validate(self.plugin)

    def test_claude_source_rejects_each_previously_shared_openai_field(self):
        path = self.plugin / ".mcp.json"
        original = json.loads(path.read_text())
        for key, value in (("http_headers", {}), ("tool_timeout_sec", 900), ("extensions", {})):
            with self.subTest(key=key):
                config = json.loads(json.dumps(original))
                config["mcpServers"]["mwm-ai"][key] = value
                path.write_text(json.dumps(config))
                with self.assertRaisesRegex(ValueError, key):
                    CLAUDE.validate(self.plugin)

    def test_unknown_oauth_field_is_refused(self):
        path = self.plugin / ".mcp.json"
        config = json.loads(path.read_text())
        config["mcpServers"]["mwm-ai"]["oauth"] = {"clientSecret": "not-a-credential"}
        path.write_text(json.dumps(config))
        with self.assertRaisesRegex(ValueError, "clientSecret"):
            CLAUDE.validate(self.plugin)

    def test_non_runtime_manifest_metadata_is_refused(self):
        path = self.plugin / ".claude-plugin/plugin.json"
        manifest = json.loads(path.read_text())
        manifest["privacyPolicyUrl"] = "https://example.invalid/privacy"
        path.write_text(json.dumps(manifest))
        with self.assertRaisesRegex(ValueError, "privacyPolicyUrl"):
            CLAUDE.validate(self.plugin)

    def test_package_json_requires_plain_object_and_allowed_fields(self):
        path = self.plugin / "package.json"
        for invalid in ([], "package text", {"name": "mwm-ai", "scripts": {}}, {"engines": {"node": {"version": "20"}}}):
            with self.subTest(value=invalid):
                path.write_text(json.dumps(invalid))
                with self.assertRaises(ValueError):
                    CLAUDE.validate(self.plugin)
        path.write_text(json.dumps({"name": "mwm-ai", "license": "MIT", "engines": {"node": ">=20"}}))
        CLAUDE.validate(self.plugin)

    def test_explicit_mcp_reference_cannot_reach_the_parent_codex_config(self):
        path = self.plugin / ".claude-plugin/plugin.json"
        manifest = json.loads(path.read_text())
        manifest["mcpServers"] = "./../.mcp.codex.json"
        path.write_text(json.dumps(manifest))
        with self.assertRaisesRegex(ValueError, "inside the package"):
            CLAUDE.validate(self.plugin)


class DistributionFormatTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.manifest = BUILDER.validate()

    def test_marketplaces_share_skills_and_isolate_codex_configuration(self):
        codex = json.loads((ROOT / ".agents/plugins/marketplace.json").read_text())["plugins"][0]
        claude = json.loads((ROOT / ".claude-plugin/marketplace.json").read_text())["plugins"][0]
        codex_root = ROOT / codex["source"]["path"]
        claude_root = ROOT / claude["source"]
        self.assertEqual(claude_root, ROOT / "plugins/mwm-ai")
        self.assertEqual(codex["name"], claude["name"])
        self.assertEqual(claude["name"], "mwm-ai")
        native = json.loads((codex_root / ".codex-plugin/plugin.json").read_text())
        self.assertEqual(codex_root / native["skills"], claude_root / "skills")
        setup = native["extensions"]["com.openai"]["onboardingSkill"]
        self.assertEqual(codex_root / setup, claude_root / "skills/setup/SKILL.md")
        self.assertFalse((codex_root / native["mcpServers"]).resolve().is_relative_to(claude_root))
        server = json.loads((codex_root / native["mcpServers"]).read_text())["mcpServers"]["mwm-ai"]
        self.assertEqual(server["extensions"]["com.openai"]["auth"], EXPECTED_AUTH)

    def test_claude_zip_matches_the_validated_github_folder(self):
        payload = BUILDER.package_payload(self.manifest, "claude")
        source = ROOT / "plugins/mwm-ai"
        self.assertEqual(payload, {p.relative_to(source).as_posix(): p.read_bytes()
                                   for p in source.rglob("*") if p.is_file()})
        self.assertNotIn(".mcp.codex.json", payload)
        self.assertNotIn("mcp.json", payload)
        self.assertFalse(any(path.startswith(".codex-plugin/") for path in payload))
        CLAUDE.validate_mcp(json.loads(payload[".mcp.json"]), "Claude ZIP")

    def test_desktop_zip_resolves_codex_config_with_auth_timeout_and_header(self):
        payload = BUILDER.package_payload(self.manifest, "desktop")
        codex = json.loads(payload[".codex-plugin/plugin.json"])
        server = json.loads(payload[codex["mcpServers"].removeprefix("./")])["mcpServers"]["mwm-ai"]
        self.assertEqual(server["extensions"]["com.openai"]["auth"], EXPECTED_AUTH)
        self.assertEqual(server["tool_timeout_sec"], 900)
        self.assertEqual(server["http_headers"], {"X-MWM-Plugin-Version": self.manifest["version"]})
        self.assertIn("interface", codex)
        self.assertEqual(codex["skills"], "./skills/")
        self.assertEqual(codex["extensions"]["com.openai"]["onboardingSkill"], "./skills/setup/SKILL.md")
        self.assertIn(codex["interface"]["logo"].removeprefix("./"), payload)

    def test_submission_zip_preserves_portable_oauth_and_openai_metadata(self):
        payload = BUILDER.package_payload(self.manifest, "submission")
        manifest = json.loads(payload["plugin.json"])
        self.assertEqual(manifest["keywords"], self.manifest["keywords"])
        self.assertLessEqual(len(manifest["keywords"]), 25)
        config = json.loads(payload["mcp.json"])
        server = config["mcpServers"]["mwm-ai"]
        self.assertEqual(server["type"], "streamable-http")
        self.assertEqual(server["url"], "https://mcp.mwm.ai/mcp")
        self.assertEqual(server["extensions"]["com.openai"]["auth"], EXPECTED_AUTH)
        self.assertEqual(config["$schema"], "https://agent-plugins.org/schemas/1.0.0/mcp.schema.json")
        self.assertEqual(manifest["extensions"]["com.openai"]["interface"], self.manifest["interface"])
        self.assertEqual(manifest["extensions"]["com.openai"]["review"], self.manifest["extensions"]["com.openai"]["review"])
        setup = manifest["extensions"]["com.openai"]["onboardingSkill"].removeprefix("./")
        self.assertIn(setup, payload)
        self.assertNotIn(".mcp.json", payload)
        self.assertNotIn(".mcp.codex.json", payload)
        self.assertFalse(any(path.startswith((".codex-plugin/", ".claude-plugin/")) for path in payload))


if __name__ == "__main__":
    unittest.main()
