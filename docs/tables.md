---
title: Tables
eyebrow: Reference · tables
order: 22
summary: table primitive — flat rows, grouped rows, chip filters, board / kanban view, sticky headers, column resize.
parent: reference
---

## Table primitive {#tables}

### table {#table}

First-class JSON table. Two shapes: flat `rows` or grouped `groups`. Renders into a real `<table>` plus a runtime control bar (filter input, stats counter, Table / List / Cards view toggle, sticky header, full-width auto-fit). Object-form headers and cells declare chip filters with multi-valued cells; groups are collapsible. A header's `status` map turns a column's values into colour-coded status pills (`good` / `warn` / `bad` / `info` / `neutral`) — the author maps their own values, so the colour language stays locale-neutral.

### Flat rows {#tables-flat}

```oku-example
{"code":{"k":"code","src":"{\n  \"kind\": \"table\",\n  \"headers\": [\n    \"Stage\",\n    { \"label\": \"Status\",\n      \"status\": { \"done\": \"good\", \"in-progress\": \"warn\", \"queued\": \"neutral\" } },\n    \"Duration\"\n  ],\n  \"rows\": [\n    [\"Plan\",  \"done\",         \"1d\"],\n    [\"Build\", \"done\",         \"3d\"],\n    [\"Test\",  \"in-progress\",  \"2d\"],\n    [\"Ship\",  \"queued\",       \"—\"]\n  ]\n}","lang":"json"},"output":{"k":"table","headers":["Stage",{"label":"Status","status":{"done":"good","in-progress":"warn","queued":"neutral"}},"Duration"],"rows":[["Plan","done","1d"],["Build","done","3d"],["Test","in-progress","2d"],["Ship","queued","—"]]}}
```

### Bars and small lines in a column {#tables-show}

A header with `show` draws its column. `"bar"` puts a bar beside each number; `"line"` turns a list of numbers into a small line. The numbers stay text, so sorting, filtering, both copies and the other three views work as before.

