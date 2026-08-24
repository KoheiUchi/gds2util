#!/usr/bin/env python3
"""GDSII 操作ツール。

使い方:
    python3 gdshand.py control.txt

コントロールファイルに操作内容を記述し、複数の GDSII から CELL を取り出して
1 つの GDSII へまとめる。

------------------------------------------------------------------------
コントロールファイルの書式
------------------------------------------------------------------------
- 行指向。1 行 1 ディレクティブ。トークンは空白区切り。
- '#' 以降はコメント。空行は無視。
- 各行は次の形:
      DIRECTIVE  位置引数...  KEY=VALUE...
  KEY=VALUE 形式のトークンはオプション、それ以外は位置引数として扱う。
  この形式により、将来ディレクティブ／オプションを追加しても互換を保てる。

対応ディレクティブ:

  LIST <gdsfile> <cell_pattern>
      入力 GDSII <gdsfile> に含まれる CELL 名を標準出力へ表示する。
      <cell_pattern> を ALL とするとそのファイルの全 CELL 名、正規表現を
      指定すると「完全一致」(re.fullmatch) する CELL 名だけを表示する。
      CELL 名は 1 行 1 名で標準出力へ（件数などの情報は標準エラーへ）出力する。
      LIST は出力 GDS には影響しない。LIST だけのコントロールファイルも可
      （その場合 OUTPUT は不要）。

  TEXTINFO <gdsfile> <cell_pattern>
      入力 GDSII <gdsfile> のうち <cell_pattern> に一致する CELL が
      「直下に」持つ TEXT（ラベル）の情報を標準出力へ表示する。
      <cell_pattern> の指定方法は LIST / INPUT と同じ（ALL または正規表現の
      完全一致）。下位 CELL の TEXT は対象外なので、必要ならパターンで
      下位 CELL も一致させる。
      1 行 1 TEXT で、タブ区切りの次の項目を出力する:
          CELL / TEXT / LAYER/TEXTTYPE / X(um) / Y(um) / 回転角(度)
          / 倍率 / X 反転(0|1) / アンカー
      見出し・件数などの付随情報は標準エラーへ出力する。
      TEXTINFO は出力 GDS には影響しない。TEXTINFO だけのコントロール
      ファイルも可（その場合 OUTPUT は不要）。

  INPUT <gdsfile> <cell_pattern> [EXPAND=ALL|N]
      入力 GDSII <gdsfile> から、正規表現 <cell_pattern> に
      「完全一致」する CELL を取り出す（re.fullmatch）。
      <cell_pattern> を ALL とすると、そのファイルの全 CELL を取り出す。
      取り出した CELL が参照する下位 CELL は自動的に同梱する。
      INPUT は複数記述でき、記述順に処理する。
      複数の入力ファイルで同名 CELL が取り出された場合は Warning を出し、
      後ろ側（後で記述した）ファイルの CELL を採用する。

      EXPAND=ALL : 一致した CELL を全階層展開（完全フラット化）する。
      EXPAND=N   : 一致した CELL を N 階層だけ展開する（N は整数）。
      EXPAND 省略時は階層を保持する。

  RENAME <old_name> <new_name> [FROM=<gdsfile>]
      取り出した CELL の名前を <old_name> から <new_name> へ変更する。
      その CELL を参照している他の CELL の参照名も追従して書き換える。
      FROM=<gdsfile> を指定すると、その入力ファイルから取り出した CELL
      だけを対象にする（複数の入力ファイルに同名 CELL がある場合に、
      どのファイルのものを改名するか指定できる）。FROM 省略時は、その名前を
      持つ全ファイルの CELL を改名する。
      RENAME は記述順に適用する（連鎖改名も可）。

  ORIGIN <cell> <dx_um> <dy_um> [FROM=<gdsfile>]
      <cell>（完全一致のセル名）の「座標原点」を移動する。
      移動距離は X=<dx_um> / Y=<dy_um>（um 単位、負値可）。
      セル内の全要素を +(dx, dy) だけ動かし、同時にそのセルを参照している
      親セル側の配置原点を -(dx, dy) 補正する。結果として、配置済みの
      全インスタンスの絶対位置は変わらず、セルの原点だけが移動する。
      FROM=<gdsfile> 省略可（その入力ファイル由来の CELL に限定）。

  MOVE <cell> <dx_um> <dy_um> [FROM=<gdsfile>]
      <cell>（完全一致のセル名）のレイアウト全体を移動する。
      移動距離は X=<dx_um> / Y=<dy_um>（um 単位、負値可）。
      セル内の全要素を +(dx, dy) だけ動かす（親側の参照は補正しない）。
      結果として、そのセルを配置している全インスタンスが (dx, dy) ずれる。
      FROM=<gdsfile> 省略可（その入力ファイル由来の CELL に限定）。

  COPY <cell> [<new_name>] [FLIP=X|Y|XY] [FROM=<gdsfile>]
      <cell>（完全一致のセル名）を複製し、新しい CELL として出力に追加する。
      下位 CELL は複製せず共有する（同じ実体を参照する）。
      <new_name> 省略時は <cell>__1, __2, ... の連番で重複しない名前を付ける
      （既に __1 がある場合は __2 等）。
      FLIP=X  : X 軸まわりに反転（上下反転。(x,y)->(x,-y)）。
      FLIP=Y  : Y 軸まわりに反転（左右反転。(x,y)->(-x,y)）。
      FLIP=XY : 両軸で反転（180 度回転。(x,y)->(-x,-y)）。
      FLIP 省略時は反転しない。
      FROM=<gdsfile> 省略可（その入力ファイル由来の CELL に限定）。

  LAYERCOPY <cell_pattern> <src_layer> <src_dtype> <dst_layer> <dst_dtype> [FROM=<gdsfile>]
      <cell_pattern> に一致する CELL 内の (src_layer, src_dtype) 上の全要素を
      (dst_layer, dst_dtype) へ複製する（元の要素はそのまま残す）。
      <cell_pattern> はセル名・正規表現（re.fullmatch）・ALL（全 CELL）を指定できる。
      対象はその CELL の直下要素のみで、下位 CELL には波及しない
      （下位も対象にしたい場合はパターンで下位 CELL も一致させる）。
      ポリゴン・パス・ラベルが対象。ラベルは texttype を dtype とみなす。
      FROM=<gdsfile> 省略可（その入力ファイル由来の CELL に限定）。

  LAYERMOVE <cell_pattern> <src_layer> <src_dtype> <dst_layer> <dst_dtype> [FROM=<gdsfile>]
      <cell_pattern> に一致する CELL 内の (src_layer, src_dtype) 上の全要素を
      (dst_layer, dst_dtype) へ変更する（元の layer/dtype は残らない）。
      その他の仕様は LAYERCOPY と同じ。

  LAYERREMOVE <cell_pattern> <layer> <dtype> [FROM=<gdsfile>]
      <cell_pattern> に一致する CELL 内の (layer, dtype) 上の全要素を削除する。
      その他の仕様は LAYERCOPY と同じ。

  OUTPUT <gdsfile> [UNIT=u] [PRECISION=p]
      出力 GDSII を 1 つ指定する。UNIT/PRECISION 省略時は
      最初の入力ファイルの値を引き継ぐ。

COPY / ORIGIN / MOVE / LAYERCOPY / LAYERMOVE / LAYERREMOVE は INPUT・RENAME の
処理がすべて終わった「出力直前」に、記述順で適用する。対象セル名は RENAME 後の
最終名で指定すること。

記述例:
    # 標準セルライブラリから INV 系セルを階層保持で取り出す
    INPUT  TR-1um_STDCELL.gds  INV_X.*
    # 別ファイルの INV_X1 を 1 階層だけ展開して取り出す（同名なのでこちらを採用）
    INPUT  INV_X1.gds          INV_X1        EXPAND=1
    # 標準ライブラリ側の INV_X1 だけを改名し、両方を出力に残す
    RENAME INV_X1  INV_X1_STD  FROM=TR-1um_STDCELL.gds
    # INV_X1_STD を左右反転して複製（名前は INV_X1_STD__1 が自動採番される）
    COPY   INV_X1_STD  FLIP=Y
    # INV_X1_STD の原点を (1.5, 0) um 動かす（配置位置は変わらない）
    ORIGIN INV_X1_STD  1.5  0
    # TOP のレイアウト全体を (-10, 20) um 動かす
    MOVE   TOP        -10   20
    # 全 CELL のレイヤ 1/0 を 5/0 へ複製する
    LAYERCOPY   ALL   1 0  5 0
    # INV_ で始まる CELL のレイヤ 10/0 を 10/2 へ変更する
    LAYERMOVE   INV_.*  10 0  10 2
    # 全 CELL のダミー用レイヤ 99/0 を削除する
    LAYERREMOVE ALL   99 0
    OUTPUT merged.gds
"""
import sys
import re
import math
import gdstk


