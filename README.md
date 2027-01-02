# HTML formatting

The published HTML in this directory is generated. From the repository root,
install Node.js (22 LTS or newer) and the Python requirements, then install the
locked formatter dependency:

Windows PCでレポートを定期実行する場合は、[ローカル定期実行ガイド](LOCAL_SCHEDULED_RUN.md)
を参照してください。

```powershell
py -3 -m pip install -r requirements.txt
npm ci
npm run format:html
npm run check:html
```

On systems without the Windows Python launcher, use `python` instead of `py -3`.
`format:html` recursively formats every `.html` file under `docs`; `check:html`
does not write files and exits nonzero if any file needs formatting.
Neither command collects data or makes network requests.

## GitHub PagesのPRプレビュー

`.github/workflows/pages-preview.yml` は `main` の `docs` を本番サイトとして、
同一リポジトリ内で開いている各PRの `docs` を
`/pr-preview/<PR番号>/` に公開します。PRのコメントにプレビューURLを追加し、
PRを閉じるとそのプレビューを削除します。forkからのPRは公開しません。

ワークフロー追加後、最初の実行で `gh-pages` ブランチが作成されたら、
リポジトリの **Settings → Pages → Build and deployment** で
Sourceを **Deploy from a branch**、Branchを **`gh-pages` / `/(root)`** に変更してください。
既存の本番URLは維持されます。ワークフローを含むPR自体はマージ後に有効になり、
マージ時の同期で既に開いているPRのプレビューも作成されます。

## srcスクリプトの機能とオプション

以下のコマンドはリポジトリのルートで実行します。オプションの記載がない
スクリプトはコマンドライン引数を受け取りません。ネットワークを利用する
スクリプトは、生成ページに加えて `data` 内のファイルも更新する場合があります。

### CityHeaven・統合カレンダー

| コマンド | 機能・オプション |
| --- | --- |
| `py -3 src\cityheaven\cityheaven_month_schedule.py` | ChromiumでCityHeavenを開いて土日出勤情報を収集し、`docs\index.html` を生成します。`CITYHEAVEN_USER` と `CITYHEAVEN_PASS` が必要です。 |
| `py -3 src\cityheaven\exists_merge.py` | CityHeavenのプロフィール・出勤情報を収集し、`data\cityheaven_profiles.json` に保存します。上記のCityHeaven認証情報が必要です。 |
| `py -3 src\integrations\report_left_merge.py` | CityHeavenの出勤・プロフィール情報を取得し、保存済みの東海・オキニラブ・NS専門レポートと結合して `docs\calendar_report.html` を生成します。上記のCityHeaven認証情報が必要です。東海レポート履歴も更新し、オキニラブ・NS専門のURL突合結果を更新する場合があります。 |

統合カレンダーのCityHeavenブラウザー動作は、環境変数で変更できます。
`CITYHEAVEN_HEADLESS=0` でブラウザーを表示し、
`CITYHEAVEN_BLOCK_RESOURCES=0` で画像・フォント・動画の読み込みを許可します。
オキニラブの時間がかかる保守処理は既定でスキップされます。
`OKINILOVE_CHECK_UNAVAILABLE=1` で掲載終了確認、
`OKINILOVE_SEARCH_ENRICH=1` で不足しているCityHeavenプロフィールURLの検索補完を行います。

### NS専門レポート

| コマンド | 機能・オプション |
| --- | --- |
| `py -3 src\ns_senmon\collect_ns_senmon.py` | 新しいNS専門記事を収集し、`data\ns_senmon_reports.jsonl` に保存します。`NS_SENMON_USER` と `NS_SENMON_PASS` が必要です。`NS_SENMON_FULL=1` を設定すると、最新保存日以降に限らず全履歴を走査します。`NS_SENMON_MAX_PAGES` で一覧の最大ページ数を指定できます（既定値: 200）。 |
| `py -3 src\ns_senmon\ns_senmon_login.py` | NS専門のログイン認証情報を確認します。ログインに失敗するとエラーを表示します。 |
| `py -3 src\ns_senmon\match_cityheaven.py` | 手動マップ、既存レポート、店舗ページ検索を使って、保存済みNS専門記事とCityHeavenプロフィールを突合します。記事JSONLを更新し、未突合データを `data\ns_senmon_unmatched.json` に出力します。 |
| `py -3 src\ns_senmon\generate_ns_senmon_report.py` | 保存済みNS専門JSONLから `docs\ns_senmon_report.html` を生成し、取得可能なプロフィール画像を取得します。 |

NS専門の更新はローカルPCの定時実行（[LOCAL_SCHEDULED_RUN.md](LOCAL_SCHEDULED_RUN.md)）で行います。
通常差分収集、CityHeaven突合、オンラインHTML生成を順に実行します。

認証情報は、ユーザー環境変数 `NS_SENMON_USER`（ユーザー名またはメールアドレス）と
`NS_SENMON_PASS`（パスワード）に設定します。コード・データファイル・コマンド引数には記載しません。
未設定または空なら失敗します。
CityHeaven突合と画像URL取得は公開ページを利用するため、CityHeavenの認証情報やChromeは不要です。

3つの処理が成功し、変更がある場合だけ、追跡対象を `main` にpushします。無変更ならコミットしません。

| 更新対象 | 内容 |
| --- | --- |
| `data\ns_senmon_reports.jsonl` | 収集記事とCityHeaven突合結果 |
| `data\ns_senmon_unmatched.json` | 未突合・候補・掲載なしの情報 |
| `data\ns_senmon_shop_search_cache.json` | 次回実行で再利用する店舗検索結果 |
| `data\ns_senmon_profile_image_cache.json` | プロフィール画像URL・掲載状況・店舗種別のキャッシュ |
| `docs\ns_senmon_report.html` | 公開HTML |

画像は外部URLを参照し、画像ファイル自体は保存しません。画像取得の失敗はログに表示し、
既存のキャッシュを利用できる場合は利用してHTML生成を続けます。
手動マップ、店舗マップ、他レポートのデータ、統合カレンダーはコミットしません。
実行中に別の更新が `main` に入った場合は、最新の `main` へrebaseして通常pushを再試行します
（pushは最大3回）。内容の衝突、権限拒否、再試行上限到達は失敗として扱い、force pushは行いません。
実行結果・認証エラー・競合の詳細はActionsタブの対象実行ログで確認してください。
Secret登録後の最初の手動実行で、実サイトの認証とレポート更新を確認できます。

### 関東レポート

`https://m.fuzoku-kanto.net/` の記事を関東専用データとして収集します。
認証には東海と同じ `FUZOKU_TOKAI_PASSWORD` 環境変数を利用します。
パスワード・Cookieをソースやデータに保存しないでください。

