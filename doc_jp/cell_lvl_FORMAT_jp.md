# cell_lvl コントロールファイル 仕様

`cell_lvl.py` が読み込む、GDSII の **2 つの CELL を Layer 毎に形状比較**する
指示を記述する行指向テキスト形式の文法定義。差分があれば、差分図形を指定の
出力 GDSII へ同じ Layer で書き出す。

```
python3 cell_lvl.py control.txt
```

- 文字コード: UTF-8
- 改行: LF（`\n`）
- 数値: `UNIT` / `PRECISION` は実寸（メートル）単位（例 `1e-6` = µm、`1e-9` = nm）。
  `OFFSET` の移動量は **µm 単位**（負値可）。`DTA` / `DTB` は整数。
  いずれも `int()` / `float()` で解釈できる任意の表記を許容する。

---

## 1. 比較のしくみ（概要）

1. `COMPARE` で指定した 2 つの CELL（A と B）を読み込む。
2. 各 CELL を **階層を全展開**し、PATH / Polygon / BOX / 配列参照などあらゆる
   図形種を**ポリゴンに変換**する。
3. **同一 Layer の図形をすべて OR（和集合）**してから、A と B の形状を比較する
   （同じ Layer 内の datatype は区別せずまとめる）。
4. Layer 毎に差分を求める。
   - `A − B`（A にしか無い領域）→ datatype `DTA`（既定 `0`）
   - `B − A`（B にしか無い領域）→ datatype `DTB`（既定 `1`）
5. いずれかの Layer に差分があれば、その比較分を 1 つの出力 CELL にまとめて
   `OUTPUT` のファイルへ書き出す。差分が無ければ CELL は作らない。

### 比較の精度

- 比較は両ファイルの DB グリッド（`PRECISION / UNIT`）のうち**細かい方**を
  共通グリッドとし、全座標を**整数 DB 座標へスナップ**してから OR / 差分を
  計算する。これにより、`OFFSET` の単位換算や A・B の `UNIT` 差に伴う
  浮動小数誤差で「偽の差分」が出ることを防ぐ。
- A と B で `UNIT` / `PRECISION` が異なっても、**物理長を基準に**正しく比較する
  （その場合は標準エラーへ注意を表示する）。

---

## 2. 字句規則（共通）

| 規則 | 内容 |
|---|---|
| 行の扱い | 各行は前後の空白を除去（strip）してから解釈する。**インデントは任意**（意味を持たない）。 |
| 空行 | 無視する。 |
| コメント | `#` 以降の文字を無視する。**行末コメントも可**（例: `OUTPUT diff.gds  # 差分出力`）。 |
| トークン区切り | 1 個以上の空白文字（スペース／タブ）。 |
| ディレクティブ | 各行の先頭トークン（`COMPARE` / `OUTPUT`）。**大文字・小文字を区別しない**。 |

### 行の構造

各行は次の形をとる。

```
DIRECTIVE  位置引数...  KEY=VALUE...
```

- `=` を含むトークンは **オプション**（`KEY=VALUE` 形式）として扱う。
  キー名は大文字・小文字を区別しない。
- それ以外のトークンは **位置引数** として、記述順に解釈する。
- この区別により、将来オプションを追加しても既存の記述と互換を保てる。

---

## 3. ディレクティブ

### 3.1 `COMPARE` — 2 つの CELL を比較

```
COMPARE  <gdsA>  <cellA>  <gdsB>  <cellB>  [OFFSET=dx,dy]  [CELL=<out>]  [DTA=<n>]  [DTB=<n>]
```

`<gdsA>` 内の `<cellA>`（A）と `<gdsB>` 内の `<cellB>`（B）を比較する。
**複数記述でき、各行が 1 つの出力 CELL を生む。**

| 引数 | 種別 | 内容 |
|---|---|---|
| `<gdsA>` | 位置引数（必須） | A 側 GDSII ファイルのパス。 |
| `<cellA>` | 位置引数（必須） | A 側 CELL 名（**完全一致**で探す）。 |
| `<gdsB>` | 位置引数（必須） | B 側 GDSII ファイルのパス。`<gdsA>` と同じでもよい。 |
| `<cellB>` | 位置引数（必須） | B 側 CELL 名（**完全一致**で探す）。`<cellA>` と同名でも別名でもよい。 |
| `OFFSET` | オプション | 比較前に **B 側**を平行移動する量。下記参照。省略時は移動しない。 |
| `CELL` | オプション | 差分を書き出す出力 CELL 名。省略時は **`<cellA>_DIFF`**。 |
| `DTA` | オプション | `A − B`（A のみ）を出力する datatype。既定 `0`。 |
| `DTB` | オプション | `B − A`（B のみ）を出力する datatype。既定 `1`。 |

#### `OFFSET`（B 側の原点合わせ）

```
OFFSET=dx,dy
```

- `dx` / `dy` は **µm 単位**（負値可）。カンマ区切りで空白を含めない。
- 比較前に **B 側の全図形を `(dx, dy)` µm だけ平行移動**してから A と比較する。
- A と B で配置原点が異なる場合の**原点合わせ**に使う。

例: B が A を `+5.5 µm`（X 方向）ずらした配置なら、`OFFSET=-5.5,0` で重ね合わせる。

#### 出力 CELL 名

- `CELL=` 省略時は **`<cellA>_DIFF`**（A 側 CELL 名 + `_DIFF`）。
- 複数 `COMPARE` で出力 CELL 名が衝突する場合は、`__1` / `__2` … を付けて
  自動的に重複を避ける（その旨を標準エラーへ表示する）。

