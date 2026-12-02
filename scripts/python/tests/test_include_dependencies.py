# SPDX-FileCopyrightText: 2026 Arm Limited and/or its affiliates <open-source-office@arm.com>
# SPDX-License-Identifier: MIT

import json
import time
from dataclasses import replace

import pytest

from include_helpers import include_runner, docker_pandoc_image  # noqa: F401
from test_include_files import directive


def prepare(r):
    r.write("Makefile", f"CONTENT_ROOT := $(CURDIR)\ninclude {r.tools}/Makefile\n")
    r.write(".gitignore", "build/\n")
    for name in ("a", "b"):
        r.write(f"src/{name}.md", f"---\ntitle: {name}\ncontact-email: docs@example.com\nbibliography: src/refs.bib\n---\n\n# {name}\n\n" + directive(f"parts/{name}.md\nparts/shared.md"))
        r.write(f"src/parts/{name}.md", f"Private {name}.\n")
    r.write("src/parts/shared.md", "Shared text.\n")
    r.write("src/refs.bib", "@article{alpha,title={Alpha},author={Alice Author},year={2020}}\n@article{unused,title={Unused},author={Bob Author},year={2021}}\n")
    for args in (["git", "init"], ["git", "add", "."],
                 ["git", "-c", "user.name=Test User", "-c", "user.email=test@example.com", "commit", "--no-gpg-sign", "-m", "init"]):
        r.run(args, cwd=r.content_path)


def make(r, *targets, check=True):
    return r.run(["make", "PYTHON_RUNNER=python3", *targets], cwd=r.content_path, check=check)


def output_times(r):
    return {p.name: p.stat().st_mtime_ns for p in (r.content / "build").glob("*.html")}


def assert_no_work(result):
    for command in ("pandoc ", "generate_image_deps.py", "generate_bib_deps.py", "generate_include_deps.py", "inkscape "):
        assert command not in result.stdout, result.stdout


def change(r, name, text):
    time.sleep(1.05)  # GNU Make 3.81 on macOS compares whole-second timestamps.
    r.write(name, text)


def test_nested_private_shared_and_unrelated_edits(include_runner):
    r = include_runner
    prepare(r)
    r.write("src/parts/a.md", directive("nested/a child.md"))
    r.write("src/parts/nested/a child.md", "Nested first.\n")
    make(r, "-j2", "html", "xhtml", "native")
    assert "Nested first." in (r.content / "build/a.html").read_text()
    assert "Nested first." in (r.content / "build/a.xhtml").read_text()
    assert '"include"' in (r.content / "build/a.native").read_text()
    assert 'Str "Nested"' in (r.content / "build/a.transformed.native").read_text()
    assert_no_work(make(r, "html", "xhtml", "native"))
    before = output_times(r)
    graph = r.content / "build/.include-deps.mk"
    graph_mtime = graph.stat().st_mtime_ns
    change(r, "src/parts/nested/a child.md", "Nested second.\n")
    make(r, "html", "xhtml")
    after = output_times(r)
    assert after["a.html"] > before["a.html"]
    assert after["b.html"] == before["b.html"]
    assert graph.stat().st_mtime_ns == graph_mtime
    assert "Nested second." in (r.content / "build/a.xhtml").read_text()
    assert_no_work(make(r, "html", "xhtml"))
    change(r, "src/parts/shared.md", "Shared changed.\n")
    make(r, "html")
    shared = output_times(r)
    assert all(shared[name] > after[name] for name in shared)
    change(r, "src/parts/unrelated.md", "Unrelated.\n")
    assert_no_work(make(r, "html"))
    assert output_times(r) == shared
    dependency_text = graph.read_text()
    assert "$(SRC_DIR)/parts/nested/a\\ child.md" in dependency_text
    assert r.content_path not in dependency_text


def test_graph_changes_deletions_inventory_and_recovery(include_runner):
    r = include_runner
    prepare(r)
    make(r, "html")
    change(r, "src/parts/a.md", directive("new.md"))
    r.write("src/parts/new.md", "New nested content.\n")
    make(r, "html")
    assert "New nested content." in (r.content / "build/a.html").read_text()
    graph = r.content / "build/.include-deps.mk"
    assert "parts/new.md" in graph.read_text()
    checked = r.content / "build/.include-deps.checked"
    checked_time = checked.stat().st_mtime_ns
    r.remove("src/parts/new.md")
    failed = make(r, "html", check=False)
    assert failed.returncode != 0
    assert "include chain: src/a.md -> src/parts/a.md -> src/parts/new.md" in failed.stderr
    assert checked.stat().st_mtime_ns == checked_time
    # Removing the directive makes the stale, deleted dependency harmless.
    change(r, "src/parts/a.md", "No longer includes the deleted file.\n")
    make(r, "html")
    assert "parts/new.md" not in graph.read_text()
    assert_no_work(make(r, "html"))
    for state in [graph, checked, r.content / "build/include-deps/documents.json"]:
        r.remove(str(state.relative_to(r.content)))
        make(r, "html")
        assert state.exists()
        assert_no_work(make(r, "html"))
    # An old timestamp on a newly discovered root still updates discovery.
    r.write("src/c.md", "---\ntitle: C\ncontact-email: docs@example.com\n---\n\n" + directive("parts/c.md"))
    r.write("src/parts/c.md", "Added root.\n")
    make(r, "html")
    assert "parts/c.md" in graph.read_text()
    r.remove("src/c.md")
    r.remove("src/parts/c.md")
    make(r, "html")
    assert "parts/c.md" not in graph.read_text()
    assert_no_work(make(r, "html"))


