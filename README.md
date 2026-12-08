# SHIFT

言葉遣い変換アプリ「SHIFT」の開発リポジトリです。

## 開発メンバーの参加

1. リポジトリ管理者が、参加メンバーのGitHubアカウントを `Settings` → `Collaborators` から招待します。非公開リポジトリの場合、招待を受けて承認した人だけがコードを取得できます。
2. VS Codeで `https://github.com/kamazawaaa2345/shift-app.git` をCloneし、作業フォルダーとして開きます。
3. Docker Desktopを起動します。
4. リポジトリ直下の `.env.example` を `.env` にコピーし、自分の値を設定します。`GEMINI_API_KEY` には各自のAPIキーを入力してください。`.env` はGitに上げず、チャットや共有ファイルにも貼らないでください。
5. VS Codeのターミナルで次を実行します。

```powershell
Copy-Item .env.example .env
# .envを編集して自分の値を設定した後

docker compose up -d --build
docker compose ps
```

アプリは <http://localhost:5000>、MySQLはホストの3307番ポートで利用します。停止は `docker compose down` です。データベースのデータは名前付きボリュームに保存されます。

## チームでのGit作業

同じブランチを複数人で同時に編集せず、作業ごとにブランチを作ります。以下はPowerShellでの例です。

```powershell
git switch main
git pull origin main
git switch -c feature/作業内容
# ファイルを編集

git status
git add app/app.py app/templates/index.html
git commit -m "Describe the change"
git push -u origin feature/作業内容
```

その後、GitHubで `feature/作業内容` から `main` へのPull Requestを作成し、メンバーに確認してもらってから取り込みます。新しい作業を始める前に `main` を更新してください。

## 秘密情報と共有

- `.env` にはAPIキーやDBパスワードを入れます。Gitへ追加しないでください。
- `.env.example` は値の例だけを記載する共有用ファイルです。実際のキーやパスワードを記載しないでください。
- Dockerを使わない場合でも、実行環境や秘密情報を個人間のDMで送らず、各自のローカル設定で管理してください。

## 起動状態の確認

```powershell
docker compose ps
docker compose logs --tail=80 web
```

`shift-db` が `healthy`、`shift-web` が `Up` ならコンテナが起動しています。
