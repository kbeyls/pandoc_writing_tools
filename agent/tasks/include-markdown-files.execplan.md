# Include Markdown files with a locally maintained Pandoc filter


This ExecPlan is a living document. Keep `Progress`, `Surprises & Discoveries`, `Decision Log`, and `Outcomes & Retrospective` current as work proceeds.

This plan follows `agent/PLANS.md` in the consuming `kristof_thinking_writing` repository. The plan itself lives at `agent/tasks/include-markdown-files.execplan.md` relative to the `pandoc_writing_tools` repository root. All implementation paths and command working directories below are relative to that tools repository unless stated otherwise. The requirements needed to execute the plan are included here so a standalone tools checkout does not need the consuming repository.

The user requested full implementation on 2026-12-02. Work is in progress on `include-markdown-files`; carry the milestones through validation without requiring an upstream contribution or publishing a fork.

## Purpose / Big Picture


Authors should be able to reuse Markdown inside another document using a fenced code block with the `include` class. The block disappears during conversion and its files become ordinary document content. For example, `src/report.md` can contain the following literal Markdown; the filenames are relative to `src/report.md`:

    # Report

    ```{.include}
    parts/background.md
    parts/results.md
    ```

After implementation, the usual HTML, Confluence XHTML, LaTeX/PDF, DOCX, PPTX, email, and transformed-native builds include both files in order. Their headings participate in numbering and TOCs, their citations participate in bibliography processing, and their images receive the normal format-specific conversions. Editing a nested included file rebuilds its consuming documents. A subsequent build with no changes does no expensive scanning or rendering.

Missing files and recursive include loops must fail with a readable include chain. Authors may reuse a file more than once when that reuse is not a loop. Implement this by vendoring a specific upstream filter revision: copying its source and license into this repository and maintaining documented local modifications. No new Git submodule, public fork, or contribution to another repository is required.

## Progress


- [x] (2026-12-02 11:01Z) Read the ExecPlan requirements, repository instructions, build rules, dependency scanners, edit-link filter, and regression workflow.
- [x] (2026-12-02 11:01Z) Confirmed the tools checkout is on `main` at `2f09374`, with no tools worktree changes before creating this plan; unrelated changes exist in the consuming repository.
- [x] (2026-12-02 11:01Z) Resolved upstream `refs/heads/main` to `0d2280517d1d73544739593e549ef7567ce968b5` for a reproducible vendor import.
- [x] Drafted the implementation contract, milestones, interfaces, and acceptance checks below. At plan creation, no runtime implementation or golden update had been made.
- [x] (2026-12-02) Checked the plan's required sections, heading spacing, whitespace, and repository scope; `.venv/bin/reuse lint` passed with no licensing errors.
- [x] (2026-12-02) Created `include-markdown-files`; baseline REUSE lint, 102 fast tests, and 21 regression tests passed. Set `TMPDIR=/tmp` because the session inherited a nonexistent temporary directory.
- [x] (2026-12-02) Vendor the pinned filter and license, record provenance, and implement/test local include semantics.
- [x] (2026-12-02) Share expansion with dependency discovery and integrate the generated include graph into Make.
- [x] (2026-12-02) Enable expansion before content filters in each rendering path and handle HTML edit links safely.
- [x] (2026-12-02) Add the feature-demo includes, documentation, and reviewed regression goldens.
- [x] (2026-12-02) REUSE lint passed; 127 fast tests and 46 regression tests passed, with no skips. All demo formats built; PDF text extraction confirmed the new content. Reviewed all seven changed text goldens; the PDF golden remains `PDF_OK`.

## Surprises & Discoveries


The upstream filter is small, but simply adding it to `COMMONFILTERS` would be incomplete. `Makefile` invokes HTML and LaTeX-specific filters before that variable. Included headings must be present before those earlier filters too.

Both `scripts/python/generate_image_deps.py:read_pandoc_json` and `scripts/python/generate_bib_deps.py:read_pandoc_json` currently run Pandoc on one Markdown file without any Lua filters. They cannot discover an image or citation that exists only in an included file. The Make rules for those scanners also currently watch the root Markdown files, not a transitive include graph. Here, a transitive include graph means the complete set of files reached through direct and nested includes for each root document.

`theme/html/add_edit_to_headers.lua` matches rendered headings to a sequential list of heading lines from one `edit-source-file`. Expanding includes before this filter would otherwise shift that list, produce incorrect edit links, or index past its end. Its behavior must be explicitly adapted, not disabled globally.

