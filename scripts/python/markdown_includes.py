#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Arm Limited and/or its affiliates <open-source-office@arm.com>
# SPDX-License-Identifier: MIT

"""Use the rendering filter to expand Markdown and discover its input files."""

from __future__ import annotations

import json
import subprocess
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class ParsedMarkdown:
    document: dict
    dependencies: tuple[Path, ...]


def read_expanded_markdown(
    markdown_path: Path,
    content_root: Path,
    markdown_format: str = "markdown-example_lists",
) -> ParsedMarkdown:
    """Return the expanded AST and files read, or propagate Pandoc's error."""
    wrapper = Path(__file__).resolve().parents[2] / "theme/include-files.lua"
    result = subprocess.run(
        [
            "pandoc", str(markdown_path.absolute()), "--from", markdown_format,
            "--lua-filter", str(wrapper),
            "-M", f"pwt-content-root={content_root.resolve()}",
            "-M", f"pwt-include-format={markdown_format}",
            "-M", "pwt-include-report=true", "-t", "json",
        ],
        cwd=content_root,
        check=True,
        stdout=subprocess.PIPE,
        text=True,
    )
    document = json.loads(result.stdout)
    report = document["meta"].pop("pwt-include-files")
    dependencies = tuple(Path(item["c"]) for item in report["c"])
    return ParsedMarkdown(document, dependencies)
