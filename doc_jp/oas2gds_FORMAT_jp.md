# oas2gds.py 仕様（OASIS → GDSII）

OASIS ファイルを読み込み、GDSII 形式で書き出すスクリプト。
[gdstk](https://heitzmann.github.io/gdstk/)（検証時 v1.0.0）でレイアウトを
`Library` として読み込み、もう一方の形式で書き出すだけの薄いラッパー。
セル階層・座標・単位/精度をそのまま保持する。

- 進捗メッセージは **標準エラー出力（stderr）** に出る（パイプ汚染を避けるため）。

逆変換は `gds2oas.py`（GDSII → OASIS）。

---

## 1. 使い方

```
python3 oas2gds.py <input.oas> [output.gds]
```

| 引数 | 必須 | 説明 |
|---|---|---|
| `<input.oas>` | ○ | 入力 OASIS ファイル |
| `[output.gds]` | — | 出力 GDSII ファイル。**省略時は入力の拡張子を `.gds` に置換**した名前。 |

オプションは無い（GDSII 書き出しは単位/精度を `Library` の値で保存する）。

---

## 2. 例

```bash
# 最小: 出力名を自動決定 (TR-1um_STDCELL.gds)
python3 oas2gds.py TR-1um_STDCELL.oas

# 出力名を明示
python3 oas2gds.py in.oas out.gds
```

---

## 3. 動作

1. `gdstk.read_oas()` で OASIS を `Library` として読み込む。
2. `Library.write_gds()` で GDSII を書き出す。
3. `<input> -> <output>  (cells=N)` を stderr に表示する。

---

## 4. 保持される情報

- セル階層（参照構造）
- POLYGON（多角形）/ PATH（パス）/ TEXT（ラベル）
- SREF（単一参照）/ AREF（配列参照）
- 単位（UNIT）・精度（PRECISION）
- レイヤー番号・データタイプ

---

## 5. 注意・既知の差異

- **OASIS 固有機能の一部は GDSII で表現できない。** 任意形状の繰り返し配置や
  一部の PROPERTY などは、変換時に gdstk が個別要素へ展開、または省略する。
- **ポリゴン数は厳密一致しないことがある。** OASIS が矩形・台形を圧縮形式で
  格納している場合、読み戻し時に多角形が分割／統合されうる。ジオメトリ（形状・面積）は
  保たれるが、`POLYGON` の個数は変わりうる。
- **頂点数の非常に多い多角形**は GDSII 書き出し時に分割されることがある（形状は不変）。

---

## 6. 依存関係

- Python 3
- `gdstk`（`pip install gdstk`）— GDSII / OASIS の双方向 I/O を提供。
