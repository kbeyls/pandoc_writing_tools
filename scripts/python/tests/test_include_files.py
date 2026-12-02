# SPDX-FileCopyrightText: 2026 Arm Limited and/or its affiliates <open-source-office@arm.com>
# SPDX-License-Identifier: MIT

import json
import os

import pytest

from include_helpers import include_runner, docker_pandoc_image  # noqa: F401


def directive(files, attributes=""):
    return f"```{{.include {attributes}}}\n{files}\n```\n"


def nodes(tree, kind):
    if isinstance(tree, dict):
        if tree.get("t") == kind:
            yield tree["c"]
        for value in tree.values():
            yield from nodes(value, kind)
    elif isinstance(tree, list):
        for value in tree:
            yield from nodes(value, kind)


def test_nested_order_repeated_files_and_dependency_report(include_runner):
    r = include_runner
    r.write("src/main.md", "# Root\n\n" + directive(" \n  // comment\n parts/one file.md \nparts/two.md\nparts/one file.md"))
    r.write("src/parts/one file.md", "One.\n\n" + directive("nested/child.md"))
    r.write("src/parts/nested/child.md", "Child.\n")
    r.write("src/parts/two.md", "Two.\n")
    tree = json.loads(r.pandoc("-M", "pwt-include-report=true").stdout)
    assert list(nodes(tree["blocks"], "Str")) == ["Root", "One.", "Child.", "Two.", "One.", "Child."]
    report = tree["meta"].pop("pwt-include-files")
    assert [p["c"].split("/src/")[1] for p in report["c"]] == [
        "main.md", "parts/one file.md", "parts/nested/child.md", "parts/two.md",
    ]
    assert not tree["meta"]
    assert not list(nodes(tree, "CodeBlock"))


@pytest.mark.parametrize("container", ["quote", "list", "div"])
def test_directives_inside_containers(include_runner, container):
    r = include_runner
    block = directive("part.md")
    if container == "quote":
        block = "\n".join("> " + line for line in block.splitlines())
    elif container == "list":
        block = "- item\n\n" + "\n".join("  " + line for line in block.splitlines())
    else:
        block = "::: wrapper\n\n" + block + "\n:::\n"
    r.write("src/main.md", block)
    r.write("src/part.md", "Included.\n")
    assert "Included." in r.pandoc().stdout


def test_literal_blocks_and_empty_directives(include_runner):
    r = include_runner
    r.write("src/main.md", "```text\nmissing.md\n```\n\n" + directive("\n // comment\n"))
    tree = json.loads(r.pandoc().stdout)
    assert [b[1] for b in nodes(tree, "CodeBlock")] == ["missing.md"]


def test_recursive_include_reports_chain(include_runner):
    r = include_runner
    r.write("src/main.md", directive("parts/a.md"))
    r.write("src/parts/a.md", directive("b.md"))
    r.write("src/parts/b.md", directive("../parts/./a.md"))
    result = r.pandoc(check=False)
    assert result.returncode != 0
    assert "recursive include" in result.stderr
    assert "src/main.md -> src/parts/a.md -> src/parts/b.md -> src/parts/a.md" in result.stderr


def test_missing_include_reports_chain(include_runner):
    r = include_runner
    r.write("src/main.md", directive("parts/a.md"))
    r.write("src/parts/a.md", directive("missing.md"))
    result = r.pandoc(check=False)
    assert result.returncode != 0
    assert "cannot read" in result.stderr
    assert "src/main.md -> src/parts/a.md -> src/parts/missing.md" in result.stderr


def test_include_depth_is_bounded_for_symlink_aliases(include_runner):
    r = include_runner
    r.write("src/main.md", directive("alias/main.md"))
    (r.content / "src/alias").symlink_to(".", target_is_directory=True)
    result = r.pandoc(check=False)
    assert result.returncode != 0
    # Some filesystems stop a symlink chain before our 64-level limit.
    assert "include chain: src/main.md" in result.stderr
    assert "maximum include depth" in result.stderr or "cannot read" in result.stderr


