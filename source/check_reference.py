#!/usr/bin/env python3
"""GDSII の CELL 参照関係チェックツール。

使い方:
    python3 check_reference.py control.txt

コントロールファイルに指示を記述し、1 個以上の入力 GDSII を読み込んで、
指定した TOP CELL から下位階層の参照（SREF / AREF）をたどる。最下層まで
たどった結果、参照先 CELL の実体がどの入力 GDSII にも無い場合は Warning を
出力する。LIST_TREE を指定すると、TOP からの参照ツリーをファイルへ出力する。

------------------------------------------------------------------------
コントロールファイルの書式
------------------------------------------------------------------------
- 行指向。1 行 1 ディレクティブ。トークンは空白区切り。
- '#' 以降はコメント（行頭・行末いずれも可）。空行は無視。
- 各行は次の形:
      DIRECTIVE  位置引数...  KEY=VALUE...
  KEY=VALUE 形式のトークンはオプション、それ以外は位置引数として扱う。

対応ディレクティブ:

  INPUT <gdsfile>
      入力 GDSII を 1 つ指定する。INPUT は複数記述でき、記述順に処理する。
      全 INPUT の CELL をまとめて 1 つの名前空間として扱い、参照先 CELL は
      どの入力ファイルからでも解決する。最低 1 つの INPUT が必要。

  TOP <cellname>
      参照をたどり始める TOP CELL 名（完全一致）。必須（1 つだけ）。

  LIST_TREE [<outfile>]
      TOP からの参照ツリーをファイルへ出力する。
      <outfile> 省略時の既定は "<TOP>_TREE.txt"。

------------------------------------------------------------------------
動作
------------------------------------------------------------------------
- TOP から参照をたどり、参照先 CELL の実体が入力 GDSII に無ければ Warning。
- 同名 CELL が複数の入力ファイルに在る場合は Warning を出し、cell_lvl.py の
  形状比較で各実体が同一かどうか検証する。レイアウトに差分があれば
  エラーメッセージを出力する（終了コード 1）。同名で複数在る場合、参照の
  解決には「後ろ側（後で記述した INPUT）」のファイルの実体を採用する。
- LIST_TREE 指定時のみツリーファイルを書き出す（既定 "<TOP>_TREE.txt"）。

記述例:
    # 1 つのファイル内で TOP の参照をチェックし、ツリーを既定名へ出力
    INPUT     TR-1um_STDCELL.gds
    TOP       MUX2
    LIST_TREE                       # -> MUX2_TREE.txt

    # 複数ファイルをまたいで参照を解決し、ツリー名を指定
    INPUT     DECAP1_a.gds
    INPUT     DECAP1_b.gds
    TOP       DECAP1
    LIST_TREE decap_tree.txt
"""
import contextlib
import os
import sys
import warnings

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gdstk
import cell_lvl


@contextlib.contextmanager
def _quiet_gds_read():
    """gdstk の GDS 読み込み時に出る未解決参照の警告を抑止する。

    1 ファイル単位で読むと、他の入力ファイルにある CELL への参照が
    「Missing referenced cell」と報告される。参照は全入力ファイルを
    まとめて解決するため、ここでの個別警告は誤解を招く。実体の無い
    参照はこのツールが改めて Warning として報告する。Python 側の
    RuntimeWarning と、C 拡張が fd 2 へ直接出す [GDSTK] 行の両方を抑止する。
    """
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        stderr_fd = sys.stderr.fileno()
        saved_fd = os.dup(stderr_fd)
        with open(os.devnull, "w") as devnull:
            sys.stderr.flush()
            os.dup2(devnull.fileno(), stderr_fd)
            try:
                yield
            finally:
                sys.stderr.flush()
                os.dup2(saved_fd, stderr_fd)
                os.close(saved_fd)


# ======================================================================
# コントロールファイル解析
# ======================================================================
class ControlError(Exception):
    """コントロールファイルの記述エラー。行番号付きで報告する。"""