| コマンド | 機能・オプション |
| --- | --- |
| `py -3 src\kanto_fuzoku\collect_fuzoku_kanto.py --preflight` | 本番JSONL・再開状態を書かず、全一覧ページの到達、重複除去後の記事URL数、上限75ページの適否、最終ページの記事取得・解析を確認します。記事URL数はお知らせを含み、レポート数は全本文解析後に確定します。上限超過・解析失敗・認証切れはエラーになります。 |
| `py -3 src\kanto_fuzoku\collect_fuzoku_kanto.py` | 差分収集し、`data\kanto_fuzoku_reports.jsonl` に1記事URLにつき1行保存します。空の初回データでは最大ページ数まで走査します。 |
| `py -3 src\kanto_fuzoku\generate_report_final.py` | `docs\kanto_final_report.html` を生成します。既定はオンラインの掲載確認・画像取得・未保存詳細の補完。`--offline` は保存済みデータのみを使用し、認証・通信を行いません。 |

**初回の全件収集前に `--preflight` の結果を確認してください。**
事前確認そのものは収集を開始しません。
収集対象は一覧の `2016/08/15/hello-world/` より前の記事です。
ユーザー指定により、Hello world! 本体と、それ以降の用語集等は収集せず、
その記事に到達したページで走査を終了します。事前確認は全一覧ページを読み、
全記事数・対象記事数・除外記事数を区別して報告します。
公開HTMLには掲載終了が確定した人物を除く全ての年齢の人物・記事を含みます。
ページの「年齢上限」で表示対象を選択でき、「年齢不明を含む」は初期状態で有効です。
初期表示では年齢不明を含めて表示し、保存済みJSONLは変更しません。
掲載状況不明の人物は保持します。
プロフィールURLを人物キーに使い、`?id=`・`?uid=` 等の識別クエリを保持します。
リピートする・しない両方の記事を保存し、同じ人物の複数レビューをまとめて表示します。
運営告知・移籍案内など、レビュー本文のない記事はJSONLに保存せず、再開状態に記録します。

収集オプションは東海と同じ意味で `--backfill --resume`、`--fill-details`、
`--recheck-profiles`（認証不要）、`--status`、`--limit`、`--overlap-days` を使用できます。
最大一覧ページ数は `--max-pages N`、または `FUZOKU_KANTO_MAX_PAGES`（既定75）で指定します。
差分の重複確認期間は既定3日、10記事ごとに途中保存します。
`--fill-groups` はサイトのカテゴリ一覧（吉原ソープ高級店・大衆店、川崎ソープ、デリヘル等）を辿り、
各記事に価格帯・エリア（`shop_group`）を付与します。ログインが必要で、付与済みの値は上書きしません。
通常は付与済みのページに達した時点で各カテゴリの走査を止め、初回は `--all-pages` で全ページを走査します。
レポートの「価格帯・エリア」フィルタは、この値が付与された記事のあるカテゴリだけを選択肢に表示します。
再開状態はGit管理外の `data\kanto_fuzoku_collect_state.json` に保存します。
取得失敗が残る場合はエラーで終了し、保存済みデータを保持します。
HTMLの `--offline --refresh-prices` は人物・記事を保持して料金だけを更新します。

関東専用HTMLは公開indexから参照します。横断カレンダー・予約困難一覧への統合と、
関東用workflow・定期実行は追加していません。

単体テスト: `py -3 -m unittest discover -s tests -p test_kanto_collection.py`
ブラウザテスト: `py -3 -m unittest discover -s tests -p test_kanto_browser.py`
（PlaywrightのChromium・WebKitが必要。公開HTMLとindexのリンクも確認します。）

### 東海レポート

| コマンド | 機能・オプション |
| --- | --- |
| `py -3 src\tokai_fuzoku\collect_fuzoku_tokai.py` | 新しい記事を差分収集し、`data\tokai_fuzoku_reports.jsonl` に保存します。最新保存記事から `--overlap-days N` 日さかのぼって確認します（既定値: 3）。`FUZOKU_TOKAI_PASSWORD` が必要です。 |
| `py -3 src\tokai_fuzoku\generate_report_final.py` | `docs\tokai_final_report.html` を生成します。既定ではログインし、プロフィール掲載状況を再確認し、不足しているレポート詳細とプロフィール画像を取得します。O-ren Groupの個人ページURLが個人プロフィールではなく一覧などを返し、対象者の名前を確認できない場合は掲載終了として除外します。`--offline` を指定すると、保存済みの詳細・掲載状況のみを使い、ログインやネットワーク通信を行いません。オンライン実行には `FUZOKU_TOKAI_PASSWORD` が必要です。 |

収集スクリプトでは、次のモードは同時に指定できません。

| オプション | 機能 |
| --- | --- |
| `--backfill` | 過去の一覧ページを走査し、未保存の記事を取り込みます。中断した補完を再開するには `--resume` を併用します。 |
| `--fill-details` | 保存済み記事のうち未保存の点数・コメント・時間・費用を補完します。 |
| `--recheck-profiles` | ログインせず、保存済みのプロフィール掲載状況を人物単位で再確認します。既定では、前回掲載終了と判定された人物が対象です。 |

その他の収集オプション: `--recheck-profiles` と併用する `--status published`、
`--status unavailable`、`--status unknown` は複数指定でき、再確認する保存状態を選べます。
`--max-pages N` は一覧の最大ページ数です（既定値: `FUZOKU_TOKAI_MAX_PAGES`
または75）。`--limit N` は処理する記事数の上限です（`--recheck-profiles` の場合は人物数）。
`--resume` は `--backfill` と併用してください。

東海の更新はローカルPCの定時実行（[LOCAL_SCHEDULED_RUN.md](LOCAL_SCHEDULED_RUN.md)）で行います。
通常差分収集とオンラインHTML生成を順に実行します。
日曜日だけ、掲載終了と判定済みの人物を `collect_fuzoku_tokai.py --recheck-profiles` で再判定します
（ログイン不要。掲載が復活した人物は掲載中に戻ります）。

東海サイトのパスワードは、ユーザー環境変数 `FUZOKU_TOKAI_PASSWORD` に設定します。
コード・データファイル・コマンド引数には記載しません。未設定または空なら失敗します。
パスワードが月ごとに変わる場合は、LINEボットに `パスワード 新しいパスワード` と送ると、
次回の定時実行で環境変数を更新します（`cloudflare/line-password-worker/README.md`）。

収集とHTML生成の両方が成功し、変更がある場合だけ、
追跡対象の `data\tokai_fuzoku_reports.jsonl` と `docs\tokai_final_report.html` を
`main` にpushします。無変更ならコミットしません。
収集の再開状態ファイルや他レポートのデータはコミットしません。

実行中に別の更新が `main` に入った場合は、最新の `main` へrebaseして通常pushを再試行します
（pushは最大3回）。内容の衝突、権限拒否、再試行上限到達は失敗として扱い、force pushは行いません。
実行結果・認証エラー・競合の詳細はActionsタブの対象実行ログで確認してください。
Secret登録後の最初の手動実行で、実サイトの認証とレポート更新を確認できます。

### オキニラブレポート

