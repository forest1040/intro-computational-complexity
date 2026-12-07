# Python 実験・図生成・テスト基盤（入門版 Entry）

『コンピュータに解けない問題はあるのか？ ― 動かして学ぶ P・NP・量子計算』（全 3 部 12 章・付録 A〜C）の実験・図生成・ユニットテスト用 Python コードです。すべての図は [plot_style.py](experiments/plot_style.py) を通じて共通のカラーパレットと TrueType フォント埋め込み（`pdf.fonttype = 42`）で生成され、すべての CSV は LF 改行（`\n`）で出力されます。

## セットアップと全件テスト

`.python-version` が指定する Python 3.12（確認済み: 3.12.13）と [uv](https://docs.astral.sh/uv/getting-started/installation/) を用いて、`python/` ディレクトリから実行します。

```sh
cd python
uv sync --locked
uv run --locked python -m unittest discover -s tests -v
```

`tests/test_intro_snippets.py` には、本書本文・発展節に掲載された Python ミニコード（第 1〜11 章）の動作検証テストが含まれています。

## 本書で使用する全 13 枚の PDF 図を一括生成する

```sh
cd python
uv run --locked python experiments/foundations.py intro_all
uv run --locked python experiments/foundations.py lab2
uv run --locked python experiments/models.py all
uv run --locked python experiments/structure.py
```

既定の出力先は `python/output/<name>/`（`foundations`, `models`, `structure`）です。実行すると標準出力にも計測結果の要約表と生成ファイル一覧が表示されます。

---

## 1. 第 1〜8 章：`experiments/foundations.py`

| コマンド | 対応章 | 生成される図（本書掲載分）・主な内容 |
|---|---|---|
| `foundations.py intro_all` | 第 1〜6 章 | `sort_comparisons.pdf`, `sort_timings.pdf`（第 1 章）、`intro_doubling.pdf`（第 2 章）、`intro_knapsack_growth.pdf`, `intro_knapsack_budget.pdf`（第 3 章）、`intro_prep.pdf`（第 4 章）、`intro-two-color.csv`（第 5 章）、`intro_coloring_verify.pdf`（第 6 章） |
| `foundations.py lab2` | 第 7・8 章 | `lab2_scaling.pdf`: 3-SAT → Clique → IS → VC の多段還元検証と、節数 $m$ に対する頂点数・辺数・変換時間のスケーリング |

個別の実験だけを実行したい場合は、`intro_all` の代わりに `intro_sort`, `intro_doubling`, `intro_knapsack`, `intro_prep`, `intro_two_color`, `intro_coloring` を指定できます（詳細は `--help` を参照）。なお、`experiments/search.py` は線形探索・二分探索・CPU 情報取得などの共通ヘルパとして `foundations.py` から参照されています。

---

## 2. 第 10〜11 章：`experiments/models.py`

```sh
uv run --locked python experiments/models.py all
uv run --locked python experiments/models.py period
```

| 図 / サブコマンド | 対応章 | 内容 |
|---|---|---|
| `output/models/grover_prob.pdf` | 第 10 章 | $N=16, 64, 256$ の Grover 反復回数 $k$ 対 成功確率 $P_k$（オーバークッキング） |
| `output/models/lab4_queries.pdf` | 第 10 章 | $n=3\dots 10$ の古典全走査・重複なし乱択・未知解数 Grover の問い合わせ予算と成功率 |
| `output/models/amplification.pdf` | 第 10 章（★節） | 単発誤り $1/3$ からの多数決増幅による誤り確率の減衰 |
| `models.py period` | 第 11 章（★節） | 周期発見と因数分解の再現実験（$N=15, a=7$ 例；本文 $N=35, a=4$・$N=33, a=5$ は `test_intro_snippets.py` で検証） |

---

## 3. 第 12 章：`experiments/structure.py`

```sh
uv run --locked python experiments/structure.py
```

| 図ファイル | 対応章 | 内容 |
|---|---|---|
| `output/structure/selection.pdf` | 第 12 章 | 登録表（$n=2048$）への照会回数 $q$ と準備・照会・出力込みの合計時間 |
| `output/structure/crossover_sensitivity.pdf` | 第 12 章 | 1 ステップの重さ比 $b/a$ と初期準備時間 $P$ に対する損益分岐点 $N_{\text{cross}}$ の感度曲線 |

（`models.py all` と `structure.py` は上記のほかに参考用の図・CSV も同じ出力先ディレクトリへ生成します。）