# ======================================================================
# コントロールファイル解析
# ======================================================================
class ControlError(Exception):
    """コントロールファイルの記述エラー。行番号付きで報告する。"""


def parse_control(path):
    """コントロールファイルを解析し (inputs, output, renames, ops, queries) を返す。

    inputs  : [{'file', 'pattern', 'expand', 'lineno'}, ...]（記述順）
    output  : {'file', 'unit', 'precision', 'lineno'}（LIST のみの場合 None）
    renames : [{'old', 'new', 'file', 'lineno', 'applied'}, ...]（記述順）
    ops     : 出力直前に記述順で適用する操作列
              （COPY / ORIGIN / MOVE / LAYERCOPY / LAYERMOVE / LAYERREMOVE）。
              共通キー: {'kind', 'directive', 'file', 'lineno', 'applied'}
              kind='copy'            : {'src', 'dst'(None可), 'flip'(None/'X'/'Y'/'XY')}
              kind='origin'/'layout' : {'cell', 'dx', 'dy'}（dx,dy は um の float）
              kind='layercopy'/'layermove'/'layerremove':
                  {'pattern', 'src'(=(layer,dtype)), 'dst'(=(layer,dtype)/削除は None)}
    queries : [{'kind', 'directive', 'file', 'pattern', 'lineno'}, ...]（記述順）
              出力 GDS に影響しない情報表示ディレクティブ。
              kind='list'     : CELL 名の一覧表示（LIST）
              kind='textinfo' : TEXT（ラベル）情報の表示（TEXTINFO）
    expand  : None（展開なし）/ 'ALL' / int（階層数）
    kind    : 'copy'（複製）/ 'origin'（原点移動・親参照を補正）/ 'layout'（補正なし）
              / 'layercopy'（レイヤ複製）/ 'layermove'（レイヤ変更）
              / 'layerremove'（レイヤ削除）
    """
    inputs = []
    output = None
    renames = []
    ops = []
    queries = []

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

            if directive in ("LIST", "TEXTINFO"):
                if len(positional) < 2:
                    raise ControlError(
                        f"{path}:{lineno}: {directive} は <gdsfile> <cell_pattern> "
                        f"が必要です")
                queries.append({
                    "kind": "list" if directive == "LIST" else "textinfo",
                    "directive": directive,
                    "file": positional[0],
                    "pattern": positional[1],
                    "lineno": lineno,
                })
            elif directive == "INPUT":
                if len(positional) < 2:
                    raise ControlError(
                        f"{path}:{lineno}: INPUT は <gdsfile> <cell_pattern> が必要です")
                inputs.append({
                    "file": positional[0],
                    "pattern": positional[1],
                    "expand": _parse_expand(options.get("EXPAND"), path, lineno),
                    "lineno": lineno,
                })
            elif directive == "RENAME":
                if len(positional) < 2:
                    raise ControlError(
                        f"{path}:{lineno}: RENAME は <old_name> <new_name> が必要です")
                renames.append({
                    "old": positional[0],
                    "new": positional[1],
                    "file": options.get("FROM"),
                    "lineno": lineno,
                    "applied": False,
                })
            elif directive == "COPY":
                if len(positional) < 1:
                    raise ControlError(
                        f"{path}:{lineno}: COPY は <cell> [<new_name>] が必要です")
                if len(positional) > 2:
                    raise ControlError(
                        f"{path}:{lineno}: COPY の位置引数が多すぎます: {positional!r}")
                ops.append({
                    "kind": "copy",
                    "directive": "COPY",
                    "src": positional[0],
                    "dst": positional[1] if len(positional) == 2 else None,
                    "flip": _parse_flip(options.get("FLIP"), path, lineno),
                    "file": options.get("FROM"),
                    "lineno": lineno,
                    "applied": False,
                })
            elif directive in ("LAYERCOPY", "LAYERMOVE"):
                if len(positional) < 5:
                    raise ControlError(
                        f"{path}:{lineno}: {directive} は <cell_pattern> "
                        f"<src_layer> <src_dtype> <dst_layer> <dst_dtype> が必要です")
                ops.append({
                    "kind": "layercopy" if directive == "LAYERCOPY" else "layermove",
                    "directive": directive,
                    "pattern": positional[0],
                    "src": (_parse_layer(positional[1], "src_layer", path, lineno),
                            _parse_layer(positional[2], "src_dtype", path, lineno)),
                    "dst": (_parse_layer(positional[3], "dst_layer", path, lineno),
                            _parse_layer(positional[4], "dst_dtype", path, lineno)),
                    "file": options.get("FROM"),
                    "lineno": lineno,
                    "applied": False,
                })
            elif directive == "LAYERREMOVE":
                if len(positional) < 3:
                    raise ControlError(
                        f"{path}:{lineno}: LAYERREMOVE は <cell_pattern> "
                        f"<layer> <dtype> が必要です")
                ops.append({
                    "kind": "layerremove",
                    "directive": "LAYERREMOVE",
                    "pattern": positional[0],
                    "src": (_parse_layer(positional[1], "layer", path, lineno),
                            _parse_layer(positional[2], "dtype", path, lineno)),
                    "dst": None,
                    "file": options.get("FROM"),
                    "lineno": lineno,
                    "applied": False,
                })
            elif directive in ("ORIGIN", "MOVE"):
                if len(positional) < 3:
                    raise ControlError(
                        f"{path}:{lineno}: {directive} は <cell> <dx_um> <dy_um> "
                        f"が必要です")
                ops.append({
                    "kind": "origin" if directive == "ORIGIN" else "layout",
                    "directive": directive,
                    "cell": positional[0],
                    "dx": _parse_um(positional[1], "dx", path, lineno),
                    "dy": _parse_um(positional[2], "dy", path, lineno),
                    "file": options.get("FROM"),
                    "lineno": lineno,
                    "applied": False,
                })
            elif directive == "OUTPUT":
                if output is not None:
                    raise ControlError(f"{path}:{lineno}: OUTPUT は 1 つだけ指定できます")
                if len(positional) < 1:
                    raise ControlError(f"{path}:{lineno}: OUTPUT は <gdsfile> が必要です")
                output = {
                    "file": positional[0],
                    "unit": _parse_float(options.get("UNIT"), "UNIT", path, lineno),
                    "precision": _parse_float(options.get("PRECISION"), "PRECISION", path, lineno),
                    "lineno": lineno,
                }
            else:
                # 未知ディレクティブはエラー。機能追加はここに分岐を足す。
                raise ControlError(f"{path}:{lineno}: 未知のディレクティブ {directive!r}")

    if not inputs and not queries:
        raise ControlError(
            f"{path}: 実行する操作がありません（INPUT も LIST も TEXTINFO もありません）")
    # INPUT があるなら出力先が必要。LIST / TEXTINFO だけなら OUTPUT は不要。
    if inputs and output is None:
        raise ControlError(f"{path}: OUTPUT がありません")
    return inputs, output, renames, ops, queries


