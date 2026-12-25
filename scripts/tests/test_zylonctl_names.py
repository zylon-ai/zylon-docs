"""The 2.0 pages only name what zylonctl has: commands, places in its console, buttons, pages and pictures."""
import contextlib
import importlib.util
import io
import json
from pathlib import Path
import tempfile
import unittest

spec = importlib.util.spec_from_file_location(
    "check_zylonctl", Path(__file__).resolve().parents[1] / "check-zylonctl.py"
)
check_zylonctl = importlib.util.module_from_spec(spec)
spec.loader.exec_module(check_zylonctl)


def command(name, options=(), arguments=(), runs=True, **rest):
    return {"command": name, "options": list(options), "arguments": list(arguments), "runs": runs, **rest}


DATA = {
    "commands": [
        command("", ["-V, --version", "--output <format>"], runs=False),
        command("status", ["--instance <name>", "--last"], ["[checks...]"]),
        command("backup", runs=False),
        command("backup create", ["--instance <name>", "--full"]),
        command("backup restore", ["--instance <name>"], ["<backup>"]),
        command("serve", ["--bind <host:port>"]),
        command("serve install", ["-y, --yes"]),
        command("services", runs=False, aliases=["addons"]),
        command("services list"),
        command("account", runs=False),
        command("account reset-password", arguments=["<email>"]),
        command("complete", hidden=True, arguments=["[words...]"]),
    ],
    "pages": [
        {"page": "backups", "path": ["Maintenance", "Backups"]},
        {"page": "workspace", "path": ["Configuration", "Workspace & tools"]},
        {"page": "outbound", "path": ["Network", "Outbound access"]},
        {"page": "outbound", "path": ["Network", "Outbound access", "Connections"]},
        {"page": "cas", "path": ["Network", "Outbound access", "Trusted CAs"]},
    ],
    "settings": [
        {"key": "assistant_name", "title": "Assistant name", "card": "Branding", "page": "workspace"},
        {"key": "network_policy.enabled", "title": "Limit connections", "card": "Limits", "page": "outbound"},
    ],
    "links": ["operations/backup"],
    "labels": ["Back up now", "Schedule", "Install {name}"],
}
ZYLONCTL = check_zylonctl.Zylonctl(DATA)


def problems(text):
    return check_zylonctl.problems_in(text, ZYLONCTL)


def terminal(line):
    return problems(f"```bash\n{line}\n```")


class CommandTests(unittest.TestCase):
    def test_commands_that_exist_pass(self):
        for line in (
            "zylonctl", "zylonctl --version", "zylonctl backup", "zylonctl backup create --full --instance acme",
            "$ zylonctl status license disk --last", "sudo zylonctl backup restore acme-2026-01-31", "zylonctl addons list",
            "zylonctl --output json status --instance acme", "zylonctl --output=json status | jq .state",
            "zylonctl serve install --bind 0.0.0.0:7777", "zylonctl complete backup cr", "zylonctl COMMAND --anything", "zylonctl 2.0",
            "zylonctl backup create --full  # stops Zylon, --quietly", "ZYLONCTL_HOME=/srv zylonctl status > status.txt",
            "sudo mv zylonctl /usr/local/bin/", "zylonctl backup create && zylonctl status", "It's zylonctl anyway",
        ):
            with self.subTest(line=line):
                self.assertEqual(terminal(line), [])

    def test_what_a_command_line_gets_wrong_comes_with_the_nearest_that_exists(self):
        for line, message in (
            ("zylonctl backups", 'zylonctl has no command "backups". Nearest: zylonctl backup'),
            ("zylonctl backup make", 'zylonctl backup has no command "make". Nearest: zylonctl backup create'),
            ("zylonctl reset-password", 'zylonctl has no command "reset-password". Nearest: zylonctl account reset-password'),
            ("zylonctl backup create --fill", "zylonctl backup create has no option --fill. Nearest: --full"),
            ("zylonctl backup --full", "zylonctl backup has no option --full"),
            ("zylonctl backup create acme", '"acme" is one argument too many. It is: zylonctl backup create'),
            ("curl https://acme.example | sh; true && zylonctl stats", 'zylonctl has no command "stats". Nearest: zylonctl status'),
            ("""echo 'eval "$(zylonctl completion bash)"' >> ~/.bashrc""", 'zylonctl has no command "completion"'),
        ):
            with self.subTest(line=line):
                self.assertEqual(len(terminal(line)), 1)
                self.assertIn(message, terminal(line)[0][1])

    def test_commands_are_read_in_code_spans_and_terminal_blocks_only(self):
        page = "\n".join([
            "zylonctl keeps a copy. Run `zylonctl stats` or `zylonctl.service`.",
            "```bash",
            "zylonctl backup create \\",
            "  --fill",
            "```",
            "```text",
            "zylonctl works",
            "```",
            "`zylonctl backups`",
        ])
        self.assertEqual([line for line, _ in problems(page)], [1, 4, 9])


