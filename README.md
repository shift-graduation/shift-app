# SHIFT

卒業研究で作っている「言葉遣い変換アプリ」です。
このリポジトリは、あなたとチームメンバーの2人で使います。

## 最初にすること

### 1. メンバーを招待する

リポジトリの管理者が、GitHubの `Settings` → `Collaborators` から、もう1人のGitHubアカウントを招待します。招待された人は、GitHubから届く招待を承認してください。リポジトリが非公開の場合、この招待がないとコードを開けません。

### 2. 2人とも自分のパソコンにリポジトリを用意する

VS Codeの「Git: Clone」を使い、次のURLを入力します。

```text
https://github.com/kamazawaaa2345/shift-app.git
```

保存先を選び、Cloneが終わったら `Open` を押します。すでに自分のパソコンに `shift-app` がある人は、もう一度Cloneする必要はありません。

### 3. 各自の設定ファイルを作る

リポジトリを開いたVS Codeのターミナルで、最初の1回だけ実行します。

```powershell
Copy-Item .env.example .env
```

作られた `.env` を開いて、自分のGemini APIキーなどを設定します。`.env` は各自のパソコンだけに置き、GitHubや相手へのメッセージには載せません。

### 4. アプリを起動する

Docker Desktopを起動してから、VS Codeのターミナルで実行します。

```powershell
docker compose up -d --build
```

ブラウザーで <http://localhost:5000> を開くとアプリを確認できます。終了するときは次を実行します。

```powershell
docker compose down
```

## 2人で作業するとき

作業を始める前に、相手に「これから何を直すか」を伝えてください。同じファイルを同時に編集すると、変更がぶつかることがあります。

作業のたびに、自分用のブランチ（作業場所）を作ります。`feature/` の後ろは、作業内容が分かる短い英語にします。例: `feature/history-design`

```powershell
git switch main
git pull origin main
git switch -c feature/history-design
```

編集が終わったら、自分の変更を保存してGitHubへ送ります。

```powershell
git add .
git commit -m "Update history design"
git push -u origin feature/history-design
```

次にGitHubでPull Requestを作ります。これは「自分の変更を `main` に入れてよいか、相手に確認してもらう申請」です。相手に内容を見てもらってから、Pull Requestの `Merge` を押して `main` に入れます。

## 次の作業を始めるとき

相手の変更を `main` に取り込んだ後、自分のパソコンにも最新の内容を取得します。

```powershell
git switch main
git pull origin main
```

その後、新しい作業用ブランチを作ってください。同じ作業用ブランチを別の作業に使い回さないでください。

## 困ったとき

起動状態は次のコマンドで確認できます。

```powershell
docker compose ps
docker compose logs --tail=80 web
```

`shift-db` が `healthy`、`shift-web` が `Up` なら、コンテナは起動しています。

`.env` にはAPIキーやパスワードが入ります。GitHubへ送らないでください。`.gitignore` により通常はGitの変更一覧に出ません。