def _parse_expand(value, path, lineno):
    if value is None:
        return None
    if value.upper() == "ALL":
        return "ALL"
    try:
        n = int(value)
    except ValueError:
        raise ControlError(f"{path}:{lineno}: EXPAND は ALL か整数です: {value!r}")
    if n < 0:
        raise ControlError(f"{path}:{lineno}: EXPAND の階層数は 0 以上です: {value!r}")
    return n


def _parse_float(value, name, path, lineno):
    if value is None:
        return None
    try:
        return float(value)
    except ValueError:
        raise ControlError(f"{path}:{lineno}: {name} は数値です: {value!r}")


def _parse_um(value, name, path, lineno):
    """移動距離（um）を float で返す。必須引数なので None は許さない。"""
    try:
        return float(value)
    except ValueError:
        raise ControlError(f"{path}:{lineno}: {name} は数値(um)です: {value!r}")


def _parse_layer(value, name, path, lineno):
    """レイヤ番号／データタイプ番号を非負整数として返す。"""
    try:
        n = int(value)
    except ValueError:
        raise ControlError(f"{path}:{lineno}: {name} は整数です: {value!r}")
    if n < 0:
        raise ControlError(f"{path}:{lineno}: {name} は 0 以上の整数です: {value!r}")
    return n


def _parse_flip(value, path, lineno):
    """FLIP オプションを正規化して返す（None / 'X' / 'Y' / 'XY'）。"""
    if value is None:
        return None
    v = value.upper()
    if v not in ("X", "Y", "XY"):
        raise ControlError(f"{path}:{lineno}: FLIP は X / Y / XY です: {value!r}")
    return v