class ConsoleTests(unittest.TestCase):
    def test_places_that_exist_pass(self):
        for place in (
            "Maintenance › Backups", "Network › Outbound access › Trusted CAs", "Network › Outbound access › Connections › Limit connections",
            "Configuration › Workspace &amp; tools › Assistant name", "Configuration › Workspace & tools › Branding › Assistant name.",
            "Maintenance › Backups › Schedule", "Maintenance › Backups › Install acme",
        ):
            with self.subTest(place=place):
                self.assertEqual(problems(f"Open **{place}**"), [])

    def test_a_wrong_place_comes_with_the_nearest_that_exists(self):
        for place, message in (
            ("Network › Trusted CAs", 'the console has no "Network › Trusted CAs". Nearest: Network › Outbound access › Trusted CAs'),
            ("Maintenance › Backup", "Nearest: Maintenance › Backups"),
            ("Maintenance › Backups › Assistant name", 'Maintenance › Backups has no "Assistant name". Nearest: Configuration › Workspace & tools › Assistant name'),
        ):
            with self.subTest(place=place):
                self.assertIn(message, problems(f"Open **{place}**")[0][1])

    def test_screens_of_keycloak_and_the_backoffice_are_not_the_consoles(self):
        self.assertEqual(problems("Open **Realm settings › Email**, then **Connector Manager › Connector setup**."), [])

    def test_bold_in_a_console_tab_is_what_the_screen_says(self):
        page = '<Tabs>\n<Tab title="{}">\nPress **Back up now**, then **Install cert-manager** or **Backup now**.\n</Tab>\n<Tab title="Command line">\n**Before** you start\n</Tab>\n</Tabs>\n**Never** mind'
        for title in ("Console", "Consola"):
            with self.subTest(title=title):
                self.assertEqual(problems(page.format(title)), [(3, 'nothing in the console says "Backup now". Nearest: Back up now')])
        # The applications of other people have their own menus.
        self.assertEqual(problems("**Backoffice > Users**"), [])


class DocumentationTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.write("scripts/zylonctl.json", json.dumps(DATA))
        self.write("docs.json", json.dumps({"redirects": []}))
        for language in ("en", "es"):
            self.write(f"{language}/v2.0/operator-manual/operations/backup.mdx", "Run `zylonctl backup create`.")

    def write(self, path, text):
        (self.root / path).parent.mkdir(parents=True, exist_ok=True)
        (self.root / path).write_text(text)

    def check(self, *arguments):
        with contextlib.redirect_stdout(io.StringIO()) as printed:
            code = check_zylonctl.main(arguments, self.root)
        return code, printed.getvalue().splitlines()

    def test_a_manual_that_names_what_exists_passes(self):
        self.assertEqual(self.check(), (0, ["OK: the 2.0 pages only name what zylonctl has."]))

    def test_the_old_tool_is_only_for_the_pages_about_leaving_it(self):
        text = "Run `sudo zylon-cli sync`, `sudo zylon status` or edit /etc/zylon/zylon-conf.yaml.\nThe Zylon CLI\n`sudo zylonctl status`\n[Bring it](/en/v2.0/operator-manual/from-zylon-cli)"
        self.write("en/v2.0/operator-manual/from-zylon-cli.mdx", text)
        self.write("en/v2.0/changelog/overview.mdx", text)
        self.write("snippets/v2.0/en/config.mdx", text)
        code, printed = self.check()
        self.assertEqual(code, 1)
        self.assertEqual([line.split(": ")[0] for line in printed[:-2]], ["snippets/v2.0/en/config.mdx:1", "snippets/v2.0/en/config.mdx:2"])

    def test_a_page_that_nobody_wrote_is_a_problem(self):
        self.write("es/v2.0/operator-manual/operations/health.mdx", "---\ntitle: \"Salud\"\n---\n\n{/* to-write */}\n")
        self.assertEqual(self.check()[1][0], "es/v2.0/operator-manual/operations/health.mdx:1: nobody has written this page yet")

    def test_the_pages_that_zylonctl_opens_exist_in_both_languages_or_redirect(self):
        (self.root / "es/v2.0/operator-manual/operations/backup.mdx").unlink()
        self.assertIn("zylonctl links to operations/backup, which the Spanish manual doesn't have", self.check()[1][0])
        self.write("docs.json", json.dumps({"redirects": [{"source": "/es/v2.0/operator-manual/operations/backup", "destination": "/es/v2.0/operator-manual/overview"}]}))
        self.assertEqual(self.check()[0], 0)

    def test_every_picture_of_the_console_is_there_and_shown(self):
        picture = "images/v2.0/console/acme-prod--backups.png"
        self.write("en/v2.0/operator-manual/overview.mdx", f"Backups:\n\n![Backups](/{picture})")
        self.assertIn(f"en/v2.0/operator-manual/overview.mdx:3: there is no {picture}. Take it from zylon-ctl", self.check()[1][0])
        self.write(picture, "")
        self.assertEqual(self.check()[0], 0)
        self.write("en/v2.0/operator-manual/overview.mdx", "")
        self.assertEqual(self.check()[1][0], f"{picture}:1: no page shows this picture. Remove it")

    def test_the_summary_counts_and_a_word_chooses_files(self):
        self.write("en/v2.0/operator-manual/overview.mdx", "`zylonctl stats` `zylonctl backup make`")
        self.write("en/v2.0/operator-manual/operations/health.mdx", "`zylonctl stats`")
        self.assertEqual(self.check("--summary"), (1, [
            "    2  en/v2.0/operator-manual/overview.mdx", "    1  en/v2.0/operator-manual/operations/health.mdx", "", "3 problems in 2 files",
        ]))
        self.assertEqual(self.check("health", "--summary")[1], ["    1  en/v2.0/operator-manual/operations/health.mdx", "", "1 problems in 1 files"])
        self.assertEqual(self.check("backup")[0], 0)


if __name__ == "__main__":
    unittest.main()