The image resolver has existing content-root conventions for `build/img`, `src/img`, and `img`. Blindly prepending each fragment directory would break existing generated image targets. Include filenames and image targets need distinct, documented resolution rules.

Upstream opens include names directly with `io.open`, warns and skips an unreadable file, and recursively processes more includes without an active-file stack. The original source uses `pandoc.read(...).blocks`, which also explains why included metadata is discarded. These observations were made from the upstream source, not from a new local implementation test.

Focused tests showed that `pandoc.path.normalize` retains `..`, so the implementation explicitly collapses path components lexically. This fixes both cycle comparisons and source-image rebasing. The 19 host filter cases pass after that correction.

The actual Docker image reports Pandoc 3.6.4; the host reports 3.8.3. Both run the same new acceptance cases. Do not assume functions newly added in Pandoc 3.7 or later are available. In particular, Lua path normalization is not a promise to resolve filesystem symlinks.

GNU Make 3.81 on macOS missed a root-file inventory change made in the same second as the last scan. The inventory updater now invalidates the include checked stamp and image graph when inventory bytes change. Ordinary unchanged inventories remain untouched.

Combined `make clean html` originally deleted dependency files after Make had already cached them as up to date. The new combined-goal path runs a clean Make invocation followed by a fresh build invocation; a regression verifies the next build does no work.

Docker Desktop briefly cached stale sizes and modification times after host-side fixture edits. Docker test fixtures now write and remove files inside the container, on the same side of filesystem sharing as the reader. This is a test-harness adjustment, not a build-time delay or retry.

One-line SPDX HTML comments in fragments produced an invalid detected license expression in the native golden. Fragments now use the existing demo’s multiline comment style; REUSE lint passes.

## Decision Log


Decision: Vendor and locally modify upstream `pandoc-ext/include-files` at commit `0d2280517d1d73544739593e549ef7567ce968b5`.
Rationale: The user cannot easily obtain permission for upstream contributions. Reusing the existing implementation and syntax avoids maintaining an independent replacement while letting this repository own the necessary fixes.
Date/Author: 2026-12-02 / Codex, following the user's requested approach.

Decision: Use the established `.include` fenced-code-block syntax and parse fragments with Pandoc, not textual substitution or a Python regular-expression parser.
Rationale: Code blocks keep paths intact, and Pandoc already understands which blocks are directives and which are ordinary examples. Citations and headings must enter the same document representation consumed by later filters.
Date/Author: 2026-12-02 / Codex.

Decision: Use one modified Lua expansion implementation for both rendering and scanner input. Python handles JSON, timestamps, and Make dependency generation, but does not independently discover nested directives from Markdown text.
Rationale: Otherwise the renderer and build graph could disagree about what was included.
Date/Author: 2026-12-02 / Codex.

Decision: Detect loops using normalized absolute filenames on the active include chain, and bound nested expansion to 64 included files on a single chain.
Rationale: An active chain permits repeated nonrecursive use. The depth bound also gives a controlled failure for path aliases, including symlink arrangements that lexical normalization cannot identify. Do not claim symlink canonicalization unless it is actually implemented and tested on the supported toolchain.
Date/Author: 2026-12-02 / Codex.

Decision: Preserve raw `.native` output as the unfiltered source representation; expand `.transformed.native` and all publication formats.
Rationale: The two existing native outputs serve different debugging purposes. Include dependency discovery still validates the document before its normal build targets run.
Date/Author: 2026-12-02 / Codex.

Decision: Preserve accurate edit links for headings in the main file, and omit edit buttons on included headings in this first implementation.
Rationale: The current line-number heuristic cannot reliably locate fragment headings, especially after heading shifts. Omission is preferable to a wrong edit destination. Full source-location tracking is outside this feature; it must not block rendering or misalign later main-file headings.
Date/Author: 2026-12-02 / Codex.

Decision: Leave document `VERSION` and `LAST_UPDATED` tied to the root document's existing Git metadata rules.
Rationale: Include dependencies must rebuild the output when fragments change, but redefining version-history aggregation is a separate behavior change. Document this limitation rather than silently inventing a combined commit count.
Date/Author: 2026-12-02 / Codex.

Decision: Invalidate successful-scan state on an inventory content change, and run combined clean/build requests as sequential fresh Make invocations.
Rationale: Actual host tests exposed timestamp-granularity and cached-prerequisite failures; these changes preserve correct discovery and no-change behavior on GNU Make 3.81 and Docker GNU Make.
Date/Author: 2026-12-02 / Codex.

## Outcomes & Retrospective


