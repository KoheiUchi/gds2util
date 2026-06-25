#!/usr/bin/env python3
"""GDSII の 2 つの CELL を Layer 毎に形状比較するツール。

使い方:
    python3 cell_lvl.py control.txt

コントロールファイルに比較内容を記述し、2 つの CELL の「同一 Layer の形状」を
比較する。各 CELL は階層を全展開し、PATH / Polygon / BOX などあらゆる図形種を
ポリゴンへ変換したうえで、同一 Layer の図形をすべて OR（和）してから形状その
ものを比較する。差分があれば、指定した出力 GDSII へ差分図形を同じ Layer で
書き出す。

------------------------------------------------------------------------
コントロールファイルの書式
------------------------------------------------------------------------
- 行指向。1 行 1 ディレクティブ。トークンは空白区切り。
- '#' 以降はコメント。空行は無視。
- 各行は次の形:
      DIRECTIVE  位置引数...  KEY=VALUE...
  KEY=VALUE 形式のトークンはオプション、それ以外は位置引数として扱う。

対応ディレクティブ:

  COMPARE <gdsA> <cellA> <gdsB> <cellB> [OFFSET=dx,dy] [CELL=<out>]
          [DTA=<n>] [DTB=<n>]
      <gdsA> 内の <cellA>（A）と <gdsB> 内の <cellB>（B）を比較する。
      <gdsA> と <gdsB> は同じファイルでもよい。<cellA> と <cellB> は
      同名でも別名でもよい（いずれも完全一致で探す）。
      両 CELL は階層を全展開し、PATH / BOX なども含め全図形をポリゴン化、
      同一 Layer の図形を OR してから比較する。

      OFFSET=dx,dy : 比較前に B 側を (dx, dy) um だけ平行移動してから
                     比較する（原点合わせ用、負値可）。省略時は (0,0)。
      CELL=<out>   : 差分を書き出す出力 CELL 名。省略時は "<cellA>_DIFF"。
      DTA=<n>      : A にしか無い図形 (A-B) を出力する datatype。既定 0。
      DTB=<n>      : B にしか無い図形 (B-A) を出力する datatype。既定 1。

      COMPARE は複数記述でき、各行が 1 つの出力 CELL を生む。差分が
      無かった COMPARE は出力 CELL を作らない（その旨を表示する）。

  OUTPUT <gdsfile> [UNIT=u] [PRECISION=p]
      差分を書き出す出力 GDSII を 1 つ指定する。
      UNIT 省略時は cellA 側ファイルの UNIT を継承する。
      PRECISION 省略時は両ファイルのうち細かい方（小さい値）を使う。
      （PRECISION を入力より粗くすると差分図形が丸めで劣化し得る。）

------------------------------------------------------------------------
差分の表し方
------------------------------------------------------------------------
- 各 Layer について A の和形状と B の和形状を比較し、
    A-B（A にしか無い領域）を datatype=DTA（既定 0）
    B-A（B にしか無い領域）を datatype=DTB（既定 1）
  として同じ Layer で出力 CELL に格納する。
- どの Layer にも差分が無ければ「差分なし」と表示し、その CELL は作らない。
- 全 COMPARE で差分が無い場合は出力ファイルを作成しない。

------------------------------------------------------------------------
比較の精度について
------------------------------------------------------------------------
- 比較は両ファイルの DB グリッドのうち細かい方を共通グリッドとし、
  全座標を整数 DB 座標へスナップしてから OR / 差分を計算する。これにより
  OFFSET 換算や UNIT 差による浮動小数誤差で「偽の差分」が出ることを防ぐ。
- A と B で UNIT/PRECISION が異なる場合も物理長を基準に正しく比較する。

記述例:
    # 基準 DECAP1（a 由来）と変種 DECAP1_1（d 由来）を比較
    COMPARE DECAP1_a.gds DECAP1  DECAP1_d.gds DECAP1_1
    OUTPUT  diff.gds
    # → 出力 CELL "DECAP1_DIFF" に差分を格納

    # 原点を (1.5, 0) um ずらして比較し、CELL 名を指定
    COMPARE A.gds TOP  B.gds TOP  OFFSET=1.5,0  CELL=TOP_DIFF
    OUTPUT  diff.gds  PRECISION=1e-9
"""
import sys
import re
import gdstk


