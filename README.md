# コンピュータに解けない問題はあるのか？

**『コンピュータに解けない問題はあるのか？ ― 動かして学ぶ P・NP・量子計算』**（シリーズ：動かして学ぶ計算量クラス Entry）の公開 PDF と Python 実験・テストコードを公開するリポジトリです。

- **Web 紹介ページ**：https://forest1040.github.io/intro-computational-complexity/
- **PDF 直リンク**：https://forest1040.github.io/intro-computational-complexity/intro-complexity.pdf（またはリポジトリ内の [intro-complexity.pdf](intro-complexity.pdf)）
- **GitHub Releases**：https://github.com/forest1040/intro-computational-complexity/releases
- **仕様・版数**：日本語 · 全 111 ページ（前付 6 頁＋本文・付録 pp. 1–105）· PDF 約 1.64 MiB · `v0.1.0-beta`（2026年12月改訂）
- **Python 確認環境**：Python 3.12.13（`uv` + `uv.lock` で固定）

## 本書の特徴

- **対象読者**：高校生〜大学初年級・一般技術読者（高校数学程度まで、**プログラミング未経験可**、線形代数・量子力学不要）
- **構成**：日常例・数値表・図を中心に進む **本文（約 6 割）** と、定義・数式・計測の詳細を収めた章末の **「★ もう少し正確に知りたい人へ（読み飛ばし可）」（約 4 割）** の二層構成
- **収録内容**：
  - **第 I 部（第 1〜4 章）**：まずは動かして測ってみよう（トランプ 8 枚〜32 枚の並べ替え逆転・Big-O・0-1 ナップサック指数爆発・辞書前処理の損益分岐点）
  - **第 II 部（第 5〜9 章）**：「解く」と「確かめる」 ―― P と NP（Yes/No 問題と P・地図 3 色塗りと NP・速い翻訳／還元・NP 完全と問題の鎖・P = NP 問題）
  - **第 III 部（第 10〜12 章）**：量子計算と実用性（波の干渉と Grover 探索・2 の 100 乗の壁と BQP vs NP・東京→大阪で見る「理論上速い ≠ 現実に速い」）
  - **付録 A〜C**：高校数学ミニ復習＋発展リファレンス、Python 実験再現手順、完全版へのナビゲーション

## Python 実験・テストの再現手順

Python 3.12 と [`uv`](https://docs.astral.sh/uv/getting-started/installation/) を使って、本書に掲載している全 13 枚の図・数値表・本文ミニコードのテストを手元で再現できます（詳細は [python/README.md](python/README.md) および本書 付録 B を参照）。

```sh
cd python
uv sync --locked
uv run --locked python -m unittest discover -s tests -v
```

本書で使用する全 13 枚の PDF 図と CSV データを生成するコマンド：

```sh
cd python
uv run --locked python experiments/foundations.py intro_all
uv run --locked python experiments/foundations.py lab2
uv run --locked python experiments/models.py all
uv run --locked python experiments/structure.py
```

## リポジトリ構成

- [intro-complexity.pdf](intro-complexity.pdf) — 公開β版 PDF（全 111 ページ）
- [index.html](index.html) / [style.css](style.css) — GitHub Pages 紹介ページ
- [python/](python/README.md) — 実験スクリプト（`experiments/`）、本文ミニコード検証を含むユニットテスト（`tests/`）、再現用ロックファイル（`uv.lock`）
- [LICENSE](LICENSE) — ライセンス情報

## 誤植・不具合のご報告

誤植、説明が分かりにくい箇所、Python コードの実行不具合などは [GitHub Issues](https://github.com/forest1040/intro-computational-complexity/issues) までお寄せください。内部の正本原稿で確認・修正した上で、新バージョンとして反映します。

## ライセンス

- **Python コード・Web サイト・CI ワークフロー**（`python/`, `index.html`, `style.css`, `.github/`）：MIT License
- **書籍本文 PDF**（`intro-complexity.pdf`）：All Rights Reserved（個人学習および教育機関での授業閲覧は無償利用可、無断再配布・商用転載不可）

詳細は [LICENSE](LICENSE) を参照してください。