Completed on `include-markdown-files`. Authors can include nested Markdown with the established fenced-block syntax, and all publication formats receive the expanded content before other filters. Missing and unreadable files, recursive chains, excessive depth, invalid formats, and invalid heading shifts fail with source context. Rendering and dependency discovery share one Lua implementation. Nested text, image, and citation changes rebuild the appropriate consumers; unchanged builds perform no full scan or rendering.

Validation passed with `TMPDIR=/tmp uv run --project . reuse lint`, `TMPDIR=/tmp uv run --project . -m pytest -q -k 'not regression'` (127 passed), and `TMPDIR=/tmp uv run --project . -m pytest -q -k regression --basetemp=.pytest-tmp` (46 passed). No tests skipped. The 25 new acceptance cases each ran on host Pandoc 3.8.3 and Docker Pandoc 3.6.4. Every feature-demo format built successfully. Extracting text with the consuming repository's existing PyMuPDF installation confirmed the direct and nested paragraphs and shifted-heading content in the eight-page PDF; this was a supplementary check, not a new tools dependency.

Reviewed golden changes contain the new included sections, citation, and figure, the resulting TOC and figure-number changes, and main-file edit-link line offsets after the inserted directives. Fragment headings have self-links but no edit buttons; later main headings retain correct edit links. No private include attributes or scanner metadata escape into published outputs. The original MIT license was compared byte-for-byte with the pinned upstream revision.

The main implementation lessons were that Pandoc normalization does not collapse `..`, Make's scan timestamps need handling on older Make versions, and a combined clean/build must use a fresh dependency graph. The tests now cover those failures. Intentional limits remain as specified: one named root input, per-file reference/footnote definitions, unchanged root-file Git metadata, no duplicate-ID rewriting, and no edit buttons for fragment headings. The pre-existing Docker submodule mount emits Git metadata warnings because `/src/.git` points outside that mount; output normalization already handles those metadata values, and that unrelated behavior was not changed.

## Context and Orientation


`pandoc_writing_tools` supplies reusable tooling to content repositories. A content repository has root documents in `src/*.md`, source images in `src/img/`, and generated outputs under `build/`. `Makefile` discovers only the top-level Markdown files, so fragments should normally live under `src/parts/` or another subdirectory. `examples/feature-demo/` is a small content repository inside this tools repository and is the integration fixture.

Pandoc parses Markdown into an abstract syntax tree, or AST: a structured document containing headings, paragraphs, links, citations, code blocks, and so on. Lua filters change that structure before an output writer renders it. JSON is a machine-readable encoding of the same structure, used by this repository's Python dependency scanners. A golden file is a checked-in expected result against which a newly generated output is compared.

`Makefile:PANDOCFLAGS` and `EMAILPANDOCFLAGS` select `markdown-example_lists`, meaning Pandoc Markdown with example-list syntax disabled. `COMMONFILTERS` runs `theme/fignos.lua`, `theme/index.lua`, `theme/toc.lua`, and citation processing. Earlier format-specific filters add self-links, TODO markup, sidenotes, feedback links, and edit links. Preserve that existing relative order while placing include expansion first.

`scripts/python/generate_image_deps.py` defines `OUTPUT_PROFILES`, `deps_for_document`, `collect_make_dependencies`, `make_variable_path`, and `render_makefile`. It writes `build/.image-deps.mk`, a Make fragment listing images required by each output. Its existing path escaping and use of Make variables avoid embedding a host checkout path that becomes invalid when Docker mounts the checkout at `/src`.

`scripts/python/generate_bib_deps.py:generate_fingerprint` collects citation IDs and writes per-document `build/bib-deps/<name>.refs.json`. That fingerprint contains only relevant bibliography data. A separate `.refs.checked` stamp records when inputs were examined even when the fingerprint's contents did not change. Reuse this separation between content and checking time for include dependencies; otherwise a changed fragment that adds no new include can cause repeated scans.

The tools repository's `AGENTS.md` requires REUSE lint, the non-regression pytest suite, and the regression pytest suite before every commit. The regression workflow uses Docker. Existing local-Pandoc-only tests can skip when Pandoc is unavailable, so new filter acceptance tests must also execute in the Docker regression job, not be silently skipped in both CI jobs.

## Behavior Contract


An include directive is a Pandoc `CodeBlock` whose classes contain `include`. Each nonblank line names one local file. Trim surrounding whitespace, retain spaces within a filename, and ignore lines whose first non-whitespace characters are `//`. Preserve file order. An ordinary code block without the class remains literal code. Includes can appear inside lists, block quotes, and divs as well as at the top level. Filenames are not shell commands, globs, or URLs.