| コマンド | 機能・オプション |
| --- | --- |
| `py -3 src\okinilove\scrape_okinilove.py` | オキニラブの記事・口コミデータを更新し、`docs\okinilove_remove_unknown.html` を再生成します。 |
| `py -3 src\okinilove\scrape_okinilove.py --diagnose-shop-index` | カテゴリ70〜72の先頭ページのHTTP応答・転送先・サイズ・店舗履歴一致数を診断します。データは変更せず、取得失敗時は異常終了します。 |
| `py -3 src\okinilove\scrape_okinilove.py --recover-numbered-profile-article URL` | 指定したオキニラブ記事から、番号付きの `www` プロフィールURLを探して取り込みます。 |
| `py -3 src\okinilove\maintain_okinilove.py --check-unavailable` | 保存済みプロフィールのHTTP 404/410を確認し、掲載終了プロフィールを削除します。保存済みCityHeaven出勤カレンダーに掲載中のプロフィールは対象外です。 |
| `py -3 src\okinilove\maintain_okinilove.py --enrich` | 店舗ページを検索して、不足しているCityHeavenプロフィールURLを補完します。 |
| `py -3 src\okinilove\render_people_summary.py` | 既存ページから人物別オキニラブHTMLと口コミ本文JSONを再生成します。不足しているプロフィール画像や業種情報を取得する場合があります。 |

オキニラブの更新はローカルPCの定時実行（[LOCAL_SCHEDULED_RUN.md](LOCAL_SCHEDULED_RUN.md)）で行います。
毎回の更新で、404/410 の掲載終了プロフィールを人物一覧HTMLとレビューJSONLから外しますが、
外す前に一覧行とレビューを `data\okinilove_unavailable_archive.json` へ退避します（誤判定でも元に戻せます）。
店舗索引のHTTPエラー、想定外の転送・HTML、店舗0件は失敗として扱います。
途中のカテゴリやページで失敗した場合も既存索引を保持し、不完全な索引で上書きしません。
失敗時の応答情報と本文先頭（最大300文字）はログに表示されます。
実行結果やエラーの詳細は、ローカルのログ（`%LOCALAPPDATA%\HeavenScheduledReports\logs`）を確認してください。

オキニラブのスタイル語句「デブ」はネガティブ分類、「超SP」「SP（スペシャルサービス）」「SP」
「二度ヌキ以上」「即プレイ」はポジティブ分類とし、含有率・おすすめ順・本文の語句表示に反映します。
他の語句分類や人物ページの補正の重みは変更しません。週間カレンダーのオキニラブ横断スコアにも、
人物ページと共有するネガポジ判定とおすすめ順を反映します。

人物ページの既定の並び順「総合おすすめ順」は、オキニラブのみのおすすめ順を0〜100の相対位置にした値と、
NS専門・東海風俗の相対スコア（週間カレンダーの共有ランキングと同じ値）の平均で並べます。
掲載人物はオキニラブのままの片側結合で、他サイトの評価は記事またはプロフィールURLから
CityHeavenプロフィールが1つに定まる人だけに結合します。結合できない人はオキニラブの相対位置だけで比べます。
結合できた人は、行を開くとNS専門・東海風俗のレポート（日付・総合点・各項目・記事リンク）も参考表示します。
これらはオキニラブの評価数・ポジネガ集計には含めません。
従来の順位は「オキニラブのみのおすすめ順」で選べます。

保守オプションは併用できます。`--time-budget N` は検索補完に使う時間の上限を秒数で指定します（既定値: 20）。`--enrich` に適用されます。`--check-unavailable` または `--enrich` のいずれかを指定してください。

### 掲載コースの60分換算目安フィルタ

共通メニューでは、地域→価格帯→店舗の順に展開し、店舗を選ぶと表示中のレポートを絞り込めます。
地域はCityHeavenプロフィールURLの都道府県から判定し、判定できない場合は「地域不明」です。
価格帯は既存の料金フィルターと同じ累積上限額で、1万円以下、1.2万円以下、1.5万円以下、
2万円以下、2.5万円以下、3万円以下、3万円超、料金不明から選びます。同じ店舗は、条件を満たす複数の上限額に表示されます。
地域と価格帯の展開中は絞り込みを変更せず、店舗を選んだ時に適用します。
一覧ページの土日出勤カレンダーには料金情報がないため、すべて料金不明として扱います。
各レポートの既存フィルタともANDで適用します。

週間カレンダー、NS専門・オキニラブ・東海の人物一覧、統合カレンダー、予約困難一覧は
共通の `data\cityheaven_shop_prices.json` を読みます。独立した時間付きの掲載コースから
90分に最も近い時間（同距離は長い方）を選んで60分相当に換算します。
通常・VIP・A/B/C・サービス内容限定・初回・会員・時間帯などの名称や条件では除外しません。
通常基本料金の保証ではなく、選んだコースの**利用条件つきの参考値**です。
価格帯を単一選択します。既定は「すべて」で、1万円未満、1万〜1.5万円未満、
1.5万〜2万円未満、2万〜2.5万円未満、2.5万〜3万円未満、3万円以上、料金不明を選べます。
各帯は下端を含み、上端を含みません（例: 15,000円は1.5万〜2万円未満）。
「料金不明」は未取得・判別不可・取得失敗等を含み、既知の価格帯には混ぜません。
既存の年齢・日付・店舗条件とANDで併用し、母集団・評価・横断順位・S/A・予定取得対象は変更しません。
NSの既存「高級」表記とは別軸で、選択帯に高級・格安等の価値判断は付けません。本文AI解析は導入しません。

人物欄の「料金の根拠・別途費用」から、採用コースと金額、税込・税別・不明、
指名・出張費等、出典URL、確認日時を確認できます。60分換算は実際の60分商品や
確定支払総額ではなく、別途料金を最安値にまとめたり黙って足したりしません。
未取得／候補あり・判定保留／候補未抽出・判定保留／取得失敗／制限／転送を区別して表示します。
「料金不明」の選択は、これら数値分類できない状態すべてが対象です。
判定根拠には表ごとの除外・保留理由を表示します。候補未抽出は料金不存在を意味しません。
見出しの店舗別リストではなく、時間/単一掲載金額の対応と表・行・注記の役割から判定します。
コース名・元ラベル・金額原文・会員/時間帯/指名制限等の利用条件を保持します。
採用時間に独立した複数の掲載金額があれば、安く見積もりすぎない目安として**高い方**を採用します。
1セル内の基本/入場/合計等を最高値にする規則ではありません。
採用時間の全比較コースの名称・金額と条件を根拠欄に併記し、採用金額と比較対象を区別します。
延長・追加料金のみの行、入浴/入泉料のみの部分料金、範囲/内訳/通常と割引の複数金額、
時間対応不能、ポイントの支払い条件不明は推測で単価化しません。
税条件が混在し採用金額との対応を復元できない場合も保留します。
旧キャッシュで表境界を復元できない見出しなし表や重複行も保留します。
料金セルの `+出張費` は別途金額未確認として保持し、掲載金額に加算せず0円とも扱いません。

