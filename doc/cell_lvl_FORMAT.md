# cell_lvl Control File Specification

Grammar definition of the line-oriented text format read by `cell_lvl.py`, which
describes instructions to **compare the shapes of two GDSII CELLs layer by layer**.
If there are differences, the difference figures are written out to the specified
output GDSII on the same layer.

```
python3 cell_lvl.py control.txt
```

- Character encoding: UTF-8
- Line endings: LF (`\n`)
- Numbers: `UNIT` / `PRECISION` are in physical (meter) units (e.g. `1e-6` = µm,
  `1e-9` = nm). The `OFFSET` displacement is **in µm** (negative values allowed).
  `DTA` / `DTB` are integers. In every case, any notation that can be parsed by
  `int()` / `float()` is accepted.

---

## 1. How the Comparison Works (Overview)

1. Load the two CELLs (A and B) specified by `COMPARE`.
2. **Fully flatten the hierarchy** of each CELL and **convert all figure types** —
   PATH / Polygon / BOX / array references, etc. — **into polygons**.
3. **OR (union) together all figures on the same layer**, then compare the shapes
   of A and B (datatypes within the same layer are merged without distinction).
4. Compute the difference for each layer.
   - `A − B` (region present only in A) → datatype `DTA` (default `0`)
   - `B − A` (region present only in B) → datatype `DTB` (default `1`)
5. If any layer has a difference, that comparison is collected into a single output
   CELL and written to the file given by `OUTPUT`. If there is no difference, no
   CELL is created.

### Comparison Precision

- The comparison uses the **finer** of the two files' DB grids (`PRECISION / UNIT`)
  as a common grid, and **snaps all coordinates to integer DB coordinates** before
  computing the OR / difference. This prevents "false differences" arising from
  floating-point error due to `OFFSET` unit conversion or differences in the `UNIT`
  of A and B.
- Even if A and B have different `UNIT` / `PRECISION`, the comparison is performed
  correctly **on the basis of physical length** (in that case a notice is shown on
  standard error).

---

## 2. Lexical Rules (Common)

| Rule | Description |
|---|---|
| Line handling | Each line is stripped of leading and trailing whitespace (strip) before being interpreted. **Indentation is arbitrary** (carries no meaning). |
| Blank lines | Ignored. |
| Comments | Characters after `#` are ignored. **Trailing comments are allowed** (e.g. `OUTPUT diff.gds  # difference output`). |
| Token separators | One or more whitespace characters (space / tab). |
| Directives | The leading token of each line (`COMPARE` / `OUTPUT`). **Case-insensitive**. |

### Line Structure

Each line takes the following form.

```
DIRECTIVE  positional-args...  KEY=VALUE...
```

- A token containing `=` is treated as an **option** (`KEY=VALUE` form). Key names
  are case-insensitive.
- All other tokens are treated as **positional arguments** and interpreted in the
  order they are written.
- Thanks to this distinction, compatibility with existing descriptions is preserved
  even if options are added in the future.

---

## 3. Directives

### 3.1 `COMPARE` — Compare Two CELLs

```
COMPARE  <gdsA>  <cellA>  <gdsB>  <cellB>  [OFFSET=dx,dy]  [CELL=<out>]  [DTA=<n>]  [DTB=<n>]
```

Compares `<cellA>` (A) in `<gdsA>` with `<cellB>` (B) in `<gdsB>`.
**Multiple lines can be written, and each line produces one output CELL.**

| Argument | Kind | Description |
|---|---|---|
| `<gdsA>` | positional (required) | Path to the A-side GDSII file. |
| `<cellA>` | positional (required) | A-side CELL name (searched by **exact match**). |
| `<gdsB>` | positional (required) | Path to the B-side GDSII file. May be the same as `<gdsA>`. |
| `<cellB>` | positional (required) | B-side CELL name (searched by **exact match**). May be the same name as `<cellA>` or a different name. |
| `OFFSET` | option | Amount by which to translate the **B side** before comparison. See below. If omitted, no translation is applied. |
| `CELL` | option | Name of the output CELL to which differences are written. If omitted, **`<cellA>_DIFF`**. |
| `DTA` | option | datatype on which `A − B` (A only) is output. Default `0`. |
| `DTB` | option | datatype on which `B − A` (B only) is output. Default `1`. |

#### `OFFSET` (B-side Origin Alignment)

```
OFFSET=dx,dy
```

- `dx` / `dy` are **in µm** (negative values allowed). Comma-separated, with no
  whitespace included.
- Before comparison, **all figures on the B side are translated by `(dx, dy)` µm**
  and then compared with A.
- Used for **origin alignment** when the placement origins of A and B differ.

Example: if B places A shifted by `+5.5 µm` (in the X direction), `OFFSET=-5.5,0`
will overlay them.

#### Output CELL Name

- When `CELL=` is omitted, **`<cellA>_DIFF`** (the A-side CELL name + `_DIFF`).
- If output CELL names collide across multiple `COMPARE` lines, `__1` / `__2` … is
  appended to automatically avoid duplication (this is reported on standard error).

### 3.2 `OUTPUT` — Difference Output Destination