### 3.2 `OUTPUT` — 差分の出力先

```
OUTPUT  <gdsfile>  [UNIT=u]  [PRECISION=p]
```

差分図形を書き出す出力 GDSII を **1 つだけ**指定する。

| 引数 | 種別 | 内容 |
|---|---|---|
| `<gdsfile>` | 位置引数（必須） | 出力 GDSII ファイルのパス。 |
| `UNIT` | オプション | 出力 UNIT（m）。省略時は `<cellA>` 側ファイルの UNIT を継承。 |
| `PRECISION` | オプション | 出力 PRECISION（m）。省略時は両ファイルの**細かい方**を使う。 |

- 全 `COMPARE` で差分が 1 つも無ければ、**出力ファイルは作成しない**
  （その旨を標準エラーへ表示する）。
- `PRECISION` を比較グリッドより**粗く**指定すると、差分図形が丸めで
  劣化し得る（注意が標準エラーへ表示される）。

---

## 4. 差分の表し方

各 Layer について A の和形状と B の和形状を比較し、次の 2 種を**同じ Layer**で
1 つの出力 CELL に格納する。

| 領域 | 意味 | datatype |
|---|---|---|
| `A − B` | **A にしか無い**領域 | `DTA`（既定 `0`） |
| `B − A` | **B にしか無い**領域 | `DTB`（既定 `1`） |

- どの Layer にも差分が無ければ「差分なし」と表示し、その CELL は作らない。
- ビューア等で `DTA` と `DTB` を色分けすれば、A 側・B 側どちらに図形が
  あるかを一目で判別できる。

---

## 5. 標準エラー出力（実行ログ）

実行結果（差分の有無、Layer 毎の差分面積など）は**標準エラー**へ表示する。
スクリプトから差分有無を判定したい場合は、終了コード（成功 `0` /
コントロールエラー `1`）を利用する。

差分ありの場合の表示例:

```
DECAP1 vs DECAP1_1: 差分あり -> CELL 'DECAP1_DIFF'
    Layer 13: A-only(dt=0)=0 um^2, B-only(dt=1)=2.25 um^2
diff.gds: 1 CELL に差分を書き出しました
```

---

## 6. サンプルスクリプト

### 6.1 最小例（既定の出力 CELL 名）

```text
# control_min.txt
# 基準 DECAP1 と変種 DECAP1_1 を比較し、差分を diff.gds へ出力する。
# 出力 CELL 名は省略 → "DECAP1_DIFF" になる。
COMPARE DECAP1_a.gds DECAP1  DECAP1_d.gds DECAP1_1
OUTPUT  diff.gds
```

```
python3 cell_lvl.py control_min.txt
```

### 6.2 原点オフセット付き比較

```text
# control_offset.txt
# B(DECAP1_b) は A を +5.5um ずらした配置。-5.5um 戻して重ね合わせて比較。
# 出力 CELL 名を AvsB に指定。
COMPARE DECAP1_a.gds DECAP1  DECAP1_b.gds DECAP1_1  OFFSET=-5.5,0  CELL=AvsB
OUTPUT  diff_offset.gds
```

### 6.3 複数比較を 1 ファイルへまとめる

```text
# control_multi.txt
# 同じ基準セルを複数の変種と比較。各 COMPARE が 1 CELL を生む。
# 出力 CELL 名は順に DECAP1_DIFF / DECAP1_DIFF__1 / DECAP1_DIFF__2（自動採番）。
COMPARE DECAP1_a.gds DECAP1  DECAP1_b.gds DECAP1_1  OFFSET=-5.5,0
COMPARE DECAP1_a.gds DECAP1  DECAP1_c.gds DECAP1_1
COMPARE DECAP1_a.gds DECAP1  DECAP1_d.gds DECAP1_1
OUTPUT  diff_all.gds
```

### 6.4 同名 CELL を別ファイル間で比較（datatype を変更）

```text
# control_samecell.txt
# 2 ファイルに同名 CELL がある場合の比較。
# A-only を datatype 10、B-only を datatype 11 で出力。出力精度は 1nm 固定。
COMPARE old/INV_X1.gds INV_X1  new/INV_X1.gds INV_X1  DTA=10 DTB=11 CELL=INV_X1_DIFF
OUTPUT  inv_diff.gds  PRECISION=1e-9
```

### 6.5 シェルからの利用例（差分の有無で分岐）

`cell_lvl.py` はコントロールエラー時に終了コード `1` を返す。差分の有無は
標準エラーのログ、または出力ファイルの有無で判定できる。

```bash
#!/bin/bash
# run_compare.sh — 差分があれば diff.gds が生成される
set -e

cat > _ctrl.txt <<'CTRL'
COMPARE ref.gds TOP  dut.gds TOP  CELL=TOP_DIFF
OUTPUT  diff.gds
CTRL

python3 cell_lvl.py _ctrl.txt

if [ -f diff.gds ]; then
    echo "差分あり: diff.gds を確認してください"
else
    echo "差分なし: 2 つの TOP は同一形状です"
fi
```

---

## 7. 制約・注意

- `<cellA>` / `<cellB>` は**完全一致**で探す（正規表現やワイルドカードは不可）。
  見つからない場合はエラーとなり、候補 CELL 名を表示する。
- 同一 Layer 内の **datatype は区別せず**まとめて OR する
  （Layer 番号だけで形状を比較する）。
- `OUTPUT` は 1 つだけ。`COMPARE` は 1 つ以上必要。
- 図形そのものの形状比較であり、テキストラベル（`Label`）は比較対象外。
