---
paths:
  - "ide/**"
  - "src/oku/changes.py"
  - "src/oku/cli.py"
---

# Editor preview

Each line is a rule in force and the test that holds it. Before changing what a line covers, read its
`why`; the text there has the failure and the measurement.


## oku preview and the editor protocol

- `oku preview` is a contract with code outside this package, and the JSON it prints is the contract. Held by `test_preview.py`. [why](../../kit-rules/editor-preview.md#oku-preview-is-a-contract-with-code-outside-this-package-and)
- A tree's `index.html` previews as the page it is the door to. [why](../../kit-rules/editor-preview.md#a-tree-s-index-html-previews-as-the-page-it-is-the-door-to)
- A front door speaks the tree's language, and every page leads back to it. Held by `test_front_door.py`. [why](../../kit-rules/editor-preview.md#a-front-door-speaks-the-tree-s-language-and-every-page-leads)
- What an editor offers an author is what `oku check` accepts. [why](../../kit-rules/editor-preview.md#what-an-editor-offers-an-author-is-what-oku-check-accepts)
- Protocol 6 hands an editor the rest of what an author types by hand. Held by `test_preview.py`. [why](../../kit-rules/editor-preview.md#protocol-6-hands-an-editor-the-rest-of-what-an-author-types-)
- A save in a served tree costs what reading titles costs, not what building pages costs. Held by `test_file_closure.py`. [why](../../kit-rules/editor-preview.md#a-save-in-a-served-tree-costs-what-reading-titles-costs-not-)
- An editor's check is `oku check` on the buffer, inside its tree. Held by `test_preview.py`. [why](../../kit-rules/editor-preview.md#an-editor-s-check-is-oku-check-on-the-buffer-inside-its-tree)
- An edit re-renders the blocks it touched and no others. Held by `test_update_in_place.py`. [why](../../kit-rules/editor-preview.md#an-edit-re-renders-the-blocks-it-touched-and-no-others)
- A page inside an editor opens files in the editor. Held by `test_host_hook.py`. [why](../../kit-rules/editor-preview.md#a-page-inside-an-editor-opens-files-in-the-editor)
- A page beside an editor knows the source line of every block, and keeps it out of the markup. Held by `test_source_lines.py`. [why](../../kit-rules/editor-preview.md#a-page-beside-an-editor-knows-the-source-line-of-every-block)
- And the reader's scrolls go back, the page's own never do. Held by `test_source_lines.py`. [why](../../kit-rules/editor-preview.md#and-the-reader-s-scrolls-go-back-the-page-s-own-never-do)
