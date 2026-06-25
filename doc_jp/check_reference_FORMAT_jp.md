# check_reference コントロールファイル 仕様

`check_reference.py` が読み込む、GDSII の CELL 参照関係チェックの指示を記述する
行指向テキスト形式の文法定義。1 個以上の入力 GDSII を読み込み、指定した TOP
CELL から下位階層の参照（SREF / AREF）をたどって参照関係を検証する。

```
python3 check_reference.py control.txt
```

- 文字コード: UTF-8
- 改行: LF（`\n`）

---

## 1. 字句規則（共通）

`gdshand.py` と同じ字句規則に従う。

| 規則 | 内容 |
|---|---|
| 行の扱い | 各行は前後の空白を除去（strip）してから解釈する。**インデントは任意**。 |
| 空行 | 無視する。 |
| コメント | `#` 以降の文字を無視する。**行末コメントも可**。 |
| トークン区切り | 1 個以上の空白文字（スペース／タブ）。 |
| ディレクティブ | 各行の先頭トークン（`INPUT` / `TOP` / `LIST_TREE`）。**大文字・小文字を区別しない**。 |

### 行の構造

```
DIRECTIVE  位置引数...  KEY=VALUE...
```

- `=` を含むトークンは **オプション**（`KEY=VALUE` 形式）として扱う。
- それ以外のトークンは **位置引数** として、記述順に解釈する。

---

## 2. ディレクティブ

### 2.1 `INPUT` — 入力 GDSII の指定

```
INPUT  <gdsfile>
```

入力 GDSII を 1 つ指定する。**複数記述でき、記述順に処理する。最低 1 つ必要。**

| 引数 | 種別 | 内容 |
|---|---|---|
| `<gdsfile>` | 位置引数（必須） | 入力 GDSII ファイルのパス。 |

- 全 `INPUT` の CELL をまとめて **1 つの名前空間** として扱う。
  参照先 CELL は **どの入力ファイルからでも** 名前で解決する
  （あるファイルの CELL が、別ファイルにある CELL を参照していてもよい）。
