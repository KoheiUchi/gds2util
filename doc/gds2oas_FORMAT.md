# gds2oas.py Specification (GDSII → OASIS)

A script that reads a GDSII file and writes it out in OASIS format.
A thin wrapper that uses [gdstk](https://heitzmann.github.io/gdstk/) (v1.0.0 at
the time of verification) to read the layout into a `Library` and write it out
in the other format. The cell hierarchy, coordinates, and unit/precision are
preserved as-is.

- Progress messages are printed to **standard error (stderr)** (to avoid
  polluting pipes).

The reverse conversion is `oas2gds.py` (OASIS → GDSII).

---

## 1. Usage

```
python3 gds2oas.py <input.gds> [output.oas] [options]
```

| Argument | Required | Description |
|---|---|---|
| `<input.gds>` | Yes | Input GDSII file |
| `[output.oas]` | — | Output OASIS file. **If omitted, the input's extension is replaced with `.oas`.** |

---

## 2. Options

`--name=value` form (value follows the equals sign).

| Option | Default | Description |
|---|---|---|
| `--compression=N` | `6` | Cell compression level `0`–`9`. `0` disables compression, `1` is fastest, `9` is highest compression. |
| `--validation=TYPE` | none | Validation value stored at the end of the file. `crc32` or `checksum32`. No validation if omitted. |

> Arguments (filenames) and options (starting with `--`) may appear in any
> order. An unknown option prints an error message and exits.

---

## 3. Examples

```bash
# Minimal: output name determined automatically (TR-1um_STDCELL.oas)
python3 gds2oas.py TR-1um_STDCELL.gds

# Explicit output name
python3 gds2oas.py in.gds out.oas

# Highest compression + CRC32 validation
python3 gds2oas.py in.gds out.oas --compression=9 --validation=crc32
```

---

## 4. Behavior

1. Read the GDSII into a `Library` via `gdstk.read_gds()`.
2. Write the OASIS via `Library.write_oas(compression_level=…, validation=…)`.
3. Print `<input> -> <output>  (cells=N)` to stderr.

---

## 5. Preserved Information

- Cell hierarchy (reference structure)
- POLYGON / PATH / TEXT (label)
- SREF (single reference) / AREF (array reference)
- Unit (UNIT) and precision (PRECISION)
- Layer numbers and datatypes

A GDS→OAS→GDS round-trip was verified on real data (a 105-cell standard cell
library): cell names, unit, precision, layer composition, and element counts
(paths/labels/references) all matched, and the **total area of every layer
(after hierarchy flattening) matched exactly**.

---

## 6. Notes and Known Differences

- **The polygon count may not match exactly.** Because OASIS stores rectangles
  and trapezoids in dedicated compressed formats, polygons may be split or
  merged during writing. The geometry (shape and area) is preserved, but the
  number of `POLYGON`s can change.
  - Verified example: 6608 → 6622 after round-trip (areas matched).
- **Polygons with very many vertices** may be split (the shape is unchanged).

---

## 7. Dependencies

- Python 3
- `gdstk` (`pip install gdstk`) — provides bidirectional GDSII / OASIS I/O.
