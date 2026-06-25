#!/usr/bin/env python3
"""テキスト -> GDSII 変換（gds2txt.py の逆変換）。

使い方:
    python3 txt2gds.py input.txt output.gds

gds2txt.py が出力する行指向テキストを読み、GDSII を生成する。
角度はテキスト中では度(degree)。gdstk へ渡す際にラジアンへ変換する。
"""
import sys
import json
import math
import gdstk


def parse(lines):
    unit = 1e-6
    precision = 1e-9
    # セル名 -> Cell。参照解決のため先に全セルを作る必要があるので
    # 参照は (cell, params) を貯めて最後にまとめて生成する。
    cells = {}
    pending_refs = []           # (parent_cell, kind, fields)

    cur_cell = None
    state = None                # None / "HEADER" / "POLYGON" / "PATH"
    poly_layer = poly_dtype = None
    poly_pts = []
    path_layer = path_dtype = path_width = path_ends = None

    def decode_ends(t):
        if t.startswith("ext:"):
            _, b, e = t.split(":")
            return (float(b), float(e))
        return t

    def get_cell(name):
        if name not in cells:
            cells[name] = gdstk.Cell(name)
        return cells[name]

    for raw in lines:
        line = raw.strip()
        if not line or line.startswith("#"):
            continue

        if state in ("POLYGON", "PATH"):
            if line == "END":
                if state == "POLYGON":
                    cur_cell.add(gdstk.Polygon(poly_pts, poly_layer, poly_dtype))
                else:
                    # simple_path=True で GDS の PATH 要素として書き出される
                    # （False だと boundary=多角形に変換されてしまう）
                    cur_cell.add(gdstk.FlexPath(
                        poly_pts, path_width, ends=path_ends,
                        layer=path_layer, datatype=path_dtype,
                        simple_path=True))
                poly_pts = []
                state = "CELL"
            else:
                x, y = line.split()
                poly_pts.append((float(x), float(y)))
            continue

        tok = line.split()
        key = tok[0]

        if key == "HEADER":
            state = "HEADER"
        elif key == "UNIT" and state == "HEADER":
            unit = float(tok[1])
        elif key == "PRECISION" and state == "HEADER":
            precision = float(tok[1])
        elif key == "CELL":
            cur_cell = get_cell(tok[1])
            state = "CELL"
        elif key == "END":
            cur_cell = None
            state = None
        elif key == "POLYGON":
            poly_layer = int(tok[1])
            poly_dtype = int(tok[2])
            poly_pts = []
            state = "POLYGON"
        elif key == "PATH":
            # PATH layer datatype width ends
            path_layer = int(tok[1])
            path_dtype = int(tok[2])
            path_width = float(tok[3])
            path_ends = decode_ends(tok[4])
            poly_pts = []
            state = "PATH"
        elif key == "TEXT":
            # TEXT layer texttype x y anchor rot mag xref "string"
            parts = line.split(None, 9)
            layer = int(parts[1]); texttype = int(parts[2])
            x = float(parts[3]); y = float(parts[4])
            anchor = parts[5]
            rot = math.radians(float(parts[6]))
            mag = float(parts[7])
            xref = bool(int(parts[8]))
            text = json.loads(parts[9])
            cur_cell.add(gdstk.Label(
                text, (x, y), anchor=anchor, rotation=rot,
                magnification=mag, x_reflection=xref,
                layer=layer, texttype=texttype))
        elif key in ("SREF", "AREF"):
            pending_refs.append((cur_cell, key, tok[1:]))
        else:
            raise ValueError(f"未知の行: {line!r}")

    # 参照を解決（全セル生成後）
    for parent, kind, f in pending_refs:
        name = f[0]
        x = float(f[1]); y = float(f[2])
        rot = math.radians(float(f[3]))
        mag = float(f[4]); xref = bool(int(f[5]))
        target = get_cell(name)
        ref = gdstk.Reference(target, origin=(x, y), rotation=rot,
                              magnification=mag, x_reflection=xref)
        if kind == "AREF":
            cols = int(f[6]); rows = int(f[7])
            v1 = (float(f[8]), float(f[9]))
            v2 = (float(f[10]), float(f[11]))
            ref.repetition = gdstk.Repetition(
                columns=cols, rows=rows, v1=v1, v2=v2)
        parent.add(ref)

    lib = gdstk.Library(unit=unit, precision=precision)
    for cell in cells.values():
        lib.add(cell)
    return lib


def main(argv):
    if len(argv) < 3:
        sys.exit(__doc__)
    with open(argv[1]) as f:
        lib = parse(f)
    lib.write_gds(argv[2])


if __name__ == "__main__":
    main(sys.argv)
