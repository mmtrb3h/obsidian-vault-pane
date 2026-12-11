# Codex Appの右ペインでObsidianの保管庫を開く方法

Codexと相談しながら、その横でObsidianのノートを開いて書き足せます。たとえば、チャットで「企画メモに今日の決定事項をまとめて」と頼み、右ペインで同じMarkdownファイルを開いて、自分の言葉に直せます。

このツールはMac上で動く小さな保管庫エディタです。ObsidianとCodexの内蔵ブラウザが、同じフォルダの実ファイルを読み書きします。個人開発の非公式ツールです。

![右ペインに表示される保管庫の例。フォルダとノートを一覧でき、上部のボタンからノートを作成できます。](docs/vault.png)

## はじめて開く

必要なものは、macOS、右ペインにブラウザを表示できるCodexデスクトップアプリ、Python 3.9以降、Obsidianで一度開いた保管庫です。ターミナルで `python3 --version` を実行するとバージョンを確認できます。

1. [Mac用ZIPをダウンロード](https://github.com/mmtrb3h/obsidian-vault-pane/releases/latest/download/Obsidian-Vault-Pane-Mac.zip)して展開します。
2. 中の **セットアップ.command** を開き、使いたい保管庫のフォルダを選びます。セットアップがファイル一覧を読み込めると、このMac専用のURLがクリップボードにコピーされます。
3. Codexで **⌘⇧B** を押してチャットの横にブラウザを表示し、アドレス欄にURLを貼り付けます。保管庫のフォルダとノートが見えたら完了です。[内蔵ブラウザの操作](https://developers.openai.com/codex/app/browser)

Codexにもノートの作成や編集を頼みたいときは、**同じ保管庫のフォルダをCodexのプロジェクトとして開きます**。ファイルを指定して依頼し、変更後に右ペインでそのノートを開き直すと内容を確認できます。

## 日常の使い方

- **ノートを作る** — 保存先のフォルダを開いて「＋ ノート」を押します。書き終えたら「保存」か ⌘S で元のMarkdownファイルに保存します。
- **フォルダや資料を加える** — 「＋ フォルダ」でフォルダを作り、「取り込む」で手元のファイルを現在のフォルダにコピーできます。
- **図面を開く** — 対応するtldrawのMarkdownノートを選ぶと「この図面をObsidianで開く」が表示されます。Obsidian側のtldrawプラグインで編集できます。標準版の右ペインではMarkdownをプレーンテキストで編集できます。
- **次の日も使う** — Macにログインするとエディタが起動します。保管庫のURLは同じです。URLを忘れたときはセットアップをもう一度実行するとコピーできます。URLにはこのMacの保管庫にアクセスするためのキーが含まれるので、公開するスクリーンショットではアドレス欄を隠してください。
- **別のMacでも使う** — そのMacに同期済みの保管庫を用意し、同じセットアップを一度実行します。オフライン時も手元のノートを編集できます。端末間の同期にはObsidian Syncなど、普段の同期手段を使ってください。

## 起動の仕組みと停止方法

セットアップは専用URLを生成し、サーバーを `127.0.0.1` で起動します。設定先は `~/Library/LaunchAgents/local.obsidian-vault-pane.plist`、実行ファイルとログの保存先は `~/Library/Application Support/Obsidian Vault Pane/` です。セットアップが保管庫を読み込めないときは、このフォルダの `server.log` で原因を確認できます。

自動起動を解除するときは、次のコマンドをターミナルで実行します。その後、Finderの「移動」→「フォルダへ移動」で上の2つのパスを開き、このツールのplistと実行ファイルのフォルダをゴミ箱に移してください。ノートは選択した保管庫に保存されています。

```sh
launchctl bootout "gui/$(id -u)/local.obsidian-vault-pane"
```

## ソースからビルドする

Node.js 22以降とnpmを使います。次のコマンドで、配布版と同じ名前のZIPができます。

```sh
npm ci
python3 package-mac.py
```

開発者向けに、tldrawのキャンバスを右ペイン内で開くビルドも用意しています。SDKの利用条件を確認し、利用形態に合うライセンスを用意してください。ライセンスキーを使う場合はビルド時に環境変数 `TLDRAW_LICENSE_KEY` を設定します。[tldrawのライセンス](https://tldraw.dev/community/license)

```sh
python3 package-mac.py --drawings
```

このコマンドで作成した `Obsidian-Vault-Pane-Drawings.zip` を自分のMacにセットアップすると、「＋ 図面」から図を作成でき、対応するtldrawのMarkdownノートをその場で編集できます。