2026-10-25の新仕様再解析では、保存283店・2,140候補を通信なしで処理しました。
旧仕様の判定済み61／保留182／転送40から、**目安あり126／保留117／転送40**です。
比較対象の拡大により旧料金や採用コースも変わります。旧料金との一致を優先する仕様ではありません。
旧61店は41店が同一、11店が採用コースまたは金額変更、9店が未解決の内訳・矢印併記等で保留です。
旧保留から74店に目安が付きました。採用時間に別々の掲載金額があるだけでは保留しません。
`c_pari` はCコース80分26,000円とVIP100分35,000円が90分から等距離なので、
長いVIP100分を採用し**21,000円/60分**。入場料2,000円・指名料0〜3,000円は別記です。
愛らぶ名古屋本店は限定90分の別金額も比較したうえで、高い方の90分27,000円を採用します。

以前の残件調査では以下の代表5店を各1回だけ確認しました（今回の再解析では追加HTTPなし）。
Cookieや認証による回避・転送先の追跡は行っていません。以下は取得時の証拠であり、旧仕様の採否とは区別します。

| 店舗URLの末尾 | 応答・保存証拠の確認結果 |
|---|---|
| `deidos-okazaki` | 200。旧記録は候補なし、HTMLから32候補を保存。会員料金併記・総額/通常の複数体系 |
| `kikoushi` | 200。旧記録は候補なし、HTMLから6候補を保存。英語単位と複数の名前付き体系・会員料金 |
| `manekin-meieki` | 200。旧記録は候補なし、HTMLから19候補を保存。コース名付き時間と税抜/税込の2金額 |
| `newreijo` | 200。入泉料のみで別途サービス料金が未確定。独立した掲載コース料金としない |
| `celeb_himitu-n` | 302。年齢確認 `http://img.cityheaven.net/cs/nenrei/` への転送を記録するだけで停止。店舗URLは変更しない |

再取得した5店は元の取得記録を `previous_evidence` に保持しています。
残る保留117店は候補あり74／候補未抽出43店です。後者は元DOMが保存されておらず、
料金なし・画像のみとは断定できません。他の転送39店は保存Locationがなく転送先未確認のままです。
現在の理由別件数は以下のとおりです（複数理由の店舗は重複計上）。

| 未解決の理由 | 店舗数 |
|---|---:|
| 候補未抽出・原DOM不足 | 43 |
| 転送先未確認 | 39 |
| 時間・単一金額の表記未対応 | 32 |
| 入浴・入泉料のみ・掲載コース不足 | 21 |
| 複数金額・内訳・税込併記 | 36 |
| 範囲・下限料金 | 7 |
| ポイントと金額の関係不明 | 3 |
| 年齢確認への転送 | 1 |

目安が出る店舗だけの分布は未解決店舗や地域全体の代表性はありません。

```powershell
# 指定店舗のみ。既存結果は保持。更新する場合だけ --refresh を追加
py -3 src\shop_prices.py --shop-url "https://www.cityheaven.net/aichi/A2301/A230103/airabugakuen/"
# 保存HTMLから1店舗を取り込む（canonical一致を確認、通信なし）
py -3 src\shop_prices.py --shop-url "https://www.cityheaven.net/aichi/A2301/A230103/airabugakuen/" --html-file "C:\path\system.html" --refresh
# 利用者が明示的に全店取得を始める場合のみ。まず上限を付ける
py -3 src\shop_prices.py --all --limit 5
py -3 src\shop_prices.py --all
py -3 src\shop_prices.py --summary
# 保存候補付きunknownを指定店舗だけ再解析。入力JSONは変更せず、通信もしない
py -3 src\shop_prices.py --reprocess-cache "C:\path\cityheaven_shop_prices.json" --shop-url "https://www.cityheaven.net/aichi/A2301/A230101/alamode/" --refresh
# 現在の保存候補全体を再判定（okも監査、通信なし）
py -3 src\shop_prices.py --reprocess-all
# 別の保存JSONを読み取り統合し再判定。元ファイルは変更しない
py -3 src\shop_prices.py --reprocess-all --reprocess-cache "C:\path\cityheaven_shop_prices.json"
# 保存データだけで各画面を再生成（料金の通信・キャッシュ更新はしない）
py -3 src\generate_weekly_schedule_report.py --offline
# 過去の保存期間を保持して再生成。指定日が保存されていなければエラー
py -3 src\generate_weekly_schedule_report.py --offline --window-start 2026-10-19
py -3 src\ns_senmon\generate_ns_senmon_report.py --offline
py -3 src\okinilove\render_people_summary.py --offline
py -3 src\tokai_fuzoku\generate_report_final.py --offline --refresh-prices
py -3 src\integrations\report_left_merge.py --offline
py -3 src\generate_booking_difficulty_report.py --refresh-prices
```

料金取得は店舗URL単位で重複排除し、逐次実行します。保存済み失敗も自動で全失効せず、
再確認は対象店舗を指定して `--refresh` を使います。全件取得はHTML生成から起動しません。
保存候補の再解析は元の取得日時・税状態を保持し、再解析日時を別に表示します。
元ページの再確認ではありません。判定保留・転送等が残れば終了コード1で件数を報告します。
全保存再判定は収集完了後に実行してください。入力と出力の変更を保存直前に検査し、
別プロセスの更新があれば上書きせず中止します。取り込みは新しい取得証拠を優先し、
異なる旧証拠・出所のハッシュも保持します。同一日時の矛盾は選択せず保留します。
複数金額や限定割引の不確かな体系は推測せず不明のままです。
取り込みHTMLは変更せず、リポジトリには料金の最小データと小さなDOMテストfixtureだけを置きます。
統合カレンダーの `--offline` は既存HTMLの予定・画像・記事を維持して料金とフィルタだけを更新します。
東海のオフライン生成も既存HTMLの画像を再利用します。
東海の `--offline --refresh-prices` は、過去のオンライン掲載確認による除外も含めて
公開済みHTMLの人物・記事を保持します。通常の `--offline` によるJSONLからの全再生成とは区別します。
予約困難一覧の `--refresh-prices` も同様に既存の人物・根拠を保持します。

### その他のオフライン生成コマンド

| コマンド | 機能 |
| --- | --- |
| `py -3 src\generate_booking_difficulty_report.py` | 保存済みのNS専門・オキニラブ・東海レポートから `docs\reservation_difficulty.html` を生成します。オンラインデータの収集は行いません。 |
| `py -3 src\generate_weekly_schedule_report.py --offline` | 3レポート全体の横断順位と、保存済みの本日から7日間の予定から `docs\weekly_schedule_okinilove.html` を生成します。画像も含めネットワーク通信しません。 |

### 3レポート横断の7日間出勤カレンダー

```powershell
py -3 src\generate_weekly_schedule_report.py
py -3 src\generate_weekly_schedule_report.py --offline
py -3 src\generate_weekly_schedule_report.py --collect
py -3 src\generate_weekly_schedule_report.py --collect --include-a
# 東海風俗・NS専門のみを順位・表示に使い、保存済み予定から生成
py -3 src\generate_weekly_schedule_report.py --offline --display-sources 東海風俗 NS専門
```