def test_include_depth_is_bounded(include_runner):
    r = include_runner
    r.write("src/main.md", directive("part0.md"))
    for i in range(65):
        r.write(f"src/part{i}.md", directive(f"part{i+1}.md"))
    result = r.pandoc(check=False)
    assert result.returncode != 0
    assert "maximum include depth (64) exceeded" in result.stderr
    assert "src/part64.md" in result.stderr


@pytest.mark.parametrize("shift, message", [("invalid", "expected an integer"), ("1.5", "expected an integer"), ("6", "invalid level 7"), ("-1", "invalid level 0")])
def test_invalid_shifts_fail(include_runner, shift, message):
    r = include_runner
    r.write("src/main.md", directive("part.md", f"shift-heading-level-by={shift}"))
    r.write("src/part.md", "# Heading\n")
    result = r.pandoc(check=False)
    assert result.returncode != 0
    assert message in result.stderr
    assert "src/main.md" in result.stderr


def test_automatic_shift_is_ordered_scoped_and_overridden(include_runner):
    r = include_runner
    r.write("src/main.md", "## Before\n\n" + directive("part.md") + "\n" + directive("part.md", "shift-heading-level-by=0") + "\n# After\n")
    r.write("src/part.md", "# Part\n\n" + directive("child.md"))
    r.write("src/child.md", "# Child\n")
    tree = json.loads(r.pandoc("-M", "include-auto=true").stdout)
    assert [h[0] for h in nodes(tree["blocks"], "Header")] == [2, 3, 4, 1, 2, 1]
    tree = json.loads(r.pandoc("-M", "include-auto=false").stdout)
    assert [h[0] for h in nodes(tree["blocks"], "Header")] == [2, 1, 1, 1, 1, 1]


def test_paths_rebase_once_and_preserve_external_targets(include_runner):
    r = include_runner
    r.write("src/main.md", "![Root](img/root)\n\n" + directive("parts/one.md"))
    r.write("src/parts/one.md", directive("nested/two.md"))
    r.write("src/parts/nested/two.md", "\n\n".join([
        "![Local](./photo.png)", "![Generated](../../img/chart)",
        "![Explicit](src/img/chart.svg)", "![Built](build/img/chart)",
        "![Web](https://example.com/image.png)", "![CDN](//example.com/image.png)",
        "[Local](../other.md?q=yes#anchor)", "[Mail](mailto:a@example.com)",
        "[FTP](ftp://example.com/file)", "[Anchor](#section)",
    ]))
    tree = json.loads(r.pandoc().stdout)
    assert [i[2][0] for i in nodes(tree, "Image")] == [
        "img/root", "src/parts/nested/photo.png", "build/img/chart",
        "build/img/chart.svg", "build/img/chart", "https://example.com/image.png",
        "//example.com/image.png",
    ]
    assert [i[2][0] for i in nodes(tree, "Link")] == [
        "src/parts/other.md?q=yes#anchor", "mailto:a@example.com", "ftp://example.com/file", "#section",
    ]


def test_reader_format_metadata_and_invalid_format(include_runner):
    r = include_runner
    r.write("src/main.md", "---\ntitle: Root\n---\n\n" + directive("part.md") + "\n" + directive("part.rst", "format=rst"))
    r.write("src/part.md", "---\ntitle: Discard\n---\n\n(@) Not an example list.\n")
    r.write("src/part.rst", "RST title\n=========\n")
    tree = json.loads(r.pandoc().stdout)
    assert list(nodes(tree["meta"], "Str")) == ["Root"]
    assert not list(nodes(tree, "OrderedList"))
    assert len(list(nodes(tree, "Header"))) == 1
    r.write("src/main.md", directive("part.md", "format=invalid-format"))
    result = r.pandoc(check=False)
    assert result.returncode != 0
    assert "cannot parse" in result.stderr and "src/part.md" in result.stderr