```
OUTPUT  <gdsfile>  [UNIT=u]  [PRECISION=p]
```

Specifies **exactly one** output GDSII to which the difference figures are written.

| Argument | Kind | Description |
|---|---|---|
| `<gdsfile>` | positional (required) | Path to the output GDSII file. |
| `UNIT` | option | Output UNIT (m). If omitted, inherits the UNIT of the `<cellA>`-side file. |
| `PRECISION` | option | Output PRECISION (m). If omitted, uses the **finer** of the two files. |

- If none of the `COMPARE` lines yield any difference, **the output file is not
  created** (this is reported on standard error).
- If `PRECISION` is specified **coarser** than the comparison grid, the difference
  figures may degrade due to rounding (a notice is shown on standard error).

---

## 4. How Differences Are Represented

For each layer, the union shape of A and the union shape of B are compared, and the
following two kinds are stored in a single output CELL on the **same layer**.

| Region | Meaning | datatype |
|---|---|---|
| `A − B` | region **present only in A** | `DTA` (default `0`) |
| `B − A` | region **present only in B** | `DTB` (default `1`) |

- If no layer has any difference, "no difference" is displayed and that CELL is not
  created.
- By color-coding `DTA` and `DTB` in a viewer, etc., you can tell at a glance whether
  a figure is on the A side or the B side.

---

## 5. Standard Error Output (Execution Log)

The execution results (presence of differences, per-layer difference area, etc.) are
displayed on **standard error**. If you want to determine the presence of differences
from a script, use the exit code (success `0` / control error `1`).

Example display when there is a difference:

```
DECAP1 vs DECAP1_1: difference found -> CELL 'DECAP1_DIFF'
    Layer 13: A-only(dt=0)=0 um^2, B-only(dt=1)=2.25 um^2
diff.gds: difference written to 1 CELL
```

---

## 6. Sample Scripts

### 6.1 Minimal Example (Default Output CELL Name)

```text
# control_min.txt
# Compare the reference DECAP1 with the variant DECAP1_1 and output the difference to diff.gds.
# The output CELL name is omitted -> becomes "DECAP1_DIFF".
COMPARE DECAP1_a.gds DECAP1  DECAP1_d.gds DECAP1_1
OUTPUT  diff.gds
```

```
python3 cell_lvl.py control_min.txt
```

### 6.2 Comparison with Origin Offset

```text
# control_offset.txt
# B (DECAP1_b) places A shifted by +5.5um. Shift back by -5.5um to overlay and compare.
# The output CELL name is specified as AvsB.
COMPARE DECAP1_a.gds DECAP1  DECAP1_b.gds DECAP1_1  OFFSET=-5.5,0  CELL=AvsB
OUTPUT  diff_offset.gds
```

### 6.3 Collecting Multiple Comparisons into One File

```text
# control_multi.txt
# Compare the same reference cell with multiple variants. Each COMPARE produces one CELL.
# The output CELL names are, in order, DECAP1_DIFF / DECAP1_DIFF__1 / DECAP1_DIFF__2 (auto-numbered).
COMPARE DECAP1_a.gds DECAP1  DECAP1_b.gds DECAP1_1  OFFSET=-5.5,0
COMPARE DECAP1_a.gds DECAP1  DECAP1_c.gds DECAP1_1
COMPARE DECAP1_a.gds DECAP1  DECAP1_d.gds DECAP1_1
OUTPUT  diff_all.gds
```

### 6.4 Comparing Same-Named CELLs Across Different Files (Changing datatype)

```text
# control_samecell.txt
# Comparison when two files have a CELL with the same name.
# Output A-only on datatype 10 and B-only on datatype 11. Output precision fixed at 1nm.
COMPARE old/INV_X1.gds INV_X1  new/INV_X1.gds INV_X1  DTA=10 DTB=11 CELL=INV_X1_DIFF
OUTPUT  inv_diff.gds  PRECISION=1e-9
```

### 6.5 Usage from a Shell (Branching on Presence of Differences)

`cell_lvl.py` returns exit code `1` on a control error. The presence of differences
can be determined from the standard-error log or from the presence of the output file.

```bash
#!/bin/bash
# run_compare.sh — if there is a difference, diff.gds is generated
set -e

cat > _ctrl.txt <<'CTRL'
COMPARE ref.gds TOP  dut.gds TOP  CELL=TOP_DIFF
OUTPUT  diff.gds
CTRL

python3 cell_lvl.py _ctrl.txt

if [ -f diff.gds ]; then
    echo "Difference found: please check diff.gds"
else
    echo "No difference: the two TOP cells have identical shapes"
fi
```

---

## 7. Constraints and Notes

- `<cellA>` / `<cellB>` are searched by **exact match** (regular expressions and
  wildcards are not allowed). If not found, an error occurs and candidate CELL names
  are displayed.
- **datatypes within the same layer are merged** and ORed without distinction
  (shapes are compared by layer number only).
- There must be exactly one `OUTPUT`. At least one `COMPARE` is required.
- This is a comparison of the figure shapes themselves; text labels (`Label`) are not
  included in the comparison.
