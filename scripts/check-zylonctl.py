#!/usr/bin/env python3
"""Check that the 2.0 pages only name what zylonctl has.

    python3 scripts/check-zylonctl.py               every problem: file, line, what doesn't exist, the nearest that does
    python3 scripts/check-zylonctl.py backup        only in the files with "backup" in their path
    python3 scripts/check-zylonctl.py --summary     how many problems each file has

What there is comes from scripts/zylonctl.json, which zylonctl writes (`bun run manual PATH` in zylon-ctl).
It reads in a page:

- commands, in backticks or in a terminal block: `zylonctl backup create --full`;
- places in the console, in bold with ›: **Configuration › Workspace & tools › Assistant name**. Keycloak's and the Backoffice's screens are let through;
- what the screen says, in bold inside <Tab title="Console"> (Spanish: "Consola"): **Save changes**;
- pictures of the console: /images/v2.0/console/acme-prod--backups.png.
"""
import argparse
import difflib
import html
import json
import re
import shlex
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SLUG = "v2.0"
LANGUAGES = {"en": "English", "es": "Spanish"}

# zylon-cli, its command and its settings file. Only these pages may name them: the one about leaving it, what
# happened in older releases, and the reference, which zylonctl writes.
OLD_TOOL = re.compile(r"zylon[- ]cli|sudo zylon(?!ctl)|zylon-conf\.yaml", re.IGNORECASE)
ABOUT_OLD_TOOL = ("operator-manual/from-zylon-cli", "operator-manual/cli/reference", "changelog/")
TO_WRITE = "{/* to-write */}"

FENCE = re.compile(r"^\s*(`{3,}|~{3,})\s*([\w-]*)")
TERMINAL = {"", "bash", "sh", "shell", "zsh", "console", "powershell"}
CONSOLE_TAB = re.compile(r"""<Tab\b[^>]*title=["'](?:Console|Consola)["']""")
CODE = re.compile(r"`([^`]+)`")
BOLD = re.compile(r"\*\*([^*]+)\*\*")
SEPARATOR = " › "
# Screens of Keycloak and of Zylon's Backoffice, which the manual writes in the same way: **Realm settings › Email**.
# zylonctl can't say whether they exist, so only the first word of the place is recognized.
OTHER_SCREENS = {
    "Realm settings", "Identity providers", "User federation", "Action",  # Keycloak
    "Connector Manager", "Gestor de Conectores",  # Backoffice
}
PICTURES = f"images/{SLUG}/console"
PICTURE = re.compile(rf"/{PICTURES}/([\w-]+\.png)")


class Zylonctl:
    """What zylonctl has, from the file that it writes."""

    def __init__(self, data):
        self.commands = {command["command"]: command for command in data["commands"]}
        # An alias reaches the same command.
        for command in data["commands"]:
            group = command["command"].rpartition(" ")[0]
            for alias in command.get("aliases", ()):
                self.commands[f"{group} {alias}".strip()] = command
        self.listed = [command["command"] for command in data["commands"] if command["command"] and not command.get("hidden")]

        self.pages = {SEPARATOR.join(item["path"]) for item in data["pages"]}
        self.places = set(self.pages)
        for setting in data["settings"]:
            for item in data["pages"]:
                if item["page"] == setting["page"]:
                    page = SEPARATOR.join(item["path"])
                    self.places.update((page + SEPARATOR + setting["card"], page + SEPARATOR + setting["title"]))

        self.labels = {label for label in data["labels"] if "{" not in label}
        # "Install {name}" is on the screen as "Install cert-manager".
        self.patterns = [re.compile(re.sub(r"\\\{.*?\\\}", ".+", re.escape(label))) for label in data["labels"] if "{" in label]
        self.titles = {name for item in data["pages"] for name in item["path"]}
        self.titles.update(setting[field] for setting in data["settings"] for field in ("card", "title"))
        self.links = data["links"]

    def has_label(self, name):
        """Whether a button, a heading or a label says it, on any page."""
        return name in self.labels or any(pattern.fullmatch(name) for pattern in self.patterns)

    def options(self, command):
        """The options that a command takes, and whether each one needs a value: its own and those of its groups."""
        found = {"-h": False, "--help": False}
        words = command.split()
        for length in range(len(words) + 1):
            for flags in self.commands[" ".join(words[:length])]["options"]:
                for name in re.findall(r"(?<!\S)--?[\w-]+", flags):
                    found[name] = "<" in flags or "[" in flags
        return found


def nearest(name, names):
    """The one of `names` that looks most like `name`."""
    return difflib.get_close_matches(name, sorted(names), n=1, cutoff=0)[0]