`--display-sources` は評価元を指定し、対象レポートだけで人物の統合・順位・評価・表示を
作り直します。省略時は従来どおり3レポート全体です。指定しない評価元の人物、評価、
レビュー、人物URLの補完情報は使いません（下記の東海・NS専門ページの参考表示を除く）。
`--collect` と併用した場合、予定・画像の
取得対象も表示対象の中から選ばれます。`--collect-sources` は取得対象だけの絞り込みで、
`--display-sources` と併用する場合はその範囲内で指定してください。
`--collect-high-rated` は表示対象のうち東海・NSの高評価者を予定取得対象にします。
`--collect-limit` は `--collect-sources` のみで有効です。
`--output FILE` は `docs` 配下の出力HTML名（既定 `weekly_schedule_okinilove.html`）です。分割アセットは
`<名前>_assets` に出力し、他ページのアセットは削除しません。東海・NS専門だけのページは
`--display-sources 東海風俗 NS専門 --output weekly_schedule_tokai_ns.html` で作成します。
このページには、同一CityHeavenプロフィールまたは対応が一意な既知の人物URLで照合できた
オキニラブ記事も参考表示します。名前だけでは照合せず、母集団・順位・評価件数には含めません。
`--output` を省略した場合は `docs\weekly_schedule_okinilove.html` を上書きします。

`--okini-young` はオキニラブの保存レポート年齢30歳未満・平均★4.0以上の人だけを掲載します（定時実行の
`weekly_schedule_okinilove.html` はこの指定です）。オキニラブ内の順位（直近重視・少数補正・減点あり）を
対象者内で0〜100にし、オキニラブ記事が3レポート横断の1人だけに対応する人は、NS専門・東海風俗の相対スコアと
等重み平均して順位付けします。結び付いた人は評価内訳とレビューにNS専門・東海風俗も表示します。
掲載対象の選定は変わりません。

両方の週間ページで、名前・店舗名・プロフィールURLを検索できます。空白区切りで入力した
すべての語を含む人物が対象で、語順は問いません。出勤など他の絞り込み条件も適用します。
スマホでも検索・表示条件・日付指定・表示件数を確認でき、料金などの詳細条件だけが折りたたまれます。
日付を選ぶとその日の予定に切り替わり、「クリア」で検索語だけを消せます。

通常生成は保存済み予定を保持し、不足画像だけを自動取得します。
`--offline` は画像も取得せず保存データだけで生成します。
`--collect` はSの予定を取得し、`--collect --include-a` はSに続いてAの予定も取得します。
取得にはPlaywright Chromium（未導入なら `py -3 -m playwright install chromium`）が必要です。
公開プロフィールの月間予定を読みます。ログイン・年齢確認・アクセス制限などで
予定が読めない場合は取得エラーとして表示し、認証や制限を回避しません。
`CITYHEAVEN_HEADLESS=0`、`CITYHEAVEN_BLOCK_RESOURCES=0` は既存収集と同様に使用できます。
1人ずつ取得し、対象者のエラーは保存・表示して残りを処理します。
対象者の取得エラーが1件以上あれば、HTMLとJSONを保存したうえで終了コード1を返します。
ブラウザー起動失敗など実行基盤のエラーは例外で停止します。

既定の母集団は掲載終了扱いを既存ルールで除外した3レポートの全評価人物です。
予約困難・人気の文言、年齢、3件未満では除外しません。NS専門・東海の総合満足度と
オキニラブの星をDBごとに順位化し、評価のある元のみを等重み平均します。NS専門・東海は
平均評価の同点平均順位パーセンタイルを評価件数1件分の50点へ縮小します。
オキニラブは人物ページのおすすめ順（全体平均1件分で補正した平均星、星同点なら
判定可能レビューがある人を先にし、補正ネガ率・補正ポジ率・判定可能レビュー数）を使った
同順位平均パーセンタイルとし、二重補正を避けるため
追加の50点への縮小は行いません。欠けた元は0点にしません。
無評価は順位対象外。1評価元は「暫定」とし、排除しません。
評価元数と、各元で同一人物・記事URLを重複除去した評価件数を表示します。
記事URLのHTTP/HTTPS違いは同一、口コミフラグメント違いは別件です。

正規化したCityHeavenプロフィールURL（`girlid-N`まで、クエリ・フラグメント除去、
www有無を統一）で同一人物を統合します。選択したレポートでCityHeaven URLが欠ける記事は、
同じ夜遊び個人URL（`/tokai/業種/shop/店舗ID/girl/人物ID/` または `/mb/st_item.cfm?ii=人物ID`）から一意のCityHeaven URLが
掲載終了除外後の保存済み他記事に確認できる場合のみ、相対スコア集計前に補完します。
広告クエリは無視しますが、複数のCityHeaven URLへの対応や店舗一覧URLは補完しません。
それ以外の外部サイトURL・URLなしは原則記事単位で残し、
未確認の外部サイトのURL構造を個人ページと推測しません。
同姓同名や移籍を推測で統合しません。未突合者も順位の分母に含め、取得対象の繰り上げはしません。
区分は人数切り上げの上位10%がS、その次から上位25%がA。
丸め前スコアの同点は競技順位（1, 1, 3）とし、境界同点は全員上位区分へ入れます。
このため割合を超える場合があり、少人数ではAが存在しない場合があります。

期間は実行時の日本時間を基準に**本日から7日間（本日〜6日後）**です。
平日を含む7日間をISO日付で保存し、年末年始も対象週の日付と照合します。
ページにない日は「未公開」、空欄も「未公開」、明示された「休み」は休み、
「未定」は未定、不明な文言は原文付きの「要確認」として扱います。
HTTPエラー・別ページ転送・DOM変更は「取得エラー」であり、休みとは扱いません。
ただし、CityHeavenの店舗スラッグとgirlidが両方同じプロフィールへの
都道府県・エリアコード変更による転送は同一人物として取得を続行します。
別店舗・別girlid・他ホスト・ログイン・年齢確認・店舗トップ等への転送は許可しません。
同じ判定を共有プロフィール画像取得と東海風俗の掲載判定にも適用します。
月間予定が対象週の一部しか公開していなくても推測や別日の転用はしません。
翌月への追加ナビゲーションは行わないため、対象日がページにない場合は未公開のままです。