# ======================================================================
# 座標変換（階層展開で使用）
#   子座標 -> 親座標。GDSII STRANS の順序に従う:
#   x_reflection(y を反転) -> magnification(拡大) -> rotation(回転) -> origin(平行移動)
# ======================================================================
def _xform_point(x, y, T):
    origin, rot, mag, xref = T
    if xref:
        y = -y
    x *= mag
    y *= mag
    c = math.cos(rot)
    s = math.sin(rot)
    return (x * c - y * s + origin[0], x * s + y * c + origin[1])


def _compose_orientation(rot_i, mag_i, xref_i, T):
    """内側要素の向き (rot_i, mag_i, xref_i) に外側変換 T を合成する。"""
    _, rot_o, mag_o, xref_o = T
    new_xref = bool(xref_o) ^ bool(xref_i)
    sign = -1.0 if xref_o else 1.0
    return (rot_o + sign * rot_i, mag_o * mag_i, new_xref)


def _placements(ref):
    """参照 ref の全配置原点を返す（repetition=配列参照を展開）。"""
    ox, oy = ref.origin
    rep = ref.repetition
    if rep is None or rep.size == 0:
        return [(ox, oy)]
    return [(ox + dx, oy + dy) for dx, dy in rep.get_offsets()]


def _xform_polygon(poly, T):
    pts = [_xform_point(x, y, T) for x, y in poly.points]
    return gdstk.Polygon(pts, poly.layer, poly.datatype)


def _xform_path(path, T):
    """単一サブパスの PATH を変換した FlexPath を返す。"""
    _, _, mag, _ = T
    pts = [_xform_point(x, y, T) for x, y in path.spine()]
    width = float(path.widths()[0][0]) * mag
    return gdstk.FlexPath(
        pts, width, ends=path.ends[0],
        layer=path.layers[0], datatype=path.datatypes[0],
        simple_path=True)


def _xform_label(lab, T):
    x, y = _xform_point(lab.origin[0], lab.origin[1], T)
    rot, mag, xref = _compose_orientation(
        lab.rotation, lab.magnification, lab.x_reflection, T)
    return gdstk.Label(
        lab.text, (x, y), anchor=lab.anchor, rotation=rot,
        magnification=mag, x_reflection=xref,
        layer=lab.layer, texttype=lab.texttype)


