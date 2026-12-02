# SPDX-FileCopyrightText: 2026 Arm Limited and/or its affiliates <open-source-office@arm.com>
# SPDX-License-Identifier: MIT

"""Run the same include acceptance tests on the host and in the build image."""

import os
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path

import pytest

from test_confluence_writer import docker_pandoc_image  # noqa: F401


@dataclass
class IncludeRunner:
    content: Path
    tools: str
    content_path: str
    docker_image: str | None = None
    read_only_mounts: tuple[tuple[Path, str], ...] = ()

    def write(self, name: str, text: str) -> Path:
        path = self.content / name
        if self.docker_image:
            # Mutate on the same side of Docker Desktop's filesystem sharing
            # as the reader; host writes can briefly leave cached sizes/mtimes.
            self.run(["python3", "-c",
                      "from pathlib import Path; import sys; p=Path(sys.argv[1]); "
                      "p.parent.mkdir(parents=True, exist_ok=True); "
                      "p.write_text(sys.stdin.read(), encoding='utf-8')", name],
                     input=text, cwd=self.content_path)
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")
        return path

    def remove(self, name: str):
        if self.docker_image:
            self.run(["python3", "-c", "from pathlib import Path; import sys; Path(sys.argv[1]).unlink()", name], cwd=self.content_path)
        else:
            (self.content / name).unlink()

    def run(self, command, *, input=None, check=True, cwd=None, mount_content=True):
        if self.docker_image:
            root = Path(__file__).resolve().parents[3]
            content_mount = ([
                "--mount", f"type=bind,source={self.content},target={self.content_path}",
            ] if mount_content else [])
            extra_mounts = []
            for source, target in self.read_only_mounts:
                extra_mounts.extend([
                    "--mount", f"type=bind,source={source},target={target},readonly",
                ])
            command = [
                "docker", "run", "--rm", "-i", "--user", f"{os.getuid()}:{os.getgid()}",
                "--mount", f"type=bind,source={root},target=/tools,readonly",
                *content_mount, *extra_mounts,
                "--workdir", cwd or self.content_path, "--entrypoint", command[0],
                self.docker_image, *command[1:],
            ]
        result = subprocess.run(command, input=input, text=True, capture_output=True,
                                cwd=cwd if not self.docker_image else None,
                                timeout=90)
        if check:
            assert result.returncode == 0, result.stdout + result.stderr
        return result

    def pandoc(self, *extra, inputs=("src/main.md",), **kwargs):
        return self.run([
            "pandoc", *inputs, "--from", "markdown-example_lists",
            "--lua-filter", f"{self.tools}/theme/include-files.lua",
            "-M", f"pwt-content-root={self.content_path}", "-t", "json", *extra,
        ], cwd=self.content_path, **kwargs)


@pytest.fixture(params=["host", pytest.param("docker", marks=pytest.mark.regression)])
def include_runner(request, tmp_path):
    root = Path(__file__).resolve().parents[3]
    if request.param == "docker":
        image = request.getfixturevalue("docker_pandoc_image")
        return IncludeRunner(tmp_path, "/tools", "/content", image)
    if not shutil.which("pandoc"):
        pytest.skip("Host Pandoc is unavailable; Docker regression runs the same cases")
    return IncludeRunner(tmp_path, str(root), str(tmp_path))
