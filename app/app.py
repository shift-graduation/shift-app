"""SHIFT: Japanese tone conversion backed by Gemini and MySQL."""

import os
from datetime import datetime

import pymysql
from dotenv import load_dotenv
from flask import Flask, flash, g, redirect, render_template, request, url_for
from google import genai
from pymysql.cursors import DictCursor

load_dotenv()

TONES = {
    "polite": "丁寧で自然な敬語",
    "casual": "親しみやすいカジュアルな口調",
    "business": "簡潔で失礼のないビジネス文書の表現",
    "concise": "意味を保った、簡潔で分かりやすい表現",
}

app = Flask(__name__)
app.secret_key = os.getenv("FLASK_SECRET_KEY", "local-development-only")


def convert_with_gemini(original_text, tone):
    """Ask Gemini to rewrite text in the selected tone."""
    api_key = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
    if not api_key or api_key == "your_gemini_api_key_here":
        raise ValueError("GEMINI_API_KEY is not configured")

    client = genai.Client(api_key=api_key)
    interaction = client.interactions.create(
        model=os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite"),
        input=(
            "あなたは日本語の文章編集アシスタントです。入力文の意味や事実を変えず、"
            f"{TONES[tone]}に変換してください。説明や前置きは付けず、変換後の文章だけを返してください。\n\n"
            f"<変換対象>\n{original_text}\n</変換対象>"
        ),
    )
    return (interaction.output_text or "").strip()


def get_db():
    """Open one database connection per request."""
    if "db" not in g:
        g.db = pymysql.connect(
            host=os.getenv("MYSQL_HOST", "db"),
            port=int(os.getenv("MYSQL_PORT", "3306")),
            user=os.getenv("MYSQL_USER", "shift_user"),
            password=os.getenv("MYSQL_PASSWORD", "shift_password"),
            database=os.getenv("MYSQL_DATABASE", "shift_db"),
            charset="utf8mb4",
            cursorclass=DictCursor,
            autocommit=False,
            connect_timeout=5,
        )
    return g.db


@app.teardown_appcontext
def close_db(_error=None):
    connection = g.pop("db", None)
    if connection is not None:
        connection.close()


def ensure_history_table(connection):
    with connection.cursor() as cursor:
        cursor.execute(
            """CREATE TABLE IF NOT EXISTS conversion_history (
                id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
                original_text TEXT NOT NULL,
                tone VARCHAR(32) NOT NULL,
                converted_text TEXT NOT NULL,
                created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
                INDEX idx_conversion_history_created_at (created_at)
            ) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"""
        )
    connection.commit()


def get_history(connection, limit=30):
    with connection.cursor() as cursor:
        cursor.execute(
            """SELECT id, original_text, tone, converted_text, created_at
               FROM conversion_history
               ORDER BY created_at DESC, id DESC LIMIT %s""",
            (limit,),
        )
        rows = cursor.fetchall()
    for row in rows:
        if isinstance(row["created_at"], datetime):
            row["created_at"] = row["created_at"].strftime("%Y-%m-%d %H:%M")
    return rows


@app.get("/")
def index():
    history = []
    try:
        connection = get_db()
        ensure_history_table(connection)
        history = get_history(connection)
    except pymysql.MySQLError:
        app.logger.exception("Could not load conversion history")
        flash("履歴データベースに接続できません。.env と Docker の起動状態を確認してください。", "error")
    return render_template(
        "index.html", tones=TONES, history=history, result=None,
        original_text="", selected_tone="polite",
    )


@app.post("/convert")
def convert():
    original_text = request.form.get("original_text", "").strip()
    selected_tone = request.form.get("tone", "polite")

    if not original_text:
        flash("変換する文章を入力してください。", "error")
        return redirect(url_for("index"))
    if len(original_text) > 10000:
        flash("文章は10,000文字以内で入力してください。", "error")
        return redirect(url_for("index"))
    if selected_tone not in TONES:
        flash("変換トーンを選び直してください。", "error")
        return redirect(url_for("index"))

    try:
        converted_text = convert_with_gemini(original_text, selected_tone)
        if not converted_text:
            raise ValueError("Gemini returned an empty response")

        connection = get_db()
        ensure_history_table(connection)
        with connection.cursor() as cursor:
            cursor.execute(
                "INSERT INTO conversion_history (original_text, tone, converted_text) VALUES (%s, %s, %s)",
                (original_text, selected_tone, converted_text),
            )
        connection.commit()
        history = get_history(connection)
        return render_template(
            "index.html", tones=TONES, history=history, result=converted_text,
            original_text=original_text, selected_tone=selected_tone,
        )
    except pymysql.MySQLError:
        app.logger.exception("Could not save conversion history")
        flash("変換結果を履歴に保存できませんでした。データベースを確認してください。", "error")
    except Exception:
        app.logger.exception("Text conversion failed")
        flash("変換に失敗しました。GEMINI_API_KEY、モデル名、利用枠、通信状態を確認してください。", "error")
    return redirect(url_for("index"))


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", "5000")), debug=os.getenv("FLASK_DEBUG") == "1")