def _inline_child(cell, child, T):
    """child の直下要素を変換 T で cell に取り込む（1 階層展開）。

    child の下位参照は向きを合成した参照として cell に追加する
    （その下位はさらに次の階層展開で処理される）。
    """
    for poly in child.polygons:
        cell.add(_xform_polygon(poly, T))
    for path in child.paths:
        if path.num_paths == 1:
            cell.add(_xform_path(path, T))
        else:
            # 複数サブパスは多角形へ平坦化して変換（GDS 読込では通常生じない）
            for poly in path.to_polygons():
                cell.add(_xform_polygon(poly, T))
    for lab in child.labels:
        cell.add(_xform_label(lab, T))
    for sref in child.references:
        rot, mag, xref = _compose_orientation(
            sref.rotation, sref.magnification, sref.x_reflection, T)
        for sx, sy in _placements(sref):
            nx, ny = _xform_point(sx, sy, T)
            cell.add(gdstk.Reference(
                sref.cell, origin=(nx, ny), rotation=rot,
                magnification=mag, x_reflection=xref))


def _expand_one_level(cell):
    refs = list(cell.references)
    for ref in refs:
        cell.remove(ref)
    for ref in refs:
        child = ref.cell
        if child is None:
            continue
        rot, mag, xref = ref.rotation, ref.magnification, ref.x_reflection
        for px, py in _placements(ref):
            _inline_child(cell, child, ((px, py), rot, mag, xref))


def expand_cell(cell, expand):
    """cell を expand 指定に従って階層展開する（cell を破壊的に変更）。"""
    if expand is None:
        return
    if expand == "ALL":
        cell.flatten()
        return
    for _ in range(expand):
        if not cell.references:
            break
        _expand_one_level(cell)


# ======================================================================
# CELL の収集
# ======================================================================
def _referenced_names(cell):
    names = set()
    for ref in cell.references:
        if ref.cell is not None:
            names.add(ref.cell.name)
        elif ref.cell_name is not None:
            names.add(ref.cell_name)
    return names


def collect_for_input(cells, matched, expand):
    """1 つの INPUT について、取り出す CELL 群を {name: Cell コピー} で返す。

    matched : 正規表現に一致した CELL 名の集合
    一致 CELL には expand を適用し、それらが参照する下位 CELL は
    （展開せず）依存解決でまとめて同梱する。
    """
    selected = {}

    # 一致した CELL（展開を適用）
    for name in matched:
        if name in selected:
            continue
        copy = cells[name].copy(name)
        expand_cell(copy, expand)
        selected[name] = copy

    # 依存（下位 CELL）を再帰的に解決。展開せずそのまま同梱する。
    queue = list(selected.values())
    while queue:
        cur = queue.pop()
        for dep in _referenced_names(cur):
            if dep in selected:
                continue
            if dep not in cells:
                print(f"Warning: 参照先 CELL {dep!r} が入力ファイルにありません",
                      file=sys.stderr)
                continue
            copy = cells[dep].copy(dep)
            selected[dep] = copy
            queue.append(copy)

    # この入力内の参照を選択済みコピーへ張り替える。
    # 以降の RENAME がオブジェクト経由で参照名へ波及するようにするため。
    relink_references(selected)
    return selected


def relink_references(by_name):
    """by_name（{name: Cell}）内の参照を、同じ集合内の同名 CELL へ張り替える。"""
    for cell in by_name.values():
        for ref in cell.references:
            target = ref.cell.name if ref.cell is not None else ref.cell_name
            if target in by_name:
                ref.cell = by_name[target]


def apply_renames(selected, renames):
    """selected（{name: Cell}）に rename を記述順で適用する。

    参照は relink_references 済みのため、Cell.name の変更が参照名へ波及する。
    対象 CELL がこの集合に在れば rename['applied'] を立てる。
    """
    for rn in renames:
        old, new = rn["old"], rn["new"]
        if old not in selected:
            continue
        rn["applied"] = True
        if old == new:
            continue
        cell = selected.pop(old)
        if new in selected and selected[new] is not cell:
            print(f"Warning: RENAME {old!r}->{new!r}: 改名先 {new!r} が同一ファイル内の "
                  f"別 CELL と衝突します。{new!r} を上書きします。", file=sys.stderr)
        cell.name = new
        selected[new] = cell


# ======================================================================
# 出力直前の操作（COPY / ORIGIN / MOVE）
# ======================================================================
# 反転を gdstk の (rotation, x_reflection) で表す。x_reflection は回転前に
# X 軸まわりで反転（y -> -y）。
#   X  : y->-y           = x_reflection
#   Y  : x->-x           = x_reflection の後に 180 度回転
#   XY : x->-x, y->-y    = 180 度回転
_FLIP_TRANSFORM = {
    "X": (0.0, True),
    "Y": (math.pi, True),
    "XY": (math.pi, False),
}


def _auto_copy_name(base, taken):
    """base__1, base__2, ... のうち taken に無い最初の名前を返す。"""
    n = 1
    while f"{base}__{n}" in taken:
        n += 1
    return f"{base}__{n}"


def _copy_cell(src, name, flip):
    """src を name で複製する。flip 指定時は反転して複製。

    deep=False なので下位 CELL は複製されず共有される。
    """
    if flip is None:
        return src.copy(name)
    rotation, x_reflection = _FLIP_TRANSFORM[flip]
    return src.copy(name, rotation=rotation, x_reflection=x_reflection)