```oku-example
{"code":{"k":"code","src":"```oku-table\n{\n  \"headers\": [\n    \"Product\",\n    {\"label\": \"Sold a day\", \"show\": \"bar\"},\n    \"Change\",\n    {\"label\": \"Last 12 weeks\", \"show\": \"line\"}\n  ],\n  \"rows\": [\n    [\"Simit\", 412, \"+18\", [352, 361, 349, 370, 358, 366, 381, 377, 390, 396, 405, 412]],\n    [\"Loaf\", 388, \"-4\", [401, 399, 404, 396, 398, 393, 395, 391, 394, 389, 390, 388]],\n    [\"Bun\", 236, \"+31\", [180, 176, 184, 179, 188, 183, 192, 201, 207, 219, 228, 236]],\n    [\"Ring cake\", 174, \"-22\", [171, 175, 182, 196, 231, 268, 254, 226, 203, 190, 181, 174]],\n    [\"Pastry\", 121, \"+9\", [96, 118, 99, 124, 101, 119, 104, 126, 103, 122, 108, 121]]\n  ]\n}\n```","lang":"markdown"},"output":{"k":"table","headers":["Product",{"label":"Sold a day","show":"bar"},"Change",{"label":"Last 12 weeks","show":"line"}],"rows":[["Simit",412,"+18",[352,361,349,370,358,366,381,377,390,396,405,412]],["Loaf",388,"-4",[401,399,404,396,398,393,395,391,394,389,390,388]],["Bun",236,"+31",[180,176,184,179,188,183,192,201,207,219,228,236]],["Ring cake",174,"-22",[171,175,182,196,231,268,254,226,203,190,181,174]],["Pastry",121,"+9",[96,118,99,124,101,119,104,126,103,122,108,121]]]}}
```

- **Bars share one scale**, from zero to the largest value of the whole column. A filter hides rows and changes no bar. Negative values grow to the left of a zero line. A cell that is empty or not a number gets no bar.
- **Each line has its own scale.** It shows how the row went, not how big it is. Point at it, tap it or reach it with Tab for the first, last, smallest and largest value and the change; a screen reader hears the same.
- **A line column sorts by its change**, first value to last, as a share of the first. Empty cells go last in both directions, here and in every column of numbers.
- With `src`, a line cell in the file is its numbers with spaces between them.

`oku check` reports what a column cannot draw as `table-show`: a word in a bar column, two units in one, a cell with no list in a line column.

### Columns that know what they hold {#tables-types}

Nothing to write: the kit reads each column of a pipe table or an `oku-table` and draws what it finds.

| Job | Priority | Cost | Change | Invoiced | Status |
|---|---|---|---|---|---|
| Roof repair | Critical | 48,500 | +1,200 | Yes | Blocked |
| Water pipes | High | 21,300 | -850 | Yes | Done |
| Fuse box | High | 2,100 | +90 | No | In progress |
| Paint | Medium | 9,400 | 0 | No | At risk |
| Curtains | Low | 850 | -40 | No | Not started |

- **Numbers** stand on the right with their label, digits under digits. Turkish and English separators, signs, `%`, currencies and common units are read, and a dash is an empty cell. Every cell has to be a number, all in one unit. Where every value has a sign, an arrow says up or down.
- **Levels and states** get a dot when the header says so (severity, risk, priority, status; *önem, öncelik, risk, durum*) and the kit knows every value. The word always stays.
- **Yes and No** get a filled and a hollow dot in no colour: "yes" is not always good news.
- **Names made of digits stay on the left**: years, versions, dates, phone numbers, codes with leading zeros, a column that counts 1, 2, 3, a column whose header ends in a word like *id*, *no*, *port* or *version*, and anything in a code span or a link.

Your own alignment wins: `:---`, `:---:` or `---:` in a pipe table, `"align"` on a header in `oku-table`. To draw a whole table as written, put `<!-- oku-table: plain -->` on the line above a pipe table, or `"types": false` in the payload.

### Rows from a file {#tables-src}

A long table is a file, not one JSON line. `src` names a `.csv`, `.tsv` or `.json` file beside the page: the first row is the headers and every other row is a row, each cell its text, read as markdown like a cell written in the payload. A `.csv` whose header is separated by `;`, which a spreadsheet saves where the comma is the decimal mark, is read that way. A `.json` file is a list of rows or a list of objects, where every key becomes a column and `null` an empty cell. Give `headers` in the payload as well when a column needs a chip filter, a status map or `wrap` — the file's first row is then skipped. The build puts the rows into the page, so both delivered trees open with no fetch. `oku check` reports a missing file, one outside the project, one that does not parse or is over 2 MB, ragged rows, and rows written inline beside a `src`. `oku spec data` prints both forms.

```oku-example
{"code":{"k":"code","src":"```oku-table\n{\"src\":\"data/orders.csv\"}\n```","lang":"markdown"},"output":{"k":"table","src":"data/orders.csv"}}
```

### Grouped rows with per-group counts {#tables-grouped}

```oku-example
{"code":{"k":"code","src":"{\n  \"kind\": \"table\",\n  \"headers\": [\"Engine\", \"Storage\", \"License\"],\n  \"groups\": [\n    { \"title\": \"Lakehouse formats\",\n      \"rows\": [\n        [\"Apache Iceberg\", \"Object store\", \"Apache 2.0\"],\n        [\"Delta Lake\",    \"Object store\", \"Apache 2.0\"]\n      ]\n    },\n    { \"title\": \"Query engines\",\n      \"rows\": [[\"Trino\", \"Pluggable\", \"Apache 2.0\"]]\n    }\n  ]\n}","lang":"json"},"output":{"k":"table","headers":["Engine","Storage","License"],"groups":[{"t":"Lakehouse formats","rows":[["Apache Iceberg","Object store","Apache 2.0"],["Apache Hudi","Object store","Apache 2.0"],["Delta Lake","Object store","Apache 2.0"]]},{"t":"Query engines","rows":[["Trino","Pluggable","Apache 2.0"],["Presto","Pluggable","Apache 2.0"]]}]}}
```

### Chip filters + multi-valued cells {#tables-chips}

Headers can declare a fixed chip set with `filter: "chips"`; cells use the object form `{ value, values }` to belong to one or more chip values. AND across columns, OR within a column. Combine with the text filter.

```oku-example
{"code":{"k":"code","src":"{\n  \"kind\": \"table\",\n  \"headers\": [\n    \"Engine\",\n    { \"label\": \"Tags\", \"filter\": \"chips\",\n      \"values\": [\"lakehouse\", \"streaming\", \"query\"] },\n    { \"label\": \"Maturity\", \"filter\": \"chips\",\n      \"values\": [\"incubating\", \"ga\", \"experimental\"] }\n  ],\n  \"rows\": [\n    [\"Apache Iceberg\",\n      { \"values\": [\"lakehouse\"] },\n      { \"value\": \"GA\", \"values\": [\"ga\"] }],\n    [\"Apache Paimon\",\n      { \"values\": [\"lakehouse\", \"streaming\"] },\n      { \"value\": \"Incubating\", \"values\": [\"incubating\"] }],\n    [\"Trino\",\n      { \"values\": [\"query\"] },\n      { \"value\": \"GA\", \"values\": [\"ga\"] }]\n  ]\n}","lang":"json"},"output":{"k":"table","headers":["Engine",{"label":"Tags","filter":"chips","values":["lakehouse","streaming","query","metadata"]},{"label":"Maturity","filter":"chips","values":["incubating","ga","experimental"]}],"rows":[["Apache Iceberg",{"values":["lakehouse","metadata"]},{"value":"GA","values":["ga"]}],["Apache Hudi",{"values":["lakehouse","streaming"]},{"value":"GA","values":["ga"]}],["Delta Lake",{"values":["lakehouse"]},{"value":"GA","values":["ga"]}],["Apache Paimon",{"values":["lakehouse","streaming"]},{"value":"Incubating","values":["incubating"]}],["Trino",{"values":["query"]},{"value":"GA","values":["ga"]}],["Apache Flink",{"values":["streaming"]},{"value":"GA","values":["ga"]}],["Pulsar Functions",{"values":["streaming","metadata"]},{"value":"Experimental","values":["experimental"]}]]}}
```

### Board view: kanban lanes in declared order {#tables-board}

Set `view: "board"` on the table block to open in kanban lanes by default — rows become cards in one lane per unique value of the group column. Declare `boardOrder` on the column header to force the lane sequence; without it, lanes appear in first-occurrence order, which rarely matches the kanban flow you want. Values present in row data but missing from `boardOrder` render at the end so authors can spot the omission. The other views (Table / List / Cards) are still one click away in the view toggle.

```oku-example
{"code":{"k":"code","src":"{\n  \"kind\": \"table\",\n  \"view\": \"board\",\n  \"headers\": [\n    \"Item\",\n    { \"label\": \"Status\",\n      \"boardOrder\": [\"queued\", \"in-progress\", \"blocked\", \"done\"] }\n  ],\n  \"rows\": [\n    [\"Cut release tag\",        \"queued\"],\n    [\"Wire CI matrix\",         \"in-progress\"],\n    [\"Vendor security review\", \"blocked\"],\n    [\"Migrate auth layer\",     \"done\"],\n    [\"Draft RFC\",              \"in-progress\"],\n    [\"Update changelog\",       \"queued\"]\n  ]\n}","lang":"json"},"output":{"k":"table","view":"board","headers":["Item",{"label":"Status","boardOrder":["queued","in-progress","blocked","done"]}],"rows":[["Cut release tag","queued"],["Wire CI matrix","in-progress"],["Vendor security review","blocked"],["Migrate auth layer","done"],["Draft RFC","in-progress"],["Update changelog","queued"]]}}
```

### Per-column wrap for multi-line cells {#tables-wrap}

Mark a column with `wrap: true` on the header object and cells in that column honour explicit newlines (`\n`) from the source. Use for narrative columns — design notes, trade-offs, error-message bodies — where the cell content reads as a short paragraph instead of a single line.

```oku-example
{"code":{"k":"code","src":"{\n  \"kind\": \"table\",\n  \"headers\": [\n    \"Option\",\n    { \"label\": \"Trade-off\", \"wrap\": true }\n  ],\n  \"rows\": [\n    [\"Mock the DB\",\n     \"Fast in CI.\\nMisses real SQL errors.\\nLast quarter's migration regression slipped past mocks.\"],\n    [\"Testcontainers\",\n     \"Slower setup (~3s/test).\\nCatches schema + driver behaviour.\\nRequires Docker.\"]\n  ]\n}","lang":"json"},"output":{"k":"table","headers":["Option",{"label":"Trade-off","wrap":true}],"rows":[["Mock the DB","Fast in CI.\nMisses real SQL errors.\nLast quarter's migration regression slipped past mocks."],["Testcontainers","Slower setup (~3s/test).\nCatches schema + driver behaviour.\nRequires Docker."]]}}
```
