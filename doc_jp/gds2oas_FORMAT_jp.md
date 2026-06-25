# gds2oas.py 仕様（GDSII → OASIS）

GDSII ファイルを読み込み、OASIS 形式で書き出すスクリプト。
[gdstk](https://heitzmann.github.io/gdstk/)（検証時 v1.0.0）でレイアウトを
`Library` として読み込み、もう一方の形式で書き出すだけの薄いラッパー。
セル階層・座標・単位/精度をそのまま保持する。

- 進捗メッセージは **標準エラー出力（stderr）** に出る（パイプ汚染を避けるため）。

逆変換は `oas2gds.py`（OASIS → GDSII）。

---

## 1. 使い方

```
python3 gds2oas.py <input.gds> [output.oas] [オプション]
```

| 引数 | 必須 | 説明 |
|---|---|---|
| `<input.gds>` | ○ | 入力 GDSII ファイル |
| `[output.oas]` | — | 出力 OASIS ファイル。**省略時は入力の拡張子を `.oas` に置換**した名前。 |

---

## 2. オプション

`--名前=値` 形式（イコールで値を続ける）。

| オプション | 既定値 | 説明 |
|---|---|---|
| `--compression=N` | `6` | セル圧縮レベル `0`〜`9`。`0` で圧縮無効、`1` が最速、`9` が最高圧縮。 |
| `--validation=TYPE` | なし | ファイル末尾に格納する検証値。`crc32` または `checksum32`。省略時は検証なし。 |

> 引数（ファイル名）とオプション（`--` 始まり）は順不同。未知のオプションは
> エラーメッセージを出して終了する。

---

## 3. 例

```bash
# 最小: 出力名を自動決定 (TR-1um_STDCELL.oas)
python3 gds2oas.py TR-1um_STDCELL.gds

# 出力名を明示
python3 gds2oas.py in.gds out.oas

# 最高圧縮 + CRC32 検証
python3 gds2oas.py in.gds out.oas --compression=9 --validation=crc32
```

---

## 4. 動作

1. `gdstk.read_gds()` で GDSII を `Library` として読み込む。
2. `Library.write_oas(compression_level=…, validation=…)` で OASIS を書き出す。
3. `<input> -> <output>  (cells=N)` を stderr に表示する。

---

## 5. 保持される情報

- セル階層（参照構造）
- POLYGON（多角形）/ PATH（パス）/ TEXT（ラベル）
- SREF（単一参照）/ AREF（配列参照）
- 単位（UNIT）・精度（PRECISION）
- レイヤー番号・データタイプ

実データ（105 セルの標準セルライブラリ）で GDS→OAS→GDS のラウンドトリップを
検証し、セル名・単位・精度・レイヤー構成・要素数（パス/ラベル/参照）が一致し、
**階層展開後の全レイヤ面積が完全一致**することを確認している。

---

## 6. 注意・既知の差異

- **ポリゴン数は厳密一致しないことがある。** OASIS は矩形・台形を専用の圧縮形式で
  格納するため、書き出し時に多角形が分割／統合されうる。ジオメトリ（形状・面積）は
  保たれるが、`POLYGON` の個数は前後で変わりうる。
  - 検証例: 6608 個 → ラウンドトリップ後 6622 個（面積は一致）。
- **頂点数の非常に多い多角形**は分割されることがある（形状は不変）。

---

## 7. 依存関係

- Python 3
- `gdstk`（`pip install gdstk`）— GDSII / OASIS の双方向 I/O を提供。