# ======================================================================
# コントロールファイル解析
# ======================================================================
class ControlError(Exception):
    """コントロールファイルの記述エラー。行番号付きで報告する。"""


def parse_control(path):
    """コントロールファイルを解析し (compares, output) を返す。

    compares : [{'fileA','cellA','fileB','cellB','offset'(dx,dy um),
                 'out'(None可),'dta','dtb','lineno'}, ...]（記述順）
    output   : {'file','unit','precision','lineno'}
    """
    compares = []
    output = None

    try:
        f = open(path)
    except OSError as e:
        raise ControlError(f"コントロールファイルを開けません: {e}")

    with f:
        for lineno, raw in enumerate(f, 1):
            line = raw.split("#", 1)[0].strip()
            if not line:
                continue

            tokens = line.split()
            directive = tokens[0].upper()
            positional, options = [], {}
            for t in tokens[1:]:
                if "=" in t:
                    k, v = t.split("=", 1)
                    options[k.upper()] = v
                else:
                    positional.append(t)

            if directive == "COMPARE":
                if len(positional) != 4:
                    raise ControlError(
                        f"{path}:{lineno}: COMPARE は "
                        f"<gdsA> <cellA> <gdsB> <cellB> が必要です")
                compares.append({
                    "fileA": positional[0],
                    "cellA": positional[1],
                    "fileB": positional[2],
                    "cellB": positional[3],
                    "offset": _parse_offset(options.get("OFFSET"), path, lineno),
                    "out": options.get("CELL"),
                    "dta": _parse_int(options.get("DTA"), "DTA", path, lineno, 0),
                    "dtb": _parse_int(options.get("DTB"), "DTB", path, lineno, 1),
                    "lineno": lineno,
                })
            elif directive == "OUTPUT":
                if output is not None:
                    raise ControlError(
                        f"{path}:{lineno}: OUTPUT は 1 つだけ指定できます")
                if len(positional) < 1:
                    raise ControlError(
                        f"{path}:{lineno}: OUTPUT は <gdsfile> が必要です")
                output = {
                    "file": positional[0],
                    "unit": _parse_float(options.get("UNIT"), "UNIT", path, lineno),
                    "precision": _parse_float(
                        options.get("PRECISION"), "PRECISION", path, lineno),
                    "lineno": lineno,
                }
            else:
                raise ControlError(
                    f"{path}:{lineno}: 未知のディレクティブ {directive!r}")

    if not compares:
        raise ControlError(f"{path}: COMPARE がありません")
    if output is None:
        raise ControlError(f"{path}: OUTPUT がありません")
    return compares, output


def _parse_offset(value, path, lineno):
    """OFFSET=dx,dy（um）を (dx, dy) の float タプルで返す。省略時 (0,0)。"""
    if value is None:
        return (0.0, 0.0)
    parts = value.split(",")
    if len(parts) != 2:
        raise ControlError(
            f"{path}:{lineno}: OFFSET は dx,dy 形式です（um）: {value!r}")
    try:
        return (float(parts[0]), float(parts[1]))
    except ValueError:
        raise ControlError(
            f"{path}:{lineno}: OFFSET の値が数値ではありません: {value!r}")


def _parse_float(value, name, path, lineno):
    if value is None:
        return None
    try:
        return float(value)
    except ValueError:
        raise ControlError(f"{path}:{lineno}: {name} は数値です: {value!r}")


def _parse_int(value, name, path, lineno, default):
    if value is None:
        return default
    try:
        return int(value)
    except ValueError:
        raise ControlError(f"{path}:{lineno}: {name} は整数です: {value!r}")


# ======================================================================
# 形状の取得と比較
# ======================================================================
def cell_polygons_by_layer(cell):
    """cell を階層展開し、全図形をポリゴン化して {layer: [Polygon,...]} を返す。

    get_polygons(include_paths=True, apply_repetitions=True) により、
    PATH / BOX / 配列参照 / 下位 CELL もすべてポリゴンとして取得する。
    """
    by_layer = {}
    for poly in cell.get_polygons():
        by_layer.setdefault(poly.layer, []).append(poly)
    return by_layer


