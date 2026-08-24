# gdshand コントロールファイル 仕様

`gdshand.py` が読み込む、GDSII 操作の指示を記述する行指向テキスト形式の文法定義。
複数の GDSII から CELL を取り出し、1 つの GDSII へまとめる操作を記述する。

```
python3 gdshand.py control.txt
```

- 文字コード: UTF-8
- 改行: LF（`\n`）
- 数値: UNIT/PRECISION は実寸（秒）単位（例 `1e-6` = µm）。`ORIGIN` / `MOVE` の
  移動距離は **µm 単位**（負値可）。いずれも `int()` / `float()` で解釈できる
  任意の表記を許容する。
- レイヤ番号／データタイプ番号（`LAYERCOPY` / `LAYERMOVE` / `LAYERREMOVE`）は 0 以上の整数。

---

## 1. 字句規則（共通）

| 規則 | 内容 |
|---|---|
| 行の扱い | 各行は前後の空白を除去（strip）してから解釈する。**インデントは任意**（意味を持たない）。 |
| 空行 | 無視する。 |
| コメント | `#` 以降の文字を無視する。**行末コメントも可**（例: `INPUT a.gds ALL  # 全取り出し`）。 |
| トークン区切り | 1 個以上の空白文字（スペース／タブ）。 |
| ディレクティブ | 各行の先頭トークン（`INPUT` / `RENAME` / `COPY` / `ORIGIN` / `MOVE` / `LAYERCOPY` / `LAYERMOVE` / `LAYERREMOVE` / `OUTPUT` / `LIST` / `TEXTINFO`）。**大文字・小文字を区別しない**。 |

### 行の構造

各行は次の形をとる。

```
DIRECTIVE  位置引数...  KEY=VALUE...
```

- `=` を含むトークンは **オプション**（`KEY=VALUE` 形式）として扱う。
  キー名は大文字・小文字を区別しない。
- それ以外のトークンは **位置引数** として、記述順に解釈する。
- この区別により、将来ディレクティブやオプションを追加しても
  既存の記述と互換を保てる。

---

## 2. ディレクティブ

### 2.1 `INPUT` — CELL の取り出し

```
INPUT  <gdsfile>  <cell_pattern>  [EXPAND=ALL|N]
```

入力 GDSII `<gdsfile>` から CELL を取り出す。**複数記述でき、記述順に処理する。**

| 引数 | 種別 | 内容 |
|---|---|---|
| `<gdsfile>` | 位置引数（必須） | 入力 GDSII ファイルのパス。 |
| `<cell_pattern>` | 位置引数（必須） | 取り出す CELL の指定。下記参照。 |
| `EXPAND` | オプション | 階層展開の指定。下記参照。省略時は階層を保持。 |

#### `<cell_pattern>`（取り出す CELL の指定）

| 指定 | 意味 |
|---|---|
| `ALL` | そのファイルの **全 CELL** を取り出す。 |
| 正規表現 | CELL 名に **完全一致**（Python `re.fullmatch`）する CELL を取り出す。 |

- 完全一致のため、部分一致させたい場合は `.*` を付ける
  （例: `INV` は `INV` のみ、`INV.*` は `INV` で始まる全 CELL）。
- 取り出した CELL が参照する **下位 CELL は自動的に同梱** される
  （階層を保持したまま取り出せる）。
- 一致する CELL が 1 つも無い場合は Warning を出し、その行は無視する。

#### `EXPAND`（階層展開）

一致した CELL のレイアウトを階層展開（フラット化）する。

| 指定 | 意味 |
|---|---|
| `EXPAND=ALL` | **全階層**を展開する（完全にフラット化し、参照が無くなる）。 |
| `EXPAND=N` | 上位から **N 階層だけ**展開する（`N` は 0 以上の整数）。 |
| （省略） | 展開しない（階層を保持）。 |

- `EXPAND=0` は「展開しない」と同義。
- `EXPAND=N` で展開しきれずに残った下位 CELL は、依存として同梱される。

### 2.2 `RENAME` — CELL 名の変更

```
RENAME  <old_name>  <new_name>  [FROM=<gdsfile>]
```

取り出した CELL の名前を変更する。**記述順に適用する**（連鎖改名も可）。