取得結果は `data\cityheaven_weekly_schedules.json` に期間開始日・プロフィールURL別に
取得日時、7日間の状態と原文、エラーを保存します。再実行は同じ対象者の結果を更新し、
今回取得しなかったAや過去期間は保持します。形式v2の `windows[開始日][プロフィールURL]` を使用します。
取得で確認した移転先は予定・画像の取得結果の `resolved_profile_url` に追加保存し、
週間レポートのプロフィールリンクに使用します。元記事のURLや既存キャッシュのキーは
書き換えません。移転先フィールドのない旧データは従来どおり元URLを使用します。
画像エラーの再試行間隔は変更しません（通常は7日後に再試行）。
旧v1の `weeks` は読み込み時に同じ開始日・7日分のまま移行し、収集時にv2で保存します。
オフライン読み込みでは元ファイルを書き換えません。開始日が一致する保存期間だけを利用し、
前日開始の期間や旧翌週データを本日へずらしたり、欠けた日を補完したりしません。
オフライン生成では対象期間だけを表示し、
取得日時を併記します（自動的な鮮度保証はしません）。
データがなければ「未取得」、URLがなければ「CityHeaven URL未突合」です。
一覧と予約困難ページから移動でき、既存の土日カレンダーは変更しません。

外観は `calendar_report.html` に合わせ、PCでは人物欄＋日別列、
スマホ・タブレットでは人物カード＋横スクロール日別ボックスを表示します。
固定ツールバーのセレクタは「予定ありのみ（7日間）」が既定です。
「本日出勤」は閲覧時のJST本日、「土日出勤」は保存期間内の土日のいずれかに
明示的な出勤予定がある人物に絞り、対応する日付列・カードだけを表示します。
未取得・未公開・未定・休み・要確認・取得エラーは出勤ありに含めません。
「全表示」でこれらの状態も確認できます。表示0名では空状態と確認方法を案内します。
本日が保存期間外なら再生成・再取得を案内し、保存初日を本日と偽って表示しません。
表示フィルタは取得対象・ランキング母集団・スコア・順位・S/A区分を変更しません。
JavaScript無効時も生成時の予定ありのみを表示します（セレクタ操作はJavaScriptが必要）。

「日付指定」は対象7日間の指定日に出勤予定がある人物を表示します。
日付セレクタを操作すると出勤条件も「日付指定」に切り替わり、本日・土日条件は残りません。
年齢は予約困難ページと同じ「絞り込みなし（既定）／30歳未満／30歳以上／不明」で併用できます。
NS専門の保存済み推定年齢、東海の推定年齢、オキニラブの保存年齢を使用し、
**現在の年齢とは断定しません**。複数年齢がある人物は該当するどちらの区分にも一致します。
年齢欠損・不正値は不明であり0歳とはしません。

ヘブンCUPは公開プロフィールのサイズ欄から取得したカップを、予定取得時に同じ応答から
保存します。CUPフィルタは「C以下」「D〜G」「H以上」（いずれも境界を含む）または
不明を指定でき、他の条件と併用できます。未取得・非公開・判別不能は不明で、
3区分には含めません。過去に取得した最新のプロフィール値を利用し、
取得日時点の情報であるため現在のプロフィールと異なる場合があります。旧キャッシュには
CUPがないため、次回の予定取得までは不明になります。

人物欄には横断相対スコアとは別に、各元の**元評価平均・件数**を表示します
（NS専門・東海は `/100点`、オキニラブは `★平均/5`）。
写真は160×180pxの予約枠内に縦横比を維持して表示し、人物名・店舗を一群にまとめます。
横断順位と横断相対スコアはラベル付きで分離し、区分・暫定は独立バッジ、
評価元サイト数・評価件数は別項目として表示します。PCの人物列は280px以上を確保します。
`calendar_report` と同様、人物欄のレポート元別「レビュー（元名・件数）」ボタンで、
人物行の直下に全日付列をまたぐ本文行を開閉します。PCはテーブル内の全幅行、
モバイルは人物カード直下の全幅ブロックです。クリック・Enter・Spaceで操作でき、
`aria-controls` と `aria-expanded` で開閉状態を示します。
開いた元の全記事の日付・元評価・出典リンク・保存済み本文をまとめて表示し、
記事ごとの追加クリックは不要です。
東海風俗の本文は `calendar_report` と同じ項目順（プレイ時間・顔・スタイル・カップ・パネル差・
プレイ・総合・リピート）で、値と対応するコメントを日本語ラベルのリストにまとめます。
項目定義は東海共通レンダラと共有し、コメントだけ保存されている場合も省略しません。
別のレビューボタンを開くと前の本文行を閉じ、
フィルタを変更したときも閉じます。定期的な表示更新だけでは開いている本文を閉じません。
本文欠損は明示し、新たに外部から本文を取得しません。
HTMLはエスケープして表示します。週間ページのアコーディオン・本文ボタンは共通の自動上端スクロールを
使用せず、標準の開閉・スクロールアンカリングを維持します。他のページの操作は変更しません。
別本文を閉じたことでクリック位置より上の高さが変化した場合も、操作したボタンの画面内位置を維持します。

週間ページは**1ページ50人**の一覧です。名前・店舗・プロフィールURL検索、料金帯、年齢、
予定・日付の条件は、表示中の50人ではなく**全人物**にAND適用します。該当者を元の順位順で
ページ分けし、件数と母集団を併記します。「条件をリセット」は予定あり・他条件なしへ戻します。
ページ移動・条件変更は開いた本文を閉じます。

初期HTMLには軽い全員分の検索索引と予定ありの先頭50人のみを含め、本文は含めません。
`docs\weekly_schedule_okinilove_assets\` の一覧JSON（順位順50人単位）を必要ページだけ読み、
本文JSON（人物単位・元別本文入り）はレビューを押したときだけ読みます。取得成功後は
そのページ内で再利用し、失敗時は理由と再試行ボタンを表示します。本文取得中に別人物やページへ
切り替えても古い応答を差し込みません。生成時に全本文を保存するためサイトへの追加アクセスは不要です。
`--offline --window-start 2026-10-19` のような既存生成コマンドでHTMLとアセットを同時に更新し、
**両方を公開・commit**してください。ファイル名は内容ハッシュで、古い生成アセットのみ更新時に整理します。
他5画面の生成方式は変更しません。

**閲覧はGitHub PagesまたはHTTP配信が基本です。** リポジトリで
`py -3 -m http.server 8000 --bind 127.0.0.1 --directory docs` を実行し、
`http://127.0.0.1:8000/weekly_schedule_okinilove.html` を開けます。
`file://` 直開きでは別JSONのfetchが制限されるため警告を表示し、初期一覧の範囲は閲覧できますが、
全件のページ移動や本文取得にはHTTP配信が必要です。JavaScript無効時も初期50人のみです。

画像は既存NSプロフィール画像キャッシュ、統合カレンダー、週間予定内の画像を優先再利用し、
オフライン生成だけでも既存画像を表示できます。今後の `--collect` は同じプロフィール応答から
画像URLと状態も取得・予定内に保存します。旧キャッシュに画像キーがなくても表示できます。
通常生成時に不足画像を自動取得します（保存済み予定は変更しません）:

```powershell
py -3 src\generate_weekly_schedule_report.py
# 通信せず生成したい場合
py -3 src\generate_weekly_schedule_report.py --offline
```