def _translate_cell(cell, dx, dy):
    """cell の直下要素すべてを (dx, dy) だけ平行移動する（破壊的）。

    下位 CELL（参照）は origin をずらすだけで中身は触らない。
    """
    for poly in cell.polygons:
        poly.translate(dx, dy)
    for path in cell.paths:
        path.translate(dx, dy)
    for lab in cell.labels:
        lab.origin = (lab.origin[0] + dx, lab.origin[1] + dy)
    for ref in cell.references:
        ref.origin = (ref.origin[0] + dx, ref.origin[1] + dy)


def _shift_refs_to(parent, target_name, dx, dy):
    """parent 内で target_name を指す参照の origin を (dx, dy) ずらす。"""
    for ref in parent.references:
        tname = ref.cell.name if ref.cell is not None else ref.cell_name
        if tname == target_name:
            ref.origin = (ref.origin[0] + dx, ref.origin[1] + dy)


def _target_entry(out_cells, name, from_file):
    """name の出力エントリを返す。未取得や FROM 不一致なら None。"""
    entry = out_cells.get(name)
    if entry is None:
        return None
    if from_file is not None and entry["file"] != from_file:
        return None
    return entry


def _apply_copy(out_cells, op):
    """COPY を適用する。複製した CELL を out_cells に追加する。"""
    entry = _target_entry(out_cells, op["src"], op["file"])
    if entry is None:
        return
    op["applied"] = True

    dst = op["dst"]
    if dst is None:
        dst = _auto_copy_name(op["src"], out_cells)
    elif dst in out_cells:
        print(f"Warning: COPY {op['src']!r}->{dst!r}: 複製先 {dst!r} が既存の "
              f"CELL と衝突します。{dst!r} を上書きします。", file=sys.stderr)

    new_cell = _copy_cell(entry["cell"], dst, op["flip"])
    out_cells[dst] = {"cell": new_cell, "file": entry["file"]}


def _apply_move(out_cells, lib_units, op):
    """ORIGIN / MOVE を適用する。移動距離 um を CELL の単位系へ換算する。"""
    entry = _target_entry(out_cells, op["cell"], op["file"])
    if entry is None:
        return
    op["applied"] = True

    unit = lib_units[entry["file"]][0]
    _translate_cell(entry["cell"], op["dx"] * 1e-6 / unit, op["dy"] * 1e-6 / unit)

    if op["kind"] == "origin":
        # 親側の参照を逆方向に補正し、絶対位置を保つ。
        # 補正量は各親 CELL のユーザ単位で計算する（単位混在に備える）。
        for pentry in out_cells.values():
            punit = lib_units[pentry["file"]][0]
            _shift_refs_to(pentry["cell"], op["cell"],
                           -op["dx"] * 1e-6 / punit, -op["dy"] * 1e-6 / punit)


def _op_target(op):
    """警告表示用に、その操作の対象を表す文字列を返す。"""
    if op["kind"] == "copy":
        return op["src"]
    if op["kind"] in ("origin", "layout"):
        return op["cell"]
    return op["pattern"]  # layercopy / layermove / layerremove


def _match_layer_targets(out_cells, pattern, from_file):
    """cell_pattern（名前/正規表現/ALL）と FROM に一致する出力エントリを返す。"""
    entries = []
    for name in select_cell_names(list(out_cells.keys()), pattern):
        entry = out_cells[name]
        if from_file is not None and entry["file"] != from_file:
            continue
        entries.append(entry)
    return entries


def _count_layer_matches(cell, layer, dtype):
    """cell の直下要素のうち (layer, dtype) に一致する要素数を返す。

    ラベルは texttype を dtype とみなす。パスはサブパス単位で数える。
    """
    n = 0
    for poly in cell.polygons:
        if poly.layer == layer and poly.datatype == dtype:
            n += 1
    for lab in cell.labels:
        if lab.layer == layer and lab.texttype == dtype:
            n += 1
    for path in cell.paths:
        n += sum(1 for l, d in zip(path.layers, path.datatypes)
                 if l == layer and d == dtype)
    return n


def _layer_copy(cell, src, dst):
    """cell の直下要素のうち src=(layer,dtype) 上の要素を dst へ複製して追加する。

    ラベルは texttype を dtype とみなす。パスは単一サブパスならパスのまま複製し、
    複数サブパス（GDS 読込では通常生じない）なら一致サブパスを多角形化して複製する。
    """
    sl, sd = src
    dl, dd = dst
    new_elems = []
    for poly in cell.polygons:
        if poly.layer == sl and poly.datatype == sd:
            p = poly.copy()
            p.layer, p.datatype = dl, dd
            new_elems.append(p)
    for lab in cell.labels:
        if lab.layer == sl and lab.texttype == sd:
            q = lab.copy()
            q.layer, q.texttype = dl, dd
            new_elems.append(q)
    for path in cell.paths:
        matched = [i for i, (l, d) in enumerate(zip(path.layers, path.datatypes))
                   if l == sl and d == sd]
        if not matched:
            continue
        if path.num_paths == 1:
            r = path.copy()
            r.set_layers(dl)
            r.set_datatypes(dd)
            new_elems.append(r)
        else:
            for poly in path.to_polygons():
                if poly.layer == sl and poly.datatype == sd:
                    poly.layer, poly.datatype = dl, dd
                    new_elems.append(poly)
    for e in new_elems:
        cell.add(e)