Resolve a relative include filename from the directory of the file containing that directive, including the first directive in the root document. Explicit absolute local filenames may be used, subject to that path actually being accessible in the current host or Docker environment. `..` is permitted. The initial supported build interface has one named root input file. Reject invocations that use includes with multiple root inputs or stdin with a clear unsupported-context error. Those invocations do not identify which source file contains a directive, so do not guess a directory or introduce an additional base-setting interface in this version. Documents without includes retain their existing behavior.

Use normalized absolute paths internally for comparisons and an ordered active stack for error reporting. Seed the stack with the named root document. Push before parsing an included file and pop when it finishes, including error cleanup. A separate set records unique dependencies; it must not be used to reject repeated nonrecursive inclusion. Enforce the depth limit before another recursive read and report the complete chain. Missing files, unreadable files, invalid formats, invalid heading shifts, and loops are fatal errors. Close opened files on success and failure. Never silently produce a shortened document.

Preserve upstream's `shift-heading-level-by` and per-block `format` attributes, plus opt-in `include-auto`. The default shift is zero. Explicit shifts take precedence over automatic shifts. Validate integer shifts and reject resulting heading levels outside 1 through 6 with the include chain. Automatic shifting uses the preceding heading written in the same containing file, in document order; returning from an include restores the parent context, matching upstream intent. Nested offsets accumulate. Do not use a child heading as the context of a later parent directive; do not rely on a traversal that processes all headings before all include blocks. Add a focused test for nested automatic/explicit shifts so scope restoration is deliberate.

The default included-file reader must explicitly use the same `markdown-example_lists` flavor as the root build, with a named format setting shared by rendering and scanners. Passing reader options alone is not sufficient evidence that extensions match. An explicit `format` applies to the indicated file; nested directives without their own `format` use the repository default. Support overrides to text-based Pandoc readers, such as `commonmark` or `rst`, without adding binary-document inclusion. Included YAML metadata stays discarded. Bibliography settings therefore belong to the root document. Citations and explicit section references can resolve across fragments because their processing runs after expansion. Markdown reference-link and footnote definitions are parsed within their own files; this is not raw-text concatenation. Document that limitation and do not add a separate preprocessor to change it. Duplicate heading IDs are not automatically renamed.

Preserve root-document links and images exactly as before. In fragments, resolve ordinary local links and images relative to the fragment, once. Preserve URI schemes, protocol-relative URLs, fragment-only links, and URL query/fragment suffixes. Avoid the upstream implementation's HTTP-only URL test. Rebase a file's own nodes without rebasing already-expanded child nodes a second time.

For compatibility with generated images, fragment targets explicitly starting with `build/img/` or `src/img/` retain their content-root meaning. Ordinary relative paths, including `./img/...` and `../img/...`, use the fragment directory. When a fragment image resolves into the content repository's `src/img` tree, express its rendering target under `build/img` with the same relative name and explicit extension, or no extension if it had none. Thus the scanner and renderer agree on normal SVG/DOT conversions. Do not change the old root-document meaning of bare `img/...`. Other fragment-local assets remain direct file dependencies rather than gaining a new image-conversion system. Test the same example on the host and in Docker to catch accidental double prefixes or mount-specific paths.

## Plan of Work


### Milestone 1: Vendor and test the expansion implementation


Create an implementation branch from the current tools mainline, preserving unrelated work and the completed TOC work. Import `include-files.lua`, its original `LICENSE`, and useful upstream sample fixtures from the pinned revision into `vendor/include-files/`. Store the source URL, full revision, import procedure, and a concise local-change list in `vendor/include-files/UPSTREAM.md`. Keep original attribution; add accurate SPDX information for upstream code and local modifications without labelling the whole upstream work as Arm-authored. Adjust `REUSE.toml` narrowly if needed and verify with REUSE lint. Builds must use the checked-in copy and never fetch it at runtime.

Adapt the copied implementation to expose `expand_document(doc, options)`, returning the expanded document and a unique ordered list of files read. Retain the upstream parsing and inclusion approach rather than writing a second independent filter. Add a small public entry point at `theme/include-files.lua` which locates the vendored code relative to `PANDOC_SCRIPT_FILE`, not the shell's current directory. The entry point obtains the named input from `PANDOC_STATE.input_files`, supplies the agreed reader flavor and content root, and consumes its private control metadata.