def test_nested_images_and_citations_participate_in_build(include_runner):
    r = include_runner
    prepare(r)
    r.write("src/parts/a.md", directive("nested/content.md"))
    r.write("src/parts/nested/content.md", "Nested citation [@alpha].\n\n![Nested image](../../img/chart)\n")
    r.write("src/img/chart.svg", '<svg xmlns="http://www.w3.org/2000/svg" width="20" height="20"><rect width="20" height="20" fill="red"/></svg>')
    make(r, "html")
    assert (r.content / "build/img/chart.svg").exists()
    fingerprint = json.loads((r.content / "build/bib-deps/a.refs.json").read_text())
    assert fingerprint["selected_entry_ids"] == ["alpha"]
    before = output_times(r)
    refs = (r.content / "src/refs.bib").read_text()
    change(r, "src/refs.bib", refs.replace("Unused", "Unreferenced"))
    make(r, "html")
    assert output_times(r) == before
    assert_no_work(make(r, "html"))
    change(r, "src/refs.bib", refs.replace("Alpha", "Revised Alpha"))
    make(r, "html")
    after = output_times(r)
    assert after["a.html"] > before["a.html"] and after["b.html"] == before["b.html"]
    change(r, "src/img/chart.svg", (r.content / "src/img/chart.svg").read_text().replace("red", "blue"))
    make(r, "html")
    assert output_times(r)["a.html"] > after["a.html"]
    assert output_times(r)["b.html"] == after["b.html"]
    assert_no_work(make(r, "html"))


def test_clean_skips_broken_includes_and_combined_clean_rebuilds(include_runner):
    r = include_runner
    prepare(r)
    make(r, "html")
    r.remove("src/parts/a.md")
    make(r, "clean")
    assert not (r.content / "build").exists()
    r.write("src/parts/a.md", "Restored.\n")
    make(r, "html")
    make(r, "clean", "html")
    assert "Restored." in (r.content / "build/a.html").read_text()
    assert_no_work(make(r, "html"))


def test_external_directory_symlinks_track_files_and_images(include_runner):
    original = include_runner
    content = original.content / "content"
    shared = original.content / "shared"
    content.mkdir()
    shared.mkdir()
    r = replace(
        original, content=content,
        content_path="/workspace/content" if original.docker_image else str(content),
        read_only_mounts=((shared, "/workspace/shared"),),
    )
    external = replace(
        original, content=shared,
        content_path="/workspace/shared" if original.docker_image else str(shared),
    )
    prepare(r)
    (content / "src/parts/shared").symlink_to("../../../shared", target_is_directory=True)
    r.write("src/parts/a.md", directive("shared/chapter.md"))
    external.write("chapter.md", "# Shared\n\n" + directive("nested/child.md"))
    child = "External first. [@alpha]\n\n[Evidence](../evidence.json)\n\n![Image](../assets/picture.svg)\n"
    external.write("nested/child.md", child)
    external.write("evidence.json", '{}\n')
    svg = '<svg xmlns="http://www.w3.org/2000/svg" width="20" height="20"><rect width="20" height="20" fill="red"/></svg>'
    external.write("assets/picture.svg", svg)

    if r.docker_image:
        missing_mount = make(replace(r, read_only_mounts=()), "html", check=False)
        assert missing_mount.returncode != 0
        assert "include chain: src/a.md -> src/parts/a.md -> src/parts/shared/chapter.md" in missing_mount.stderr
        write_attempt = r.run([
            "python3", "-c",
            "from pathlib import Path; Path('/workspace/shared/evidence.json').write_text('changed')",
        ], cwd=r.content_path, check=False)
        assert write_attempt.returncode != 0
        assert "Read-only file system" in write_attempt.stderr
        assert (shared / "evidence.json").read_text() == '{}\n'

    make(r, "html")
    html = (content / "build/a.html").read_text()
    assert "External first." in html
    assert 'href="src/parts/shared/evidence.json"' in html
    assert 'src="data:image/svg+xml' in html
    graph = (content / "build/.include-deps.mk").read_text()
    images = (content / "build/.image-deps.mk").read_text()
    assert "$(SRC_DIR)/parts/shared/chapter.md" in graph
    assert "$(SRC_DIR)/parts/shared/nested/child.md" in graph
    assert "$(SRC_DIR)/parts/shared/assets/picture.svg" in images
    for generated in (graph, images):
        assert str(shared) not in generated
        assert "/workspace/shared" not in generated
    fingerprint = json.loads((content / "build/bib-deps/a.refs.json").read_text())
    assert fingerprint["selected_entry_ids"] == ["alpha"]
    assert_no_work(make(r, "html"))

    before = output_times(r)
    change(external, "nested/child.md", child.replace("first", "second"))
    make(r, "html")
    after_text = output_times(r)
    assert after_text["a.html"] > before["a.html"]
    assert after_text["b.html"] == before["b.html"]
    assert "External second." in (content / "build/a.html").read_text()
    assert_no_work(make(r, "html"))

    change(external, "assets/picture.svg", svg.replace("red", "blue"))
    make(r, "html")
    after_image = output_times(r)
    assert after_image["a.html"] > after_text["a.html"]
    assert after_image["b.html"] == after_text["b.html"]
    assert_no_work(make(r, "html"))