def _layer_op_on_cell(cell, kind, src, dst):
    """1 つの CELL に対しレイヤ操作を適用し、対象となった要素数を返す。"""
    sl, sd = src
    count = _count_layer_matches(cell, sl, sd)
    if count == 0:
        return 0
    if kind == "layerremove":
        cell.filter([(sl, sd)], remove=True)
    elif kind == "layermove":
        cell.remap({(sl, sd): dst})
    else:  # layercopy
        _layer_copy(cell, src, dst)
    return count


def _apply_layer(out_cells, op):
    """LAYERCOPY / LAYERMOVE / LAYERREMOVE を適用する。

    cell_pattern と FROM に一致する各 CELL の直下要素に対しレイヤ操作を行う
    （下位 CELL には波及しない）。ラベルは texttype を dtype とみなす。
    """
    entries = _match_layer_targets(out_cells, op["pattern"], op["file"])
    if not entries:
        return
    op["applied"] = True

    sl, sd = op["src"]
    ncell = nelem = 0
    for entry in entries:
        n = _layer_op_on_cell(entry["cell"], op["kind"], op["src"], op["dst"])
        if n:
            ncell += 1
            nelem += n

    if op["kind"] == "layerremove":
        print(f"{op['directive']}: {sl}/{sd} を {ncell} CELL / {nelem} 要素から"
              f"削除しました", file=sys.stderr)
    else:
        dl, dd = op["dst"]
        verb = "複製" if op["kind"] == "layercopy" else "変更"
        print(f"{op['directive']}: {sl}/{sd} -> {dl}/{dd} を {ncell} CELL / "
              f"{nelem} 要素に{verb}しました", file=sys.stderr)


def apply_ops(out_cells, lib_units, ops):
    """出力 CELL 群に COPY / ORIGIN / MOVE / LAYER* を記述順で適用する。

    out_cells : {name: {'cell', 'file'}}（参照は relink 済みであること）
    lib_units : {file: (unit, precision)}（um→ユーザ単位の換算に使う）

    COPY は out_cells に CELL を追加するため、後続の操作・自動採番からは
    追加済みの CELL も見える（記述順に依存関係を組める）。
    """
    for op in ops:
        if op["kind"] == "copy":
            _apply_copy(out_cells, op)
        elif op["kind"] in ("origin", "layout"):
            _apply_move(out_cells, lib_units, op)
        else:  # layercopy / layermove / layerremove
            _apply_layer(out_cells, op)


# ======================================================================
# メイン処理
# ======================================================================
def select_cell_names(all_names, pattern):
    """pattern に一致する CELL 名のリストを返す。ALL は全 CELL。"""
    if pattern == "ALL":
        return list(all_names)
    try:
        rx = re.compile(pattern)
    except re.error as e:
        raise ControlError(f"正規表現が不正です {pattern!r}: {e}")
    return [n for n in all_names if rx.fullmatch(n)]


def _label_rows(cell, unit):
    """cell の直下ラベルを表示用の値の組にして返す（GDS 内の記述順）。

    座標はユーザ単位から um へ換算する（unit は m/ユーザ単位）。
    回転角は度、X 反転は 0/1 で表す。
    """
    scale = unit * 1e6
    rows = []
    for lab in cell.labels:
        rot = lab.rotation or 0.0
        mag = 1.0 if lab.magnification is None else lab.magnification
        rows.append((
            cell.name,
            lab.text,
            f"{lab.layer}/{lab.texttype}",
            f"{lab.origin[0] * scale:.4f}",
            f"{lab.origin[1] * scale:.4f}",
            f"{math.degrees(rot):g}",
            f"{mag:g}",
            "1" if lab.x_reflection else "0",
            lab.anchor,
        ))
    return rows


_TEXTINFO_HEADER = ("CELL", "TEXT", "LAYER/TEXTTYPE", "X_um", "Y_um",
                    "ROT_deg", "MAG", "XREF", "ANCHOR")


def show_textinfo(cells, unit, names):
    """names の各 CELL の直下 TEXT 情報を標準出力へ表示し、件数を返す。

    1 行 1 TEXT のタブ区切り。見出しは（パイプ処理を邪魔しないよう）標準エラーへ。
    """
    print("# " + "\t".join(_TEXTINFO_HEADER), file=sys.stderr)
    ntext = 0
    for name in names:
        for row in _label_rows(cells[name], unit):
            print("\t".join(row))
            ntext += 1
    return ntext