Define private settings `pwt-content-root` and `pwt-include-format` for paths and the reader flavor. For scanner calls only, `pwt-include-report=true` requests the dependencies as a `MetaList` of `MetaString` filenames under `pwt-include-files`. The wrapper replaces any previous value of this reserved report field. Ordinary render calls must not leak a dependency list or control settings into output metadata. This report travels in the same JSON result as the expanded AST, avoiding temporary shared manifest files and races between concurrent builds.

Add `scripts/python/tests/test_include_files.py`. Exercise successful inclusion and each failure mode through the installed Pandoc and through the Docker regression environment using the existing fixture patterns in `test_confluence_writer.py`. The immediate proof is that a nested include renders real text and headings, while a missing file and `a.md -> b.md -> a.md` fail quickly with those paths in stderr. No Make integration is needed to verify this milestone. Include a bounded test for a symlink/alias recursion and document whether it is recognized as a loop or stopped by the depth limit.

### Milestone 2: Share expansion with scanners and build the include graph


Add `scripts/python/markdown_includes.py` as the single Python entry point for requesting expanded Pandoc JSON. It invokes the same `theme/include-files.lua`, passes the reader flavor explicitly, uses the content root as the working directory, removes the private report metadata from the returned AST, and returns both the AST and dependency paths. It must use argument arrays for subprocesses and propagate errors, not interpolate filenames into shell commands.

Change `generate_image_deps.py:deps_for_document` and `generate_bib_deps.py:generate_fingerprint` to consume that shared result. Preserve existing public scanner defaults and update callers/mocks where necessary. Include-only citations must affect bibliography selection, and include-only images must enter the existing output-profile resolver. Do not fingerprint every bibliography entry or rebuild every document as a shortcut.

Add `scripts/python/generate_include_deps.py` to scan root documents using the same shared function and produce `build/.include-deps.mk`. Emit transitive included-file prerequisites for every affected publication target and `.transformed.native`. Also emit prerequisites for each document's bibliography checked stamp, the global image dependency scan, and the include graph's own checked stamp. Keep filenames escaped and variableized using the existing image dependency helpers, so a dependency file can be reused under a different Docker mount path.

Use `build/.include-deps.checked` as the scan-time stamp and write `.include-deps.mk` atomically only when its bytes change. Its normal prerequisites include root files, known included files, the shared scanner, the wrapper, and vendored implementation. The `.mk` content depends order-only on the checked stamp and has a recovery rule if it is missing. Advance the checked stamp only after a successful scan. If a missing known input is still referenced, let the Lua error show the include chain; if the directive has been removed, allow the scan to remove the stale dependency. Emit empty fallback rules for previously known include filenames, as compiler dependency files do, so stale deleted prerequisites do not prevent rescanning before the directive can be re-evaluated.

Track additions and deletions of root documents using `build/include-deps/documents.json`, a sorted inventory of the current `src/*.md` roots excluding `AGENTS.md`. Update that small inventory once at Make startup for non-clean invocations, writing only if names change; this can be an `--inventory-only` mode of the new script. Treat inventory errors as fatal. The inventory is a prerequisite of the graph scan and affected global discovery rules. This cheap filename check must not invoke Pandoc. Do not attach a permanently out-of-date force target to an included makefile: doing so can cause Make to restart indefinitely.

Include the generated graph and checked stamp early enough that Make refreshes the graph before deciding output recipes. A failed graph scan must stop the build, even if an older graph exists; choose mandatory generated `include` rules with working first-build recipes instead of silently ignoring errors with `-include`. Preserve the existing exception for a pure `make clean`, and retain correct behavior for `make clean all`. Keep the root Markdown file first in rendering pattern prerequisites so `$<` remains the correct input. Apply appropriate `.PRECIOUS` protection to new incremental-state files.

Add `scripts/python/tests/test_include_dependencies.py`, and extend `test_image_dependencies.py`, `test_bib_dependencies.py`, and `test_incremental_noop_builds.py`. Prove that nested edits rebuild only consumers; adding/removing a nested include refreshes the graph; deleting an obsolete fragment permits a corrected document to build; deleting a still-required fragment fails intelligibly; missing generated state recovers; and a second no-change build invokes no Pandoc, bibliography scan, image scan, or full include scan. The small inventory check is allowed. Include path-with-spaces and moved content-root tests.

### Milestone 3: Integrate all rendering paths and protect edit links


Introduce a named `INCLUDE_FILTERS` command-line fragment in `Makefile`, containing the wrapper and its private content-root/reader settings. Place it before the first content-processing filter in HTML, email HTML, LaTeX, XHTML, DOCX, PPTX, and transformed-native recipes. Add both the wrapper and vendored code to the corresponding Make prerequisites. Do not merely prepend it inside the existing `COMMONFILTERS`, because several recipes run other filters earlier. Retain raw `.native` as unfiltered source output and keep PDF/EML dependency chains intact.