def to_grid(polys, unit, work_prec, offset_m=(0.0, 0.0)):
    """ポリゴン群を共通グリッドの整数 DB 座標へスナップして返す。

    unit       : このポリゴンが属するファイルの UNIT（m/ユーザ単位）
    work_prec  : 共通グリッド間隔（m/DB ステップ）
    offset_m   : 物理座標(m)で加える平行移動量 (ox, oy)
    整数座標(float)のポリゴンを返す（layer/datatype は比較では未使用）。
    """
    f = unit / work_prec          # ユーザ座標 -> DB ステップ数の係数
    ox = offset_m[0] / work_prec  # オフセットを DB ステップ数へ
    oy = offset_m[1] / work_prec
    out = []
    for p in polys:
        pts = [(round(x * f + ox), round(y * f + oy)) for x, y in p.points]
        out.append(gdstk.Polygon(pts))
    return out


def grid_to_user(poly, work_prec, unit_out):
    """整数 DB 座標のポリゴンを出力ユーザ座標へその場で変換する。

    user = q * work_prec / unit_out。書き出し時の量子化
    round(user * unit_out / prec_out) は prec_out==work_prec なら q に戻る。
    （Polygon.points は書き込み不可のため scale() で座標を変更する。）
    """
    g = work_prec / unit_out
    poly.scale(g, g)


def compare_cells(cellA, unitA, precA, cellB, unitB, precB, offset_um, dta, dtb):
    """A と B を Layer 毎に比較し、差分ポリゴン群と統計を返す。

    返り値: (diffs, work_prec)
      diffs : [{'layer','side'('A'|'B'),'poly'(整数DB座標),'area_q2'}, ...]
      side='A' は A-B（A のみ）、'B' は B-A（B のみ）。
    """
    work_prec = min(precA, precB)
    offset_m = (offset_um[0] * 1e-6, offset_um[1] * 1e-6)

    layersA = cell_polygons_by_layer(cellA)
    layersB = cell_polygons_by_layer(cellB)

    diffs = []
    for layer in sorted(set(layersA) | set(layersB)):
        gridA = to_grid(layersA.get(layer, []), unitA, work_prec)
        gridB = to_grid(layersB.get(layer, []), unitB, work_prec, offset_m)

        # 整数座標なので boolean は precision=1（整数解像度）で厳密。
        a_only = gdstk.boolean(gridA, gridB, "not", precision=1.0,
                               layer=layer, datatype=dta) if gridA else []
        b_only = gdstk.boolean(gridB, gridA, "not", precision=1.0,
                               layer=layer, datatype=dtb) if gridB else []

        for poly in a_only:
            area = abs(poly.area())
            if area > 0:
                diffs.append({"layer": layer, "side": "A",
                              "poly": poly, "area_q2": area})
        for poly in b_only:
            area = abs(poly.area())
            if area > 0:
                diffs.append({"layer": layer, "side": "B",
                              "poly": poly, "area_q2": area})

    return diffs, work_prec


# ======================================================================
# メイン処理
# ======================================================================
def _unique_name(base, taken):
    """taken に無い CELL 名を返す（衝突時は base__1, __2, ...）。"""
    if base not in taken:
        return base
    n = 1
    while f"{base}__{n}" in taken:
        n += 1
    return f"{base}__{n}"


def _find_cell(cells, name, fname):
    if name not in cells:
        avail = ", ".join(sorted(cells)) or "(なし)"
        raise ControlError(
            f"{fname}: CELL {name!r} がありません。候補: {avail}")
    return cells[name]


