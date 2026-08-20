# 日本株 中期スクリーニング & 通知パイプライン

J-Quants API v2 を使って日本株(REIT含む)を機械的にスクリーニングし、
決算発表日の見逃し防止とSlack通知を行うツール群です。個人の分析用途向け。

J-Quantsの利用規約上、取得データや分析結果を第三者に配布・継続提供することは
禁止されています。あくまで個人利用に留めてください。

## できること

| スクリプト | レイヤー | 内容 |
|---|---|---|
| `scripts/run_earnings_calendar.py` | ① | 直近N日以内の決算発表予定をSlackに通知 (REIT含む全銘柄対象) |
| `scripts/run_screening.py` | ② | 一次スクリーニング条件で全銘柄をスコアリングし、CSV出力+Slack通知 |
| `scripts/check_company.py` | 個別チェック | 気になる銘柄の過去5期の業績トレンドから成長の健全性を判定 |

`①決算発表日カレンダー` が一番手軽に動き、「決算を見逃す」という中期投資で
一番痛いミスをまず防げます。慣れてきたら `②スクリーニング` に進んでください。

## セットアップ

```powershell
# 1. Python仮想環境を作成 (Windows PowerShell想定)
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt

# 2. .env を作成してAPIキーを設定
copy .env.example .env
# .env を開いて JQUANTS_API_KEY と SLACK_WEBHOOK_URL を入力
```

- `JQUANTS_API_KEY`: [J-Quantsダッシュボード](https://jpx-jquants.com/)で発行するV2用APIキー。
  無料プランは12週間遅延データ・1年で自動解約のため、実運用するならLight以上を推奨。
- `SLACK_WEBHOOK_URL`: SlackアプリのIncoming Webhooksで発行するURL。未設定の場合、
  通知内容はコンソールに出力されるだけになる(動作確認は可能)。

## 実行方法

```powershell
# 決算発表日カレンダー (デフォルト: 今日から7日以内)
python scripts\run_earnings_calendar.py
python scripts\run_earnings_calendar.py --days 3

# スクリーニング (全銘柄の株価・財務情報を取得するため数分かかる)
python scripts\run_screening.py

# 個別銘柄の健全性チェック
python scripts\check_company.py 7203
python scripts\check_company.py 7203 8951 --notify
```

## config/ の設定

- `config/screening.yaml`: 一次スクリーニングの閾値。時価総額・営業増益率・
  営業利益率・自己資本比率・営業CF連続プラス期数・PER業種中央値・平均出来高、
  および「何個条件を満たせば候補に残すか (`min_pass_conditions`)」を設定する。
  条件を厳しくしすぎると人気化済みの銘柄しか残らないため、デフォルトは
  8条件中3個以上でヒットする緩めの設定にしてある。
- `config/watchlist.yaml`: `run_earnings_calendar.py` の対象を特定銘柄に絞りたい
  場合に使う (空なら全銘柄が対象)。

## Windowsタスクスケジューラへの登録

1. タスクスケジューラを開き、「基本タスクの作成」
2. トリガー: 毎日 (決算カレンダー) / 毎週月曜 (スクリーニング) など運用に合わせて設定
3. 操作: 「プログラムの開始」→ `D:\claude\stocks\scripts\run_daily.bat`
   (スクリーニングは別タスクとして `scripts\run_screening.bat` を週1回のトリガーで登録するのが軽い)
4. 「条件」タブでバッテリー駆動時の制限などを外し、平日朝(市場が開く前)に設定する

## 個別銘柄チェック (`check_company.py`) の判定ロジック

過去5期分の本決算(通期)の開示から以下を機械的に確認する:

- 売上高・営業利益が過去何期中プラス成長だったか
- 営業CFが直近何期連続プラスか
- 営業CFが当期純利益を継続的に下回っていないか(利益の質)
- 自己資本比率の推移(悪化していないか)

これらから `順調に成長` / `横ばい/一部に懸念` / `要注意` / `判定不能` を出力する。
**投資判断の最終確認ではなく、決算短信を読む前の一次スクリーニングとして使うこと。**
特にBSの棚卸資産・売上債権の増加ペースなど、`fin/summary` だけでは取得できない
詳細項目は短信本文を直接確認する必要がある。

## J-Quants V2 主要フィールド対応表 (このリポジトリで使っているもの)

`/fins/summary` (財務情報サマリ):

| フィールド | 意味 |
|---|---|
| `Sales` / `OP` / `OdP` / `NP` | 売上高 / 営業利益 / 経常利益 / 当期純利益 |
| `EPS` / `DEPS` | 1株利益 / 潜在株調整後EPS |
| `EqAR` | 自己資本比率 |
| `CFO` / `CFI` / `CFF` | 営業CF / 投資CF / 財務CF |
| `FOP` / `FSales` / `FNP` | 進行期(CurFY)の会社通期予想 |
| `NxFOP` / `NxFSales` / `NxFNP` | 来期(NxtFY)の初期会社予想 (本決算開示時に公表) |
| `ShOutFY` / `AvgSh` | 期末発行済株式数 / 期中平均株式数 |
| `CurPerSt` / `CurPerEn` | 対象期間の開始日/終了日 |
| `CurFYSt` / `CurFYEn` | 当該会計年度の開始日/終了日 |

`CurPerEn == CurFYEn` の行が「本決算(通期)」の開示。このリポジトリのコードは
`CurPerType` の文字列表記に依存せず、この構造的な条件で本決算を判定している。

REIT(J-REIT)は上場銘柄一覧(`/equities/master`)のMarket区分に専用コードが
存在しないため、会社名が「投資法人」を含むかどうかで判定している
(`src/jquants_client.py` の `REIT_NAME_KEYWORD`)。

## 未実装 (次のステップの候補)

- レイヤー3: 決算短信PDFの差分要約 (Claude APIでKPI・変化点を抽出)
- EDINET APIによる有報・大量保有報告の取り込み
- 進捗率の前年同期比較を使った加速/減速アラート (`src/metrics.py` に
  `progress_rate_delta_vs_prior_year` を実装済みだが、パイプラインへの
  組み込みは未対応)

## 開発者向け: テスト実行

API非依存の指標計算・個別銘柄判定ロジックはユニットテストがある。

```powershell
pip install -r requirements-dev.txt
pytest tests/ -v
```
