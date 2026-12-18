"""Flask request handlers collected into one application controller."""

import io
import re

import pymysql
from flask import flash, redirect, render_template, request, send_file, session, url_for
from werkzeug.security import check_password_hash

if __package__:
    from .config import (
        AUDIENCES,
        HISTORY_PAGE_SIZE,
        HISTORY_SCREEN_SIZE,
        MAX_INSTRUCTION_LENGTH,
        MAX_TEXT_LENGTH,
        TONES,
    )
    from .services import UploadValidationError
else:
    from config import (
        AUDIENCES,
        HISTORY_PAGE_SIZE,
        HISTORY_SCREEN_SIZE,
        MAX_INSTRUCTION_LENGTH,
        MAX_TEXT_LENGTH,
        TONES,
    )
    from services import UploadValidationError


class ShiftController:
    """Connects HTTP requests to account, history, upload, and conversion services."""

    def __init__(self, app, database, accounts, history, converter, uploads):
        self.app = app
        self.database = database
        self.accounts = accounts
        self.history = history
        self.converter = converter
        self.uploads = uploads

    def register_routes(self):
        self.app.before_request(self.require_login)
        self.app.after_request(self.persist_theme_cookie)
        self.app.teardown_appcontext(self.database.close_request_connection)
        self.app.errorhandler(413)(self.upload_too_large)
        self.app.add_url_rule("/login", "login", self.login, methods=["GET", "POST"])
        self.app.add_url_rule("/guest", "guest_login", self.guest_login, methods=["POST"])
        self.app.add_url_rule("/register", "register", self.register, methods=["GET", "POST"])
        self.app.add_url_rule("/account", "account_settings", self.account_settings, methods=["GET", "POST"])
        self.app.add_url_rule("/account/avatar", "account_avatar", self.account_avatar, methods=["GET"])
        self.app.add_url_rule("/logout", "logout", self.logout, methods=["POST"])
        self.app.add_url_rule("/", "index", self.index, methods=["GET"])
        self.app.add_url_rule("/history", "history_page", self.history_page, methods=["GET"])
        self.app.add_url_rule("/history/delete", "delete_history", self.delete_history, methods=["POST"])
        self.app.add_url_rule("/convert", "convert", self.convert, methods=["POST"])

    @staticmethod
    def persist_theme_cookie(response):
        theme = session.get("theme")
        if theme in {"light", "dark"}:
            response.set_cookie(
                "shift_theme",
                theme,
                max_age=60 * 60 * 24 * 365,
                httponly=True,
                samesite="Lax",
                path="/",
            )
        return response

    @staticmethod
    def require_login():
        if request.endpoint in {"login", "register", "guest_login", "static"}:
            return None
        if session.get("user_id") is None and not session.get("guest"):
            return redirect(url_for("login"))
        return None

    @staticmethod
    def upload_too_large(_error):
        if request.endpoint == "register":
            flash("プロフィール画像は4MB以内にしてください。", "error")
            return redirect(url_for("register"))
        flash("アップロードできるファイルは10MBまでです。", "error")
        return redirect(url_for("index"))

    def login(self):
        if session.get("user_id") is not None:
            return redirect(url_for("index"))
        if request.method == "POST":
            username = request.form.get("username", "").strip()
            password = request.form.get("password", "")
            try:
                account = self.accounts.find_by_username(username)
            except pymysql.MySQLError:
                self.app.logger.exception("Could not load account for login")
                flash("データベースに接続できません。Dockerの起動状態を確認してください。", "error")
                return render_template("auth.html", page="login", clear_login_fields=False)

            if account and account["password_hash"] and check_password_hash(account["password_hash"], password):
                session.clear()
                session["user_id"] = account["id"]
                session["username"] = account["username"]
                session["theme"] = account.get("theme") if account.get("theme") in {"light", "dark"} else "light"
                session["has_avatar"] = bool(account.get("has_avatar"))
                session["avatar_color"] = account.get("avatar_color", "#3478c7")
                return redirect(url_for("index"))
            flash("ユーザー名またはパスワードが違います。", "error")
        return render_template(
            "auth.html",
            page="login",
            clear_login_fields=request.args.get("clear") == "1",
        )

    def guest_login(self):
        session.clear()
        session["guest"] = True
        session["username"] = "ゲスト"
        session["theme"] = request.cookies.get("shift_theme", "light")
        if session["theme"] not in {"light", "dark"}:
            session["theme"] = "light"
        session["has_avatar"] = False
        session["avatar_color"] = "#0e7490"
        return redirect(url_for("index"))

    def register(self):
        if session.get("user_id") is not None:
            return redirect(url_for("index"))
        if request.method == "POST":
            username = request.form.get("username", "").strip()
            password = request.form.get("password", "")
            avatar_file = request.files.get("avatar")
            avatar_data = None
            avatar_mime = None
            avatar_error = None
            if avatar_file and avatar_file.filename:
                avatar_data = avatar_file.stream.read(4 * 1024 * 1024 + 1)
                if len(avatar_data) > 4 * 1024 * 1024:
                    avatar_error = "プロフィール画像は4MB以内にしてください。"
                else:
                    avatar_mime = self.detect_avatar_mime(avatar_data)
                    if avatar_mime is None:
                        avatar_error = "PNG、JPEG、WebP形式の画像を選択してください。"

            if avatar_error:
                flash(avatar_error, "error")
            elif not re.fullmatch(r"[A-Za-z0-9_.-]{3,32}", username):
                flash("ユーザー名は半角英数字と . _ - を使い、3～32文字で入力してください。", "error")
            elif len(password) < 8:
                flash("パスワードは8文字以上にしてください。", "error")
            else:
                try:
                    user_id, avatar_color = self.accounts.create(
                        username,
                        password,
                        avatar_data=avatar_data,
                        avatar_mime=avatar_mime,
                    )
                    session.clear()
                    session["user_id"] = user_id
                    session["username"] = username
                    session["theme"] = "light"
                    session["has_avatar"] = avatar_data is not None
                    session["avatar_color"] = avatar_color
                    return redirect(url_for("index"))
                except pymysql.IntegrityError:
                    self.database.rollback_request_connection()
                    flash("そのユーザー名はすでに使われています。", "error")
                except pymysql.MySQLError:
                    self.database.rollback_request_connection()
                    self.app.logger.exception("Could not create account")
                    flash("アカウントを作成できませんでした。データベースを確認してください。", "error")
        return render_template("auth.html", page="register")

    def account_settings(self):
        if session.get("guest"):
            if request.method == "POST":
                theme = request.form.get("theme", "light")
                if theme in {"light", "dark"}:
                    session["theme"] = theme
                return redirect(url_for("index"))
            return render_template("guest_account.html")
        if request.method == "POST":
            user_id = session["user_id"]
            username = request.form.get("username", "").strip()
            theme = request.form.get("theme", "light")
            current_password = request.form.get("current_password", "")
            new_password = request.form.get("new_password", "")
            confirm_password = request.form.get("confirm_password", "")
            password_requested = any((current_password, new_password, confirm_password))
            avatar_file = request.files.get("avatar")
            avatar_data = None
            avatar_mime = None
            avatar_error = None
            if avatar_file and avatar_file.filename:
                avatar_data = avatar_file.stream.read(4 * 1024 * 1024 + 1)
                if len(avatar_data) > 4 * 1024 * 1024:
                    avatar_error = "プロフィール画像は4MB以内にしてください。"
                else:
                    avatar_mime = self.detect_avatar_mime(avatar_data)
                    if avatar_mime is None:
                        avatar_error = "PNG、JPEG、WebP形式の画像を選択してください。"

            if avatar_error:
                flash(avatar_error, "error")
            elif theme not in {"light", "dark"}:
                flash("テーマを選択してください。", "error")
            elif not re.fullmatch(r"[A-Za-z0-9_.-]{3,32}", username):
                flash("ユーザー名は半角英数字と . _ - を使い、3～32文字で入力してください。", "error")
            elif password_requested and not all((current_password, new_password, confirm_password)):
                flash("パスワードを変更する場合は、現在のパスワードと新しいパスワードをすべて入力してください。", "error")
            elif password_requested and len(new_password) < 8:
                flash("新しいパスワードは8文字以上にしてください。", "error")
            elif password_requested and new_password != confirm_password:
                flash("新しいパスワードと確認用パスワードが一致しません。", "error")
            elif not password_requested and avatar_data is None and username == session.get("username") and theme == session.get("theme", "light"):
                return redirect(url_for("index"))
            else:
                try:
                    if password_requested:
                        account = self.accounts.find_by_id(user_id)
                        if not account or not check_password_hash(account["password_hash"], current_password):
                            flash("現在のパスワードが違います。", "error")
                            return render_template("account.html")

                    self.accounts.update_account(
                        user_id,
                        username,
                        password=new_password if password_requested else None,
                        theme=theme,
                        avatar_data=avatar_data,
                        avatar_mime=avatar_mime,
                    )
                    session["username"] = username
                    session["theme"] = theme
                    if avatar_data is not None:
                        session["has_avatar"] = True
                    return redirect(url_for("index"))
                except pymysql.IntegrityError:
                    self.database.rollback_request_connection()
                    flash("そのユーザー名はすでに使われています。", "error")
                except pymysql.MySQLError:
                    self.database.rollback_request_connection()
                    self.app.logger.exception("Could not update account settings")
                    flash("アカウント設定を保存できませんでした。データベースを確認してください。", "error")

        return render_template("account.html")

    @staticmethod
    def detect_avatar_mime(data):
        if data.startswith(b"\x89PNG\r\n\x1a\n"):
            return "image/png"
        if data.startswith(b"\xff\xd8\xff"):
            return "image/jpeg"
        if len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
            return "image/webp"
        return None

    def account_avatar(self):
        if session.get("user_id") is None:
            return "", 404
        avatar = self.accounts.get_avatar(session["user_id"])
        if not avatar or not avatar.get("avatar_data"):
            return "", 404
        response = send_file(
            io.BytesIO(avatar["avatar_data"]),
            mimetype=avatar["avatar_mime"] or "application/octet-stream",
            max_age=0,
        )
        response.headers["Cache-Control"] = "private, no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        return response

    def logout(self):
        session.clear()
        return redirect(url_for("login", clear="1"))

    def index(self):
        history = []
        if not session.get("guest"):
            try:
                history = self.history.list_for_user(session["user_id"], limit=HISTORY_PAGE_SIZE)
            except pymysql.MySQLError:
                self.app.logger.exception("Could not load conversion history")
                flash("履歴データベースに接続できません。.env と Docker の起動状態を確認してください。", "error")
        return render_template(
            "index.html",
            tones=TONES,
            audiences=AUDIENCES,
            history=history,
            result=None,
            original_text="",
            selected_tone="unspecified",
            selected_audience="unspecified",
            custom_instruction="",
        )

    def history_page(self):
        if session.get("guest"):
            flash("履歴を使うにはアカウント登録またはログインが必要です。", "error")
            return redirect(url_for("index"))
        history = []
        try:
            history = self.history.list_for_user(session["user_id"], limit=HISTORY_SCREEN_SIZE)
        except pymysql.MySQLError:
            self.app.logger.exception("Could not load conversion history page")
            flash("履歴データベースに接続できません。.env と Docker の起動状態を確認してください。", "error")
        return render_template("history.html", tones=TONES, audiences=AUDIENCES, history=history)

    def delete_history(self):
        if session.get("guest"):
            return redirect(url_for("index"))
        raw_ids = request.form.getlist("history_ids")
        history_ids = sorted({int(value) for value in raw_ids if value.isdecimal()})
        if not history_ids:
            flash("削除する履歴を選択してください。", "error")
            return redirect(url_for("history_page"))

        try:
            self.history.delete_for_user(session["user_id"], history_ids)
        except pymysql.MySQLError:
            self.app.logger.exception("Could not delete conversion history")
            self.database.rollback_request_connection()
            flash("履歴を削除できませんでした。データベースの状態を確認してください。", "error")
        return redirect(url_for("history_page"))

    def convert(self):
        original_text = request.form.get("original_text", "").strip()
        try:
            upload = self.uploads.process(request.files.get("source_file"))
        except UploadValidationError as error:
            flash(str(error), "error")
            return redirect(url_for("index"))

        selected_tone = request.form.get("tone", "unspecified")
        selected_audience = request.form.get("audience", "unspecified")
        custom_instruction = request.form.get("custom_instruction", "").strip()

        if not original_text and upload is None:
            flash("文章を入力するか、変換するファイルを選んでください。", "error")
            return redirect(url_for("index"))
        if len(original_text) > MAX_TEXT_LENGTH:
            flash(f"文章は{MAX_TEXT_LENGTH}文字以内で入力してください。", "error")
            return redirect(url_for("index"))
        if selected_tone not in TONES:
            flash("変換トーンを選び直してください。", "error")
            return redirect(url_for("index"))
        if selected_audience not in AUDIENCES:
            flash("相手・目的を選び直してください。", "error")
            return redirect(url_for("index"))
        if len(custom_instruction) > MAX_INSTRUCTION_LENGTH:
            flash(f"追加指定は{MAX_INSTRUCTION_LENGTH}文字以内で入力してください。", "error")
            return redirect(url_for("index"))

        try:
            converted_text = self.converter.convert(
                original_text,
                selected_tone,
                selected_audience,
                upload=upload,
                custom_instruction=custom_instruction,
            )
            if not converted_text:
                raise ValueError("Gemini returned an empty response")

            history_original = original_text
            if upload is not None:
                history_original = f"{original_text}\n[添付ファイル: {upload.filename}]".strip()
            if session.get("guest"):
                history = []
            else:
                self.history.save(
                    session["user_id"],
                    history_original,
                    selected_tone,
                    converted_text,
                    audience=selected_audience,
                    custom_instruction=custom_instruction,
                )
                history = self.history.list_for_user(session["user_id"], limit=HISTORY_PAGE_SIZE)
            return render_template(
                "index.html",
                tones=TONES,
                audiences=AUDIENCES,
                history=history,
                result=converted_text,
                original_text=original_text,
                selected_tone=selected_tone,
                selected_audience=selected_audience,
                custom_instruction=custom_instruction,
            )
        except pymysql.MySQLError:
            self.app.logger.exception("Could not save conversion history")
            self.database.rollback_request_connection()
            flash("変換結果を履歴に保存できませんでした。データベースを確認してください。", "error")
        except Exception:
            self.app.logger.exception("Text conversion failed")
            flash("変換に失敗しました。GEMINI_API_KEY、モデル名、利用枠、通信状態を確認してください。", "error")
        return redirect(url_for("index"))
