# Table Setter Plugin

The table setter plugin enhances the Unstructured Platform with logic to "fixup" table chunks. 
The goal is to improve the "semantic value" of chunks by attaching header information to chunks
even if the header is on a much earlier page or otherwise becomes "detached" during partitioning
or chunking.

Before:

```json
[
  {
    "type": "TableChunk",
    "element_id": "123",
    "text": "Month Widgets",
    "metadata": {
      "text_as_html": "<table><tr><td>Month</td><td>Widgets</td></tr></table>"
    }
  },
  {
    "type": "TableChunk",
    "element_id": "124",
    "text": "Jan 44.5",
    "metadata": {
      "text_as_html": "<table><tr><td>Jan</td><td>44.5</td></tr></table>"
    }
  }
]
```
After: 
(the diff is in the new first row of the second chunk)

```json
[
  {
    "type": "TableChunk",
    "element_id": "123",
    "text": "Month Widgets",
    "metadata": {
      "text_as_html": "<table><tr><td>Month</td><td>Widgets</td></tr></table>"
    }
  },
  {
    "type": "TableChunk",
    "element_id": "124",
    "text": "Jan 44.5",
    "metadata": {
      "is_continuation": true,
      "text_as_html": "<table><tr><td>Month</td><td>Widgets</td></tr><tr><td>Jan</td><td>44.5</td></tr></table>"
    }
  }
]
```

# Heuristics

We employ a few simple heuristics to achieve this deterministically: 
1. Given a table chunk, what is the best candidate interpretation of "its header"? Is there one?
2. Given a table chunk, what is the best candidate "first chunk from the same table"
3. Given two table chunks, are they "mergeable"?


# 1. Find Header, if it exists, in a single table chunk

If the chunk includes any standard header elements (th, thead, etc), these are taken as the header.
Otherwise, we look at the content of the first row and apply a test to decide if it "looks" distinct
from the other rows in the chunk. This is the most "heuristic" aspect. 
The main idea is to use a column-wise "apparent type" comparison, and if there is a consistent type
amongst all-but-first in at least one column, then we take the first as a header.

### Examples:
#### Happy path:
This table will have its header inferred because the apparent types of "age" and "23" are distinct.
```html
<table>
<tr><td>name</td><td>age</td></tr>
<tr><td>John</td><td>23</td></tr>
</table>
```
### Contra
This table will not have its header inferred because all columns are strings in all rows. 
```html
<table>
    <tr><td>name</td><td>color</td><td>status</td></tr>
    <tr><td>Alice</td><td>blue</td><td>complete</td></tr>
    <tr><td>Bob</td><td>green</td><td>in progress</td></tr>
</table>
```

# 2. Find the "first chunk" from a table
The easy case is any TableChunk that has `metadata.is_continuation=true`, in which case we "walk"
backward in the JSON until this is no longer true. But there are cases (notably tables that span pages)
where this is not expected to be set even though the table would reasonably be thought to be continuing
to a human reader. In these cases, the heuristic is to look at the preceding page for a table, and to
compare the number of columns therein. The process continues until a "header" is found. This means that
if the document uses a style where each page repeats the header, we don't even need to traverse at all.

# 3. Are these two TableChunks mergeable?
Simply a column-count test

# Technical Notes & implementation plan

While the end-goal is a Platform Plugin, we acknowledge that manipulating tables like this will
prove useful in myriad situations. For this reason we structure the project in 4 layers:

1. Core HTML-based transformation utilites
2. JSON-document level functions
3. CLI application, mostly for testing but expected to be useful in unforeseen situations
4. The Platform Plugin - an HTTP server confirming to the Platform Plugin API Specification

Phase 1 of the project will include the first 3, and the plugin API wrapper will be phase 2.

We select Python as the implementation language to prioritize readability.
We should select performance-optimized HTML and JSON parsing libraries. We expect our HTML
to be generated cleanly in the partitioner step so we do not currently perceive a need for handling
malformed HTML (which would imply a project like Beautiful Soup, which can be slow but robust).
selectolax or lxml are suggested for HTML, and orjson for JSON.

Some heuristics may benefit from the Pandas tool (evaluating column-wise data), 
which also has read_html() interface.

Use uv and pyproject.toml.

## Testing 

We provide some before/after examples here and in supporting files that should be nearly verbatim
input/output test cases. It should be easy to add examples to this pile. The cases shuold include
expected "edge cases" like tables that have broken chains of "is_continuation" (perhaps because they
spanned a page break), headers that are not "real" headers, etc.

We expect to see performance benchmarks as well as code coverage, with reports easy to generate.
There should be a "fixture" generator that can create examples of somewhat arbitrary shape but distinct
real contents to drive load into the benchmarking/performance tests.

Malformed HTML should "fail through gracefully" - the project will not become a source of new stringency
in a pipeline, and will instead be a "best effort" that conforms to the principle "first, do no harm".
Accordingly, NOTHING about the incoming JSON is modified _except_ the metadata.text_as_html (and optionally,
the main text) fields.  

# CLI Interface

tablesetter CLI can work on JSON files from stdin and stdout or input arguments.

```bash
cat foo.json | tablesetter > fixedup.json
cat foo.json | tablesetter --modify-text > fixedup.json
tablesetter --in foo.json --modify-text --out fixedup.json
```