@pytest.mark.parametrize("stdin", [True, False])
def test_ambiguous_inputs_only_fail_when_includes_are_used(include_runner, stdin):
    r = include_runner
    r.write("src/main.md", "Plain text.\n")
    r.write("src/second.md", "Second.\n")
    kwargs = {"inputs": (), "input": "Plain text.\n"} if stdin else {"inputs": ("src/main.md", "src/second.md")}
    r.pandoc(**kwargs)
    if stdin:
        kwargs["input"] = directive("part.md")
    else:
        r.write("src/main.md", directive("part.md"))
    result = r.pandoc(**kwargs, check=False)
    assert result.returncode != 0
    assert "exactly one named input file" in result.stderr


def test_edit_links_keep_main_file_line_numbers(include_runner):
    r = include_runner
    r.write("src/main.md", "# Before\n\n" + directive("part.md", "shift-heading-level-by=1") + "\n# After\n")
    r.write("src/part.md", "# Fragment\n")
    tree = json.loads(r.pandoc(
        "-M", "pwt-include-mark-headers=true", "-M", "edit-source-file=src/main.md",
        "-M", "edit-url-base=https://example.com/edit/main.md",
        "--lua-filter", f"{r.tools}/theme/html/add_edit_to_headers.lua",
    ).stdout)
    assert [link[2][0] for link in nodes(tree, "Link")] == [
        "https://example.com/edit/main.md#L1", "https://example.com/edit/main.md#L7",
    ]
    assert "pwt-include" not in json.dumps(tree)


def test_shared_parser_uses_named_source_from_another_directory(include_runner):
    r = include_runner
    r.write("src/main.md", directive("parts/child.md"))
    r.write("src/parts/child.md", "A citation [@example].\n\n![Local](./local.png)\n")
    expected = json.loads(r.pandoc().stdout)
    result = r.run([
        "python3", "-c",
        "import json,sys; from pathlib import Path; sys.path.insert(0, sys.argv[1]); "
        "from markdown_includes import read_expanded_markdown; "
        "parsed=read_expanded_markdown(Path(sys.argv[2]), Path(sys.argv[3])); "
        "print(json.dumps({'doc':parsed.document, 'deps':list(map(str,parsed.dependencies))}))",
        f"{r.tools}/scripts/python", f"{r.content_path}/src/main.md", r.content_path,
    ], cwd=f"{r.content_path}/src/parts")
    parsed = json.loads(result.stdout)
    assert parsed["doc"] == expected
    assert [p.split("/src/")[1] for p in parsed["deps"]] == ["main.md", "parts/child.md"]


def test_unreadable_include_is_fatal(include_runner):
    if os.geteuid() == 0:
        pytest.skip("Root can read files regardless of their permission bits")
    r = include_runner
    # Docker Desktop's shared filesystem can allow reads despite mode 000.
    # Create this fixture on the reader's native filesystem instead.
    result = r.run([
        "python3", "-c", """
import subprocess
import sys
import tempfile
from pathlib import Path

with tempfile.TemporaryDirectory() as directory:
    root = Path(directory).resolve()
    (root / 'src').mkdir()
    (root / 'src/main.md').write_text(sys.argv[2])
    unreadable = root / 'src/unreadable.md'
    unreadable.write_text('Hidden.\\n')
    unreadable.chmod(0)
    try:
        result = subprocess.run([
            'pandoc', 'src/main.md', '--from', 'markdown-example_lists',
            '--lua-filter', sys.argv[1], '-M', f'pwt-content-root={root}',
            '-t', 'json',
        ], cwd=root)
    finally:
        unreadable.chmod(0o600)
    sys.exit(result.returncode)
""", f"{r.tools}/theme/include-files.lua", directive("unreadable.md"),
    ], check=False, cwd="/tmp", mount_content=False)
    assert result.returncode != 0
    assert "cannot read" in result.stderr, result.stderr
    assert "src/main.md -> src/unreadable.md" in result.stderr, result.stderr