対象はCityHeaven URLのあるSと、対象期間の保存済み予定がある掲載者です。
未取得のAも対象にする場合は `--include-a` を追加します。
画像がある人は再取得せず、不足者全員を既存プロフィール画像取得ヘルパーへ渡し、
`data\cityheaven_weekly_images.json` に保存します。全4,639人へのアクセスは行いません。
小さな既定件数制限はありません。任意で `--image-limit N` を指定できますが、
制限・時間切れで未処理の不足者が残る場合は件数を報告し終了コード1を返します。
旧 `--collect-images` も互換オプションとして使用できます。
取得処理の時間上限は既存ヘルパーの120秒です。
画像URL未検出・エラーの再試行待ちは既存規則の7日、404/410は再取得しません。
実行結果には対象／再利用／今回補完／残り（失敗・掲載なし・URL未検出・未処理）を表示します。
失敗・掲載なし・未処理があればHTMLを保存したうえで終了コード1を返します。
画像URL未検出（画像が存在しないという断定ではありません）／未取得／取得失敗／
表示時の読込失敗を明示します。画像URLを保存し、画像本体は表示時に読み込みます。
画像・代替表示は160×180pxを予約し、読込時に後続の位置が移動しないようにしています。
不足画像はHTTPでプロフィールHTMLを読み、OG/Twitter画像とimg要素の
`src`・`data-src`・`data-original`・`data-lazy-src`・`data-echo`・srcset属性を候補にします。
アイコン等を除外し、人物画像パス・画像種別・氏名一致のスコアで選びます。
`--collect` 時はブラウザーで読んだプロフィールDOMに同じ抽出処理を使います。
この抽出はNS専門・オキニラブにも共有され、東海風俗の独自抽出も `data-echo` に対応します。
HTTP取得で認証・年齢確認等の別ページに転送された場合は画像未検出ではなく取得失敗とします。
2026-10-18に保存済み `no_image` の6プロフィールを限定再確認し、5名を画像URL取得済みに更新しました。
残る1名は年齢確認ページへの転送であり、制限を回避せず取得失敗として保存しています。
404/410や他のキャッシュは一括失効させていません。

上記に記載していない `src` 内のファイルは、共通ヘルパー、レンダラー、
データアクセス用モジュールです。単独で実行するのではなく、各エントリーポイントから読み込まれます。

## Generated output

`src/html_format.py` calls the same `scripts/format-html.cjs` formatter used by
the npm commands. All current HTML writers use `write_html(path, source)`:

| Output | Generator / writer |
| --- | --- |
| `index.html` | `src/cityheaven/cityheaven_month_schedule.py` |
| `calendar_report.html` | `src/integrations/report_left_merge.py` |
| `ns_senmon_report.html` | `src/ns_senmon/generate_ns_senmon_report.py` |
| `tokai_final_report.html` | `src/tokai_fuzoku/generate_report_final.py` |
| `okinilove_remove_unknown.html` | `src/okinilove/render_people_summary.py`, including intermediate updates in `src/okinilove/scrape_okinilove.py` |
| `reservation_difficulty.html` | `src/generate_booking_difficulty_report.py` |
| `weekly_schedule_okinilove.html` | `src/generate_weekly_schedule_report.py` |

Calendar review buttons retain the collapsed-by-default behavior. Open rows use
CSS to switch between cards (up to 1100 CSS pixels, or coarse-pointer touch
devices) and desktop table rows, including after rotation/resizing. Tablet
reviews no longer inherit a seven-day table's oversized minimum width.
Each review spans every schedule column. Long review text wraps
at all widths. Buttons expose `aria-controls` / `aria-expanded`, including when the
shared script fails to load. Offline Chromium/WebKit touch and desktop checks are
in `tests/test_calendar_browser.py` (390, 820, 1024, 1366, and 1440 CSS-pixel viewports).
These are emulations, not physical iPhone/iPad tests.

`reservation_difficulty.html` is generated offline from the NS専門,
オキニラブ, and 東海風俗 JSONL reports. It lists candidates whose saved report
text describes booking difficulty, being sold out (`完売`), or popularity
(`人気`). These are separate, nonexclusive categories with a classification
filter; the default shows booking-difficulty and sold-out candidates in the
ordinary-candidate group, excluding people supported only by uncertain evidence.
Popularity candidates include people described as popular but easy to book.
Negated popularity/sellout statements and future predictions are excluded.
Substring matches in `恋人気分` (feeling like lovers) and `不人気`
(unpopular) are not counted as popularity evidence or highlighted.
Inflected negations (`予約が埋まっていない`, `完売もなく`,
`人気嬢ではない`), explicit predictions, shop-only popularity (`人気店`),
and clear fallback choices referring to another person are excluded.
Checks use individual fields and sentence-local context rather than suppressing
an entire review because a different sentence contains a negation.
Ambiguous comparisons, subject references, equipment-description fields, and
speculation carry visible review reasons. The confirmation filter separates
ordinary candidates, all candidates, and review-only people. A person with
independent ordinary evidence remains an ordinary candidate; uncertain mentions
do not qualify them for an additional category in the default confirmation mode.
Names that also occur as saved shop names, or missing/placeholder names, require
identity review and are kept separate by article instead of merged by a
potentially misidentified profile URL. Source records are not corrected or guessed.
Keywords may still refer to another person or a temporary situation: the labels
describe saved wording, not verified popularity or current availability.
Person table cells, photos,
ratings, and detail rows are embedded from the existing docs reports, so
reviews can be read without leaving the page. Okinilove's separate review
bodies are inlined at generation time; no additional fetch is needed to open
them. Matching reviews are marked and their bodies open when the person's
details are expanded. Person-level ratings retain all reviews in the source
docs, including those without booking-difficulty wording.
Every matching entry includes a separate **抽出に使用した保存本文** block
containing the complete, exact saved fields that supplied accepted or uncertain
matches, with their field labels, when those fields are not already visible.
Tokai comment text already displayed in its report is highlighted in place
instead of being copied a second time. Highlights use the extraction's exact
character ranges, not a second search against a possibly different docs body.
Text is escaped; the source docs remain unchanged. A notice identifies fields
whose complete text cannot be found in the existing docs display (ignoring
whitespace), including omitted comments and different saved versions.
HTTP/HTTPS-equivalent article links share a rendered entry, but all distinct
saved evidence fields and raw records remain available.
The age filter uses Okinilove's categories: no restriction, under 30, 30 or
older, and unknown. It reads the displayed person ages across all three
reports, not ages mentioned in review text. A person with multiple displayed
ages matches either applicable age category; unknown means no displayed age
is available. Age and text filters apply together.