def run_queries(queries, load, lib_units):
    """LIST / TEXTINFO を記述順に処理する（出力 GDS には影響しない）。"""
    for spec in queries:
        cells = load(spec["file"])
        names = sorted(select_cell_names(cells.keys(), spec["pattern"]))
        if spec["kind"] == "list":
            for n in names:
                print(n)
            print(f"{spec['file']}: パターン {spec['pattern']!r} に一致する CELL "
                  f"{len(names)} 件", file=sys.stderr)
        else:  # textinfo
            ntext = show_textinfo(cells, lib_units[spec["file"]][0], names)
            print(f"{spec['file']}: パターン {spec['pattern']!r} に一致する CELL "
                  f"{len(names)} 件 / TEXT {ntext} 件", file=sys.stderr)


def run(inputs, output, renames, ops, queries):
    lib_cache = {}            # file -> {name: Cell}
    lib_units = {}            # file -> (unit, precision)
    out_cells = {}            # name -> {'cell', 'file'}

    def load(fname):
        """GDS を読み込み {name: Cell} を返す（キャッシュ付き）。"""
        if fname not in lib_cache:
            try:
                lib = gdstk.read_gds(fname)
            except Exception as e:
                raise ControlError(f"入力 GDS を読めません {fname!r}: {e}")
            lib_cache[fname] = {c.name: c for c in lib.cells}
            lib_units[fname] = (lib.unit, lib.precision)
        return lib_cache[fname]

    # LIST / TEXTINFO: 指定 GDS の情報を標準出力へ表示する（出力 GDS には影響しない）
    run_queries(queries, load, lib_units)

    # 情報表示のみで INPUT が無ければここで終了（マージ・出力は行わない）
    if not inputs:
        return

    for spec in inputs:
        fname = spec["file"]
        cells = load(fname)
        matched = select_cell_names(cells.keys(), spec["pattern"])
        if not matched:
            print(f"Warning: {fname}: パターン {spec['pattern']!r} に一致する "
                  f"CELL がありません", file=sys.stderr)
            continue

        selected = collect_for_input(cells, matched, spec["expand"])

        # この入力ファイルが対象の RENAME を適用する
        #   FROM 未指定（全ファイル対象）か FROM がこのファイルに一致するもの。
        applicable = [rn for rn in renames
                      if rn["file"] is None or rn["file"] == fname]
        apply_renames(selected, applicable)

        for name, cell in selected.items():
            prev = out_cells.get(name)
            if prev is not None and prev["file"] != fname:
                print(f"Warning: CELL {name!r} は複数の入力ファイルにあります "
                      f"({prev['file']} と {fname})。後者 {fname} を採用します。",
                      file=sys.stderr)
            out_cells[name] = {"cell": cell, "file": fname}

    if not out_cells:
        raise ControlError("取り出された CELL が 1 つもありません")

    # 適用されなかった RENAME を警告（対象 CELL が取り出されなかった等）
    for rn in renames:
        if not rn["applied"]:
            where = f"（FROM={rn['file']}）" if rn["file"] else ""
            print(f"Warning: RENAME {rn['old']!r}->{rn['new']!r}{where}: 対象 CELL が "
                  f"見つからず適用されませんでした", file=sys.stderr)

    # 参照先を出力側の CELL オブジェクトへ張り替える
    #   名前で解決し、後勝ちで採用された CELL に参照を一致させる。
    by_name = {n: e["cell"] for n, e in out_cells.items()}
    relink_references(by_name)

    # COPY / ORIGIN / MOVE を記述順で適用する（参照張り替え後・出力直前）
    apply_ops(out_cells, lib_units, ops)
    for op in ops:
        if not op["applied"]:
            target = _op_target(op)
            where = f"（FROM={op['file']}）" if op["file"] else ""
            print(f"Warning: {op['directive']} {target!r}{where}: 対象 CELL が "
                  f"見つからず適用されませんでした", file=sys.stderr)

    # UNIT/PRECISION の決定（OUTPUT 指定 > 最初の入力ファイル）
    first_file = inputs[0]["file"]
    in_unit, in_prec = lib_units[first_file]
    for fname, (u, p) in lib_units.items():
        if (u, p) != (in_unit, in_prec):
            print(f"Warning: 入力ファイル間で UNIT/PRECISION が異なります "
                  f"({first_file}={in_unit}/{in_prec}, {fname}={u}/{p})。"
                  f"座標は変換されません。", file=sys.stderr)
    unit = output["unit"] if output["unit"] is not None else in_unit
    precision = output["precision"] if output["precision"] is not None else in_prec

    out_lib = gdstk.Library(unit=unit, precision=precision)
    for entry in out_cells.values():
        out_lib.add(entry["cell"])
    out_lib.write_gds(output["file"])

    print(f"{output['file']}: {len(out_cells)} CELL を書き出しました",
          file=sys.stderr)


def main(argv):
    if len(argv) != 2:
        sys.exit(__doc__)
    try:
        inputs, output, renames, ops, queries = parse_control(argv[1])
        run(inputs, output, renames, ops, queries)
    except ControlError as e:
        sys.exit(f"エラー: {e}")


if __name__ == "__main__":
    main(sys.argv)
