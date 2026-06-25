# GDSII Text Format Specification

The grammar definition of the line-oriented text format that `gds2txt.py` outputs and `txt2gds.py` reads.
It represents the main GDSII elements (polygons, paths, labels, cell references) and their hierarchical
structure in a human-readable and human-writable form.

- Character encoding: UTF-8
- Line ending: LF (`\n`)
- Unit system: numeric values such as coordinates and line widths are in **user units (usually µm)**. The
  correspondence with physical dimensions is determined by `UNIT` / `PRECISION` in the `HEADER`.
- Angles: **degrees**. Counterclockwise is positive.

---

## 1. Lexical Rules (Common)

| Rule | Description |
|---|---|
| Line handling | Each line is stripped of leading and trailing whitespace before being interpreted. **Indentation is arbitrary** (has no meaning). |
| Blank lines | Ignored. |
| Comments | A line whose first character (after stripping) is `#` is ignored. End-of-line comments are **not allowed**. |
| Token separator | One or more whitespace characters (space / tab). |
| Keywords | The first token of each line (`HEADER` `UNIT` `PRECISION` `CELL` `POLYGON` `PATH` `TEXT` `SREF` `AREF` `END`). **Case-sensitive**. |

### Numeric Literals

- Integer values use integer notation (e.g. `8`, `-3`); non-integers use Python's `repr(float)` notation
  (the shortest round-trippable representation; e.g. `5.3`, `61.300000000000004`, `1e-06`).
- The reader accepts any notation that can be interpreted by `int()` / `float()`
  (`1.0`, `1e-9`, `-0.5`, etc.).

### String Literals (only the body of `TEXT`)

- Written as a **JSON string** (`"..."`, with escaping per JSON).
- Examples: `"gnd"`, `"net 1"`, `"a\"b"`, `"日本語"`.
- This allows whitespace, quotation marks, and non-ASCII characters to be represented safely.

---

## 2. Overall File Structure

```
<HEADER block>

<CELL block>
<CELL block>
...
```

- One `HEADER` block at the top.
- Followed by zero or more `CELL` blocks.
- Blank lines between blocks are arbitrary.

EBNF-style overview:

```
file      = header , { cell } ;
header    = "HEADER" , unit , precision ;
cell      = "CELL" name , { element } , "END" ;
element   = polygon | path | text | sref | aref ;
```

---

## 3. HEADER Block

```
HEADER
  UNIT <unit>
  PRECISION <precision>
```

| Line | Description | Default |
|---|---|---|
| `HEADER` | Block-start keyword (on its own line). | — |
| `UNIT <unit>` | User unit expressed in meters. `1e-06` means 1 unit = 1 µm. | `1e-06` |
| `PRECISION <precision>` | Database unit (grid resolution) expressed in meters. `1e-09` means 1 nm. | `1e-09` |

- `UNIT` / `PRECISION` are optional (defaults are used when omitted). Their order does not matter.

Example:
```
HEADER
  UNIT 1e-06
  PRECISION 1e-09
```

---

## 4. CELL Block

```
CELL <name>
  ...elements...
END
```

- `<name>`: cell name. Must **not contain whitespace** (anything after the first token is ignored).
- The range enclosed by `CELL` and `END` is one cell.
- It may contain zero or more elements (`POLYGON` / `PATH` / `TEXT` / `SREF` / `AREF`) in **any order**.
- The cell that a reference (`SREF` / `AREF`) points to **does not depend on definition order**
  within the file (forward references and self-references are allowed; referencing an undefined name
  automatically creates an empty cell).

> **Note on the ambiguity of `END`**: `END` is used both as "the terminator of a `POLYGON`/`PATH` block"
> and as "the terminator of a `CELL` block." The interpretation is determined by context
> (an `END` that appears in the middle of a polygon/path coordinate list closes that block,
> and any other `END` closes the cell).

---

## 5. Elements

### 5.1 POLYGON

```
POLYGON <layer> <datatype>
  <x> <y>
  <x> <y>
  ...
END
```

| Item | Type | Description |
|---|---|---|
| `<layer>` | integer | Layer number |
| `<datatype>` | integer | Datatype number |
| `<x> <y>` | 2 numbers | Vertex coordinates. One vertex per line, 3 or more. |
| `END` | — | Block terminator |

- Vertices are in order. Closing is automatic (there is no need to explicitly repeat the start and end points).

Example:
```
POLYGON 3 1
  -1.3 -1.3
  -1.3 1.3
  1.3 1.3
  1.3 -1.3
END
```

### 5.2 PATH

```
PATH <layer> <datatype> <width> <ends>
  <x> <y>
  <x> <y>
  ...
END
```

| Item | Type | Description |
|---|---|---|
| `<layer>` | integer | Layer number |
| `<datatype>` | integer | Datatype number |
| `<width>` | number | Line width (user units) |
| `<ends>` | end specification | End (line-end) shape. See the table below. |
| `<x> <y>` | 2 numbers | Vertex coordinates of the **centerline**. One vertex per line, 2 or more. |
| `END` | — | Block terminator |