Cross-database sorting defaults to a relative satisfaction score, independent
of popularity/sellout mentions. Scores use all saved records in each DB,
including people outside the candidate list: NS/Tokai overall points and
Okinilove stars. Records sharing a person key and article URL are counted once
(HTTP/HTTPS variants are equivalent; review fragments remain distinct).
For NS専門, each rated article gets an extra 0, 1, 2, or 3 points for
`初めて`, `2回目`, `3回目`, or `4回以上` respectively before averaging.
Missing or unknown visit counts add nothing. This also applies to the shared
weekly ranking; displayed raw ratings and high-rating thresholds are unchanged.
Each person's mean rating is converted to a 0–100 percentile within that DB,
using average ranks for ties and 50 for a single rated person. NS/Tokai scores
are shrunk toward 50 with one prior review: `(count * percentile + 50) / (count + 1)`.
Okinilove uses the same ordering as its people page recommendation sort:
corrected mean stars, classifiable-review availability when stars tie, corrected
negative rate, corrected positive rate, then classifiable review count. Exact
ties receive the same average-rank percentile;
its recommendation ordering already applies one-review priors, so no additional
shrink toward 50 is applied.

Available DB scores are averaged with equal weight per DB, not by review
count. Missing DB ratings do not count as zero; people without any ratings
sort last. The page shows the original DB averages, rated review counts,
per-DB adjusted scores, and combined score. Saved-data person grouping and
coverage may differ from the embedded source report summaries. These scores
are relative positions, not an absolute quality comparison across sources.
Separate sort options use distinct matching article counts or the original
extraction order. Sorting preserves the age, category, confirmation, and text filters. Record
deep links reveal review-only candidates as well as ordinary candidates.

Okinilove records missing from its existing docs are rendered offline with
its existing person-summary renderer and saved review bodies.
In `weekly_schedule_okinilove.html`, Okinilove review bodies of 300 or more
characters are replaced by summaries stored in
`data/okinilove_report_summaries.json`. Each summary is matched by article URL
and a whitespace-normalized body hash; shorter reports remain unchanged, and
new or edited long reports need a matching summary entry. Generation makes no
external AI/API calls.
Tokai records excluded from its normal report are rendered from the matching
JSONL records using the same person/report HTML renderer, without applying
that report's age filter. Records marked unavailable are excluded using the
latest Tokai person status, fresh Okinilove 404/410 status-cache entries, and
NS「掲載終了?」or cached profile 404/410 results. Unknown or stale Okinilove
status results are retained. Their profile images are reused from the generated
Tokai report when the profile URL matches. The full saved JSON and source links
remain available as secondary information. The databases do not retain original
external-page HTML. Generation requires the three existing docs
reports and `docs/okinilove_review_bodies.json`; it never collects online data.
Regenerate it with:

```powershell
py -3 src\generate_booking_difficulty_report.py
```

The extraction is a keyword-based snapshot, not a check of current schedules.
Only identical normalized profile URLs are merged; records without profile
URLs remain separate so namesakes are not combined by guesswork.

Run generators as before, with Node.js on `PATH` and `npm ci` already completed;
formatting is automatic at the write boundary. No extra formatting step is
required after generation. New HTML writers should also use `write_html`.
The string/soup builders remain unchanged. Formatting failures raise an error
before the HTML file is opened for writing; there is no unformatted fallback.
Generators themselves may collect data; do not run them merely to format HTML.

The pinned `js-beautify` version and `.jsbeautifyrc` are shared by both paths.
HTML uses two-space indentation and LF line endings (also enforced for HTML by
`.gitattributes`, including Windows checkouts). Text is not wrapped, and
attribute values are not rewritten. Contents of `script`, `style`, `pre`,
`textarea`, and `p` are left untouched: paragraphs include review text displayed
with CSS `white-space: pre-wrap`, whose newlines and spaces are meaningful.
Consequently, embedded JS/CSS and some paragraphs intentionally retain long
lines. Edit templates/renderers for persistent content changes, not only the
generated pages. JSON review bodies and shared CSS/JS are outside the formatting
scope.

Offline regression checks (no report collection):

```powershell
py -3 -m unittest discover -s tests
npm run check:html
```

## Tokai report sorting and person aggregation

`tokai_final_report.html` groups reports by normalized profile URL. It does not
guess that different URLs (or reports with no profile URL) represent the same
person. Each person's card shows the latest available name/shop/profile link
and image, report count, latest date, and averages for total, play, face, style,
and panel difference. Each average shows its own `n`; missing/invalid values
are excluded, zero is valid, and a score with no values is shown as 未評価.
Opening a person shows every original report, newest first, with its original
date, link, scores, and comments. The JSONL remains one row per article.

おすすめ順 compares each person's total, play, face, then style average in
descending order, without weighting or statistical correction. Each score can
also be selected individually, as can the person's newest report date. Missing
averages come after valid averages (including zero). Ties use newest report
date, then original input order; missing dates come last. Repeat status and
panel difference never affect rank.

Search and all existing filters match individual reports: a person is shown
when at least one single report satisfies every active condition, and only
matching reports remain visible inside that person's card. Thus conditions
cannot be combined across different reports. Averages and sort order always
use the person's full report history, including while filtered. The count
distinguishes visible people from matching reports and shows both page totals.
Sorting remains available when the mobile filter panel is collapsed; changing
the order preserves expanded people and filter conditions, and resetting
conditions preserves the selected order.

The Tokai page starts with its detailed filter panel expanded on mobile as well
as desktop. The mobile 絞り込み button still closes and reopens the panel, with
`aria-expanded` reflecting its state. This initial state is specific to Tokai;
other pages retain their existing mobile collapse behavior. The initial people,
counts, and recommended order do not require an empty search.

Offline regression tests execute the actual JavaScript from both the template
and published HTML using Node.js, including initial sorting, changing modes,
missing/zero averages, ties, same-report filter matching, reset, and expanded
person state:

```powershell
py -3 -m unittest discover -s tests -p test_tokai_sorting.py
```

Real-browser checks cover both generated and published pages in Chromium and
WebKit, including mobile initial visibility, closing/reopening, empty searches,
shop filtering, no results, reset, desktop sorting and expanded-state retention,
scroll/reload/history, and blocked or delayed shared JavaScript. Requests are
intercepted locally; profile images and remote pages are never downloaded.
Playwright WebKit is not an actual iPhone running Brave, so it cannot establish
device-specific rendering behavior.

```powershell
py -3 -m playwright install chromium webkit
py -3 -m unittest discover -s tests -p test_tokai_browser.py
```

### Applying renderer changes alongside newer data

Keep the latest `data\tokai_fuzoku_reports.jsonl`; do not replace it with data
from an older feature branch. Apply renderer/test/documentation changes first,
then regenerate the HTML from that latest JSONL instead of overwriting a newer
HTML with the feature branch's generated file:

```powershell
py -3 src\tokai_fuzoku\generate_report_final.py --offline
```

`--offline` uses stored details and the latest recorded profile availability,
without login, collection, profile checks, or image requests. Age/deletion
filters alone do not reproduce the published set, so use the existing generator
rather than filtering the JSONL manually. The command does not modify JSONL.
Without `--offline`, the generator may log in and fetch reports.

Review the HTML diff against the latest page: report count, URLs, text, images,
and existing filter attributes should remain unchanged for a matching enriched
JSONL/HTML pair. Only the sort UI/script and sort metadata should change.
Then run the regression command above and `npm run check:html`.