def nearest_command(group, word, zylonctl):
    """What `zylonctl GROUP WORD` may have meant: that word in another group, or another command of this one."""
    same_word = [name for name in zylonctl.listed if name.split()[-1] == word]
    same_group = [name for name in zylonctl.listed if group and name.startswith(f"{group} ")]
    return nearest(f"{group} {word}".strip(), same_word or same_group or zylonctl.listed)


def command_problem(words, zylonctl):
    """What zylonctl doesn't have of the command that `words`, which come after `zylonctl`, make."""
    command = ""
    arguments = 0
    value_next = False
    for word in words:
        if value_next:
            value_next = False
            continue
        if word == "--":  # What comes after it is for another program.
            return None
        if word.startswith("-"):
            name, equals, _ = word.partition("=")
            options = zylonctl.options(command)
            if name not in options:
                return f"{shown(command)} has no option {name}. Nearest: {nearest(name, options)}"
            value_next = options[name] and not equals
            continue
        longer = f"{command} {word}".strip()
        if longer in zylonctl.commands and not arguments:
            command = zylonctl.commands[longer]["command"]
            continue
        is_group = any(name.startswith(f"{command} ".lstrip()) for name in zylonctl.commands if name)
        if is_group:
            # Anything but a word is a placeholder, such as COMMAND, or a version: "zylonctl 2.0".
            if not re.fullmatch(r"[a-z][a-z-]*", word):
                return None
            return f'{shown(command)} has no command "{word}". Nearest: zylonctl {nearest_command(command, word, zylonctl)}'
        arguments += 1
        takes = zylonctl.commands[command]["arguments"]
        if arguments > len(takes) and not any("..." in argument for argument in takes):
            usage = " ".join([shown(command), *takes])
            return f'"{word}" is one argument too many. It is: {usage}'
    return None


def shown(command):
    return f"zylonctl {command}".strip()


OPERATORS = {"|", "||", "&", "&&", ";", ">", ">>", "2>", "<", "\\"}


def commands_in(line):
    """The words after each `zylonctl` that a line of the terminal runs."""
    # echo "$(zylonctl …)" runs one too.
    found = [words for inner in re.findall(r"\$\(([^()]*)\)", line) for words in commands_in(inner)]
    try:
        words = shlex.split(line, comments=True)
    except ValueError:  # An apostrophe that isn't a quote.
        words = line.split()
    current = None
    starts = True
    for word in words:
        if word in OPERATORS:
            current, starts = None, True
        elif current is not None:
            current.append(word)
        elif starts and re.fullmatch(r"(?:.*[/\\])?zylonctl(?:\.exe)?", word):
            current = []
            found.append(current)
        elif word not in ("$", "sudo") and not re.match(r"\w+=", word):
            starts = False  # Another program, which can take zylonctl as an argument.
    return found


def place_problem(place, zylonctl):
    """What the console doesn't have of "Group › Page › Setting"."""
    if place in zylonctl.places:
        return None
    parts = place.split(SEPARATOR)
    if parts[0] in OTHER_SCREENS:
        return None
    same_name = [other for other in zylonctl.places if other.endswith(SEPARATOR + parts[-1])]
    closest = nearest(place, same_name or zylonctl.places)
    for length in range(len(parts), 0, -1):
        page = SEPARATOR.join(parts[:length])
        if page in zylonctl.pages:
            # After the page come a card, a setting or a button.
            missing = [part for part in parts[length:] if page + SEPARATOR + part not in zylonctl.places and not zylonctl.has_label(part)]
            return f'{page} has no "{missing[0]}". Nearest: {closest}' if missing else None
    return f'the console has no "{place}". Nearest: {closest}'


def bold_problem(text, in_console_tab, zylonctl):
    name = " ".join(html.unescape(text).replace("’", "'").split()).rstrip(".,:")
    if "›" in name:
        return place_problem(SEPARATOR.join(part.strip() for part in name.split("›")), zylonctl)
    if in_console_tab and name not in zylonctl.titles and not zylonctl.has_label(name):
        return f'nothing in the console says "{name}". Nearest: {nearest(name, zylonctl.titles | zylonctl.labels)}'
    return None


