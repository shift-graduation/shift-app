import os
from flask import Flask

app = Flask(__name__)

@app.route("/")
def index():
    db_host = os.getenv("MYSQL_HOST", "未設定")
    db_name = os.getenv("MYSQL_DATABASE", "未設定")
    return f"SHIFT 言葉遣い変換アプリ 起動中！ (DB: {db_name} @ {db_host})"

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)