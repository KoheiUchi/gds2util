# gdshand Control File Specification

The grammar definition of the line-oriented text format read by `gdshand.py` that describes instructions for GDSII operations.
It describes operations that extract CELLs from multiple GDSII files and combine them into a single GDSII.

```
python3 gdshand.py control.txt
```

- Character encoding: UTF-8
- Line ending: LF (`\n`)
- Numbers: `UNIT`/`PRECISION` are in physical (meter) units (e.g. `1e-6` = µm). The
  move distances of `ORIGIN` / `MOVE` are **in µm** (negative values allowed). All of them
  accept any notation that can be interpreted by `int()` / `float()`.
- Layer / datatype numbers (`LAYERCOPY` / `LAYERMOVE` / `LAYERREMOVE`) are non-negative integers.

---

## 1. Lexical Rules (Common)

| Rule | Description |
|---|---|
| Line handling | Each line is stripped of leading/trailing whitespace (strip) before being interpreted. **Indentation is arbitrary** (carries no meaning). |
| Blank lines | Ignored. |
| Comments | Characters after `#` are ignored. **End-of-line comments are also allowed** (e.g. `INPUT a.gds ALL  # extract all`). |
| Token separator | One or more whitespace characters (space/tab). |
| Directive | The first token of each line (`INPUT` / `RENAME` / `COPY` / `ORIGIN` / `MOVE` / `LAYERCOPY` / `LAYERMOVE` / `LAYERREMOVE` / `OUTPUT` / `LIST` / `TEXTINFO`). **Case-insensitive**. |

### Line Structure

Each line takes the following form.

```
DIRECTIVE  positional_args...  KEY=VALUE...
```

- A token containing `=` is treated as an **option** (`KEY=VALUE` form).
  Key names are case-insensitive.
- Any other token is treated as a **positional argument**, interpreted in the order written.
- Thanks to this distinction, even if directives or options are added in the future,
  compatibility with existing descriptions is preserved.

---

## 2. Directives

### 2.1 `INPUT` — Extracting CELLs

```
INPUT  <gdsfile>  <cell_pattern>  [EXPAND=ALL|N]
```

Extracts CELLs from the input GDSII `<gdsfile>`. **Multiple lines can be written, and they are processed in the order written.**

| Argument | Type | Description |
|---|---|---|
| `<gdsfile>` | Positional (required) | Path to the input GDSII file. |
| `<cell_pattern>` | Positional (required) | Specification of the CELLs to extract. See below. |
| `EXPAND` | Option | Specification of hierarchy expansion. See below. When omitted, the hierarchy is preserved. |

#### `<cell_pattern>` (Specification of CELLs to extract)

| Specification | Meaning |
|---|---|
| `ALL` | Extracts **all CELLs** in that file. |
| Regular expression | Extracts CELLs whose name **fully matches** (Python `re.fullmatch`). |

- Because matching is full-match, append `.*` to do a partial match
  (e.g. `INV` matches only `INV`, while `INV.*` matches all CELLs starting with `INV`).
- The **lower-level CELLs referenced by the extracted CELL are automatically included**
  (so it can be extracted while preserving the hierarchy).
- If no CELL matches at all, a Warning is issued and that line is ignored.

#### `EXPAND` (Hierarchy expansion)

Expands (flattens) the layout of the matched CELL.

| Specification | Meaning |
|---|---|
| `EXPAND=ALL` | Expands **all hierarchy levels** (fully flattened, with no references remaining). |
| `EXPAND=N` | Expands **only N levels** from the top (`N` is an integer of 0 or more). |
| (omitted) | Does not expand (preserves the hierarchy). |

- `EXPAND=0` is equivalent to "do not expand".
- Lower-level CELLs that remain unexpanded under `EXPAND=N` are included as dependencies.

### 2.2 `RENAME` — Changing a CELL Name

```
RENAME  <old_name>  <new_name>  [FROM=<gdsfile>]
```

Changes the name of an extracted CELL. **Applied in the order written** (chained renaming is also possible).