| 引数 | 種別 | 内容 |
|---|---|---|
| `<old_name>` | 位置引数（必須） | 変更前の CELL 名。 |
| `<new_name>` | 位置引数（必須） | 変更後の CELL 名。 |
| `FROM` | オプション | 対象を 1 つの入力ファイルに限定する。値は `INPUT` に書いたパスと同一文字列。 |

- 改名した CELL を参照している他の CELL の **参照名も追従** して書き換わる。
- **`FROM` の用途**: 複数の入力ファイルに同名 CELL があるとき、どのファイルの
  CELL を改名するかを指定する。これにより片方だけを改名し、両方を出力に
  共存させることができる（[3 章](#3-cell-名の衝突同名-cell-の取り出し)の衝突回避）。
- `FROM` 省略時は、その名前を持つ **全ファイル** の CELL を改名する。
- 対象 CELL が取り出されていない場合は Warning を出す（その `RENAME` は無視）。
- 改名先 `<new_name>` が同一ファイル内の別 CELL と衝突する場合は Warning を出し、
  改名した CELL で上書きする。

> 適用順序: `INPUT`（取り出し・展開）→ `RENAME`（ファイル単位）→ 出力時の
> 同名衝突解決（後勝ち）。したがって `RENAME` は衝突解決より前に効く。

#### 記述例（同名衝突の回避）

```text
INPUT  TR-1um_STDCELL.gds  INV_X1
INPUT  INV_X1.gds          INV_X1
# 標準ライブラリ側だけを改名 → INV_X1_STD と INV_X1 が両方出力される
RENAME INV_X1  INV_X1_STD  FROM=TR-1um_STDCELL.gds
OUTPUT merged.gds
```

### 2.3 `ORIGIN` — 座標原点の移動（補正あり）

```
ORIGIN  <cell>  <dx_um>  <dy_um>  [FROM=<gdsfile>]
```

`<cell>` の **座標原点** を移動する。セル内の全要素を `+(dx, dy)` だけ動かし、
**同時にそのセルを参照している親セル側の配置原点を `-(dx, dy)` 補正** する。
結果として、配置済みの全インスタンスの **絶対位置は変わらず、セルの原点だけが移動** する。

| 引数 | 種別 | 内容 |
|---|---|---|
| `<cell>` | 位置引数（必須） | 対象 CELL 名（**完全一致**。正規表現ではない）。 |
| `<dx_um>` | 位置引数（必須） | X 方向の移動距離（µm 単位、負値可）。 |
| `<dy_um>` | 位置引数（必須） | Y 方向の移動距離（µm 単位、負値可）。 |
| `FROM` | オプション | 対象を 1 つの入力ファイル由来の CELL に限定する。値は `INPUT` に書いたパスと同一文字列。 |

- 移動距離は µm 指定。座標値は CELL 由来ファイルの `UNIT` でユーザ単位へ換算される。
- 下位 CELL（参照）は配置原点をずらすだけで、その中身は変更しない。
- 対象 CELL が取り出されていない、または `FROM` と採用元ファイルが一致しない場合は
  Warning を出す（その `ORIGIN` は無視）。

### 2.4 `MOVE` — レイアウト全体の移動（補正なし）

```
MOVE  <cell>  <dx_um>  <dy_um>  [FROM=<gdsfile>]
```

`<cell>` のレイアウト全体を移動する。セル内の全要素を `+(dx, dy)` だけ動かす
（**親側の参照は補正しない**）。結果として、そのセルを配置している
**全インスタンスが `(dx, dy)` ずれる**。

引数は `ORIGIN` と同じ（`<cell> <dx_um> <dy_um> [FROM=...]`）。
`ORIGIN` との違いは親セル側の参照を補正しない点だけ。

### 2.5 `COPY` — CELL の複製（反転対応）

```
COPY  <cell>  [<new_name>]  [FLIP=X|Y|XY]  [FROM=<gdsfile>]
```

`<cell>` を複製し、新しい CELL として出力に追加する。
**下位 CELL は複製せず共有する**（同じ実体を参照する）。

| 引数 | 種別 | 内容 |
|---|---|---|
| `<cell>` | 位置引数（必須） | 複製元の CELL 名（**完全一致**。正規表現ではない）。 |
| `<new_name>` | 位置引数（省略可） | 複製先の CELL 名。省略時は自動採番（下記）。 |
| `FLIP` | オプション | 反転の指定（下記）。省略時は反転しない。 |
| `FROM` | オプション | 複製元を 1 つの入力ファイル由来の CELL に限定する。値は `INPUT` に書いたパスと同一文字列。 |

#### `<new_name>`（複製先の名前）

- 指定した場合はその名前を使う。既存の CELL と衝突する場合は Warning を出し、
  複製した CELL で上書きする。
- **省略した場合は `<cell>__1`, `<cell>__2`, … の連番** で、既存と重複しない
  最小の番号を自動採番する（例: 既に `__1` があれば `__2`）。

#### `FLIP`（反転）

| 指定 | 意味 | 座標変換 |
|---|---|---|
| `FLIP=X` | X 軸まわりに反転（上下反転） | `(x, y) -> (x, -y)` |
| `FLIP=Y` | Y 軸まわりに反転（左右反転） | `(x, y) -> (-x, y)` |
| `FLIP=XY` | 両軸で反転（= 180° 回転） | `(x, y) -> (-x, -y)` |
| （省略） | 反転しない | — |

- 反転は複製先の CELL 全体（直下のジオメトリと下位参照の配置・向き）に作用する。
  下位 CELL の中身そのものは変更しない（共有のまま、参照側で反転を表現する）。
- 大文字・小文字は区別しない（`FLIP=xy` も可）。`X` / `Y` / `XY` 以外はエラー。
- 複製元 CELL が取り出されていない、または `FROM` と採用元ファイルが一致しない
  場合は Warning を出す（その `COPY` は無視）。

> `COPY` で追加した CELL は、後続の `COPY` / `ORIGIN` / `MOVE` および自動採番からも
> 見える。`COPY TOP TOP_M` の後に `MOVE TOP_M ...` のように記述順で連鎖できる。

> `COPY` / `ORIGIN` / `MOVE` / `LAYERCOPY` / `LAYERMOVE` / `LAYERREMOVE` は
> `INPUT`・`RENAME` の処理がすべて終わった **出力直前** に、**記述順** で適用する。
> したがって対象セル名は **`RENAME` 後の最終名** で指定すること。

### 2.6 `LAYERCOPY` / `LAYERMOVE` / `LAYERREMOVE` — レイヤ／データタイプ操作

```
LAYERCOPY    <cell_pattern>  <src_layer> <src_dtype>  <dst_layer> <dst_dtype>  [FROM=<gdsfile>]
LAYERMOVE    <cell_pattern>  <src_layer> <src_dtype>  <dst_layer> <dst_dtype>  [FROM=<gdsfile>]
LAYERREMOVE  <cell_pattern>  <layer> <dtype>                                   [FROM=<gdsfile>]
```

一致した CELL の直下要素について、レイヤ／データタイプを操作する。

| ディレクティブ | 動作 |
|---|---|
| `LAYERCOPY` | `(src_layer, src_dtype)` 上の全要素を `(dst_layer, dst_dtype)` へ **複製** する（元の要素は残す）。 |
| `LAYERMOVE` | `(src_layer, src_dtype)` 上の全要素を `(dst_layer, dst_dtype)` へ **変更** する（元の layer/dtype は残らない）。 |
| `LAYERREMOVE` | `(layer, dtype)` 上の全要素を **削除** する。 |

| 引数 | 種別 | 内容 |
|---|---|---|
| `<cell_pattern>` | 位置引数（必須） | 対象 CELL。`ALL` ／ 正規表現（`re.fullmatch`）／ CELL 名の完全一致。`INPUT` と同じ書式。 |
| `<src_layer> <src_dtype>` | 位置引数（必須） | 元のレイヤ番号・データタイプ（0 以上の整数）。`LAYERREMOVE` では削除対象の `<layer> <dtype>`。 |
| `<dst_layer> <dst_dtype>` | 位置引数（`LAYERCOPY` / `LAYERMOVE` で必須） | 変更先のレイヤ番号・データタイプ。 |
| `FROM` | オプション | 対象を 1 つの入力ファイル由来の CELL に限定する。値は `INPUT` に書いたパスと同一文字列。 |

- **対象要素**: ポリゴン・パス・ラベル。**ラベルは `texttype` を dtype とみなして一致判定する**（例: `LAYERREMOVE ALL 5 0` はレイヤ 5・texttype 0 のラベルも削除する）。
- 操作は **各一致 CELL の直下要素にのみ作用し、下位 CELL には波及しない**。下位も対象にしたい場合は `<cell_pattern>` で下位 CELL も一致させる（例: `ALL`）。
- 単一サブパスのパスはパスのまま複製し、複数サブパスのパス（GDS 読込では通常生じない）は `LAYERCOPY` 時に一致サブパスを多角形化してフォールバックする。
- 処理した CELL 数・要素数の要約を標準エラー出力へ表示する。
- `<cell_pattern>` に一致する CELL が無い（または `FROM` で全て除外される）場合は Warning を出す（その操作は無視）。一致した CELL に元レイヤの要素が無い場合は Warning ではなく 0 要素として報告する。

> `COPY` / `ORIGIN` / `MOVE` と同様、これらも **出力直前** に **記述順** で適用する。
> 対象セル名は **`RENAME` 後の最終名** で指定すること。`COPY` で追加した CELL も
> 後続のレイヤ操作の対象にできる。

### 2.7 `OUTPUT` — 出力先

```
OUTPUT  <gdsfile>  [UNIT=u]  [PRECISION=p]
```

出力 GDSII を **1 つだけ** 指定する（複数指定はエラー）。

| 引数 | 種別 | 内容 |
|---|---|---|
| `<gdsfile>` | 位置引数（必須） | 出力 GDSII ファイルのパス。 |
| `UNIT` | オプション | 出力の単位（秒）。省略時は **最初の入力ファイル**の値を継承。 |
| `PRECISION` | オプション | 出力の精度（秒）。省略時は同上。 |

### 2.8 `LIST` — CELL 名の一覧表示（確認用）

```
LIST  <gdsfile>  <cell_pattern>
```

指定した GDSII に含まれる CELL 名を **標準出力** へ表示する確認用ディレクティブ。
**出力 GDS には影響しない**（取り出し・マージとは独立）。

| 引数 | 種別 | 内容 |
|---|---|---|
| `<gdsfile>` | 位置引数（必須） | 一覧表示する GDSII ファイルのパス。 |
| `<cell_pattern>` | 位置引数（必須） | 表示する CELL の指定（`INPUT` と同じ）。下記参照。 |

`<cell_pattern>` は `INPUT` と同じ:

| 指定 | 意味 |
|---|---|
| `ALL` | そのファイルの **全 CELL** 名を表示。 |
| 正規表現 | CELL 名に **完全一致**（`re.fullmatch`）するものだけ表示。 |

- CELL 名は **1 行 1 名**で標準出力へ、名前順（ソート済み）で出力する。
  パイプやリダイレクトで他コマンドへ渡しやすいよう、件数などの付随情報は
  **標準エラー出力** へ出す。
- `LIST` だけのコントロールファイルも有効（その場合 **`OUTPUT` は不要**）。
- 一致が 0 件でもエラーにはせず、標準出力は空、件数のみ標準エラーへ出す。

### 2.9 `TEXTINFO` — TEXT（ラベル）情報の表示（確認用）

```
TEXTINFO  <gdsfile>  <cell_pattern>
```

指定した GDSII のうち `<cell_pattern>` に一致する CELL が持つ **TEXT（ラベル）**
の情報を **標準出力** へ表示する確認用ディレクティブ。
**出力 GDS には影響しない**（取り出し・マージとは独立）。

| 引数 | 種別 | 内容 |
|---|---|---|
| `<gdsfile>` | 位置引数（必須） | 表示する GDSII ファイルのパス。 |
| `<cell_pattern>` | 位置引数（必須） | 対象 CELL の指定（`LIST` / `INPUT` と同じ）。`ALL` または正規表現の完全一致（`re.fullmatch`）。 |

- 対象は各 CELL の **直下の TEXT のみ**で、**下位 CELL には波及しない**
  （`LAYERCOPY` 等と同じ規則。下位も見たい場合はパターンで下位 CELL も一致させる）。
- **1 行 1 TEXT** で、**タブ区切り**の次の項目を標準出力へ出す。
  CELL は名前順（ソート済み）、同一 CELL 内の TEXT は **GDS 内の記述順**。

| 列 | 内容 |
|---|---|
| `CELL` | その TEXT を持つ CELL 名。 |
| `TEXT` | 文字列そのもの。 |
| `LAYER/TEXTTYPE` | レイヤ番号 / テキストタイプ番号（`48/0` の形式）。 |
| `X_um` / `Y_um` | 配置座標（**µm**、小数 4 桁）。ファイルの `UNIT` から換算する。 |
| `ROT_deg` | 回転角（**度**）。 |
| `MAG` | 倍率（文字サイズの拡大率）。下記参照。 |
| `XREF` | X 反転（`1` = 反転あり / `0` = なし）。下記参照。 |
| `ANCHOR` | アンカー位置（`o` / `n` / `s` / `e` / `w` / `nw` / `sw` / `ne` / `se`）。下記参照。 |

#### `MAG` / `XREF` / `ANCHOR`（文字の描かれ方）

いずれも GDSII の TEXT 要素が持つ「文字の描かれ方」の属性で、位置・レイヤ以外の情報。

| 列 | GDSII レコード | 内容 |
|---|---|---|
| `MAG` | `MAG` | **倍率**（文字サイズの拡大率）。GDSII の TEXT は文字高さを直接持たず、表示サイズはビューアの基準サイズ × `MAG` で決まる。指定が無い TEXT は `1`。 |
| `XREF` | `STRANS` の反転ビット | **X 反転**（x_reflection）。`1` は Y 座標を反転（`y -> -y`）＝上下反転した鏡文字、`0` は反転なし。 |
| `ANCHOR` | `PRESENTATION` の justification | **アンカー位置**。テキスト外接枠の **どの点が `X_um` / `Y_um` の座標に一致するか**。GDSII の水平（左／中央／右）＋垂直（上／中央／下）の揃え指定を方位で表したもの。 |

`ANCHOR` の読み方（座標に一致する点と、文字が伸びる向き）:

| 値 | 座標に一致する点 | 文字が伸びる向き |
|---|---|---|
| `o` | 中心 | 上下左右へ均等 |
| `w` / `e` | 左端中央 / 右端中央 | 右へ / 左へ |
| `s` / `n` | 下端中央 / 上端中央 | 上へ / 下へ |
| `sw` / `se` / `nw` / `ne` | 各コーナー | その対角方向へ |

- `XREF` / `ROT_deg` / `MAG` の適用順は GDSII の `STRANS` の規定どおり
  **X 反転 → 倍率 → 回転**（`EXPAND` による階層展開時の座標変換も同じ順序で扱う）。
- 例: `INV_X1	A	48/0	5.5000	27.5000	0	1	0	w` は
  「座標 (5.5, 27.5) がテキストの左端中央、等倍・回転なし・反転なしで
  右向きに `A` と描かれる」という意味。

- 見出し行と件数は **標準エラー出力** へ出す（`LIST` と同じ理由。標準出力は
  データ行だけなのでパイプ・リダイレクトで加工しやすい）。
- `TEXTINFO` だけのコントロールファイルも有効（その場合 **`OUTPUT` は不要**）。
- 一致が 0 件、または TEXT が 1 つも無い場合もエラーにはしない
  （標準出力は空、件数のみ標準エラーへ出す）。

---

## 3. CELL 名の衝突（同名 CELL の取り出し）

複数の入力ファイルから **同名の CELL** が取り出された場合:

- **Warning** を標準エラー出力に表示する。
- **後ろ側（後で記述した `INPUT`）のファイル**の CELL を採用する。
- 参照（下位 CELL の呼び出し）は名前で解決され、採用された CELL に張り替えられる。

> 注: 自動同梱された下位 CELL も含め、名前が衝突したものはすべてこの規則に従う。

---

## 4. その他の規則

- `INPUT` も `LIST` も `TEXTINFO` も 1 つも無い場合はエラー（実行する操作が無い）。
- `INPUT` がある場合は `OUTPUT` が必須。`LIST` / `TEXTINFO` だけのときは `OUTPUT` 不要。
- `LIST` / `TEXTINFO` は**記述順**に処理し、その後に取り出し・マージ・出力を行う。
- 入力ファイル間で UNIT / PRECISION が異なる場合は Warning を出す
  （座標値の換算は行わない。`OUTPUT` の `UNIT` / `PRECISION` が優先）。
- 未知のディレクティブはエラー（行番号付きで報告）。

#### 適用順序（全体）

```
INPUT（取り出し・展開） → RENAME（ファイル単位） → 同名衝突解決（後勝ち）
  → COPY / ORIGIN / MOVE / LAYERCOPY / LAYERMOVE / LAYERREMOVE（記述順・出力直前） → 出力
```

これらの出力直前操作は衝突解決の後に効くため、対象セル名は `RENAME` 後の
最終名で指定する。記述順に適用され、`COPY` で追加した CELL も後続の操作から
参照（またはレイヤ操作の対象に）できる。

---

## 5. 記述例

```text
# gdshand コントロールファイルの記述例

# 標準セルライブラリから INV_X で始まるセルを階層保持で取り出す
INPUT  TR-1um_STDCELL.gds  INV_X.*

# DECAP1 を全階層展開（フラット化）して取り出す
INPUT  TR-1um_STDCELL.gds  DECAP1        EXPAND=ALL

# 別ファイルの INV_X1 を取り出す（同名なので Warning を出し、こちらを採用）
INPUT  INV_X1.gds          INV_X1

# 出力（UNIT/PRECISION は最初の入力ファイルを継承）
OUTPUT merged.gds
```

---

## 6. 文法（BNF 風の概要）

```
file        ::= line*
line        ::= blank | comment | input | rename | copy | origin | move
              | layercopy | layermove | layerremove | output | list | textinfo
input       ::= "INPUT"  gdsfile  cell_pattern  option*
rename      ::= "RENAME" old_name new_name option*   # FROM=gdsfile で対象限定
copy        ::= "COPY"   cell [new_name] option*     # FLIP=X|Y|XY / FROM=gdsfile
origin      ::= "ORIGIN" cell dx_um dy_um option*    # FROM=gdsfile で対象限定
move        ::= "MOVE"   cell dx_um dy_um option*    # FROM=gdsfile で対象限定
layercopy   ::= "LAYERCOPY"   cell_pattern src_layer src_dtype dst_layer dst_dtype option*  # FROM=gdsfile
layermove   ::= "LAYERMOVE"   cell_pattern src_layer src_dtype dst_layer dst_dtype option*  # FROM=gdsfile
layerremove ::= "LAYERREMOVE" cell_pattern layer dtype option*                              # FROM=gdsfile
output      ::= "OUTPUT" gdsfile  option*
list        ::= "LIST"   gdsfile  cell_pattern       # CELL 名を標準出力へ表示
textinfo    ::= "TEXTINFO" gdsfile cell_pattern      # TEXT 情報を標準出力へ表示
option      ::= KEY "=" VALUE
cell_pattern::= "ALL" | regex          # regex は re.fullmatch
cell        ::= CELL 名（完全一致）
new_name    ::= CELL 名（省略時は cell__n を自動採番）
dx_um, dy_um::= 移動距離（µm、float、負値可）
layer, dtype::= レイヤ番号／データタイプ（0 以上の整数。ラベルは texttype を dtype とみなす）
gdsfile     ::= ファイルパス（空白を含まない）
comment     ::= "#" 任意の文字...      # 行頭・行末いずれも可
```

> 拡張方針: ディレクティブの追加は `gdshand.py` の `parse_control()` に分岐を、
> 処理を `run()` に追加することで行う。オプションは `KEY=VALUE` で受けるため、
> 既存行の互換を壊さずに拡張できる。

---

## 7. 機能別コントロールファイルのサンプル

各機能を単独で確認できる最小サンプル。`python3 gdshand.py <ファイル>` で実行する。

### 7.1 CELL の取り出し（正規表現・完全一致）

`INV_X` で始まる CELL だけを階層保持で取り出す。下位 CELL は自動同梱。

```text
INPUT  TR-1um_STDCELL.gds  INV_X.*
OUTPUT inv_cells.gds
```

### 7.2 全 CELL の取り出し（`ALL`）

ファイル内の全 CELL をそのまま取り出す。

```text
INPUT  INV_X1.gds  ALL
OUTPUT copy.gds
```

### 7.3 複数ファイルからの取り出し

複数の `INPUT` を記述順に処理し、1 つの GDSII へまとめる。

```text
INPUT  TR-1um_STDCELL.gds  NAND.*
INPUT  TR-1um_STDCELL.gds  NOR.*
INPUT  INV_X1.gds          ALL
OUTPUT gates.gds
```

### 7.4 同名 CELL の衝突（後勝ち）

両ファイルに `INV_X1` がある。Warning を出し、後ろの `INV_X1.gds` 側を採用する。

```text
INPUT  TR-1um_STDCELL.gds  INV_X1
INPUT  INV_X1.gds          INV_X1
OUTPUT last_wins.gds
```

### 7.5 階層展開（全階層 `EXPAND=ALL`）

一致 CELL を完全にフラット化する（参照が無くなる）。

```text
INPUT  TR-1um_STDCELL.gds  DECAP1  EXPAND=ALL
OUTPUT decap_flat.gds
```

### 7.6 階層展開（N 階層 `EXPAND=N`）

上位から 1 階層だけ展開する。展開しきれない下位 CELL は依存として同梱。

```text
INPUT  TR-1um_STDCELL.gds  DECAP1  EXPAND=1
OUTPUT decap_1level.gds
```

### 7.7 CELL 名の変更（`RENAME`）

取り出した CELL を改名する。参照名も追従する。

```text
INPUT  TR-1um_STDCELL.gds  DECAP1
RENAME DECAP1  DECAP_CELL
OUTPUT renamed.gds
```

### 7.8 同名 CELL を改名して共存させる（`RENAME` + `FROM`）

両ファイルの `INV_X1` のうち、標準ライブラリ側だけを改名する。
衝突が解消され、`INV_X1_STD` と `INV_X1` が両方出力される。

```text
INPUT  TR-1um_STDCELL.gds  INV_X1
INPUT  INV_X1.gds          INV_X1
RENAME INV_X1  INV_X1_STD  FROM=TR-1um_STDCELL.gds
OUTPUT coexist.gds
```

### 7.9 座標原点の移動（`ORIGIN`、補正あり）

`INV_X1` の原点を X 方向 +1.5 µm 動かす。配置済みインスタンスの絶対位置は
変わらず、原点だけが移動する（親側の参照が自動補正される）。

```text
INPUT  TR-1um_STDCELL.gds  ALL
ORIGIN INV_X1  1.5  0
OUTPUT origin_shift.gds
```

### 7.10 レイアウト全体の移動（`MOVE`、補正なし）

`TOP` のレイアウト全体を `(-10, 20)` µm 動かす。`TOP` を配置している
全インスタンスが同じだけずれる（親側は補正しない）。

```text
INPUT  TR-1um_STDCELL.gds  ALL
MOVE   TOP  -10  20
OUTPUT layout_shift.gds
```

### 7.11 CELL の複製（`COPY`、自動採番）

`INV_X1` を複製する。名前省略なので `INV_X1__1` が自動採番される。
2 回書けば `INV_X1__1`, `INV_X1__2` となる。

```text
INPUT  TR-1um_STDCELL.gds  INV_X1
COPY   INV_X1
COPY   INV_X1
OUTPUT copies.gds
```

### 7.12 反転して複製（`COPY` + `FLIP`）

`INV_X1` を左右反転（Y 軸まわり）して `INV_X1_MY` という名前で複製する。

```text
INPUT  TR-1um_STDCELL.gds  INV_X1
COPY   INV_X1  INV_X1_MY  FLIP=Y
OUTPUT flipped.gds
```

### 7.13 レイヤの複製（`LAYERCOPY`）

全 CELL のレイヤ `1/0` 上の全要素を `5/0` へ複製する（元の `1/0` は残す）。
ポリゴン・パス・ラベル（ラベルは texttype で一致）がすべて複製される。

```text
INPUT     TR-1um_STDCELL.gds  ALL
LAYERCOPY ALL  1 0  5 0
OUTPUT    layer_copied.gds
```

### 7.14 レイヤの変更（`LAYERMOVE`）

`INV_` で始まる CELL に限り、レイヤ `10/0` 上の全要素を `10/2` へ変更する
（元の `10/0` は残らない）。下位 CELL は一致しない限り対象にならない。

```text
INPUT     TR-1um_STDCELL.gds  ALL
LAYERMOVE INV_.*  10 0  10 2
OUTPUT    layer_moved.gds
```

### 7.15 レイヤの削除（`LAYERREMOVE`）

全 CELL からダミーレイヤ `99/0` 上の全要素を削除する。`FROM=` で対象を
1 つの入力ファイルに限定できる。

```text
INPUT       TR-1um_STDCELL.gds  ALL
INPUT       INV_X1.gds          ALL
# 標準ライブラリ由来の CELL からだけ 99/0 を削除する
LAYERREMOVE ALL  99 0  FROM=TR-1um_STDCELL.gds
OUTPUT      layer_removed.gds
```

### 7.16 出力の単位・精度を指定（`UNIT` / `PRECISION`）

省略時は最初の入力ファイルの値を継承する。明示する場合は次のように書く。

```text
INPUT  TR-1um_STDCELL.gds  INV_X1
OUTPUT out.gds  UNIT=1e-6  PRECISION=1e-9
```

### 7.17 全機能を組み合わせた例

```text
# 取り出し（正規表現）＋ 階層展開
INPUT  TR-1um_STDCELL.gds  INV_X.*
INPUT  TR-1um_STDCELL.gds  DECAP1        EXPAND=ALL

# 別ファイルからも取り出し
INPUT  INV_X1.gds          INV_X1

# 標準ライブラリ側の INV_X1 だけ改名（両方を残す）
RENAME INV_X1  INV_X1_STD  FROM=TR-1um_STDCELL.gds

# 改名後の INV_X1_STD を上下反転して複製（名前は INV_X1_STD__1 を自動採番）
COPY   INV_X1_STD  FLIP=X
# 改名後の名前で原点を移動（配置位置は不変）
ORIGIN INV_X1_STD  1.5  0
# 取り出した INV_X.* の TOP セルのレイアウト全体を移動
MOVE   INV_X4      0    -5

# 全 CELL のレイヤ 1/0 を 5/0 へ複製し、ダミーレイヤ 99/0 を削除
LAYERCOPY   ALL  1 0  5 0
LAYERREMOVE ALL  99 0

# 出力
OUTPUT merged.gds  UNIT=1e-6  PRECISION=1e-9
```

### 7.18 CELL 名の一覧表示（`LIST`）

GDSII に含まれる CELL 名を確認する。`OUTPUT` は不要。

```text
# 全 CELL 名を表示
LIST TR-1um_STDCELL.gds ALL
# INV_X で始まる CELL 名だけ表示
LIST TR-1um_STDCELL.gds INV_X.*
```

CELL 名は標準出力へ 1 行 1 名で出る。ファイルへ保存・パイプ処理もできる
（件数などは標準エラーへ出るので混ざらない）。

```sh
python3 gdshand.py list.txt > cells.txt      # CELL 名だけを保存
python3 gdshand.py list.txt 2>/dev/null | wc -l   # 件数を数える
```

### 7.19 TEXT 情報の表示（`TEXTINFO`）

CELL が持つ TEXT（ラベル）の文字列・レイヤ・座標を確認する。`OUTPUT` は不要。

```text
# INV_X1 の TEXT を確認
TEXTINFO TR-1um_STDCELL.gds INV_X1
# INV_ で始まる全 CELL の TEXT を確認
TEXTINFO TR-1um_STDCELL.gds INV_.*
# ファイル内の全 CELL の TEXT を確認
TEXTINFO TR-1um_STDCELL.gds ALL
```

出力例（タブ区切り。見出しと件数は標準エラーへ出る）:

```text
INV_X1	A	48/0	5.5000	27.5000	0	1	0	w
INV_X1	vdd	48/0	0.0000	55.0000	0	1	0	w
INV_X1	gnd	48/0	0.0000	0.0000	0	1	0	w
INV_X1	Y	48/0	11.0000	33.0000	0	1	0	w
```

データ行だけが標準出力へ出るので、そのまま加工できる。

```sh
python3 gdshand.py textinfo.txt > texts.tsv        # TSV として保存
python3 gdshand.py textinfo.txt 2>/dev/null | cut -f2 | sort -u   # 文字列だけ一覧
```

`TEXTINFO` は対象 CELL の**直下**の TEXT だけを表示する。下位 CELL の TEXT も
見たい場合は `ALL` などパターンで下位 CELL も一致させる（あるいは
`INPUT ... EXPAND=ALL` で展開した GDS を出力し、それを `TEXTINFO` で見る）。