def lines_of(text):
    """The lines of a page as (number, where, line), where that is "terminal", "console" (a Console tab) or "text".

    Other code blocks are left out, and a command that goes on in the next lines comes as one.
    """
    where = "text"
    fence = None
    in_terminal = False
    command = ""
    for number, line in enumerate(text.splitlines(), 1):
        mark = FENCE.match(line)
        if fence is None and mark:
            fence, in_terminal = mark[1], mark[2] in TERMINAL
        elif fence is None:
            if CONSOLE_TAB.search(line):
                where = "console"
            yield number, where, line
            if "</Tab>" in line:
                where = "text"
        elif mark and not mark[2] and mark[1].startswith(fence):
            fence = None
        elif in_terminal and line.endswith("\\"):
            command += line[:-1] + " "
        elif in_terminal:
            yield number, "terminal", command + line
            command = ""


def problems_in(text, zylonctl):
    """The problems of a page's text, as (line, what's wrong)."""
    found = []
    for number, where, line in lines_of(text):
        code = [line] if where == "terminal" else CODE.findall(line)
        problems = [command_problem(words, zylonctl) for written in code for words in commands_in(written)]
        if where != "terminal":
            problems += [bold_problem(name, where == "console", zylonctl) for name in BOLD.findall(CODE.sub("", line))]
        found += [(number, problem) for problem in problems if problem]
    return found


def old_tool_problems(text):
    found = []
    for number, line in enumerate(text.splitlines(), 1):
        name = OLD_TOOL.search(line.replace("/operator-manual/from-zylon-cli", ""))  # A link to that page is fine.
        if name:
            found.append((number, f'"{name[0]}" belongs to the old tool. Say how zylonctl does it, or link to from-zylon-cli'))
    return found


def link_problems(zylonctl, root):
    """The pages that zylonctl opens from its console and commands, in both languages."""
    redirects = {entry["source"] for entry in json.loads((root / "docs.json").read_text())["redirects"]}
    found = []
    for link in zylonctl.links:
        for language, name in LANGUAGES.items():
            page = f"{language}/{SLUG}/operator-manual/{link}"
            if not (root / f"{page}.mdx").is_file() and f"/{page}" not in redirects:
                found.append((1, f"zylonctl links to {link}, which the {name} manual doesn't have. Write it, or redirect it in docs.json"))
    return found


def picture_problems(root, shown):
    """The pictures of the console that nobody took, and the ones that no page shows. `shown` has where each one is."""
    folder = root / PICTURES
    found = [
        (*place, f"there is no {PICTURES}/{name}. Take it from zylon-ctl: bun run manual:pictures PATH --new")
        for name, places in shown.items() if not (folder / name).is_file() for place in places
    ]
    return found + [
        (f"{PICTURES}/{path.name}", 1, "no page shows this picture. Remove it")
        for path in sorted(folder.glob("*.png")) if path.name not in shown
    ]


def check(root=ROOT):
    """Every problem as (file, line, what's wrong)."""
    zylonctl = Zylonctl(json.loads((root / "scripts/zylonctl.json").read_text()))
    found = [("scripts/zylonctl.json", *problem) for problem in link_problems(zylonctl, root)]
    pictures = {}
    for folder in (*(f"{language}/{SLUG}" for language in LANGUAGES), f"snippets/{SLUG}"):
        for path in sorted((root / folder).rglob("*.mdx")):
            text = path.read_text()
            file = path.relative_to(root).as_posix()
            problems = [(1, "nobody has written this page yet")] if TO_WRITE in text else []
            problems += problems_in(text, zylonctl)
            if not path.relative_to(root / folder).as_posix().startswith(ABOUT_OLD_TOOL):
                problems += old_tool_problems(text)
            found += [(file, *problem) for problem in problems]
            for number, line in enumerate(text.splitlines(), 1):
                for name in PICTURE.findall(line):
                    pictures.setdefault(name, []).append((file, number))
    return sorted(found + picture_problems(root, pictures))


def main(arguments=None, root=ROOT):
    parser = argparse.ArgumentParser(description="Check that the 2.0 pages only name what zylonctl has.")
    parser.add_argument("part", nargs="?", default="", help="only the files with this in their path, such as operations/backup")
    parser.add_argument("--summary", action="store_true", help="how many problems each file has, instead of each problem")
    options = parser.parse_args(arguments)

    found = [problem for problem in check(root) if options.part in problem[0]]
    if not found:
        print("OK: the 2.0 pages only name what zylonctl has.")
        return 0
    files = Counter(file for file, _, _ in found)
    if options.summary:
        lines = [f"{count:5}  {file}" for file, count in files.most_common()]
    else:
        lines = [f"{file}:{line}: {problem}" for file, line, problem in found]
    print("\n".join(lines))
    print(f"\n{len(found)} problems in {len(files)} files")
    return 1


if __name__ == "__main__":
    sys.exit(main())
