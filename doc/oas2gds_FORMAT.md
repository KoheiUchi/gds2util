# oas2gds.py Specification (OASIS → GDSII)

A script that reads an OASIS file and writes it out in GDSII format.
A thin wrapper that uses [gdstk](https://heitzmann.github.io/gdstk/) (v1.0.0 at
the time of verification) to read the layout into a `Library` and write it out
in the other format. The cell hierarchy, coordinates, and unit/precision are
preserved as-is.

- Progress messages are printed to **standard error (stderr)** (to avoid
  polluting pipes).

The reverse conversion is `gds2oas.py` (GDSII → OASIS).

---

## 1. Usage

```
python3 oas2gds.py <input.oas> [output.gds]
```

| Argument | Required | Description |
|---|---|---|
| `<input.oas>` | Yes | Input OASIS file |
| `[output.gds]` | — | Output GDSII file. **If omitted, the input's extension is replaced with `.gds`.** |

There are no options (GDSII writing stores the unit/precision from the
`Library`'s values).

---

## 2. Examples

```bash
# Minimal: output name determined automatically (TR-1um_STDCELL.gds)
python3 oas2gds.py TR-1um_STDCELL.oas

# Explicit output name
python3 oas2gds.py in.oas out.gds
```

---

## 3. Behavior

1. Read the OASIS into a `Library` via `gdstk.read_oas()`.
2. Write the GDSII via `Library.write_gds()`.
3. Print `<input> -> <output>  (cells=N)` to stderr.

---

## 4. Preserved Information

- Cell hierarchy (reference structure)
- POLYGON / PATH / TEXT (label)
- SREF (single reference) / AREF (array reference)
- Unit (UNIT) and precision (PRECISION)
- Layer numbers and datatypes

---

## 5. Notes and Known Differences

- **Some OASIS-specific features cannot be represented in GDSII.** Arbitrary
  repetition placements and some PROPERTYs, etc., are expanded into individual
  elements or omitted by gdstk during conversion.
- **The polygon count may not match exactly.** If OASIS stored rectangles and
  trapezoids in compressed format, polygons may be split or merged when read
  back. The geometry (shape and area) is preserved, but the number of
  `POLYGON`s can change.
- **Polygons with very many vertices** may be split during GDSII writing (the
  shape is unchanged).

---

## 6. Dependencies

- Python 3
- `gdstk` (`pip install gdstk`) — provides bidirectional GDSII / OASIS I/O.