def parse_control(path):
    """コントロールファイルを解析し (inputs, top, tree) を返す。

    inputs : [gdsfile, ...]（記述順）
    top    : TOP CELL 名（str）
    tree   : LIST_TREE 指定時 {'file': outfile or None}、未指定なら None
    """
    inputs = []
    top = None
    tree = None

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

            if directive == "INPUT":
                if len(positional) < 1:
                    raise ControlError(
                        f"{path}:{lineno}: INPUT は <gdsfile> が必要です")
                inputs.append(positional[0])
            elif directive == "TOP":
                if len(positional) < 1:
                    raise ControlError(
                        f"{path}:{lineno}: TOP は <cellname> が必要です")
                if top is not None:
                    raise ControlError(
                        f"{path}:{lineno}: TOP は 1 つだけ指定できます")
                top = positional[0]
            elif directive == "LIST_TREE":
                if len(positional) > 1:
                    raise ControlError(
                        f"{path}:{lineno}: LIST_TREE の位置引数が多すぎます: "
                        f"{positional!r}")
                tree = {
                    "file": positional[0] if positional else None,
                }
            else:
                raise ControlError(
                    f"{path}:{lineno}: 未知のディレクティブ {directive!r}")

    if not inputs:
        raise ControlError(f"{path}: INPUT がありません")
    if top is None:
        raise ControlError(f"{path}: TOP がありません（TOP CELL 名は必須です）")
    return inputs, top, tree


# ======================================================================
# 参照の取得
# ======================================================================
def _ref_name(ref):
    """参照先 CELL 名を返す。

    gdstk では ref.cell が Cell / RawCell（解決済み）、str（未解決＝同一
    ファイルに実体が無い参照）、None のいずれにもなり得る。いずれの場合も
    名前を取り出す。
    """
    c = ref.cell
    if c is None:
        return ref.cell_name
    if isinstance(c, str):
        return c
    return c.name


def referenced_counts(cell):
    """cell が直接参照する下位 CELL を {name: 配置数} で返す。

    AREF（配列参照）は repetition を展開した配置数を数える。
    """
    counts = {}
    for ref in cell.references:
        name = _ref_name(ref)
        if name is None:
            continue
        rep = ref.repetition
        n = rep.size if (rep is not None and rep.size) else 1
        counts[name] = counts.get(name, 0) + n
    return counts


# ======================================================================
# メイン処理
# ======================================================================
def run(inputs, top, tree):
    file_cells = {}    # file -> {name: Cell}
    file_units = {}    # file -> (unit, precision)
    name_files = {}    # name -> [file, ...]（記述順）
    resolved = {}      # name -> Cell（後勝ちで採用した実体）

    for fname in inputs:
        try:
            with _quiet_gds_read():
                lib = gdstk.read_gds(fname)
        except Exception as e:
            raise ControlError(f"入力 GDS を読めません {fname!r}: {e}")
        cells = {c.name: c for c in lib.cells}
        file_cells[fname] = cells
        file_units[fname] = (lib.unit, lib.precision)
        for name, cell in cells.items():
            name_files.setdefault(name, []).append(fname)
            resolved[name] = cell   # 後勝ち（後の INPUT を採用）

    if top not in resolved:
        avail = ", ".join(sorted(resolved)) or "(なし)"
        raise ControlError(
            f"TOP CELL {top!r} がどの入力ファイルにもありません。候補: {avail}")

    had_error = False

    # --- 参照ツリーをたどり、到達 CELL・欠落参照を収集 ---------------------
    reachable = set()       # 到達した（実体のある）CELL 名
    missing = {}            # 欠落 CELL 名 -> それを参照する親名（最初の 1 つ）

    def walk(name, ancestors):
        """name の下位参照をたどる。ancestors は循環検出用の祖先集合。"""
        reachable.add(name)
        for child, _cnt in sorted(referenced_counts(resolved[name]).items()):
            if child not in resolved:
                missing.setdefault(child, name)
                continue
            if child in ancestors:
                # 循環参照は一度だけ警告し、これ以上たどらない
                print(f"Warning: 循環参照を検出しました（{name!r} -> {child!r}）。"
                      f"これ以上たどりません。", file=sys.stderr)
                continue
            if child in reachable:
                continue
            walk(child, ancestors | {name})

    walk(top, set())

    for child in sorted(missing):
        print(f"Warning: 参照先 CELL {child!r} の実体が入力ファイルにありません "
              f"（{missing[child]!r} から参照）", file=sys.stderr)

    # --- 同名 CELL の重複チェック（到達 CELL のみ対象）---------------------
    for name in sorted(reachable):
        files = name_files[name]
        if len(files) < 2:
            continue
        print(f"Warning: CELL {name!r} が複数の入力ファイルに存在します: "
              f"{', '.join(files)}。形状が同一か検証します。", file=sys.stderr)
        if compare_duplicates(name, files, file_cells, file_units):
            had_error = True

    print(f"参照チェック完了: TOP={top!r}, 到達 CELL {len(reachable)} 件, "
          f"欠落参照 {len(missing)} 件", file=sys.stderr)

    # --- LIST_TREE 出力 ---------------------------------------------------
    if tree is not None:
        outfile = tree["file"] or f"{top}_TREE.txt"
        write_tree(outfile, top, resolved, name_files)
        print(f"{outfile}: 参照ツリーを書き出しました", file=sys.stderr)

    return had_error


