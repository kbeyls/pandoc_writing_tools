# pandoc_writing_tools

This repository provides tools to write markdown documents, which are then built
to various output formats with Pandoc. It extends standard markdown by using
Pandoc's Lua filter system to add features like figure numbering,
cross-references, index entries, mini-TOCs, tracking TODOs, and more.

This repository evolved from the tools that were built to create
[llsoftsecbook](https://llsoftsec.github.io/llsoftsecbook/), but is designed to
be reusable for other content projects.

<!--TOC-->

- [Quick start](#quick-start)
  - [Adding Python dependencies in a content repository](#adding-python-dependencies-in-a-content-repository)
- [Output formats](#output-formats)
- [Features, implemented as Lua filters](#features-implemented-as-lua-filters)
  - [Figures, examples, definitions, and section references (fignos.lua)](#figures-examples-definitions-and-section-references-fignoslua)
  - [Index entries (index.lua)](#index-entries-indexlua)
  - [Mini table of contents (toc.lua)](#mini-table-of-contents-toclua)
  - [Feedback buttons (add\_feedback\_buttons.lua)](#feedback-buttons-add_feedback_buttonslua)
  - [Markup TODOs (markup\_todo.lua)](#markup-todos-markup_todolua)
  - [Features only for HTML output](#features-only-for-html-output)
    - [Clickable headers (clickable\_headers.lua)](#clickable-headers-clickable_headerslua)
    - [Convert to sidenote (convert\_to\_sidenote.lua)](#convert-to-sidenote-convert_to_sidenotelua)
    - [Optional: markup\_issue.lua](#optional-markup_issuelua)
    - [Optional: add\_edit\_to\_headers.lua](#optional-add_edit_to_headerslua)
  - [Generate Confluence content (confluence.lua)](#generate-confluence-content-confluencelua)
  - [Confluence uploads (upload\_to\_confluence.py)](#confluence-uploads-upload_to_confluencepy)
- [Incremental dependency tracking](#incremental-dependency-tracking)
- [Contributing](#contributing)
  - [AI-assisted contribution policy](#ai-assisted-contribution-policy)

<!--TOC-->

## Quick start

0. Make sure you have Docker installed and running.
1. Clone this repository and its submodules:

   ```shell
   git clone --recursive https://github.com/kbeyls/pandoc_writing_tools.git
   ```

2. Build the feature demo:

   ```shell
   cd pandoc_writing_tools/examples/feature-demo
   ./build_with_docker.sh all
   ```

3. Open the generated HTML, PDF, and other files in
   `examples/feature-demo/build/` to see the various features in action.

4. Choose how you want to start your own writing project.

   You only need one of these paths. Start inside this checkout for quick
   experimentation; use a standalone content repository for a real writing
   project that should live in its own git repository.

   **Path A: inside this checkout**

   Use this if you want another example project next to `feature-demo`. Copy
   the feature demo to a sibling directory under `examples/`:

   ```shell
   cd ../..
   cp -R examples/feature-demo examples/my-writing
   rm -rf examples/my-writing/build
   ```

   Then edit `examples/my-writing/build_with_docker.sh` so the Docker command
   passes `-C examples/my-writing "$@"` instead of
   `-C examples/feature-demo "$@"`. Adapt the files under
   `examples/my-writing/src/`, especially the metadata at the top of the
   markdown file:

   - `title`
   - `contact-email`
   - `github-repo`
   - `edit-source-file`
   - `edit-url-base`
   - `bibliography`

   You can keep `src/feature-demo.md` while experimenting, or rename the
   markdown and bibliography files. If you rename them, update matching
   metadata such as `bibliography`, `edit-source-file`, and `edit-url-base`.

   **Path B: standalone content repository**

   Use this if your writing project should live outside this repository. Copy
   the feature demo to the location where your content repository should live,
   initialize that repository, and add `pandoc_writing_tools` as a submodule:

   ```shell
   cd /path/where/you/want/the/content/repository
   cp -R /path/to/pandoc_writing_tools/examples/feature-demo my-writing
   cd my-writing
   rm -rf build
   git init
   git submodule add https://github.com/kbeyls/pandoc_writing_tools.git pandoc_writing_tools
   git submodule update --init --recursive
   ```

   In the copied `Makefile`, point `TOOLS_ROOT` at the tools submodule and keep
   `CONTENT_ROOT` pointed at the content repository that contains your `src/`
   directory:

   ```make
   TOOLS_ROOT := $(CURDIR)/pandoc_writing_tools
   CONTENT_ROOT := $(CURDIR)

   HTML_ISSUE_LINKS = 1
   HTML_EDIT_LINKS = 1

   include $(TOOLS_ROOT)/Makefile
   ```

   Replace the copied `build_with_docker.sh` with this thin wrapper:

   ```shell
   #!/bin/sh
   set -e

   CONTENT_ROOT="$(cd "$(dirname "$0")" && pwd)"
   exec "${CONTENT_ROOT}/pandoc_writing_tools/docker/build_content_with_docker.sh" \
     --content-root "${CONTENT_ROOT}" -- "$@"
   ```

   Git-derived metadata such as `VERSION` and `LAST_UPDATED` is computed from
   the closest `.git` directory when walking up from `CONTENT_ROOT`, so commit
   your initial content before relying on those fields.

5. After completing either path, build and inspect the generated documentation:

   ```shell
   ./build_with_docker.sh all
   ```

   If you kept the `feature-demo.md` filename, verify that the build produced
   files such as `build/feature-demo.html`, `build/feature-demo.pdf`,
   `build/feature-demo.xhtml`, `build/feature-demo.docx`,
   `build/feature-demo.pptx`, and `build/feature-demo.eml`. If you renamed the
   markdown source, the output files use that new stem instead.

### Adding Python dependencies in a content repository

Repositories that use only the Python packages provided by
`pandoc_writing_tools` need neither `pyproject.toml` nor `uv.lock`. If your
content repository has Python helpers with additional dependencies, manage and
commit both files, for example:

```shell
uv init --bare                 # only when starting a new Python project
uv add <package>
git add pyproject.toml uv.lock
./build_with_docker.sh
```

The Docker helper detects the two files and builds the additional dependency
layer automatically; no separate Dockerfile is needed in the content repo.  For
more details, see [Docker builds and customization](docs/docker-builds.md).

## Output formats

Outputs are written under `build/` in the content repository:

- HTML: `build/*.html`
- PDF: `build/*.pdf`
- Confluence XHTML: `build/*.xhtml`
- DOCX: `build/*.docx`
- PPTX: `build/*.pptx`
- EML (HTML email with inline images): `build/*.eml`
- Pandoc native AST: `build/*.native`
- LaTeX: `build/*.tex`

## Features, implemented as Lua filters

This section describes the Lua filters provided in `theme/`, what features
they provide, and how to use those features in your markdown source.

All of these features are present in
`examples/feature-demo/src/feature-demo.md`, which you can refer to for a
complete demo of the syntax.

### Including Markdown files (include-files.lua)

Use an `include` code block to insert another file's content:

````markdown
```{.include}
parts/background.md
parts/results.md
```
````

Each line names a local file relative to the file containing the directive.
Nested includes use the nested file's directory. Blank lines and lines starting
with `//` after whitespace are ignored; filenames may contain spaces. Put
fragments in a subdirectory such as `src/parts/` so Make does not treat them as
standalone documents. The same fragment may be included more than once.

To shift all headings in a fragment, add `shift-heading-level-by=1` to the code
block's attributes. A level-one heading then becomes level two. Nested shifts
accumulate. With root metadata `include-auto: true`, a directive without an
explicit shift uses the preceding heading level in its containing file (zero
before any heading). A child's headings do not change its parent's context.
Invalid shifts, levels outside 1–6, missing files, and recursive chains fail the
build with the include chain. A depth limit of 64 also bounds path-alias loops.

Fragments use the build's `markdown-example_lists` reader. A block may specify
`format=rst` or another text-based Pandoc reader; nested blocks without a format
use the normal Markdown default. Fragment metadata is discarded, so bibliography
settings belong in the root document. Citations, section references, numbering,
and TOCs work across fragments. Reference-link and footnote definitions stay
within their own parsed file, and duplicate heading IDs are not renamed.

Local links and images in fragments are relative to the fragment. URI targets
and links such as `#section` are preserved. For generated images, `src/img/...`
and `build/img/...` explicitly refer to the content repository's image trees.
A relative image path resolving into `src/img/` is also mapped to `build/img/`;
omit the extension to get the normal format-specific SVG/PDF/PNG conversion.
Other fragment-local images are used directly. Root-document image conventions
remain the same.

All publication outputs and `.transformed.native` expand includes before other
filters; raw `.native` retains the original directive. HTML edit buttons remain
accurate for main-file headings and are omitted for fragment headings. Document
`VERSION` and `LAST_UPDATED` still describe the main file's Git history.

Normal Make builds enable inclusion automatically. Direct Pandoc invocations
can use `--lua-filter /path/to/pandoc_writing_tools/theme/include-files.lua`
and `-M pwt-content-root=/path/to/content-repository`. Includes require exactly
one named input file; stdin and multiple input files are unsupported when they
contain include directives.

The filter is a locally maintained, pinned copy of
[pandoc-ext/include-files](https://github.com/pandoc-ext/include-files).
Builds need no download or additional submodule. See
[`vendor/include-files/UPSTREAM.md`](vendor/include-files/UPSTREAM.md) for its
license, provenance, local changes, and update procedure.

### Figures, examples, definitions, and section references (fignos.lua)

This script provides the ability to create numbered figures, examples and
definition environments, and to reference them from the text. It also provides
referring to sections.

```markdown
![A demo figure](img/demo-figure.svg){#fig:demo}
See Figure [@fig:demo] for details.
```

Examples and definitions:

```markdown
::: {#ex:demo .example caption="Demo example"}
Example content.
:::

::: {#def:demo .definition caption="Demo definition"}
Definition content.
:::

See Example [@ex:demo] and Definition [@def:demo].
```

Section references:

```markdown
# Overview {#sec:overview}
See section [@sec:overview].
```

Numbered references are the default, but can also show the section title, or
both the number and title:

```markdown
# A detailed overview of the system {#sec:overview ref-title="system overview"}

See section [@sec:overview]{ref-style=number}.
See section [@sec:overview]{ref-style=title}.
See section [@sec:overview]{ref-style=number-title}.
```

These render as `1`, `“system overview”`, and `1 (“system overview”)`. The
optional `ref-title` header attribute gives references a concise title when the
heading itself is long. Without it, title-bearing references use the complete
heading text.

A document can select `number`, `title`, or `number-title` as the default in its
YAML metadata:

```yaml
---
section-reference-style: number-title
---
```

An individual `ref-style` overrides the document setting. If the setting is
absent, unadorned `@sec:` references continue to use `number`. Citation prefixes
remain visible; because the style attribute belongs to an outer span, use nested
brackets for a prefixed styled reference, for example
`[[see @sec:overview]]{ref-style=title}`.

For deliberately one-off wording, an ordinary Markdown link such as
`[the introductory discussion](#sec:overview)` remains available. Unlike an
`@sec:` reference, its text is not updated from the target heading and the
section-reference filter does not validate its target.

### Index entries (index.lua)

This lua filter allows you to mark index entries in the text, which are then
collected and emitted in an index div. The simplest usage is to just add
`.index` spans around the relevant text and add an index div somewhere in the
document. The filter will collect all `.index` spans and emit them as entries in
the index div. You can also specify an `entry` attribute on the span to
customize the index entry text, and use `!` to create nested entries.

```markdown
The [widget]{.index} is useful.
A [concept]{.index entry="idea"} can be renamed.
Nested entries: The widget is [blue]{.index entry="widget!blue"}.
Multiple entries: [αβ]{.index entry="alpha;beta"}.

::: {#index}
:::
```

### Mini table of contents (toc.lua)

Insert a div that will contain a full or partial table of contents, requested
with the `toc-list-top-level` and `toc-list-entry-levels` attributes. The filter
will populate the div with a nested list of links to the headers in the document
that match the specified levels. For example, to insert a mini-TOC that includes
H2 and H3 headers under the "Overview" section:

```markdown
::: {toc-list-top-level=#sec:overview toc-list-entry-levels=2-3}
:::
```

For a table of contents covering the entire document, set `toc-list-top-level`
to an empty string. This starts collection at the beginning of the document:

```markdown
::: {toc-list-top-level="" toc-list-entry-levels=1-3}
:::
```

### Feedback buttons (add_feedback_buttons.lua)

Adds feedback buttons to H1/H2 headers. Requires metadata:

```yaml
contact-email: docs@example.com
```

`VERSION` is provided by the build tooling, and `title` is taken from the
front matter.

### Markup TODOs (markup_todo.lua)

Often while writing a document you want to mark TODO items in the text. Using
TODOs often helps you with overcoming writer's block. If there is just one thing
you can't put into words yet, just leave a TODO, which unblocks you and helps
you to continue writing.

This filter provides a way to do that, and to have them rendered in a consistent
way across output formats.

Inline and block TODOs:

```markdown
Please [fix this]{.todo}.

::: {.TODO}
Block TODO content.
:::
```

### Features only for HTML output

#### Clickable headers (clickable_headers.lua)

Adds a self-link anchor to headers in HTML. No extra syntax required.

#### Convert to sidenote (convert_to_sidenote.lua)

Footnotes become HTML sidenotes:

```markdown
This sentence has a note.[^1]

[^1]: Footnote content.
```

#### Optional: markup_issue.lua

Enables GitHub issue links for `.issue` spans. Requires metadata:

```yaml
github-repo: https://github.com/example/repo
```

Enable by setting `HTML_ISSUE_LINKS=1` before including the tools Makefile, or
on the command line:

```shell
make html HTML_ISSUE_LINKS=1
```

#### Optional: add_edit_to_headers.lua

Adds an edit link to each header. Required metadata (build fails if missing):

```yaml
edit-source-file: src/feature-demo.md
edit-url-base: https://github.com/example/repo/edit/main/src/feature-demo.md
```

Enable by setting `HTML_EDIT_LINKS=1` before including the tools Makefile, or
on the command line:

```shell
make html HTML_EDIT_LINKS=1
```

### Generate Confluence content (confluence.lua)

Used by the `xhtml` build target to emit Confluence storage format. This xhtml
output can be uploaded via the Confluence REST API and rendered properly on
Confluence pages. The `scripts/python/upload_to_confluence.py` script provides
an example of how to do that.

Images default to 440 pixels wide in Confluence output. Use the optional
`confluence-width` image attribute to make an image either smaller or larger:

```markdown
![Compact overview](build/img/overview){confluence-width=220px}
![Wide architecture](build/img/architecture){confluence-width=880px}
```

The value must be a positive integer followed by lowercase `px`. It controls
both ordinary Confluence image attachments and automatically generated draw.io
diagrams. Other output formats retain their own sizing behavior; use their
normal Pandoc attributes, such as `width=50%`, when needed.

### Confluence uploads (upload_to_confluence.py)

Build the Confluence XHTML output, which can then be uploaded to Confluence
using the upload script with a Confluence PAT stored in an environment variable:

```shell
./build_with_docker.sh xhtml
uv run --project pandoc_writing_tools scripts/python/upload_to_confluence.py \
  --url https://<space>.atlassian.net/wiki \
  --env_token CONFLUENCE_TOKEN \
  --pageid 12345 \
  --file build/feature-demo.xhtml \
  --dry-run
```

Notes:

- `--dry-run` writes a prepared `.dryrun.confluence.xhtml` file and skips all
  remote updates. Use `--dry-run-output` to override the output path.
- Images referenced in the XHTML are uploaded as attachments and rewritten to
  Confluence attachment links.
- Graphviz images whose DOT sources contain links are uploaded automatically as
  interactive draw.io diagrams on Confluence Server/Data Center. This requires
  the draw.io app on the target server; Confluence Cloud is not supported by
  this integration yet.
- If `build/<name>.pdf` or `build/<name>.html` exists next to the XHTML file,
  those formats are uploaded as attachments and linked in the page.
- Inline comments are reattached on a best-effort basis (exact match first,
  then a position-based fallback).

## Incremental dependency tracking

The shared Makefile automatically derives per-document dependencies for inputs
that are often shared across many documents. Authors can add image references
and citations in Markdown without manually updating Makefile prerequisites.

`scripts/python/generate_include_deps.py` records transitive Markdown includes
in `build/.include-deps.mk`. Editing a fragment rebuilds its consumers. The image
and bibliography scanners use the same Lua expansion as rendering, so nested
images and citations participate in dependency tracking too. A small root-file
inventory detects added and removed documents; unchanged builds do not rerun
Pandoc or the full dependency scanners. A pure `make clean` skips scanning,
even when an include is broken.

`scripts/python/generate_image_deps.py` parses the Markdown documents with
Pandoc JSON and writes `build/.image-deps.mk`. That generated Make include
records which local images each document references, including images resolved
through the configured default image extensions.

`scripts/python/generate_bib_deps.py` writes one bibliography fingerprint per
document under `build/bib-deps/`. Each fingerprint contains the normalized
bibliography entries selected by that document's citations. When a shared
`.bib` file changes, Make reruns the fingerprint generator for affected
documents, but unchanged fingerprints keep their mtimes so unrelated document
outputs remain up to date.

These generated dependency files live under `build/` and should not be
committed. Delete `build/` to regenerate them from scratch.

### Image sources and logical references

Keep source images in `src/img/`; generated images belong in `build/img/` and
should not be committed. For source formats that the build can render in
several ways, use an extensionless logical path in Markdown:

```markdown
![Component flow](build/img/component-flow)
```

Pandoc then selects SVG for HTML, PDF for LaTeX/PDF, and PNG for Confluence,
Word, PowerPoint, native, and email outputs. The shared Makefile generates the
selected file automatically.

The supported source conventions are:

| Source in `src/img/` | Markdown reference | Build behavior |
|---|---|---|
| `component-flow.svg` | `build/img/component-flow` | Copies SVG and uses Inkscape to produce PDF and PNG. |
| `component-flow.excalidraw.svg` | `build/img/component-flow` | Preserves the editable Excalidraw filename while omitting `.excalidraw` from generated filenames; copies SVG and uses Inkscape for PDF and PNG. |
| `component-flow.dot` | `build/img/component-flow` | Uses Graphviz to render SVG, PDF, and PNG directly. |
| `photo.png`, `photo.jpg`, or `photo.jpeg` | Include the extension, such as `build/img/photo.png`. | Copies the bitmap without converting it to other formats. |

The feature demo shows the Excalidraw and Graphviz conventions together in its
[Images section](examples/feature-demo/src/feature-demo.md), backed by
[`demo-excalidraw.excalidraw.svg`](examples/feature-demo/src/img/demo-excalidraw.excalidraw.svg)
and
[`demo-graphviz.dot`](examples/feature-demo/src/img/demo-graphviz.dot).

Clickable Graphviz regions are preserved automatically on Confluence
Server/Data Center. Use the normal extensionless DOT-backed image syntax:

```markdown
![Component flow](build/img/component-flow)
```

Put each target URL and optional hover text in the DOT source so links have a
single source of truth:

```dot
service [
  label="Service"
  URL="https://example.com/service"
  tooltip="Service documentation"
]
```

Other output formats are unchanged: HTML uses SVG, LaTeX/PDF uses PDF, and
Office and email outputs use PNG. For Confluence, Make additionally generates
an uncompressed `.drawio` file containing the Graphviz SVG as a vector
background and transparent linked regions derived from Graphviz's image map.
The upload script publishes that file using the installed Server/Data Center
draw.io attachment convention and uses the normal PNG as its preview.

The linked regions use rectangular bounds around Graphviz's `rect`, `circle`,
and `poly` image-map areas. This is exact for rectangular nodes and may make a
small amount of transparent space around ellipses or polygons clickable. Use
`--dry-run` to inspect the generated macro and attachment list before uploading.
Add the `.no-drawio` class when a linked DOT image should remain an ordinary
PNG attachment on Confluence:

```markdown
![Component flow](build/img/component-flow){.no-drawio}
```

Generated variants can also be requested directly. Make's image targets use
absolute paths, so invoke them from the content repository root as follows:

```shell
make "$(pwd)/build/img/component-flow.svg"
make "$(pwd)/build/img/component-flow.pdf"
make "$(pwd)/build/img/component-flow.png"
make "$(pwd)/build/img/component-flow.drawio"
```

Native SVG and Excalidraw conversion requires Inkscape. Native DOT conversion
requires Graphviz's `dot` executable; set
`GRAPHVIZ_DOT=/path/to/dot` on the Make command line when it is not on `PATH`
or when a specific Graphviz installation is required. The Docker image includes
both Inkscape and Graphviz.

## Contributing

Developer notes, regression testing, and golden update guidance live in
[`CONTRIBUTING.md`](CONTRIBUTING.md).

### AI-assisted contribution policy

The AI tool use policy for this project is inspired by the [LLVM AI Tool Use
Policy](https://llvm.org/docs/AIToolPolicy.html). Basically: contributors can
use whatever tools they would like to craft their contributions, but there must
be a human in the loop. Contributors must read and review all LLM-generated
code or text before they ask other project members to review it. The
contributor is always the author and is fully accountable for their
contributions. Contributors should be sufficiently confident that the
contribution is high enough quality that asking for a review is a good use of
scarce maintainer time, and they should be able to answer questions about their
work during review.