- 同名 CELL が複数の入力ファイルに在る場合は [3 章](#3-同名-cell-の扱い)参照。

### 2.2 `TOP` — TOP CELL の指定（必須）

```
TOP  <cellname>
```

参照をたどり始める TOP CELL 名を指定する。**必須**（**1 つだけ**指定できる）。

| 引数 | 種別 | 内容 |
|---|---|---|
| `<cellname>` | 位置引数（必須） | TOP CELL 名（**完全一致**。正規表現ではない）。 |

- `<cellname>` がどの入力ファイルにも無い場合はエラー（候補名を表示）。

### 2.3 `LIST_TREE` — 参照ツリーの出力

```
LIST_TREE  [<outfile>]
```

TOP からの参照ツリーをファイルへ出力する。**省略可**（指定したときだけ出力）。

| 引数 | 種別 | 内容 |
|---|---|---|
| `<outfile>` | 位置引数（省略可） | 出力ファイルのパス。**省略時は `<TOP>_TREE.txt`**。 |

- ツリーはインデント形式（1 階層 = 4 スペース）。各行は CELL 名を表す。
- 同一 CELL が複数箇所から参照される場合は、それぞれの位置で展開する。
- 配置数が 2 以上の参照（AREF など）は `[xN]` を付す。
- 同名 CELL が複数ファイルに在る場合は `(DUP: file1, file2)` を付す。
- 実体の無い参照は `(MISSING: 入力ファイルに実体なし)` と表記する。
- 循環参照はその位置で `(CYCLE)` と表記して打ち切る。

---

## 3. 同名 CELL の扱い

複数の入力ファイルに **同名の CELL** が在る場合（かつ TOP から到達する場合）:

- **Warning** を標準エラー出力に表示する。
- `cell_lvl.py` の形状比較で、各ファイルの実体が **同一かどうか検証** する
  （Layer 毎に階層を全展開して形状を比較する）。
- レイアウトに差分があれば **エラーメッセージ**（差分 Layer と面積）を出力し、
  終了コードを `1` にする。差分が無ければ「形状一致」と表示する。
- 参照の解決には **後ろ側（後で記述した `INPUT`）** のファイルの実体を採用する。

---

## 4. 参照チェックの動作

- TOP から SREF / AREF をたどり、到達する全 CELL を収集する。
- 参照先 CELL の **実体がどの入力 GDSII にも無い** 場合は **Warning** を出力する
  （どの親 CELL から参照されているかを併記）。
- 循環参照を検出した場合は Warning を出し、それ以上はたどらない。
- 終了コードは、同名 CELL の **レイアウト差分が 1 件でもあれば `1`**、
  それ以外（欠落参照の Warning のみ等）は `0`。

---

## 5. 出力先

| 出力 | 行き先 |
|---|---|
| Warning / エラー / 進捗・件数 | 標準エラー出力 |
| 参照ツリー | `LIST_TREE` で指定したファイル（既定 `<TOP>_TREE.txt`） |

---

## 6. 文法（BNF 風の概要）

```
file       ::= line*
line       ::= blank | comment | input | top | list_tree
input      ::= "INPUT"     gdsfile
top        ::= "TOP"       cellname
list_tree  ::= "LIST_TREE" [outfile]
cellname   ::= CELL 名（完全一致）
gdsfile    ::= ファイルパス（空白を含まない）
outfile    ::= ファイルパス（省略時 "<TOP>_TREE.txt"）
comment    ::= "#" 任意の文字...      # 行頭・行末いずれも可
```

---

## 7. 記述例

### 7.1 単一ファイルで参照をチェックし、ツリーを既定名へ出力

```text
INPUT     TR-1um_STDCELL.gds
TOP       MUX2
LIST_TREE                       # -> MUX2_TREE.txt
```

### 7.2 複数ファイルをまたいで参照を解決し、ツリー名を指定

`TOP` が別ファイルにある下位 CELL を参照していても、まとめて解決する。

```text
INPUT     blockA.gds
INPUT     blockB.gds
TOP       CHIP_TOP
LIST_TREE chip_tree.txt
```

### 7.3 ツリー出力なし（参照チェックと同名検証だけ）

`LIST_TREE` を書かなければツリーファイルは作らず、欠落参照の Warning と
同名 CELL の形状検証だけを行う。

```text
INPUT  blockA.gds
INPUT  blockB.gds
TOP    CHIP_TOP
```

---

## 8. 機能別コントロールファイルのサンプル

各機能を単独で確認できる最小サンプル。`python3 check_reference.py <ファイル>` で
実行する。このリポジトリにあるファイル（`TR-1um_STDCELL.gds` /
`DECAP1_a.gds` 〜 `DECAP1_d.gds` / `INV_X1.gds`）でそのまま動く。

### 8.1 参照ツリーの出力（既定名）

`FILL1TAP` の参照ツリーを既定名 `FILL1TAP_TREE.txt` へ出力する。
下位 CELL（`cont_n$13` などのコンタクト）が配置数つきで並ぶ。

```text
INPUT     TR-1um_STDCELL.gds
TOP       FILL1TAP
LIST_TREE                       # -> FILL1TAP_TREE.txt
```

### 8.2 参照ツリーの出力（ファイル名を指定）

出力ファイル名を明示する。

```text
INPUT     TR-1um_STDCELL.gds
TOP       FILL1TAPNM
LIST_TREE fill_tree.txt
```

### 8.3 ツリー出力なし（参照チェックだけ）

`LIST_TREE` を書かなければツリーは作らず、欠落参照の Warning と
同名 CELL の形状検証だけを行う。

```text
INPUT  TR-1um_STDCELL.gds
TOP    FILL1TAP
```

### 8.4 同名 CELL の検証（複数ファイルに同名 CELL）

`DECAP1_1` は `DECAP1_a.gds` と `DECAP1_b.gds` の両方にある。Warning を出し、
`cell_lvl.py` の形状比較で同一かどうか検証する。差分があれば Layer 別の
差分面積をエラー出力し、終了コードを `1` にする（差分が無ければ「形状一致」）。

```text
INPUT  DECAP1_a.gds
INPUT  DECAP1_b.gds
TOP    DECAP1_1
```

### 8.5 4 ファイルの同名 CELL を一括検証

同名 `DECAP1_1` を 4 ファイル分まとめて読み込む。先頭ファイル（`DECAP1_a.gds`）を
基準に、残り 3 ファイルとそれぞれ形状比較する。

```text
INPUT  DECAP1_a.gds
INPUT  DECAP1_b.gds
INPUT  DECAP1_c.gds
INPUT  DECAP1_d.gds
TOP    DECAP1_1
```

### 8.6 複数ファイルをまたいで参照を解決

`TOP` が別ファイルにある下位 CELL を参照していても、全 `INPUT` を
まとめた名前空間で解決する（下記はファイル名の指定例。実在の階層に
合わせて読み替える）。

```text
INPUT     blockA.gds
INPUT     blockB.gds
TOP       CHIP_TOP
LIST_TREE chip_tree.txt
```

### 8.7 欠落参照の検出

`TOP` から参照する下位 CELL の実体がどの入力にも無い場合、Warning を出す。
例えば下位を含むファイルを `INPUT` に加え忘れると、その参照が欠落として
報告される。

```text
INPUT  blockA.gds      # CHIP_TOP はあるが下位 blockB の CELL は無い
TOP    CHIP_TOP
```

---

## 9. 関連ツール

- `gdshand.py` … 複数 GDSII から CELL を取り出してまとめる（[gdshand_FORMAT.md](gdshand_FORMAT.md)）。
- `cell_lvl.py` … 2 つの CELL を Layer 毎に形状比較する。本ツールの
  同名 CELL 検証はこのモジュールの比較関数を利用する（[cell_lvl_FORMAT.md](cell_lvl_FORMAT.md)）。
