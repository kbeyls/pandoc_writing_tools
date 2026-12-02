<!-- SPDX-FileCopyrightText: 2026 Arm Limited and/or its affiliates <open-source-office@arm.com> -->
<!-- SPDX-License-Identifier: MIT -->

# Vendored include-files

Source: <https://github.com/pandoc-ext/include-files>

Revision: `0d2280517d1d73544739593e549ef7567ce968b5`

The original `include-files.lua` is by Albert Krewinkel (2019–2021).
`LICENSE` is copied unchanged from the same revision, with its Pandoc Extensions
copyright notice. Both are MIT licensed. Local changes are maintained here;
ordinary builds need no network access, fork, or upstream contribution.

The public entry point is `theme/include-files.lua`. The vendored module retains
the upstream CodeBlock → read → recursive expansion → heading-shift approach,
with these local changes:

- An explicit per-document API, reader flavor, content root, and dependency list.
- Relative includes start from the containing file, including the root file.
- Missing/read/parse errors, recursive chains, and excessive depth are fatal.
- Files close before parsing; state is local to one expansion.
- Top-down traversal observes headings in source order. Automatic shift context
  is local to each file and is restored on returning from an include, as upstream
  intended. Explicit shifts win; resulting levels must be 1–6.
- Blank and indented comment lines are ignored; paths may contain spaces.
- URI-aware asset rebasing happens before recursion, preventing double rebasing.
  Generated images retain the tools' `src/img` and `build/img` conventions.
- Optional private heading markers let HTML omit fragment edit buttons without
  changing the main document's line mapping.

To update, clone upstream into a scratch directory, check out the desired full
revision, and compare its source and license with this pinned original using
`git diff 0d2280517d1d73544739593e549ef7567ce968b5 <new-revision> -- include-files.lua LICENSE`.
Apply reviewed upstream changes without losing the local behavior, update this
record, and run REUSE lint, the fast tests, and Docker regression tests listed
in `AGENTS.md`. Do not replace the local module blindly or fetch it at runtime.