For HTML builds with edit links enabled, supply `pwt-include-mark-headers=true`. The include wrapper consumes this flag and marks only fragment headings with a reserved `pwt-include-origin` attribute. Update `theme/html/add_edit_to_headers.lua` to recognize and remove that attribute, omit the fragment heading's edit button, and leave its main-file heading counter unchanged. Other formats and scanner calls do not request the marker. Verify that root headings after an include retain their correct original file/line links and that no private attributes escape into published outputs. This avoids changing source-heading levels or inventing line numbers.

Verify inclusion before numbering, references, TOCs, TODOs, feedback links, and sidenotes. Add focused tests with includes before and between main-file headings. Test an explicit heading shift with HTML edit links enabled; the shifted fragment must not be mistaken for a main-file heading. Verify cross-fragment section references and citations. All format-specific changes should operate on the one expanded document rather than reimplement inclusion inside a writer.

### Milestone 4: Demonstrate, document, and validate the complete feature


Add a small included section under `examples/feature-demo/src/parts/`, and a nested fragment under that directory. Show one normal include and one manual heading shift in `examples/feature-demo/src/feature-demo.md`. Put a citation and a reference to an existing generated image in included content so the fixture exercises dependency discovery as well as text insertion. The root document supplies bibliography metadata. Keep fragment files out of the standalone `DOCS` list by using subdirectories. Add appropriate copyright/license headers for the new fixtures.

Document the syntax, relative include filenames, generated-image conventions, heading shifts, metadata behavior, parse-time reference-definition limitation, error behavior, omitted fragment edit buttons, and unchanged version-metadata policy in `README.md`. Keep the usage guide concise and put maintenance details about vendor updates in `vendor/include-files/UPSTREAM.md`. Explain that normal builds need no download or new submodule initialization.

Build the complete feature demo and regenerate goldens with the repository's updater. Review the actual diffs: included content must appear at the directive location, links and numbering must agree, and additions must explain any shifted edit-line links. Run all required checks before each implementation commit and record actual results here. A test that never runs because Pandoc or Docker is unavailable is not acceptance evidence for inclusion.

## Concrete Steps


Begin from the `pandoc_writing_tools` root. The following commands describe the implementation and validation workflow; completed results are recorded above. In this session, prefix uv validation commands with `TMPDIR=/tmp` because the inherited temporary directory no longer exists:

    git status --short --branch
    git switch -c include-markdown-files
    uv sync --locked
    uv run --project . reuse lint
    uv run --project . -m pytest -q -k "not regression"
    uv run --project . -m pytest -q -k regression --basetemp=.pytest-tmp

If the implementation branch already exists, inspect it and resume the appropriate branch instead of resetting or discarding work. The pre-feature suite historically had 102 non-regression and 21 regression tests, but record the actual current baseline rather than requiring those counts on a changed mainline.

For the vendor import, use a fresh scratch checkout, check out the recorded revision, inspect the license and source, and copy only the relevant files into `vendor/include-files/`. For example, from the tools root, with a unique temporary directory:

    include_upstream_dir=$(mktemp -d /tmp/pwt-include-upstream.XXXXXX)
    git clone https://github.com/pandoc-ext/include-files.git "$include_upstream_dir"
    git -C "$include_upstream_dir" checkout --detach 0d2280517d1d73544739593e549ef7567ce968b5
    git -C "$include_upstream_dir" rev-parse HEAD

The final command must print the recorded revision. Importing from that repository is a read-only operation; no upstream push or pull request is part of this work. Record the source and local modifications in `UPSTREAM.md` so future updates can be compared with the original import.

After the relevant milestones create the scripts/tests, use these focused commands from the tools root:

    uv run --project . -m pytest scripts/python/tests/test_include_files.py -q
    uv run --project . -m pytest scripts/python/tests/test_include_dependencies.py -q
    uv run --project . -m pytest scripts/python/tests/test_image_dependencies.py scripts/python/tests/test_bib_dependencies.py scripts/python/tests/test_incremental_noop_builds.py -q
    uv run --project . scripts/python/generate_include_deps.py --content-root examples/feature-demo --output examples/feature-demo/build/.include-deps.mk
    ./examples/feature-demo/build_with_docker.sh all
    uv run --project . scripts/python/update_regression_goldens.py --accept
    git diff --check
    uv run --project . reuse lint
    uv run --project . -m pytest -q -k "not regression"
    uv run --project . -m pytest -q -k regression --basetemp=.pytest-tmp

