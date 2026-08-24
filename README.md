# gds2util

A collection of Python scripts for manipulating, modifying, checking, and converting
GDSII layout data. Built on top of [gdstk](https://heitzmann.github.io/gdstk/), the
tools cover cell extraction/merging, shape-level comparison, reference checking, and
format conversion (GDSII ↔ text, GDSII ↔ OASIS).

## Requirements

- Python 3
- [gdstk](https://heitzmann.github.io/gdstk/) — `pip install gdstk`

## Tools

The scripts live under [`source/`](source/). Each tool that uses a control file has a
detailed format specification under [`doc/`](doc/) (English) and
[`doc_jp/`](doc_jp/) (Japanese).

### gdshand.py — extract, merge, and modify cells

Reads a line-oriented control file describing operations that extract CELLs from one or
more GDSII files and combine them into a single GDSII. Supports:

- `INPUT` — extract cells by name (regex full-match or `ALL`), optionally flattening the
  hierarchy (`EXPAND=ALL` / `EXPAND=N`). Referenced lower-level cells are auto-included.
- `RENAME` — rename a cell (references follow); `FROM=` scopes it to one input file so
  same-named cells from different files can coexist.
- `ORIGIN` — move a cell's coordinate origin while compensating parent references (absolute
  instance positions unchanged).
- `MOVE` — move a cell's entire layout (parent references not compensated).
- `COPY` — duplicate a cell, with optional flipping (`FLIP=X|Y|XY`) and auto-numbering.
- `LAYERCOPY` / `LAYERMOVE` / `LAYERREMOVE` — copy, move, or remove all elements on a
  `(layer, datatype)` within matching cells (`FROM=` scopes to one input file). Polygons,
  paths, and labels are affected; only each cell's own elements, not lower-level cells.
- `OUTPUT` — write the merged GDSII (with optional `UNIT` / `PRECISION`).
- `LIST` — list cell names in a GDSII to stdout (for verification).
- `TEXTINFO` — print tab-separated TEXT (label) info — cell, text, layer/texttype,
  position, rotation, magnification, reflection, anchor — for matching cells to stdout.

```
python3 gdshand.py control.txt
```

See [doc/gdshand_FORMAT.md](doc/gdshand_FORMAT.md).

### cell_lvl.py — layer-by-layer shape comparison

Compares the shapes of two GDSII CELLs layer by layer. Each cell is fully flattened and
all figure types are converted to polygons, then unioned per layer and differenced.
Differences are written to an output GDSII: `A − B` on datatype `DTA` (default `0`),
`B − A` on datatype `DTB` (default `1`). Supports `OFFSET=dx,dy` for origin alignment.
Comparison snaps to a common DB grid, so it is robust against floating-point and
differing `UNIT` / `PRECISION` between the two files.

```
python3 cell_lvl.py control.txt
```

See [doc/cell_lvl_FORMAT.md](doc/cell_lvl_FORMAT.md).

### check_reference.py — verify cell reference relationships

Reads one or more GDSII files and, starting from a specified `TOP` cell, traverses
SREF / AREF references into the lower hierarchy. Reports missing references and circular
references, and can emit an indented reference tree (`LIST_TREE`). When same-named cells
exist across multiple input files, it verifies whether their shapes are identical using
`cell_lvl.py`'s comparison (exit code `1` if they differ).

```
python3 check_reference.py control.txt
```

See [doc/check_reference_FORMAT.md](doc/check_reference_FORMAT.md).

### gds2txt.py / txt2gds.py — GDSII ↔ text

Convert GDSII to and from a human-readable, human-writable line-oriented text format.
Supports polygons, paths (centerline / width / end shape), labels, and single/array cell
references, along with the cell hierarchy. Useful for inspecting or hand-editing layouts.

```
python3 gds2txt.py input.gds [output.txt]   # GDSII -> text (stdout if output omitted)
python3 txt2gds.py input.txt output.gds     # text -> GDSII
```

See [doc/gds2txt_FORMAT.md](doc/gds2txt_FORMAT.md) for the text format.

### gds2oas.py / oas2gds.py — GDSII ↔ OASIS

Thin gdstk wrappers that convert between GDSII and OASIS, preserving the cell hierarchy,
coordinates, layers/datatypes, and unit/precision. `gds2oas.py` supports `--compression`
and `--validation` options.

```
python3 gds2oas.py input.gds [output.oas] [--compression=N] [--validation=crc32|checksum32]
python3 oas2gds.py input.oas [output.gds]
```

See [doc/gds2oas_FORMAT.md](doc/gds2oas_FORMAT.md) and
[doc/oas2gds_FORMAT.md](doc/oas2gds_FORMAT.md).

## Documentation

| Tool | English | Japanese |
|---|---|---|
| gdshand | [doc/gdshand_FORMAT.md](doc/gdshand_FORMAT.md) | [doc_jp/gdshand_FORMAT_jp.md](doc_jp/gdshand_FORMAT_jp.md) |
| cell_lvl | [doc/cell_lvl_FORMAT.md](doc/cell_lvl_FORMAT.md) | [doc_jp/cell_lvl_FORMAT_jp.md](doc_jp/cell_lvl_FORMAT_jp.md) |
| check_reference | [doc/check_reference_FORMAT.md](doc/check_reference_FORMAT.md) | [doc_jp/check_reference_FORMAT_jp.md](doc_jp/check_reference_FORMAT_jp.md) |
| gds2txt / txt2gds | [doc/gds2txt_FORMAT.md](doc/gds2txt_FORMAT.md) | [doc_jp/gds2txt_FORMAT_jp.md](doc_jp/gds2txt_FORMAT_jp.md) |
| gds2oas | [doc/gds2oas_FORMAT.md](doc/gds2oas_FORMAT.md) | [doc_jp/gds2oas_FORMAT_jp.md](doc_jp/gds2oas_FORMAT_jp.md) |
| oas2gds | [doc/oas2gds_FORMAT.md](doc/oas2gds_FORMAT.md) | [doc_jp/oas2gds_FORMAT_jp.md](doc_jp/oas2gds_FORMAT_jp.md) |