#### End specification `<ends>`

| Notation | Meaning | GDS pathtype |
|---|---|---|
| `flush` | Cut flat at the endpoint (no extension) | 0 |
| `round` | Semicircle (radius = width/2) | 1 |
| `extended` | Square extension by half the line width | 2 |
| `ext:<begin>:<end>` | Extend the start and end points by arbitrary lengths respectively | 4 |
| `smooth` | Smooth ends (gdstk extension, non-standard GDS) | — |

- Example of the `ext:` form: `ext:0.5:0.5` (extend both start and end by 0.5 each). `<begin>` `<end>` are numbers.
- Note: when reading GDS, gdstk returns `extended` under the name `extendend`, but
  this text format normalizes it to the canonical name `extended` on output.

Example:
```
PATH 8 1 5.3 flush
  0 -11.55
  0 11.55
END
```

### 5.3 TEXT (Label)

Written on a **single line**.

```
TEXT <layer> <texttype> <x> <y> <anchor> <rotation> <magnification> <xref> <string>
```

| Field | Type | Description |
|---|---|---|
| `<layer>` | integer | Layer number |
| `<texttype>` | integer | Texttype number |
| `<x> <y>` | number | Placement origin |
| `<anchor>` | string | Reference position (see table below) |
| `<rotation>` | number | Rotation angle (**degrees**) |
| `<magnification>` | number | Magnification |
| `<xref>` | `0` / `1` | X-axis reflection (mirroring). `1` means reflected |
| `<string>` | JSON string | Displayed string (**the entire rest of the line**; whitespace allowed) |

- From the start through `<xref>` are 9 fixed whitespace-separated tokens; `<string>` is the **rest of the line**
  interpreted directly as JSON (it may contain whitespace internally).

#### anchor values

| Value | Position |
|---|---|
| `o` | Center |
| `n` `s` `e` `w` | Midpoint of the top / bottom / right / left edge |
| `ne` `nw` `se` `sw` | Each corner |

Example:
```
TEXT 48 0 0 0 w 0 0.5 0 "gnd"
```

### 5.4 SREF (Single Cell Reference)

Written on a **single line**.

```
SREF <cell> <x> <y> <rotation> <magnification> <xref>
```

| Field | Type | Description |
|---|---|---|
| `<cell>` | string | Referenced cell name (no whitespace) |
| `<x> <y>` | number | Placement origin |
| `<rotation>` | number | Rotation angle (**degrees**) |
| `<magnification>` | number | Magnification |
| `<xref>` | `0` / `1` | X-axis reflection |

Example:
```
SREF cont_n 0.5 55 0 1 0
```

### 5.5 AREF (Array Cell Reference)

Written on a **single line**. Adds 6 array parameters to the 6 fields of `SREF`.

```
AREF <cell> <x> <y> <rotation> <magnification> <xref> <cols> <rows> <v1x> <v1y> <v2x> <v2y>
```

| Field | Type | Description |
|---|---|---|
| `<cell>` to `<xref>` | — | Same as `SREF` (placement of the reference instance) |
| `<cols>` | integer | Number of columns (count in the `v1` direction) |
| `<rows>` | integer | Number of rows (count in the `v2` direction) |
| `<v1x> <v1y>` | number | Spacing vector in the column direction |
| `<v2x> <v2y>` | number | Spacing vector in the row direction |

- The placement positions are `origin + i*v1 + j*v2` (`0 ≤ i < cols`, `0 ≤ j < rows`).
- A rectangular array is represented as `v1 = (sx, 0)`, `v2 = (0, sy)`.
- `gds2txt.py` expands any repetition that cannot be expressed as above (e.g. explicit) into a group of individual `SREF`s on output.

Example (2 columns × 3 rows, spacing 5 / 4):
```
AREF cont 0 0 0 1 0 2 3 5 0 0 4
```

---

## 6. Complete Example

```
HEADER
  UNIT 1e-06
  PRECISION 1e-09

CELL INV_X1
  POLYGON 3 1
    -1.3 -1.3
    -1.3 1.3
    1.3 1.3
    1.3 -1.3
  END
  PATH 8 1 5.3 flush
    0 -11.55
    0 11.55
  END
  TEXT 48 0 0 0 w 0 0.5 0 "gnd"
END

CELL TOP
  SREF INV_X1 0 0 0 1 0
  SREF INV_X1 30 0 0 1 1
END
```

---

## 7. Scope and Notes

- **Supported elements**: polygons / paths / labels / cell references (single and array), and the cell hierarchy they form.
- **Not supported (ignored)**: GDS properties (PROPATTR/PROPVALUE), BOX, NODE,
  and extended information such as layer names.
- **Normalized items**:
  - Consecutive duplicate vertices (zero-length segments) on a path centerline are removed by gdstk
    (the shape is unchanged).
  - Polygons with a very large number of vertices may be split when written to GDS (the shape is unchanged).
- Internally (in gdstk) rotation angles are in radians, but in this text format they are written in **degrees**
  (each script performs the conversion).