A direct smoke test, once the demo contains `src/parts/included-section.md`, is:

    pandoc examples/feature-demo/src/feature-demo.md --from markdown-example_lists --lua-filter theme/include-files.lua -M pwt-content-root=examples/feature-demo -M pwt-include-format=markdown-example_lists -t native

Its output must contain real blocks from the fragment and no remaining `.include` directive blocks. This direct command checks only expansion; the normal Docker build checks numbering, citation processing, all output writers, and dependency handling together.

For an incremental demonstration, use a disposable copy of the feature-demo content fixture, as existing Make integration tests do. Build HTML and XHTML, change only nested fragment text, and build again. Both relevant outputs must change. Build a third time without edits and observe no Pandoc/scanner/image-conversion commands. Run `make -n html xhtml` after the successful build to confirm there is no pending rendering work, but do not treat dry-run alone as a substitute for the real builds.

## Validation and Acceptance


The filter tests must cover direct and nested inclusion, multiple filenames in order, repeated nonrecursive inclusion, empty/comment-only directives, whitespace and filenames with spaces, ordinary code blocks, directives nested inside document containers, manual and automatic shifts, reader-format consistency, discarded fragment metadata, and local/external links and images. Also verify the clear error for includes with stdin or multiple root inputs, and unchanged behavior for those inputs when no include is present. Tests should assert resulting blocks, text, heading levels, and targets, not implementation-specific helper names.

Add named failure tests such as `test_missing_include_reports_chain`, `test_recursive_include_reports_chain`, `test_repeated_nonrecursive_include_is_allowed`, and `test_include_depth_is_bounded`. Before this change, the normal build treats `.include` as a code block rather than satisfying these assertions. Afterward, successful cases expand and failure cases exit nonzero promptly. Expected diagnostic shapes are:

    include-files: cannot read "src/parts/missing.md"
    include chain: src/report.md -> src/parts/section.md -> src/parts/missing.md

    include-files: recursive include
    include chain: src/report.md -> src/parts/a.md -> src/parts/b.md -> src/parts/a.md

    include-files: maximum include depth (64) exceeded
    include chain: ...

Do not promise source line numbers when the parser does not supply them. Include filenames and the chain are required. A failed build must not report success using a stale dependency graph or create a new successful checked stamp.

End-to-end tests must include two independent root documents with distinct fragments plus one shared fragment. Editing a private fragment rebuilds only its consumer, editing the shared fragment rebuilds both, and editing an unrelated file rebuilds neither. A nested include added by changing an existing fragment must appear on the next build, not require a clean build. Source deletion, root-document inventory changes, unchanged dependency sets after text edits, recovery of deleted generated state, and `make clean` must all terminate correctly.

Put an image and citation only in nested content. Verify the appropriate image conversion runs before the document writer, editing that image rebuilds its consumers, changing the cited bibliography entry rebuilds them, and changing an unused bibliography entry retains the existing no-rebuild behavior. The expanded AST and graph must agree when accessed from a different working directory and from Docker. Dependency files must not retain host-specific absolute prefixes for files inside the content root.

The feature-demo regression run must exercise HTML, XHTML, TeX, PDF creation, DOCX, PPTX, email, and transformed native. The PDF golden currently checks only that a nonempty PDF exists, so additionally inspect the generated TeX for the included text and use available PDF text extraction for a smoke check; do not describe `PDF_OK` alone as proof of textual correctness. Raw native deliberately retains the source directive. Existing documents without includes must retain their outputs except for independently justified changes recorded in this plan.

All newly added filter/integration tests must run in the Docker regression CI job. Full acceptance requires REUSE lint and both required pytest selections to pass with the new cases executed. Record actual counts, skip reasons, and any remaining limitations in `Outcomes & Retrospective`.

## Idempotence and Recovery


The only network operation required by this feature is the deliberate vendor import or a later deliberate vendor update. Ordinary builds read the checked-in filter. Keep the pinned import identifiable and document local changes; updates must be reviewed and retested rather than fetched automatically.

Generated dependency data belongs under the content repository's `build/`. Use temporary files followed by atomic replacement, write content files only when bytes change, and update successful-check timestamps separately. A failed scan must leave no partially written graph or success stamp. Deleting generated state and rebuilding must reconstruct it. A pure clean must not parse broken includes merely to remove old build output.

