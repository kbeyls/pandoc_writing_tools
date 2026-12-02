# Build documents with symlinked external sources


This living ExecPlan follows `agent/PLANS.md` in the consuming repository. Keep Progress, Surprises & Discoveries, Decision Log, and Outcomes & Retrospective current. Paths below are relative to `pandoc_writing_tools` unless prefixed with `consumer:`.

## Purpose / Big Picture


Authors should be able to keep shared Markdown and its assets in a sibling repository, include it through a directory symlink, and run the normal Docker build. Docker must see the external source read-only. Make dependencies must retain the content repository's paths through that symlink so they work on both the host and in Docker, where absolute mount paths differ.

The concrete consumer is `/Users/kribey01/dev/kristof_thinking_writing`. Its sibling `/Users/kribey01/dev/sdl-compiler-hardening` contains `compiler-hardening-option-matrix.md` and `verification-results/`. The consumer currently links only the Markdown file, leaving the target invisible in Docker and the matrix's relative evidence paths unresolved beside the file symlink.

## Progress


- [x] (2026-12-02) Reproduced the missing include target and verified a read-only sibling mount plus directory symlink in a temporary Docker fixture. All 820 evidence link targets exist with that layout.
- [x] (2026-12-02) Inspected the helper, scanner, existing tests, and consumer changes. Tools branch is `include-markdown-files` at `9fc53ec`; the consumer has unrelated unstaged edits and a staged file symlink.
- [x] (2026-12-02) Added the repeatable read-only mount option, validation before Docker calls, and argument-preservation tests; all 21 helper tests pass.
- [x] (2026-12-02) Preserved symlink paths in Make dependencies. Host and Docker integration tests pass for nested external includes, citations, images, selective rebuilds, no-change builds, missing mounts, and read-only enforcement.
- [x] (2026-12-02) Replaced the consumer's file symlink with a directory symlink, updated its directive and wrapper, and documented the checkout layout. The full consumer Docker build exits successfully; all 820 evidence links resolve inside Docker.
- [x] (2026-12-02) Ran REUSE lint, all 143 non-regression tests, all 47 Docker regression tests, shell syntax and diff checks, and the full consumer Docker build. Recorded results and finalized the reusable change on `include-markdown-files`; consumer edits remain separate.

## Surprises & Discoveries


The current Lua filter correctly reports the missing include chain. Docker exposes only the content repository at `/src`; the existing link resolves to `/sdl-compiler-hardening/compiler-hardening-option-matrix.md`, which is absent without another mount.

`scripts/python/generate_image_deps.py:make_variable_path` calls `Path.resolve()`. This follows symlinks, turning the content-relative include path into a host-specific or container-specific external absolute path. Both include and image dependency generators use this function.

The previous temporary experiment showed that linking the whole source directory also preserves the matrix's 820 relative evidence paths. Merely mounting the sibling repository fixes file reading but leaves those paths relative to the wrong directory.

The session inherited a deleted `TMPDIR`. Validation commands use `TMPDIR=/tmp`; no product code was changed for that environment issue. Docker fixture edits use a separate writable mount of disposable test data to avoid Docker Desktop's host-write cache behavior; the actual sibling repository is mounted read-only throughout validation.

The first full regression run passed 46 tests but failed the existing unreadable-file case. An isolated probe confirmed Docker Desktop's bind mount allowed a read at mode `000`, whereas a native container file denied it. The permission test now creates its fixture in the reader's native temporary filesystem; it still checks the real Pandoc failure and include chain, without weakening assertions or skipping Docker coverage. Both host and Docker focused cases pass.

## Decision Log


Decision: Add repeatable `--read-only-mount HOST_DIR CONTAINER_DIR` options to the existing POSIX shell helper.
Rationale: Explicit host and container paths support different consuming repository layouts without hardcoding sibling names in reusable tooling. Runtime mounts need no image rebuild or new Python dependency. Relative host directories resolve against `--content-root`.
Date/Author: 2026-12-02 / Codex.

Decision: Preserve paths through symlinks when generating Make prerequisites.
Rationale: Make follows those paths to check target mtimes, while the generated file stays portable across host and Docker mounts. This change does not promise detection of retargeting a symlink to a file whose mtime predates the existing output.
Date/Author: 2026-12-02 / Codex.

Decision: Keep consumer-specific configuration in its wrapper and use a directory symlink under `src/parts/`.
Rationale: Relative includes and evidence paths share the directory namespace of the original source; no rewrite or copy of the sibling repository's files is needed.
Date/Author: 2026-12-02 / Codex.

Decision: Run the unreadable-file test on a native filesystem and allow the test runner to omit its unused content mount.
Rationale: File-permission enforcement is the behavior under test. Docker Desktop's shared filesystem does not enforce the fixture's mode bits consistently, independently of the new mount option.
Date/Author: 2026-12-02 / Codex.

## Outcomes & Retrospective


The helper now accepts repeated read-only mounts without changing its default invocation or adding dependencies. The consumer includes the live matrix through a directory symlink; the source repository remains untouched. Generated prerequisites use `$(SRC_DIR)/parts/compiler-hardening/compiler-hardening-option-matrix.md` rather than a host or container absolute path.

The full consumer Docker build passed. A separate read-only container check found 820 evidence links and zero missing targets. LaTeX still reports unresolved references, unavailable glyphs, and annotations outside page boundaries; these warnings do not fail the build and are outside this include-path fix.

REUSE lint, all 143 non-regression tests, and all 47 Docker regression tests pass, with no skips. Shell syntax and `git diff --check` also pass. The reusable change is complete on `include-markdown-files`. Consumer changes remain uncommitted to preserve the user's existing work; the replacement directory symlink retains the original file symlink's staged intent.

