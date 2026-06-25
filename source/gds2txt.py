#!/usr/bin/env python3
"""GDSII -> テキスト変換。

使い方:
    python3 gds2txt.py input.gds [output.txt]
    # output.txt を省略すると標準出力へ

txt2gds.py で読み戻せる行指向のテキスト形式で出力する。

対応要素:
    - POLYGON  ... 多角形
    - PATH     ... パス（中心線・線幅・端点形状を保持）
    - TEXT     ... ラベル
    - SREF     ... セル参照（単一配置）
    - AREF     ... セル参照（配列。rectangular / regular のみ。その他は SREF に展開）
プロパティや BOX/NODE 等の要素は無視する。
角度は度(degree)で出力する（gdstk 内部はラジアン）。
"""
import sys
import json
import math
import gdstk


def fmt(v):
    """float をなるべく短く round-trip 可能に文字列化。整数値は整数表記。"""
    v = float(v)
    if v == int(v):
        return str(int(v))
    return repr(v)


# gdstk が読み取り時に返す端点名 -> FlexPath コンストラクタが受け付ける名前
END_READ2WRITE = {"extendend": "extended"}


def write_polygon(out, poly):
    out.write(f"  POLYGON {poly.layer} {poly.datatype}\n")
    for x, y in poly.points:
        out.write(f"    {fmt(x)} {fmt(y)}\n")
    out.write("  END\n")


def encode_ends(e):
    """端点形状を1トークンへ。文字列(flush等)はそのまま、
    カスタム延長(2要素)は 'ext:<begin>:<end>' で表現。"""
    if isinstance(e, str):
        return END_READ2WRITE.get(e, e)
    b, t = e
    return f"ext:{fmt(b)}:{fmt(t)}"


def write_path(out, path):
    # GDS の PATH は単一サブパス・一定線幅。複数サブパスの FlexPath は
    # GDS 読み込みでは生じないが、念のため多角形へ平坦化する。
    if path.num_paths != 1:
        for poly in path.to_polygons():
            write_polygon(out, poly)
        return
    layer = path.layers[0]
    dtype = path.datatypes[0]
    width = float(path.widths()[0][0])
    ends = encode_ends(path.ends[0])
    out.write(f"  PATH {layer} {dtype} {fmt(width)} {ends}\n")
    for x, y in path.spine():
        out.write(f"    {fmt(x)} {fmt(y)}\n")
    out.write("  END\n")


def dump(lib, out):
    out.write("HEADER\n")
    out.write(f"  UNIT {lib.unit!r}\n")
    out.write(f"  PRECISION {lib.precision!r}\n")
    out.write("\n")

    for cell in lib.cells:
        out.write(f"CELL {cell.name}\n")

        for poly in cell.polygons:
            write_polygon(out, poly)

        for path in cell.paths:
            write_path(out, path)

        for lab in cell.labels:
            x, y = lab.origin
            out.write(
                f"  TEXT {lab.layer} {lab.texttype} {fmt(x)} {fmt(y)} "
                f"{lab.anchor} {fmt(math.degrees(lab.rotation))} "
                f"{fmt(lab.magnification)} {int(lab.x_reflection)} "
                f"{json.dumps(lab.text)}\n"
            )

        for ref in cell.references:
            name = ref.cell.name if ref.cell is not None else ref.cell_name
            x, y = ref.origin
            base = (
                f"{name} {fmt(x)} {fmt(y)} {fmt(math.degrees(ref.rotation))} "
                f"{fmt(ref.magnification)} {int(ref.x_reflection)}"
            )
            rep = ref.repetition
            if rep is not None and rep.size > 0:
                # 配列参照
                cols = rep.columns
                rows = rep.rows
                if rep.spacing is not None:           # rectangular
                    cols = cols if cols else 1
                    rows = rows if rows else 1
                    v1 = (rep.spacing[0], 0.0)
                    v2 = (0.0, rep.spacing[1])
                elif rep.v1 is not None and rep.columns is not None:  # regular
                    v1 = tuple(rep.v1)
                    v2 = tuple(rep.v2)
                else:
                    # その他(explicit 等) は個別 SREF に展開
                    for ox, oy in rep.get_offsets():
                        out.write(
                            f"  SREF {name} {fmt(x + ox)} {fmt(y + oy)} "
                            f"{fmt(math.degrees(ref.rotation))} "
                            f"{fmt(ref.magnification)} {int(ref.x_reflection)}\n"
                        )
                    continue
                out.write(
                    f"  AREF {base} {cols} {rows} "
                    f"{fmt(v1[0])} {fmt(v1[1])} {fmt(v2[0])} {fmt(v2[1])}\n"
                )
            else:
                out.write(f"  SREF {base}\n")

        out.write("END\n\n")


def main(argv):
    if len(argv) < 2:
        sys.exit(__doc__)
    infile = argv[1]
    lib = gdstk.read_gds(infile)
    if len(argv) >= 3:
        with open(argv[2], "w") as f:
            dump(lib, f)
    else:
        dump(lib, sys.stdout)


if __name__ == "__main__":
    main(sys.argv)