Use disposable fixture repositories for mutation tests. Do not edit a consuming repository's unrelated documents, reset its changes, or rewrite the completed TOC history. Keep implementation commits focused and run the repository's required checks before each commit. Do not push branches, publish a fork, or make an upstream contribution as part of this plan.

## Artifacts and Notes


The vendor provenance source is `https://github.com/pandoc-ext/include-files`, revision `0d2280517d1d73544739593e549ef7567ce968b5`. The filter is an MIT-licensed Lua source file with Albert Krewinkel's existing copyright notice. Preserve the actual license file from that revision. This URL identifies the import source; all required feature behavior is specified above rather than delegated to external documentation.

The feature demo's generated graph includes this dependency (shown with only one consumer for brevity):

    $(BUILD_DIR)/feature-demo.html: $(SRC_DIR)/parts/included-section.md $(SRC_DIR)/parts/nested/details.md $(SRC_DIR)/parts/shifted-section.md

The missing-file acceptance case checks this exact diagnostic chain and a nonzero exit status:

    include chain: src/main.md -> src/parts/a.md -> src/parts/missing.md

`test_nested_private_shared_and_unrelated_edits` verifies that a text-only nested edit preserves the graph file's mtime, rebuilds only the consuming document, and that the next build invokes no Pandoc or dependency scanner. `test_graph_changes_deletions_inventory_and_recovery` verifies stale dependency removal, failed-scan stamp preservation, root additions/removals, and regeneration of missing state files. Both cases passed on the host and in Docker.

A final Docker Make invocation over the full feature demo performed no work:

    make: Nothing to be done for 'all'.

Final suite output:

    127 passed, 46 deselected in 59.47s
    46 passed, 127 deselected in 64.70s

The imported source and license are the only upstream files needed; repository-specific test fixtures exercise the modified behavior instead of copying unused upstream examples.

## Interfaces and Dependencies


In `vendor/include-files/include-files.lua`, expose the locally maintained expansion entry point:

    expand_document(doc, options) -> expanded_doc, dependency_files

`doc` is a Pandoc document. `options` supplies the root input filename, content-root directory, default reader-format string, reader options, and whether included headers need the private edit-link marker. `dependency_files` is the unique ordered list of absolute normalized local files read during expansion, including the root input. Per-call state must be local so processing two documents does not leak the previous include stack, metadata, or automatic-shift state.

`theme/include-files.lua` is the supported `--lua-filter` entry point and translates Pandoc's input information and private settings into those options. It returns normal Pandoc filter tables and adds dependency-report metadata only in scanner mode. Use APIs available in the Docker image and standard Lua file I/O; do not require a new Lua package manager or invoke a shell to read include filenames.

In `scripts/python/markdown_includes.py`, provide a result object and shared parser with this shape:

    @dataclass(frozen=True)
    class ParsedMarkdown:
        document: dict
        dependencies: tuple[Path, ...]

    def read_expanded_markdown(
        markdown_path: Path,
        content_root: Path,
        markdown_format: str = "markdown-example_lists",
    ) -> ParsedMarkdown:
        ...

In `scripts/python/generate_include_deps.py`, provide `collect_include_dependencies(content_root: Path) -> dict[Path, tuple[Path, ...]]`, plus deterministic Make rendering and atomic writing. The CLI accepts `--content-root`, `--output`, and `--inventory-only`; normal mode writes the graph, while inventory-only updates `build/include-deps/documents.json` without invoking Pandoc. The Make recipes own the checked-stamp update after normal mode succeeds.

Use Python's standard library and existing Pandoc/uv/Docker infrastructure. No new third-party Python runtime dependency is expected. If one proves necessary, document the reason here and add it to this tools repository's normal `pyproject.toml` and `uv.lock`, rather than relying on ad hoc installation flags.

Revision note (2026-12-02): Created this plan after the user chose a locally maintained vendored filter because upstream contributions are difficult to authorize. The plan includes the discovered dependency-scanner, generated-image-path, and edit-link interactions so implementing inclusion does not leave the existing build workflow incomplete.

Revision note (2026-12-02, implementation): Recorded the passing baseline and clarified automatic-shift scope. Tests demonstrated that lexical collapse of `..` is required in addition to Pandoc normalization.

Revision note (2026-12-02, integration): Completed all implementation milestones and reviewed the changed goldens. Recorded Make compatibility fixes, Docker test-fixture synchronization, and PDF text evidence; full pre-commit validation is running.

Revision note (2026-12-02, completion): Recorded passing full-suite results, reviewed output differences, retained limitations, and concrete dependency/error evidence. All implementation milestones are complete.
