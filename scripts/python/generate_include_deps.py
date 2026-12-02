#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Arm Limited and/or its affiliates <open-source-office@arm.com>
# SPDX-License-Identifier: MIT

"""Generate transitive Markdown include prerequisites for Make."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from collections.abc import Sequence

from generate_bib_deps import write_if_changed
from generate_image_deps import OUTPUT_PROFILES, make_variable_path, render_makefile
from markdown_includes import read_expanded_markdown


def document_paths(content_root: Path) -> list[Path]:
    return sorted(p for p in (content_root / "src").glob("*.md") if p.name != "AGENTS.md")


def collect_include_dependencies(content_root: Path) -> dict[Path, tuple[Path, ...]]:
    return {
        document: read_expanded_markdown(document, content_root).dependencies
        for document in document_paths(content_root)
    }


def render_dependencies(
    documents: dict[Path, tuple[Path, ...]], content_root: Path,
) -> str:
    build_dir = content_root / "build"

    def variable(filename: Path) -> str:
        return make_variable_path(filename, content_root, build_dir)

    rules: dict[str, set[str]] = {}
    all_fragments: set[str] = set()
    for document, files in documents.items():
        fragments = {variable(p) for p in files if p != document.absolute()}
        all_fragments.update(fragments)
        for profile in OUTPUT_PROFILES.values():
            if profile.suffix != ".native":
                rules[variable(build_dir / (document.stem + profile.suffix))] = fragments
        rules[variable(build_dir / "bib-deps" / (document.stem + ".refs.checked"))] = fragments
    rules["$(INCLUDE_DEPS_CHECKED)"] = all_fragments
    rules["$(IMAGE_DEPS_MK)"] = all_fragments
    rendered = render_makefile(rules).replace("generate_image_deps.py", "generate_include_deps.py")
    # A removed include may no longer be referenced. Let the scanner decide,
    # instead of Make failing before it can refresh the old graph.
    return rendered + "\n".join(f"{p}:" for p in sorted(all_fragments)) + "\n"


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--content-root", required=True, type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--inventory-only", action="store_true")
    args = parser.parse_args(argv)
    root = args.content_root.resolve()
    if args.inventory_only:
        names = [p.relative_to(root).as_posix() for p in document_paths(root)]
        changed = write_if_changed(
            root / "build/include-deps/documents.json", json.dumps(names, indent=2) + "\n",
        )
        if changed:
            # GNU Make 3.81 compares whole-second mtimes. An inventory change
            # in the same second as the last scan must still invalidate it.
            (root / "build/.include-deps.checked").unlink(missing_ok=True)
            (root / "build/.image-deps.mk").unlink(missing_ok=True)
    else:
        if args.output is None:
            parser.error("--output is required unless --inventory-only is used")
        write_if_changed(args.output, render_dependencies(collect_include_dependencies(root), root))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
