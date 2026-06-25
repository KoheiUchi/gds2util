# check_reference Control File Specification

A line-oriented text format read by `check_reference.py` that describes
instructions for checking the CELL reference relationships of GDSII data.
It reads one or more input GDSII files and, starting from a specified TOP
CELL, traverses the references (SREF / AREF) into the lower hierarchy to
verify the reference relationships.

```
python3 check_reference.py control.txt
```

- Character encoding: UTF-8
- Line endings: LF (`\n`)

---

## 1. Lexical Rules (Common)

Follows the same lexical rules as `gdshand.py`.

| Rule | Description |
|---|---|
| Line handling | Each line is stripped of leading and trailing whitespace before being interpreted. **Indentation is arbitrary.** |
| Blank lines | Ignored. |
| Comments | Characters following `#` are ignored. **End-of-line comments are also allowed.** |
| Token separator | One or more whitespace characters (space / tab). |
| Directive | The first token of each line (`INPUT` / `TOP` / `LIST_TREE`). **Case-insensitive.** |

### Line Structure

```
DIRECTIVE  positional args...  KEY=VALUE...
```

- A token containing `=` is treated as an **option** (`KEY=VALUE` form).
- Any other token is treated as a **positional argument**, interpreted in the
  order written.

---

## 2. Directives

### 2.1 `INPUT` — Specifying an Input GDSII

```
INPUT  <gdsfile>
```

Specifies one input GDSII. **Multiple may be given and are processed in the
order written. At least one is required.**

| Argument | Type | Description |
|---|---|---|
| `<gdsfile>` | Positional (required) | Path to the input GDSII file. |

- The CELLs of all `INPUT` files are treated together as **a single namespace**.
  A referenced CELL is resolved by name **from any input file**
  (a CELL in one file may reference a CELL in another file).