def run(compares, output):
    lib_cache = {}   # file -> {name: Cell}
    lib_units = {}   # file -> (unit, precision)

    def load(fname):
        if fname not in lib_cache:
            try:
                lib = gdstk.read_gds(fname)
            except Exception as e:
                raise ControlError(f"入力 GDS を読めません {fname!r}: {e}")
            lib_cache[fname] = {c.name: c for c in lib.cells}
            lib_units[fname] = (lib.unit, lib.precision)
        return lib_cache[fname]

    out_cells = {}        # name -> gdstk.Cell（差分ありのみ）
    work_precs = []       # 出力 PRECISION 既定の決定用
    unitA_first = None    # 出力 UNIT 既定の決定用（最初の cellA 側）

    for spec in compares:
        cellsA = load(spec["fileA"])
        cellsB = load(spec["fileB"])
        cA = _find_cell(cellsA, spec["cellA"], spec["fileA"])
        cB = _find_cell(cellsB, spec["cellB"], spec["fileB"])
        unitA, precA = lib_units[spec["fileA"]]
        unitB, precB = lib_units[spec["fileB"]]
        if unitA_first is None:
            unitA_first = unitA

        if (unitA, precA) != (unitB, precB):
            print(f"注意: {spec['cellA']} と {spec['cellB']} で UNIT/PRECISION が "
                  f"異なります（{unitA}/{precA} と {unitB}/{precB}）。"
                  f"物理長を基準に比較します。", file=sys.stderr)

        diffs, work_prec = compare_cells(
            cA, unitA, precA, cB, unitB, precB,
            spec["offset"], spec["dta"], spec["dtb"])
        work_precs.append(work_prec)

        label = f"{spec['cellA']} vs {spec['cellB']}"
        if spec["offset"] != (0.0, 0.0):
            label += f" (OFFSET={spec['offset'][0]},{spec['offset'][1]} um)"

        if not diffs:
            print(f"{label}: 差分なし", file=sys.stderr)
            continue

        # Layer 毎の差分面積を集計して表示
        um2 = (work_prec * 1e6) ** 2   # 1 q^2 あたりの um^2
        per_layer = {}
        for d in diffs:
            slot = per_layer.setdefault(d["layer"], {"A": 0.0, "B": 0.0})
            slot[d["side"]] += d["area_q2"] * um2

        out_name = spec["out"] or f"{spec['cellA']}_DIFF"
        out_name = _unique_name(out_name, out_cells)
        if spec["out"] and out_name != spec["out"]:
            print(f"注意: 出力 CELL 名 {spec['out']!r} が衝突するため "
                  f"{out_name!r} に変更しました。", file=sys.stderr)

        cell = gdstk.Cell(out_name)
        for d in diffs:
            cell.add(d["poly"])
        out_cells[out_name] = {"cell": cell, "work_prec": work_prec}

        print(f"{label}: 差分あり -> CELL {out_name!r}", file=sys.stderr)
        for layer in sorted(per_layer):
            a, b = per_layer[layer]["A"], per_layer[layer]["B"]
            print(f"    Layer {layer}: A-only(dt={spec['dta']})={a:.6g} um^2, "
                  f"B-only(dt={spec['dtb']})={b:.6g} um^2", file=sys.stderr)

    if not out_cells:
        print("全 COMPARE で差分なし。出力ファイルは作成しません。",
              file=sys.stderr)
        return

    # 出力 UNIT/PRECISION の決定
    unit = output["unit"] if output["unit"] is not None else unitA_first
    precision = (output["precision"] if output["precision"] is not None
                 else min(work_precs))
    if output["precision"] is not None and output["precision"] > min(work_precs):
        print(f"注意: 出力 PRECISION={output['precision']} は比較グリッド "
              f"{min(work_precs)} より粗いため、差分図形が丸めで劣化し得ます。",
              file=sys.stderr)

    # 整数 DB 座標を出力ユーザ座標へ変換し直す（セル毎の work_prec を使う）
    out_lib = gdstk.Library(unit=unit, precision=precision)
    for entry in out_cells.values():
        cell, wp = entry["cell"], entry["work_prec"]
        for poly in cell.polygons:
            grid_to_user(poly, wp, unit)
        out_lib.add(cell)
    out_lib.write_gds(output["file"])

    print(f"{output['file']}: {len(out_cells)} CELL に差分を書き出しました",
          file=sys.stderr)


def main(argv):
    if len(argv) != 2:
        sys.exit(__doc__)
    try:
        compares, output = parse_control(argv[1])
        run(compares, output)
    except ControlError as e:
        sys.exit(f"エラー: {e}")


if __name__ == "__main__":
    main(sys.argv)
