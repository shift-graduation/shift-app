# SHIFT

卒業研究で開発している「言葉遣い変換アプリ」です。

GitHubリポジトリ: https://github.com/shift-graduation/shift-app

## 2人で作業する準備

### 1. メンバーに書き込み権限を付ける

このリポジトリは公開設定です。コードを見る・Cloneするだけなら招待は不要ですが、変更をGitHubへ送るには書き込み権限が必要です。

管理者はGitHubで `shift-graduation/shift-app` を開き、`Settings` → `Collaborators` → `Add people` から相手を招待し、`Write` 権限を付けます。相手は届いた招待を承認してください。

### 2. 各自のパソコンにリポジトリを用意する

VS Codeでコマンドパレットを開き（`Ctrl+Shift+P`）、`Git: Clone` を選びます。次のURLを入力してください。

```text
https://github.com/shift-graduation/shift-app.git
```

保存先を選び、Cloneが終わったら `Open` を押します。保存先には、`shift-app` フォルダーそのものではなく、その親フォルダーを選びます。

すでに `shift-app` を開いている場合はCloneし直す必要はありません。VS Codeのターミナルで接続先を確認できます。

```powershell
git remote -v
```

接続先が上記URLと違う場合は、次で変更します。

```powershell
git remote set-url origin https://github.com/shift-graduation/shift-app.git
```

### 3. 各自の設定ファイルを作る

リポジトリを開いたVS Codeのターミナルで、最初の1回だけ実行します。

```powershell
Copy-Item .env.example .env
```

作られた `.env` にGemini APIキー、Flask秘密鍵、MySQLのパスワードを設定します。Gemini APIキーを設定するのはアプリを起動するPCです。`.env`はGitHubへ送らないでください。

### 4. アプリを起動する

Docker Desktopを起動してから、VS Codeのターミナルで実行します。

```powershell
docker compose up -d --build
```

アプリを起動したPCでは <http://localhost:5000> を開きます。別PCからは同じ信頼できるLANにつなぎ、起動PCのIPv4アドレスを`ipconfig`で調べて `http://起動PCのIPv4アドレス:5000/` を開きます。別PC側でDockerを起動する必要はありません。

全員の文章変換は起動PCの`.env`にあるGemini APIキーで行われ、利用量もそのキーの所有者側に計上されます。変換履歴はアカウントごとに分けて表示します。利用中は起動PCとDockerを動かしておいてください。

初回は「アカウントを作成」からユーザー名とSHIFT専用パスワードを登録します。登録コードは不要で、作成後そのままログインします。履歴はアカウントごとに分けて表示します。MySQL管理者はDB内の全履歴を閲覧できます。

**HTTPではパスワード、セッション情報、入力文章が暗号化されません。** 信頼できるLAN内だけで使い、他サービスのパスワードを使い回さないでください。ルーターでポート転送してインターネットへ公開しないでください。

Windowsファイアウォールに通信許可を求められた場合は、プライベートネットワーク内でのみ許可してください。終了するときは次を実行します。

```powershell
docker compose down
```

## ブランチを分けて作業する

`main` はみんなで共有する基準のブランチです。直接編集せず、各自の作業ブランチで変更します。

作成者の作業ブランチ `work/takumi` は作成・公開済みです。作成者のPCでこのブランチに切り替えるには、次を実行します。

```powershell
git switch work/takumi
```

もう1人のメンバーは、まず `main` を最新にしてから自分用のブランチを作ります。ここでは例として `work/member2` を使います。

```powershell
git switch main
git pull origin main
git switch -c work/member2
git push -u origin work/member2
```

`work/member2` は相手が使うブランチ名の例です。ブランチは2人で共有せず、それぞれ自分用のものを使います。

### 作業を始めるとき

`main` に相手の変更が取り込まれていたら、自分の作業ブランチにも反映してから作業します。作成者の場合は `work/takumi`、もう1人は自分のブランチ名に読み替えてください。

```powershell
git switch main
git pull origin main
git switch work/takumi
git merge main
```

### 作業を保存してGitHubに送る

変更したファイルを保存してから、次を実行します。

```powershell
git add .
git commit -m "変更内容を短く書く"
git push
```

初回に `git push -u origin ブランチ名` を実行していれば、次からは `git push` だけで送れます。

### Pull Requestでmainに取り込む

GitHubで自分の作業ブランチから `main` に向けてPull Requestを作ります。これは、変更を `main` に取り込む前に相手に確認してもらう申請です。相手に内容を確認してもらってから、`Merge` を押して取り込みます。

## 困ったとき

起動状態は次のコマンドで確認できます。

```powershell
docker compose ps
docker compose logs --tail=80 web
```

`shift-db` が `healthy`、`shift-web` が `Up` なら、コンテナは起動しています。

`.env` にはGemini APIキー、Flask秘密鍵、DBパスワードが入ります。GitHubへ送らないでください。`.gitignore` により通常はGitの変更一覧に出ません。
