---
paths:
  - "src/oku/**"
  - "kit/schema/**"
  - "kit/renderer.js"
  - "skill/**"
  - "pyproject.toml"
---

# The CLI, the page format and the build

Each line is a rule in force and the test that holds it. Before changing what a line covers, read its
`why`; the text there has the failure and the measurement.


## Build, manifests, front-matter, checks, vendoring

- A kit.json governs its whole tree, and the language was the one thing reading it that asked the page's own directory. Held by `test_languages.py`. [why](../../kit-rules/build-and-format.md#a-kit-json-governs-its-whole-tree-and-the-language-was-the-o)
- A translation is the same page, not another page. [why](../../kit-rules/build-and-format.md#a-translation-is-the-same-page-not-another-page)
- A manifest path is in URL space, and `source` is not. Held by `test_url_safe_paths.py`. [why](../../kit-rules/build-and-format.md#a-manifest-path-is-in-url-space-and-source-is-not)
- Match the manifest path by SUFFIX, never by equality. [why](../../kit-rules/build-and-format.md#match-the-manifest-path-by-suffix-never-by-equality)
- Every standalone page inlines the manifest. [why](../../kit-rules/build-and-format.md#every-standalone-page-inlines-the-manifest)
- "Standalone" is how the file carries the kit, not how many files there are. Held by `test_standalone_site_tree.py`. [why](../../kit-rules/build-and-format.md#standalone-is-how-the-file-carries-the-kit-not-how-many-file)
- No auto-redirect on load. Held by `test_language_follows_the_page.py`. [why](../../kit-rules/build-and-format.md#no-auto-redirect-on-load)
- A built page says what it was built from. Held by `test_build_provenance.py`. [why](../../kit-rules/build-and-format.md#a-built-page-says-what-it-was-built-from)
- Front-matter is `title` + `summary`. [why](../../kit-rules/build-and-format.md#front-matter-is-title-summary)
- Presentation rules live in `oku check`, not in prose. Held by `test_check.py`. [why](../../kit-rules/build-and-format.md#presentation-rules-live-in-oku-check-not-in-prose)
- Visuals are ranked, and the ranking is in the briefing. [why](../../kit-rules/build-and-format.md#visuals-are-ranked-and-the-ranking-is-in-the-briefing)
- A file the page points at travels with the page. Held by `test_build_carries_assets.py`. [why](../../kit-rules/build-and-format.md#a-file-the-page-points-at-travels-with-the-page)
- And it travels only as far as the project owns it. Held by `test_build_carries_assets.py`. [why](../../kit-rules/build-and-format.md#and-it-travels-only-as-far-as-the-project-owns-it)
- And a code the check emits is a code `docs/cli.md` explains. Held by `test_authority_agreement.py`. [why](../../kit-rules/build-and-format.md#and-a-code-the-check-emits-is-a-code-docs-cli-md-explains)
- `oku build` runs the checks `oku check` runs — it did not, and the gap was the whole point of one of them. [why](../../kit-rules/build-and-format.md#oku-build-runs-the-checks-oku-check-runs-it-did-not-and-the-)
- And its severity follows what can be known, which is the reason it could not just be switched on. Held by `test_authority_agreement`. [why](../../kit-rules/build-and-format.md#and-its-severity-follows-what-can-be-known-which-is-the-reas)
- A project may declare .gitignore its skip list, and must ask for it. [why](../../kit-rules/build-and-format.md#a-project-may-declare-gitignore-its-skip-list-and-must-ask-f)
- Off by default, and that is the load-bearing part. Held by `test_gitignored_walk.py`. [why](../../kit-rules/build-and-format.md#off-by-default-and-that-is-the-load-bearing-part)
- A word a reader might also write cannot be a string-table key. Held by `test_i18n_coverage.py`. [why](../../kit-rules/build-and-format.md#a-word-a-reader-might-also-write-cannot-be-a-string-table-ke)
- A path in a document is a thing the reader can look inside. [why](../../kit-rules/build-and-format.md#a-path-in-a-document-is-a-thing-the-reader-can-look-inside)
- The build carries what the carried files reference. [why](../../kit-rules/build-and-format.md#the-build-carries-what-the-carried-files-reference)
- And the images a carried file shows travel by its place too. Held by `test_viewed_file_images.py`. [why](../../kit-rules/build-and-format.md#and-the-images-a-carried-file-shows-travel-by-its-place-too)
- And a viewed file's `.md` link is that file's, not the page's. [why](../../kit-rules/build-and-format.md#and-a-viewed-file-s-md-link-is-that-file-s-not-the-page-s)
- The full path is derived, never shipped. Held by `test_file_viewer.py`. [why](../../kit-rules/build-and-format.md#the-full-path-is-derived-never-shipped)
- A shared page carries only itself, and what it reaches. Held by `test_pack.py`. [why](../../kit-rules/build-and-format.md#a-shared-page-carries-only-itself-and-what-it-reaches)
- A host with many packages serves one kit: `oku kit export` + `oku pack --kit <export> --kit-url /k/`. Held by `test_pack_shared_kit.py`. [why](../../kit-rules/build-and-format.md#a-host-with-many-packages-serves-one-kit-oku-kit-export-oku-)
- Print is looked at, sheet by sheet. Held by `test_pdf.py`. [why](../../kit-rules/build-and-format.md#print-is-looked-at-sheet-by-sheet)
- mermaid and Prism are fetched once, not per page. [why](../../kit-rules/build-and-format.md#mermaid-and-prism-are-fetched-once-not-per-page)
- mermaid is one release, named by its bytes. Held by `test_vendor_pins.py`. [why](../../kit-rules/build-and-format.md#mermaid-is-one-release-named-by-its-bytes)
- A page asks for the grammars it uses, and only for those. [why](../../kit-rules/build-and-format.md#a-page-asks-for-the-grammars-it-uses-and-only-for-those)
- The tree says which grammars it needs. [why](../../kit-rules/build-and-format.md#the-tree-says-which-grammars-it-needs)
- The kit stops asking for what it cannot serve. [why](../../kit-rules/build-and-format.md#the-kit-stops-asking-for-what-it-cannot-serve)
- `src/oku/prism_catalog.json` is what makes both decidable. Held by `test_prism_catalog.py`. [why](../../kit-rules/build-and-format.md#src-oku-prism-catalog-json-is-what-makes-both-decidable)
- An unclosed code fence takes the rest of the page with it, and now says so. Held by `test_check.py`. [why](../../kit-rules/build-and-format.md#an-unclosed-code-fence-takes-the-rest-of-the-page-with-it-an)
- They are deliberately NOT inlined. Held by `test_vendor_offline.py`. [why](../../kit-rules/build-and-format.md#they-are-deliberately-not-inlined)
- The typefaces are vendored too, and they have no CDN behind them. Held by `test_fonts_are_local.py`. [why](../../kit-rules/build-and-format.md#the-typefaces-are-vendored-too-and-they-have-no-cdn-behind-t)
- `__okuVendorPath()` is a function; `window.__okuVendorBase` is a string. [why](../../kit-rules/build-and-format.md#okuvendorpath-is-a-function-window-okuvendorbase-is-a-string)
- Seven sources decide what a block kind is, and they cannot see each other. Held by `test_authority_agreement.py`. [why](../../kit-rules/build-and-format.md#seven-sources-decide-what-a-block-kind-is-and-they-cannot-se)
- The check resolves a registry reference the way the runtime does, or it is checking a different page. Held by `test_check.py`. [why](../../kit-rules/build-and-format.md#the-check-resolves-a-registry-reference-the-way-the-runtime-)
- `info-tip` is a fence now. [why](../../kit-rules/build-and-format.md#info-tip-is-a-fence-now)

## HTML islands, inline tags, links, heading ids

- HTML islands build on the kit. [why](../../kit-rules/islands-and-markdown.md#html-islands-build-on-the-kit)
- A tag the kit calls inline is a tag the kit draws. Held by `test_inline_html.py`. [why](../../kit-rules/islands-and-markdown.md#a-tag-the-kit-calls-inline-is-a-tag-the-kit-draws)
- A link in a payload goes where the same link in prose goes. Held by `test_payload_links_to_pages.py`. [why](../../kit-rules/islands-and-markdown.md#a-link-in-a-payload-goes-where-the-same-link-in-prose-goes)
- A link's words may hold brackets, and a bare address is a link. Held by `test_link_text_and_bare_urls.py`. [why](../../kit-rules/islands-and-markdown.md#a-link-s-words-may-hold-brackets-and-a-bare-address-is-a-lin)
- A viewed document is read, not run. [why](../../kit-rules/islands-and-markdown.md#a-viewed-document-is-read-not-run)
- A `<style>` is confined rather than dropped. Held by `test_viewed_document_is_inert.py`. [why](../../kit-rules/islands-and-markdown.md#a-style-is-confined-rather-than-dropped)
- A blank line ends an island's BLOCK, never its element. Held by `test_html_island_spans_blank_lines.py`. [why](../../kit-rules/islands-and-markdown.md#a-blank-line-ends-an-island-s-block-never-its-element)
- A typed fence inside an island splits the island's own block. Held by `test_check.py`. [why](../../kit-rules/islands-and-markdown.md#a-typed-fence-inside-an-island-splits-the-island-s-own-block)
- Multi-line code inside an island is a `<pre>`, never `<br>`. [why](../../kit-rules/islands-and-markdown.md#multi-line-code-inside-an-island-is-a-pre-never-br)
- A heading's id is one rule, computed in three places. Held by `test_heading_slug.py`. [why](../../kit-rules/islands-and-markdown.md#a-heading-s-id-is-one-rule-computed-in-three-places)
- Never do index arithmetic on a case-folded copy. Held by `test_search_excerpt.py`. [why](../../kit-rules/islands-and-markdown.md#never-do-index-arithmetic-on-a-case-folded-copy)