- When CELLs of the same name exist in multiple input files, see
  [Section 3](#3-handling-of-same-name-cells).

### 2.2 `TOP` — Specifying the TOP CELL (Required)

```
TOP  <cellname>
```

Specifies the name of the TOP CELL from which to begin traversing references.
**Required** (**exactly one** may be specified).

| Argument | Type | Description |
|---|---|---|
| `<cellname>` | Positional (required) | TOP CELL name (**exact match**, not a regular expression). |

- If `<cellname>` does not exist in any input file, it is an error
  (candidate names are displayed).

### 2.3 `LIST_TREE` — Outputting the Reference Tree

```
LIST_TREE  [<outfile>]
```

Outputs the reference tree starting from TOP to a file. **Optional** (output
occurs only when specified).

| Argument | Type | Description |
|---|---|---|
| `<outfile>` | Positional (optional) | Path to the output file. **Defaults to `<TOP>_TREE.txt`.** |

- The tree is in indented form (1 hierarchy level = 4 spaces). Each line
  represents a CELL name.
- When the same CELL is referenced from multiple places, it is expanded at
  each location.
- A reference with a placement count of 2 or more (such as AREF) is marked
  with `[xN]`.
- When CELLs of the same name exist in multiple files, `(DUP: file1, file2)`
  is appended.
- A reference with no actual entity is marked as
  `(MISSING: 入力ファイルに実体なし)` (i.e., "no entity in the input files").
- A circular reference is marked as `(CYCLE)` at that location and traversal
  is cut off.

---

## 3. Handling of Same-Name CELLs

When CELLs of **the same name** exist in multiple input files (and are
reachable from TOP):

- A **Warning** is printed to standard error.
- The shape comparison of `cell_lvl.py` is used to **verify whether the
  entities in each file are identical** (the hierarchy is fully expanded
  per Layer and the shapes are compared).
- If the layouts differ, an **error message** (the differing Layer and area)
  is output and the exit code is set to `1`. If there is no difference,
  "shapes match" is displayed.
- For reference resolution, the entity from the **later** file (the `INPUT`
  written later) is adopted.

---

## 4. Reference Check Behavior

- Starting from TOP, SREF / AREF are traversed to collect all reachable CELLs.
- When the **entity of a referenced CELL does not exist in any input GDSII**,
  a **Warning** is output (also noting which parent CELL references it).
- When a circular reference is detected, a Warning is issued and no further
  traversal is done.
- The exit code is `1` **if there is even one layout difference among
  same-name CELLs**; otherwise (e.g., only missing-reference Warnings) it
  is `0`.

---

## 5. Output Destinations

| Output | Destination |
|---|---|
| Warning / error / progress and counts | Standard error |
| Reference tree | The file specified by `LIST_TREE` (default `<TOP>_TREE.txt`) |

---

## 6. Grammar (BNF-Style Overview)

```
file       ::= line*
line       ::= blank | comment | input | top | list_tree
input      ::= "INPUT"     gdsfile
top        ::= "TOP"       cellname
list_tree  ::= "LIST_TREE" [outfile]
cellname   ::= CELL name (exact match)
gdsfile    ::= file path (no whitespace)
outfile    ::= file path (default "<TOP>_TREE.txt")
comment    ::= "#" any characters...      # allowed at line start or line end
```

---

## 7. Examples

### 7.1 Check References from a Single File and Output the Tree to the Default Name

```text
INPUT     TR-1um_STDCELL.gds
TOP       MUX2
LIST_TREE                       # -> MUX2_TREE.txt
```

### 7.2 Resolve References Across Multiple Files and Specify the Tree Name

Even if `TOP` references lower CELLs located in another file, they are
resolved together.

```text
INPUT     blockA.gds
INPUT     blockB.gds
TOP       CHIP_TOP
LIST_TREE chip_tree.txt
```

### 7.3 No Tree Output (Reference Check and Same-Name Verification Only)

If `LIST_TREE` is not written, no tree file is created; only the
missing-reference Warning and the shape verification of same-name CELLs
are performed.

```text
INPUT  blockA.gds
INPUT  blockB.gds
TOP    CHIP_TOP
```

---

## 8. Per-Feature Sample Control Files

Minimal samples that let you exercise each feature individually. Run with
`python3 check_reference.py <file>`. They work as-is with the files in this
repository (`TR-1um_STDCELL.gds` / `DECAP1_a.gds` through `DECAP1_d.gds` /
`INV_X1.gds`).

### 8.1 Reference Tree Output (Default Name)

Outputs the reference tree of `FILL1TAP` to the default name
`FILL1TAP_TREE.txt`. The lower CELLs (contacts such as `cont_n$13`) are
listed with their placement counts.

```text
INPUT     TR-1um_STDCELL.gds
TOP       FILL1TAP
LIST_TREE                       # -> FILL1TAP_TREE.txt
```

### 8.2 Reference Tree Output (Specified File Name)

Specifies the output file name explicitly.

```text
INPUT     TR-1um_STDCELL.gds
TOP       FILL1TAPNM
LIST_TREE fill_tree.txt
```

### 8.3 No Tree Output (Reference Check Only)

If `LIST_TREE` is not written, no tree is created; only the missing-reference
Warning and the shape verification of same-name CELLs are performed.

```text
INPUT  TR-1um_STDCELL.gds
TOP    FILL1TAP
```

### 8.4 Same-Name CELL Verification (Same-Name CELL in Multiple Files)

`DECAP1_1` exists in both `DECAP1_a.gds` and `DECAP1_b.gds`. A Warning is
issued, and the shape comparison of `cell_lvl.py` verifies whether they are
identical. If there is a difference, the per-Layer differing area is output
as an error and the exit code is set to `1` (if there is no difference,
"shapes match").

```text
INPUT  DECAP1_a.gds
INPUT  DECAP1_b.gds
TOP    DECAP1_1
```

### 8.5 Batch Verification of a Same-Name CELL Across 4 Files

Reads the same-name `DECAP1_1` from all 4 files together. Using the first
file (`DECAP1_a.gds`) as the reference, each of the remaining 3 files is
compared against it by shape.

```text
INPUT  DECAP1_a.gds
INPUT  DECAP1_b.gds
INPUT  DECAP1_c.gds
INPUT  DECAP1_d.gds
TOP    DECAP1_1
```

### 8.6 Resolve References Across Multiple Files

Even if `TOP` references lower CELLs located in another file, they are
resolved in the namespace formed by combining all `INPUT` files (the
following uses example file names; adapt them to your actual hierarchy).

```text
INPUT     blockA.gds
INPUT     blockB.gds
TOP       CHIP_TOP
LIST_TREE chip_tree.txt
```

### 8.7 Detecting Missing References

When the entity of a lower CELL referenced from `TOP` does not exist in any
input, a Warning is issued. For example, if you forget to add the file
containing the lower CELL to `INPUT`, that reference is reported as missing.

```text
INPUT  blockA.gds      # has CHIP_TOP but not the lower blockB CELL
TOP    CHIP_TOP
```

---

## 9. Related Tools

- `gdshand.py` … Extracts and combines CELLs from multiple GDSII files
  ([gdshand_FORMAT_en.md](gdshand_FORMAT_en.md)).
- `cell_lvl.py` … Compares two CELLs by shape per Layer. The same-name CELL
  verification of this tool uses the comparison functions of this module
  ([cell_lvl_FORMAT_en.md](cell_lvl_FORMAT_en.md)).