## Context and Orientation


`docker/build_content_with_docker.sh` builds the tools image, optional custom layer, and optional Python dependency layer, then runs Make with the content repository mounted at `/src`. Its options precede `--`; everything after that separator is a Make argument. Tests in `scripts/python/tests/test_build_content_with_docker.py` substitute a fake Docker executable and inspect its argument arrays.

`generate_include_deps.py` and `generate_image_deps.py` write generated Make fragments under the consumer's `build/`. A prerequisite is a source file whose modification time Make compares with an output. `make_variable_path` substitutes names such as `$(SRC_DIR)` so these fragments work regardless of the checkout's absolute path. Keep lexical normalization (absolute paths with `.` and `..` collapsed) separate from filesystem resolution, which follows symlinks to another repository.

The consumer's root `build_with_docker.sh` delegates to the reusable helper. Its include directive lives in `src/sdl-compiler-security-hardening-template.md`. Replace `src/parts/compiler-hardening-option-matrix.md` with `src/parts/compiler-hardening -> ../../../sdl-compiler-hardening`, and change the directive to `parts/compiler-hardening/compiler-hardening-option-matrix.md`. Preserve the sibling's Markdown and evidence files untouched.

## Plan of Work


First extend the helper with `--read-only-mount HOST_DIR CONTAINER_DIR`. Validate directories and absolute, normalized container destinations before invoking Docker. Reject missing operands, nonexistent source directories, comma/newline path values that would break Docker's mount argument format, and destinations that replace `/` or overlap the required `/src` content mount. Preserve spaces and shell metacharacters as literal arguments, support repeated options, and forward all Make arguments unchanged. Keep POSIX shell and avoid `eval`. Extend the existing fake-Docker tests to cover forwarding, defaults, validation, and custom/content image layers.

Next change `make_variable_path` to normalize paths without following symlinks. Keep existing Make escaping and root variable substitution. Add tests for symlinked Markdown and images, a nested include through a directory symlink, and external source edits followed by a no-change build. Run equivalent integration cases on the host and in Docker. A Docker test must also demonstrate that the extra mount is read-only and missing mounts still fail with the include chain.

Finally configure the consumer wrapper with `--read-only-mount ../sdl-compiler-hardening /sdl-compiler-hardening`, replace the symlink, and update the include. Document the sibling checkout requirement in `consumer:README.md` and generic mount usage in `docs/docker-builds.md`. Run the full tools checks and normal consumer Docker build. Confirm generated dependency files contain the symlink path, not the external mount path. Preserve staging for the user's replaced symlink without staging the unrelated large document edit.

## Concrete Steps


From the tools checkout, run focused tests while implementing:

    TMPDIR=/tmp uv run --project . -m pytest scripts/python/tests/test_build_content_with_docker.py -q
    TMPDIR=/tmp uv run --project . -m pytest scripts/python/tests/test_include_dependencies.py scripts/python/tests/test_image_dependencies.py -q

Before committing the reusable changes, run:

    TMPDIR=/tmp uv run --project . reuse lint
    TMPDIR=/tmp uv run --project . -m pytest -q -k 'not regression'
    TMPDIR=/tmp uv run --project . -m pytest -q -k regression --basetemp=.pytest-tmp
    git diff --check

From the consuming repository, run:

    TMPDIR=/tmp ./build_with_docker.sh

`TMPDIR=/tmp` works around this session's inherited deleted temporary directory. It is not a new build requirement. Access to Docker and uv's cache may require execution outside the sandbox. No upload, push, or external repository modification is part of this work.

## Validation and Acceptance


Fake-Docker tests must prove that repeated mounts become separate `--mount` arguments with `readonly`, spaces and metacharacters remain literal, relative sources use the content root, and invalid arguments fail before any Docker call. Existing no-mount and custom-image behavior must continue to pass.

The integration fixture must read a nested fragment, local image, and evidence link through a directory symlink to an external directory. Its generated graph must use `$(SRC_DIR)/parts/...` without either host or container external prefixes. Editing external Markdown or an image must rebuild only its consumer; the next build must invoke no Pandoc or full dependency scanner. A real container write into the mounted source must fail. The consumer build must complete and all 820 matrix evidence targets must resolve inside the container. Record actual test counts and any unrelated build warnings.

## Idempotence and Recovery


Use disposable directories for external-edit tests. The actual sibling repository is read-only during validation. Do not overwrite a consumer symlink with an unexpected target: check it first. Preserve the existing consumer document and staged work apart from the requested symlink replacement. Generated state under `build/` can be recreated; changes to scanner code already invalidate old dependency graphs through Make prerequisites.

## Interfaces and Dependencies


The only new public interface is the repeatable shell option `--read-only-mount HOST_DIR CONTAINER_DIR`. Existing Python signatures remain unchanged. No new package dependencies are needed. The reusable helper does not know the compiler-hardening repository name; only the consuming wrapper supplies that configuration.

## Artifacts and Notes


Expected include prerequisite after the change:

    $(SRC_DIR)/parts/compiler-hardening/compiler-hardening-option-matrix.md

The consumer build log is `/tmp/pwt-external-mount-build.log`. A separate container inspection reported `Evidence links: 820; missing targets: 0` and confirmed the prerequisite above. The final required checks reported `143 passed, 47 deselected` and `47 passed, 143 deselected`.

Revision note (2026-12-02): Created this follow-up plan for the user-authorized external mount, directory symlink, and dependency portability changes.

Revision note (2026-12-02): Completed implementation and validation, recorded the Docker Desktop permission-fixture correction, and preserved the consumer's unrelated changes.
