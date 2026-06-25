#!/usr/bin/env python3
"""OASIS -> GDSII 変換。

使い方:
    python3 oas2gds.py input.oas [output.gds]
    # output.gds を省略すると input の拡張子を .gds に置き換えたファイル名

gdstk でレイアウトを読み込み、GDSII として書き出すだけの薄いラッパー。
セル階層・POLYGON/PATH/TEXT/SREF/AREF・単位精度はそのまま保持される。

注意:
    - OASIS 固有の機能（任意の繰り返し配置・PROPERTY 等）のうち
      GDSII で表現できないものは gdstk が個別要素へ展開／省略する。
"""
import os
import sys
import gdstk


def main(argv):
    if len(argv) < 2:
        sys.exit(__doc__)

    infile = argv[1]
    outfile = argv[2] if len(argv) >= 3 else os.path.splitext(infile)[0] + ".gds"

    lib = gdstk.read_oas(infile)
    lib.write_gds(outfile)
    print(f"{infile} -> {outfile}  (cells={len(lib.cells)})", file=sys.stderr)


if __name__ == "__main__":
    main(sys.argv)