def compare_duplicates(name, files, file_cells, file_units):
    """同名 CELL を先頭ファイルと他ファイルで形状比較する。

    差分があれば各ペアについてエラーメッセージを出力し True を返す。
    """
    base_file = files[0]
    cellA = file_cells[base_file][name]
    unitA, precA = file_units[base_file]
    found_diff = False

    for other in files[1:]:
        cellB = file_cells[other][name]
        unitB, precB = file_units[other]
        diffs, work_prec = cell_lvl.compare_cells(
            cellA, unitA, precA, cellB, unitB, precB,
            offset_um=(0.0, 0.0), dta=0, dtb=1)
        if not diffs:
            print(f"  OK: CELL {name!r} は {base_file} と {other} で形状一致",
                  file=sys.stderr)
            continue

        found_diff = True
        um2 = (work_prec * 1e6) ** 2
        per_layer = {}
        for d in diffs:
            slot = per_layer.setdefault(d["layer"], {"A": 0.0, "B": 0.0})
            slot[d["side"]] += d["area_q2"] * um2
        print(f"  エラー: CELL {name!r} は {base_file} と {other} で "
              f"レイアウトに差分があります", file=sys.stderr)
        for layer in sorted(per_layer):
            a, b = per_layer[layer]["A"], per_layer[layer]["B"]
            print(f"      Layer {layer}: {base_file}-only={a:.6g} um^2, "
                  f"{other}-only={b:.6g} um^2", file=sys.stderr)

    return found_diff


def write_tree(outfile, top, resolved, name_files):
    """TOP からの参照ツリーをインデント形式でファイルへ書き出す。

    同名 CELL が複数親から参照される場合はそれぞれの位置で展開する。
    循環参照はその場で打ち切る。実体の無い参照は (MISSING) と表記する。
    """
    lines = [f"# 参照ツリー  TOP={top}"]

    def emit(name, depth, count, ancestors):
        indent = "    " * depth
        suffix = f"  [x{count}]" if count and count > 1 else ""
        if name not in resolved:
            lines.append(f"{indent}{name}{suffix}  (MISSING: 入力ファイルに実体なし)")
            return
        dup = "  (DUP: %s)" % ", ".join(name_files[name]) \
            if len(name_files[name]) > 1 else ""
        if name in ancestors:
            lines.append(f"{indent}{name}{suffix}{dup}  (CYCLE)")
            return
        lines.append(f"{indent}{name}{suffix}{dup}")
        for child, cnt in sorted(referenced_counts(resolved[name]).items()):
            emit(child, depth + 1, cnt, ancestors | {name})

    emit(top, 0, 1, set())

    with open(outfile, "w") as f:
        f.write("\n".join(lines) + "\n")


def main(argv):
    if len(argv) != 2:
        sys.exit(__doc__)
    try:
        inputs, top, tree = parse_control(argv[1])
        had_error = run(inputs, top, tree)
    except ControlError as e:
        sys.exit(f"エラー: {e}")
    if had_error:
        sys.exit(1)


if __name__ == "__main__":
    main(sys.argv)