| Argument | Type | Description |
|---|---|---|
| `<old_name>` | Positional (required) | The CELL name before the change. |
| `<new_name>` | Positional (required) | The CELL name after the change. |
| `FROM` | Option | Limits the target to a single input file. The value is the same string as the path written in `INPUT`. |

- The **reference names** in other CELLs that reference the renamed CELL **follow along** and are rewritten as well.
- **Purpose of `FROM`**: When CELLs with the same name exist in multiple input files, it specifies which
  file's CELL to rename. This allows renaming only one of them and keeping both
  coexisting in the output (collision avoidance in [Section 3](#3-cell-name-collision-extracting-cells-with-the-same-name)).
- When `FROM` is omitted, CELLs with that name in **all files** are renamed.
- If the target CELL has not been extracted, a Warning is issued (that `RENAME` is ignored).
- If the rename target `<new_name>` collides with another CELL in the same file, a Warning is issued
  and the renamed CELL overwrites it.

> Application order: `INPUT` (extraction/expansion) → `RENAME` (per file) →
> same-name collision resolution at output time (last wins). Therefore `RENAME` takes effect before collision resolution.

#### Example (Avoiding same-name collisions)

```text
INPUT  TR-1um_STDCELL.gds  INV_X1
INPUT  INV_X1.gds          INV_X1
# Rename only the standard-library side → both INV_X1_STD and INV_X1 are output
RENAME INV_X1  INV_X1_STD  FROM=TR-1um_STDCELL.gds
OUTPUT merged.gds
```

### 2.3 `ORIGIN` — Moving the Coordinate Origin (with compensation)

```
ORIGIN  <cell>  <dx_um>  <dy_um>  [FROM=<gdsfile>]
```

Moves the **coordinate origin** of `<cell>`. It moves all elements in the cell by `+(dx, dy)` and
**simultaneously compensates the placement origin on the parent-cell side that references this cell by `-(dx, dy)`**.
As a result, the **absolute positions of all placed instances do not change; only the origin of the cell moves**.

| Argument | Type | Description |
|---|---|---|
| `<cell>` | Positional (required) | Target CELL name (**full match**, not a regular expression). |
| `<dx_um>` | Positional (required) | Move distance in the X direction (in µm, negative values allowed). |
| `<dy_um>` | Positional (required) | Move distance in the Y direction (in µm, negative values allowed). |
| `FROM` | Option | Limits the target to CELLs originating from a single input file. The value is the same string as the path written in `INPUT`. |

- The move distance is specified in µm. Coordinate values are converted to user units using the `UNIT` of the file the CELL came from.
- For lower-level CELLs (references), only the placement origin is shifted; their contents are not changed.
- If the target CELL has not been extracted, or if `FROM` does not match the file the CELL was adopted from,
  a Warning is issued (that `ORIGIN` is ignored).

### 2.4 `MOVE` — Moving the Entire Layout (without compensation)

```
MOVE  <cell>  <dx_um>  <dy_um>  [FROM=<gdsfile>]
```

Moves the entire layout of `<cell>`. It moves all elements in the cell by `+(dx, dy)`
(**the parent-side references are not compensated**). As a result,
**all instances that place this cell are shifted by `(dx, dy)`**.

The arguments are the same as `ORIGIN` (`<cell> <dx_um> <dy_um> [FROM=...]`).
The only difference from `ORIGIN` is that the parent-cell-side references are not compensated.

### 2.5 `COPY` — Duplicating a CELL (with flipping support)

```
COPY  <cell>  [<new_name>]  [FLIP=X|Y|XY]  [FROM=<gdsfile>]
```

Duplicates `<cell>` and adds it to the output as a new CELL.
**The lower-level CELLs are not duplicated but shared** (they reference the same entity).

| Argument | Type | Description |
|---|---|---|
| `<cell>` | Positional (required) | The source CELL name to duplicate (**full match**, not a regular expression). |
| `<new_name>` | Positional (optional) | The destination CELL name. When omitted, it is auto-numbered (see below). |
| `FLIP` | Option | Specification of flipping (see below). When omitted, no flipping is done. |
| `FROM` | Option | Limits the source to CELLs originating from a single input file. The value is the same string as the path written in `INPUT`. |

#### `<new_name>` (Destination name)

- If specified, that name is used. If it collides with an existing CELL, a Warning is issued
  and the duplicated CELL overwrites it.
- **When omitted, it is auto-numbered as `<cell>__1`, `<cell>__2`, …**, using the
  smallest number that does not duplicate an existing one (e.g. if `__1` already exists, `__2`).

#### `FLIP` (Flipping)

| Specification | Meaning | Coordinate transform |
|---|---|---|
| `FLIP=X` | Flip about the X axis (vertical flip) | `(x, y) -> (x, -y)` |
| `FLIP=Y` | Flip about the Y axis (horizontal flip) | `(x, y) -> (-x, y)` |
| `FLIP=XY` | Flip about both axes (= 180° rotation) | `(x, y) -> (-x, -y)` |
| (omitted) | No flip | — |

- The flip acts on the entire destination CELL (the geometry directly within it and the placement/orientation of lower-level references).
  It does not change the contents of the lower-level CELLs themselves (they remain shared, with the flip expressed on the referencing side).
- Case is not distinguished (`FLIP=xy` is also valid). Anything other than `X` / `Y` / `XY` is an error.
- If the source CELL has not been extracted, or if `FROM` does not match the file it was adopted from,
  a Warning is issued (that `COPY` is ignored).

> A CELL added by `COPY` is also visible to subsequent `COPY` / `ORIGIN` / `MOVE` and to auto-numbering.
> You can chain them in the order written, such as `MOVE TOP_M ...` after `COPY TOP TOP_M`.

> `COPY` / `ORIGIN` / `MOVE` / `LAYERCOPY` / `LAYERMOVE` / `LAYERREMOVE` are applied **just before output**,
> after all `INPUT` and `RENAME` processing is complete, in the **order written**.
> Therefore the target cell name must be specified using the **final name after `RENAME`**.

### 2.6 `LAYERCOPY` / `LAYERMOVE` / `LAYERREMOVE` — Layer/Datatype Operations

```
LAYERCOPY    <cell_pattern>  <src_layer> <src_dtype>  <dst_layer> <dst_dtype>  [FROM=<gdsfile>]
LAYERMOVE    <cell_pattern>  <src_layer> <src_dtype>  <dst_layer> <dst_dtype>  [FROM=<gdsfile>]
LAYERREMOVE  <cell_pattern>  <layer> <dtype>                                   [FROM=<gdsfile>]
```

Operate on the layer / datatype of the elements directly contained in the matched CELLs.

| Directive | Action |
|---|---|
| `LAYERCOPY` | **Copies** all elements on `(src_layer, src_dtype)` to `(dst_layer, dst_dtype)` (the originals are kept). |
| `LAYERMOVE` | **Changes** all elements on `(src_layer, src_dtype)` to `(dst_layer, dst_dtype)` (the originals do not remain). |
| `LAYERREMOVE` | **Deletes** all elements on `(layer, dtype)`. |

| Argument | Type | Description |
|---|---|---|
| `<cell_pattern>` | Positional (required) | Target CELLs. `ALL` / a regular expression (`re.fullmatch`) / an exact CELL name. Same syntax as `INPUT`. |
| `<src_layer> <src_dtype>` | Positional (required) | Source layer number and datatype (non-negative integers). For `LAYERREMOVE`, this is the single `<layer> <dtype>` to delete. |
| `<dst_layer> <dst_dtype>` | Positional (required for `LAYERCOPY` / `LAYERMOVE`) | Destination layer number and datatype. |
| `FROM` | Option | Limits the target to CELLs originating from a single input file. The value is the same string as the path written in `INPUT`. |

- **Target elements**: polygons, paths, and labels. **Labels are matched by their `texttype`, which is treated as the datatype** (e.g. `LAYERREMOVE ALL 5 0` also removes labels on layer 5, texttype 0).
- The operation affects **only the elements directly contained in each matched CELL; it does not propagate into lower-level CELLs**. To also affect lower-level cells, make `<cell_pattern>` match them too (e.g. `ALL`).
- Single-subpath paths are copied as paths; multi-subpath paths (which do not normally arise from reading GDS) fall back to converting the matching subpaths to polygons for `LAYERCOPY`.
- A summary of the affected CELL / element counts is printed to standard error.
- If `<cell_pattern>` matches no CELL (or `FROM` excludes all of them), a Warning is issued (that operation is ignored). Matching a CELL that happens to have no element on the source layer is not a warning (it is reported as 0 elements).

> Like `COPY` / `ORIGIN` / `MOVE`, these are applied **just before output**, in the **order written**.
> Specify the target cell name using the **final name after `RENAME`**. A CELL added by `COPY` can also be
> targeted by a subsequent layer operation.

### 2.7 `OUTPUT` — Output Destination

```
OUTPUT  <gdsfile>  [UNIT=u]  [PRECISION=p]
```

Specifies **only one** output GDSII (specifying multiple is an error).

| Argument | Type | Description |
|---|---|---|
| `<gdsfile>` | Positional (required) | Path to the output GDSII file. |
| `UNIT` | Option | Output unit (meters). When omitted, inherits the value of the **first input file**. |
| `PRECISION` | Option | Output precision (meters). When omitted, same as above. |

### 2.8 `LIST` — Listing CELL Names (for verification)

```
LIST  <gdsfile>  <cell_pattern>
```

A verification directive that displays the CELL names contained in the specified GDSII to **standard output**.
**It does not affect the output GDS** (independent of extraction/merging).

| Argument | Type | Description |
|---|---|---|
| `<gdsfile>` | Positional (required) | Path to the GDSII file to list. |
| `<cell_pattern>` | Positional (required) | Specification of the CELLs to display (same as `INPUT`). See below. |

`<cell_pattern>` is the same as `INPUT`:

| Specification | Meaning |
|---|---|
| `ALL` | Displays **all CELL** names in that file. |
| Regular expression | Displays only those whose CELL name **fully matches** (`re.fullmatch`). |

- CELL names are output to standard output, **one name per line**, in name order (sorted).
  To make it easy to pass to other commands via pipes or redirects, accompanying information such as
  counts is output to **standard error**.
- A control file consisting only of `LIST` is also valid (in that case **`OUTPUT` is not required**).
- Even when there are 0 matches, it is not an error; standard output is empty, and only the count is sent to standard error.

### 2.9 `TEXTINFO` — Displaying TEXT (Label) Information (for verification)

```
TEXTINFO  <gdsfile>  <cell_pattern>
```

A verification directive that displays the **TEXT (label)** information held by the CELLs
matching `<cell_pattern>` in the specified GDSII to **standard output**.
**It does not affect the output GDS** (independent of extraction/merging).

| Argument | Type | Description |
|---|---|---|
| `<gdsfile>` | Positional (required) | Path to the GDSII file to inspect. |
| `<cell_pattern>` | Positional (required) | Specification of the target CELLs (same as `LIST` / `INPUT`): `ALL`, or a regular expression matched with `re.fullmatch`. |

- Only the TEXT **directly inside** each CELL is reported; it **does not descend into
  lower-level CELLs** (the same rule as `LAYERCOPY` etc.). To see lower levels, make the
  pattern match those CELLs as well.
- **One TEXT per line**, **tab-separated**, with the following columns.
  CELLs come in name order (sorted); TEXTs within one CELL come in **the order written in
  the GDS**.

| Column | Description |
|---|---|
| `CELL` | Name of the CELL holding the TEXT. |
| `TEXT` | The string itself. |
| `LAYER/TEXTTYPE` | Layer number / texttype number (e.g. `48/0`). |
| `X_um` / `Y_um` | Position (**µm**, 4 decimal places), converted using the file's `UNIT`. |
| `ROT_deg` | Rotation angle (**degrees**). |
| `MAG` | Magnification (scale factor of the character size). See below. |
| `XREF` | X reflection (`1` = reflected / `0` = not). See below. |
| `ANCHOR` | Anchor position (`o` / `n` / `s` / `e` / `w` / `nw` / `sw` / `ne` / `se`). See below. |

#### `MAG` / `XREF` / `ANCHOR` (how the text is drawn)

All three are attributes of the GDSII TEXT element that describe **how the text is drawn**,
i.e. information other than its position and layer.

| Column | GDSII record | Description |
|---|---|---|
| `MAG` | `MAG` | **Magnification** (scale factor of the character size). A GDSII TEXT carries no explicit character height; the displayed size is the viewer's nominal size × `MAG`. A TEXT without the record is `1`. |
| `XREF` | Reflection bit of `STRANS` | **X reflection** (x_reflection). `1` reflects the Y coordinate (`y -> -y`), i.e. mirrored text flipped top-to-bottom; `0` means no reflection. |
| `ANCHOR` | Justification of `PRESENTATION` | **Anchor position**: **which point of the text bounding box coincides with the `X_um` / `Y_um` coordinate**. It expresses the GDSII horizontal (left/center/right) plus vertical (top/middle/bottom) justification as a compass direction. |

How to read `ANCHOR` (the point that coincides with the coordinate, and where the text extends):

| Value | Point at the coordinate | Direction the text extends |
|---|---|---|
| `o` | Center | Evenly in all directions |
| `w` / `e` | Left edge, middle / right edge, middle | To the right / to the left |
| `s` / `n` | Bottom edge, center / top edge, center | Upward / downward |
| `sw` / `se` / `nw` / `ne` | The respective corner | Toward the opposite corner |

- `XREF` / `ROT_deg` / `MAG` are applied in the order defined by the GDSII `STRANS`:
  **X reflection → magnification → rotation** (the coordinate transformation used when
  expanding the hierarchy with `EXPAND` follows the same order).
- Example: `INV_X1	A	48/0	5.5000	27.5000	0	1	0	w` means
  "the coordinate (5.5, 27.5) is the left edge, middle of the text; `A` is drawn to the
  right at unit magnification, without rotation or reflection."

- The header line and the counts go to **standard error** (same rationale as `LIST`:
  standard output carries only data rows, so it is easy to pipe or redirect).
- A control file consisting only of `TEXTINFO` is also valid (in that case
  **`OUTPUT` is not required**).
- Neither 0 matching CELLs nor 0 TEXTs is an error (standard output is empty, and only the
  counts are sent to standard error).

---

## 3. CELL Name Collision (Extracting CELLs with the Same Name)

When **CELLs with the same name** are extracted from multiple input files:

- A **Warning** is displayed to standard error.
- The CELL from **the file on the later side (the `INPUT` written later)** is adopted.
- References (calls to lower-level CELLs) are resolved by name and re-bound to the adopted CELL.

> Note: This rule applies to everything whose names collide, including auto-included lower-level CELLs.

---

## 4. Other Rules

- If there is no `INPUT`, no `LIST`, and no `TEXTINFO` at all, it is an error (there is no operation to perform).
- If there is an `INPUT`, `OUTPUT` is required. When there is only `LIST` / `TEXTINFO`, `OUTPUT` is not required.
- `LIST` / `TEXTINFO` are processed **in the order written**, before extraction, merging and output.
- If UNIT / PRECISION differ between input files, a Warning is issued
  (coordinate values are not converted; the `UNIT` / `PRECISION` of `OUTPUT` take precedence).
- An unknown directive is an error (reported with the line number).

#### Application Order (Overall)

```
INPUT (extraction/expansion) → RENAME (per file) → same-name collision resolution (last wins)
  → COPY / ORIGIN / MOVE / LAYERCOPY / LAYERMOVE / LAYERREMOVE (order written, just before output) → output
```

Because these output-time operations take effect after collision resolution, the target cell name must be specified
using the final name after `RENAME`. They are applied in the order written, and a CELL added by `COPY` can also be
referenced (or have its layers operated on) by subsequent operations.

---

## 5. Example

```text
# Example of a gdshand control file

# Extract cells starting with INV_X from the standard cell library, preserving the hierarchy
INPUT  TR-1um_STDCELL.gds  INV_X.*

# Extract DECAP1, expanding (flattening) all hierarchy levels
INPUT  TR-1um_STDCELL.gds  DECAP1        EXPAND=ALL

# Extract INV_X1 from another file (same name, so a Warning is issued and this one is adopted)
INPUT  INV_X1.gds          INV_X1

# Output (UNIT/PRECISION inherit from the first input file)
OUTPUT merged.gds
```

---

## 6. Grammar (BNF-style overview)

```
file        ::= line*
line        ::= blank | comment | input | rename | copy | origin | move
              | layercopy | layermove | layerremove | output | list | textinfo
input       ::= "INPUT"  gdsfile  cell_pattern  option*
rename      ::= "RENAME" old_name new_name option*   # FROM=gdsfile limits the target
copy        ::= "COPY"   cell [new_name] option*     # FLIP=X|Y|XY / FROM=gdsfile
origin      ::= "ORIGIN" cell dx_um dy_um option*    # FROM=gdsfile limits the target
move        ::= "MOVE"   cell dx_um dy_um option*    # FROM=gdsfile limits the target
layercopy   ::= "LAYERCOPY"   cell_pattern src_layer src_dtype dst_layer dst_dtype option*  # FROM=gdsfile
layermove   ::= "LAYERMOVE"   cell_pattern src_layer src_dtype dst_layer dst_dtype option*  # FROM=gdsfile
layerremove ::= "LAYERREMOVE" cell_pattern layer dtype option*                              # FROM=gdsfile
output      ::= "OUTPUT" gdsfile  option*
list        ::= "LIST"   gdsfile  cell_pattern       # display CELL names to standard output
textinfo    ::= "TEXTINFO" gdsfile cell_pattern      # display TEXT information to standard output
option      ::= KEY "=" VALUE
cell_pattern::= "ALL" | regex          # regex is re.fullmatch
cell        ::= CELL name (full match)
new_name    ::= CELL name (auto-numbered as cell__n when omitted)
dx_um, dy_um::= move distance (µm, float, negative values allowed)
layer, dtype::= layer number / datatype (non-negative integer; labels use texttype as dtype)
gdsfile     ::= file path (containing no spaces)
comment     ::= "#" any characters...      # allowed at line start or line end
```

> Extension policy: Adding a directive is done by adding a branch in `parse_control()` of `gdshand.py`,
> and adding the processing in `run()`. Because options are received as `KEY=VALUE`,
> they can be extended without breaking the compatibility of existing lines.

---

## 7. Sample Control Files by Feature

Minimal samples for verifying each feature independently. Run with `python3 gdshand.py <file>`.

### 7.1 Extracting CELLs (regular expression, full match)

Extract only CELLs starting with `INV_X`, preserving the hierarchy. Lower-level CELLs are auto-included.

```text
INPUT  TR-1um_STDCELL.gds  INV_X.*
OUTPUT inv_cells.gds
```

### 7.2 Extracting All CELLs (`ALL`)

Extract all CELLs in the file as-is.

```text
INPUT  INV_X1.gds  ALL
OUTPUT copy.gds
```

### 7.3 Extracting from Multiple Files

Process multiple `INPUT`s in the order written, and combine them into a single GDSII.

```text
INPUT  TR-1um_STDCELL.gds  NAND.*
INPUT  TR-1um_STDCELL.gds  NOR.*
INPUT  INV_X1.gds          ALL
OUTPUT gates.gds
```

### 7.4 Same-Name CELL Collision (last wins)

Both files contain `INV_X1`. A Warning is issued, and the later `INV_X1.gds` side is adopted.

```text
INPUT  TR-1um_STDCELL.gds  INV_X1
INPUT  INV_X1.gds          INV_X1
OUTPUT last_wins.gds
```

### 7.5 Hierarchy Expansion (all levels, `EXPAND=ALL`)

Fully flatten the matched CELL (no references remain).

```text
INPUT  TR-1um_STDCELL.gds  DECAP1  EXPAND=ALL
OUTPUT decap_flat.gds
```

### 7.6 Hierarchy Expansion (N levels, `EXPAND=N`)

Expand only 1 level from the top. Lower-level CELLs that cannot be fully expanded are included as dependencies.

```text
INPUT  TR-1um_STDCELL.gds  DECAP1  EXPAND=1
OUTPUT decap_1level.gds
```

### 7.7 Changing a CELL Name (`RENAME`)

Rename an extracted CELL. The reference names follow along as well.

```text
INPUT  TR-1um_STDCELL.gds  DECAP1
RENAME DECAP1  DECAP_CELL
OUTPUT renamed.gds
```

### 7.8 Renaming Same-Name CELLs to Coexist (`RENAME` + `FROM`)

Of the `INV_X1` in both files, rename only the standard-library side.
The collision is resolved, and both `INV_X1_STD` and `INV_X1` are output.

```text
INPUT  TR-1um_STDCELL.gds  INV_X1
INPUT  INV_X1.gds          INV_X1
RENAME INV_X1  INV_X1_STD  FROM=TR-1um_STDCELL.gds
OUTPUT coexist.gds
```

### 7.9 Moving the Coordinate Origin (`ORIGIN`, with compensation)

Move the origin of `INV_X1` by +1.5 µm in the X direction. The absolute positions of placed instances
do not change; only the origin moves (the parent-side references are automatically compensated).

```text
INPUT  TR-1um_STDCELL.gds  ALL
ORIGIN INV_X1  1.5  0
OUTPUT origin_shift.gds
```

### 7.10 Moving the Entire Layout (`MOVE`, without compensation)

Move the entire layout of `TOP` by `(-10, 20)` µm. All instances that place `TOP`
are shifted by the same amount (the parent side is not compensated).

```text
INPUT  TR-1um_STDCELL.gds  ALL
MOVE   TOP  -10  20
OUTPUT layout_shift.gds
```

### 7.11 Duplicating a CELL (`COPY`, auto-numbering)

Duplicate `INV_X1`. Since the name is omitted, `INV_X1__1` is auto-numbered.
Writing it twice yields `INV_X1__1`, `INV_X1__2`.

```text
INPUT  TR-1um_STDCELL.gds  INV_X1
COPY   INV_X1
COPY   INV_X1
OUTPUT copies.gds
```

### 7.12 Duplicating with Flipping (`COPY` + `FLIP`)

Duplicate `INV_X1` flipped horizontally (about the Y axis) under the name `INV_X1_MY`.

```text
INPUT  TR-1um_STDCELL.gds  INV_X1
COPY   INV_X1  INV_X1_MY  FLIP=Y
OUTPUT flipped.gds
```

### 7.13 Copying a Layer (`LAYERCOPY`)

Copy all elements on layer `1/0` to `5/0` in every CELL (the originals on `1/0` are kept).
Polygons, paths, and labels (labels matched by texttype) are all copied.

```text
INPUT     TR-1um_STDCELL.gds  ALL
LAYERCOPY ALL  1 0  5 0
OUTPUT    layer_copied.gds
```

### 7.14 Changing a Layer (`LAYERMOVE`)

Change all elements on layer `10/0` to `10/2`, but only in CELLs whose name starts with `INV_`
(the originals on `10/0` do not remain). Lower-level CELLs are not affected unless they also match.

```text
INPUT     TR-1um_STDCELL.gds  ALL
LAYERMOVE INV_.*  10 0  10 2
OUTPUT    layer_moved.gds
```

### 7.15 Deleting a Layer (`LAYERREMOVE`)

Delete all elements on the dummy layer `99/0` from every CELL. Restrict the target to a single
input file with `FROM=`.

```text
INPUT       TR-1um_STDCELL.gds  ALL
INPUT       INV_X1.gds          ALL
# Remove 99/0 only from CELLs originating from the standard library
LAYERREMOVE ALL  99 0  FROM=TR-1um_STDCELL.gds
OUTPUT      layer_removed.gds
```

### 7.16 Specifying Output Unit/Precision (`UNIT` / `PRECISION`)

When omitted, the values of the first input file are inherited. To specify them explicitly, write as follows.

```text
INPUT  TR-1um_STDCELL.gds  INV_X1
OUTPUT out.gds  UNIT=1e-6  PRECISION=1e-9
```

### 7.17 Example Combining All Features

```text
# Extraction (regular expression) + hierarchy expansion
INPUT  TR-1um_STDCELL.gds  INV_X.*
INPUT  TR-1um_STDCELL.gds  DECAP1        EXPAND=ALL

# Also extract from another file
INPUT  INV_X1.gds          INV_X1

# Rename only the INV_X1 from the standard library (keep both)
RENAME INV_X1  INV_X1_STD  FROM=TR-1um_STDCELL.gds

# Duplicate the renamed INV_X1_STD flipped vertically (name auto-numbered as INV_X1_STD__1)
COPY   INV_X1_STD  FLIP=X
# Move the origin using the renamed name (placement position unchanged)
ORIGIN INV_X1_STD  1.5  0
# Move the entire layout of the TOP cell of the extracted INV_X.*
MOVE   INV_X4      0    -5

# Copy layer 1/0 to 5/0 across all cells, then delete the dummy layer 99/0
LAYERCOPY   ALL  1 0  5 0
LAYERREMOVE ALL  99 0

# Output
OUTPUT merged.gds  UNIT=1e-6  PRECISION=1e-9
```

### 7.18 Listing CELL Names (`LIST`)

Check the CELL names contained in a GDSII. `OUTPUT` is not required.

```text
# Display all CELL names
LIST TR-1um_STDCELL.gds ALL
# Display only CELL names starting with INV_X
LIST TR-1um_STDCELL.gds INV_X.*
```

CELL names are output to standard output, one name per line. They can also be saved to a file or piped
(counts and the like go to standard error, so they do not get mixed in).

```sh
python3 gdshand.py list.txt > cells.txt      # save only the CELL names
python3 gdshand.py list.txt 2>/dev/null | wc -l   # count the number
```

### 7.19 Displaying TEXT Information (`TEXTINFO`)

Check the string, layer, and position of the TEXT (labels) a CELL holds. `OUTPUT` is not required.

```text
# Check the TEXT in INV_X1
TEXTINFO TR-1um_STDCELL.gds INV_X1
# Check the TEXT in every CELL starting with INV_
TEXTINFO TR-1um_STDCELL.gds INV_.*
# Check the TEXT in every CELL in the file
TEXTINFO TR-1um_STDCELL.gds ALL
```

Example output (tab-separated; the header and the counts go to standard error):

```text
INV_X1	A	48/0	5.5000	27.5000	0	1	0	w
INV_X1	vdd	48/0	0.0000	55.0000	0	1	0	w
INV_X1	gnd	48/0	0.0000	0.0000	0	1	0	w
INV_X1	Y	48/0	11.0000	33.0000	0	1	0	w
```

Only data rows go to standard output, so they can be post-processed directly.

```sh
python3 gdshand.py textinfo.txt > texts.tsv        # save as TSV
python3 gdshand.py textinfo.txt 2>/dev/null | cut -f2 | sort -u   # list the strings only
```

`TEXTINFO` shows only the TEXT **directly inside** the target CELLs. To see the TEXT of
lower-level CELLs as well, make the pattern match them too (e.g. `ALL`), or write out a
flattened GDS with `INPUT ... EXPAND=ALL` and run `TEXTINFO` on that file.
