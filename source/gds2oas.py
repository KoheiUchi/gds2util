#!/usr/bin/env python3
"""GDSII -> OASIS 変換。

使い方:
    python3 gds2oas.py input.gds [output.oas]
    # output.oas を省略すると input の拡張子を .oas に置き換えたファイル名

gdstk でレイアウトを読み込み、OASIS として書き出すだけの薄いラッパー。
セル階層・POLYGON/PATH/TEXT/SREF/AREF・単位精度はそのまま保持される。

OASIS 書き出しオプション:
    --compression=N      ... セル圧縮レベル 0..9 (既定 6, 0で無効)
    --validation=TYPE    ... ファイル検証 crc32 / checksum32 (既定なし)
"""
import os
import sys
import gdstk


def main(argv):
    args = [a for a in argv[1:] if not a.startswith("--")]
    opts = [a for a in argv[1:] if a.startswith("--")]

    if not args:
        sys.exit(__doc__)

    infile = args[0]
    outfile = args[1] if len(args) >= 2 else os.path.splitext(infile)[0] + ".oas"

    compression = 6
    validation = None
    for o in opts:
        if o.startswith("--compression="):
            compression = int(o.split("=", 1)[1])
        elif o.startswith("--validation="):
            validation = o.split("=", 1)[1]
        else:
            sys.exit(f"不明なオプション: {o}\n{__doc__}")

    lib = gdstk.read_gds(infile)
    lib.write_oas(outfile, compression_level=compression, validation=validation)
    print(f"{infile} -> {outfile}  (cells={len(lib.cells)})", file=sys.stderr)


if __name__ == "__main__":
    main(sys.argv)
