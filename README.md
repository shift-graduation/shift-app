# SHIFT

## アプリを開く

- このPCで開く: [SHIFTを開く](http://localhost:5000/)
- 同じLANの別PCから開く: [SHIFTを開く](http://192.168.141.25:5000/)

Dockerが起動している間に使えます。別PCからは同じLANに接続してください。起動PCのIPv4アドレスが変わった場合は、`ipconfig`で確認したアドレスにリンクを更新してください。

卒業研究で開発している「言葉遣い変換アプリ」です。

GitHubリポジトリ: https://github.com/shift-graduation/shift-app

## 2人で作業する　準備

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

この共有フォルダーではなく、各自のWindowsユーザーフォルダーに個人設定を作ります。VS Codeのターミナルで実行します。

```powershell
New-Item -ItemType Directory "$env:USERPROFILE\.shift-app" -Force
Copy-Item .env.example "$env:USERPROFILE\.shift-app\.env"
notepad "$env:USERPROFILE\.shift-app\.env"
```

`.env` にGemini APIキー、Flask秘密鍵、MySQLのパスワードを設定します。起動CMDはこの個人設定を読み込みます。`.env`を共有フォルダーやGitHubへ置かないでください。

### 4. アプリを起動する

Docker Desktopを起動してから、このクローン内の `起動.cmd` をダブルクリックします。停止するときは `停止.cmd` を使います。別PCからは同じ信頼できるLANにつなぎ、起動PCのIPv4アドレスを`ipconfig`で調べて `http://起動PCのIPv4アドレス:5000/` を開きます。別PC側でDockerを起動する必要はありません。

文章変換はDockerを起動したPCの個人設定にあるGemini APIキーで行われ、利用量もそのキーの所有者側に計上されます。変換履歴はアカウントごとに分けて表示します。利用中は起動PCとDockerを動かしておいてください。

初回は「アカウントを作成」からユーザー名とSHIFT専用パスワードを登録します。登録コードは不要で、作成後そのままログインします。履歴はアカウントごとに分けて表示します。MySQL管理者はDB内の全履歴を閲覧できます。

**HTTPではパスワード、セッション情報、入力文章が暗号化されません。** 信頼できるLAN内だけで使い、他サービスのパスワードを使い回さないでください。ルーターでポート転送してインターネットへ公開しないでください。

Windowsファイアウォールに通信許可を求められた場合は、プライベートネットワーク内でのみ許可してください。停止するときはクローン内の `停止.cmd` を実行します。

## 別のPCでアプリを個別に起動する

別のPCでも、リポジトリをクローンしてDocker Desktopから起動できます。Dockerにプロジェクトを事前に登録する必要はありません。以下はWindowsのコマンドプロンプト（CMD）での手順です。

### 1. 必要なソフトを用意する

別PCにGitとDocker Desktopをインストールします。Docker Desktopを起動してから、CMDで次を実行し、コマンドが使えることを確認します。

```cmd
git --version
docker compose version
```

### 2. GitHubからクローンする

CMDで次を順番に実行します。デスクトップに `shift-app` フォルダーが作成されます。

```cmd
cd /d "%USERPROFILE%\Desktop"
git clone https://github.com/shift-graduation/shift-app.git
cd shift-app
```

すでにクローン済みの場合は、クローンを重ねず、その `shift-app` フォルダーを開いて最新状態にします。

```cmd
cd /d "%USERPROFILE%\Desktop\shift-app"
git pull origin main
```

### 3. そのPC・Windowsアカウント専用の `.env` を作る

同じCMDで、クローンした `shift-app` フォルダーにいることを確認してから実行します。

```cmd
mkdir "%USERPROFILE%\.shift-app"
copy .env.example "%USERPROFILE%\.shift-app\.env"
notepad "%USERPROFILE%\.shift-app\.env"
```

メモ帳で次の設定を入力して保存してください。

- `GEMINI_API_KEY`：このPCで文章変換に使うGemini APIキー
- `FLASK_SECRET_KEY`：このPC用に決めた秘密の文字列
- `MYSQL_ROOT_PASSWORD` と `MYSQL_PASSWORD`：このPC用に決めたMySQLパスワード（両者は別の値にします）

`.env` はWindowsアカウントごとに別々に作成し、GitHubや共有フォルダーに置かないでください。`.env.example` のサンプル文字列のままではなく、各自の値に変更します。

### 4. 起動・停止する

Docker Desktopが起動している状態で、クローンしたフォルダー内の `起動.cmd` を実行します。ブラウザーが開かない場合は、`http://localhost:5000/` にアクセスしてください。終了するときは `停止.cmd` を実行します。

この方法では、アカウント、変換履歴、MySQLデータ、Gemini APIキーはPCごとに別になります。別PCのアプリからも同じデータやAPIキーを使いたい場合は、1台のPCでアプリを起動し、ほかのPCから同じ信頼できるLAN内の `http://起動PCのIPv4アドレス:5000/` にアクセスしてください。その場合、利用中は起動PCとDockerを動かしておきます。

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
