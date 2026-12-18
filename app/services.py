"""Application services for database access, uploads, and Gemini conversion."""

import os
import secrets
import tempfile
from dataclasses import dataclass
from datetime import datetime

import pymysql
from flask import current_app, g
from google import genai
from pymysql.cursors import DictCursor
from werkzeug.security import generate_password_hash
from werkzeug.utils import secure_filename


AVATAR_COLORS = (
    "#9d174d", "#c2410c", "#a16207", "#4d7c0f", "#047857", "#0f766e",
    "#0e7490", "#0369a1", "#1d4ed8", "#4338ca", "#6d28d9", "#7e22ce",
    "#a21caf", "#be185d", "#b91c1c", "#166534", "#155e75", "#5b21b6",
)


class DatabaseService:
    """Owns request-scoped MySQL connections and schema initialization."""

    def get_connection(self):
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

    @staticmethod
    def close_request_connection(_error=None):
        connection = g.pop("db", None)
        if connection is not None:
            connection.close()

    @staticmethod
    def rollback_request_connection():
        connection = g.get("db")
        if connection is not None:
            connection.rollback()

    def ensure_schema(self):
        connection = self.get_connection()
        with connection.cursor() as cursor:
            cursor.execute(
                """CREATE TABLE IF NOT EXISTS app_users (
                    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
                    username VARCHAR(32) NOT NULL UNIQUE,
                    password_hash VARCHAR(255) NOT NULL,
                    theme VARCHAR(16) NOT NULL DEFAULT 'light',
                    avatar_data MEDIUMBLOB NULL,
                    avatar_mime VARCHAR(32) NULL,
                    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
                ) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"""
            )
            cursor.execute("SHOW COLUMNS FROM app_users LIKE 'theme'")
            if cursor.fetchone() is None:
                cursor.execute(
                    "ALTER TABLE app_users ADD COLUMN theme VARCHAR(16) NOT NULL DEFAULT 'light' AFTER password_hash"
                )
            cursor.execute("SHOW COLUMNS FROM app_users LIKE 'avatar_data'")
            if cursor.fetchone() is None:
                cursor.execute("ALTER TABLE app_users ADD COLUMN avatar_data MEDIUMBLOB NULL AFTER theme")
            cursor.execute("SHOW COLUMNS FROM app_users LIKE 'avatar_mime'")
            if cursor.fetchone() is None:
                cursor.execute("ALTER TABLE app_users ADD COLUMN avatar_mime VARCHAR(32) NULL AFTER avatar_data")
            cursor.execute("SHOW COLUMNS FROM app_users LIKE 'avatar_color'")
            if cursor.fetchone() is None:
                cursor.execute("ALTER TABLE app_users ADD COLUMN avatar_color VARCHAR(7) NULL AFTER avatar_mime")
            cursor.execute("SELECT id FROM app_users WHERE avatar_color IS NULL")
            for account in cursor.fetchall():
                cursor.execute(
                    "UPDATE app_users SET avatar_color = %s WHERE id = %s",
                    (secrets.choice(AVATAR_COLORS), account["id"]),
                )
            cursor.execute(
                """CREATE TABLE IF NOT EXISTS conversion_history (
                    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
                    user_id BIGINT UNSIGNED NULL,
                    original_text TEXT NOT NULL,
                    tone VARCHAR(32) NOT NULL,
                    audience VARCHAR(32) NOT NULL DEFAULT 'unspecified',
                    custom_instruction VARCHAR(200) NOT NULL DEFAULT '',
                    converted_text TEXT NOT NULL,
                    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    INDEX idx_conversion_history_created_at (created_at),
                    INDEX idx_conversion_history_user_created_at (user_id, created_at)
                ) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"""
            )
            cursor.execute("SHOW COLUMNS FROM conversion_history LIKE 'user_id'")
            if cursor.fetchone() is None:
                cursor.execute(
                    "ALTER TABLE conversion_history ADD COLUMN user_id BIGINT UNSIGNED NULL AFTER id"
                )
            cursor.execute("SHOW COLUMNS FROM conversion_history LIKE 'audience'")
            if cursor.fetchone() is None:
                cursor.execute(
                    "ALTER TABLE conversion_history ADD COLUMN audience VARCHAR(32) NOT NULL "
                    "DEFAULT 'unspecified' AFTER tone"
                )
            cursor.execute("SHOW COLUMNS FROM conversion_history LIKE 'custom_instruction'")
            if cursor.fetchone() is None:
                cursor.execute(
                    "ALTER TABLE conversion_history ADD COLUMN custom_instruction VARCHAR(200) "
                    "NOT NULL DEFAULT '' AFTER audience"
                )
            cursor.execute(
                "SHOW INDEX FROM conversion_history WHERE Key_name = %s",
                ("idx_conversion_history_user_created_at",),
            )
            if cursor.fetchone() is None:
                cursor.execute(
                    "CREATE INDEX idx_conversion_history_user_created_at "
                    "ON conversion_history (user_id, created_at)"
                )
        connection.commit()
        return connection


class AccountRepository:
    """Reads and writes user accounts."""

    def __init__(self, database):
        self.database = database

    def find_by_username(self, username):
        connection = self.database.ensure_schema()
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT id, username, password_hash, theme, avatar_color, avatar_data IS NOT NULL AS has_avatar "
                "FROM app_users WHERE username = %s",
                (username,),
            )
            return cursor.fetchone()

    def find_by_id(self, user_id):
        connection = self.database.ensure_schema()
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT id, username, password_hash, theme FROM app_users WHERE id = %s",
                (user_id,),
            )
            return cursor.fetchone()

    def create(self, username, password, avatar_data=None, avatar_mime=None):
        connection = self.database.ensure_schema()
        avatar_color = secrets.choice(AVATAR_COLORS)
        with connection.cursor() as cursor:
            cursor.execute(
                "INSERT INTO app_users (username, password_hash, avatar_color, avatar_data, avatar_mime) "
                "VALUES (%s, %s, %s, %s, %s)",
                (username, generate_password_hash(password), avatar_color, avatar_data, avatar_mime),
            )
            user_id = cursor.lastrowid
        connection.commit()
        return user_id, avatar_color

    def update_username(self, user_id, username):
        connection = self.database.ensure_schema()
        with connection.cursor() as cursor:
            cursor.execute(
                "UPDATE app_users SET username = %s WHERE id = %s",
                (username, user_id),
            )
        connection.commit()

    def update_password(self, user_id, password):
        connection = self.database.ensure_schema()
        with connection.cursor() as cursor:
            cursor.execute(
                "UPDATE app_users SET password_hash = %s WHERE id = %s",
                (generate_password_hash(password), user_id),
            )
        connection.commit()

    def update_account(self, user_id, username, password=None, theme=None, avatar_data=None, avatar_mime=None):
        connection = self.database.ensure_schema()
        assignments = ["username = %s"]
        values = [username]
        if password is not None:
            assignments.append("password_hash = %s")
            values.append(generate_password_hash(password))
        if theme is not None:
            assignments.append("theme = %s")
            values.append(theme)
        if avatar_data is not None and avatar_mime is not None:
            assignments.extend(["avatar_data = %s", "avatar_mime = %s"])
            values.extend([avatar_data, avatar_mime])
        values.append(user_id)
        with connection.cursor() as cursor:
            cursor.execute(
                f"UPDATE app_users SET {', '.join(assignments)} WHERE id = %s",
                values,
            )
        connection.commit()

    def get_avatar(self, user_id):
        connection = self.database.ensure_schema()
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT avatar_data, avatar_mime FROM app_users WHERE id = %s",
                (user_id,),
            )
            return cursor.fetchone()


class HistoryRepository:
    """Stores, lists, and removes history for the current user."""

    def __init__(self, database):
        self.database = database

    def list_for_user(self, user_id, limit=30):
        connection = self.database.ensure_schema()
        with connection.cursor() as cursor:
            cursor.execute(
                """SELECT id, original_text, tone, audience, custom_instruction, converted_text, created_at
                   FROM conversion_history WHERE user_id = %s
                   ORDER BY created_at DESC, id DESC LIMIT %s""",
                (user_id, limit),
            )
            rows = cursor.fetchall()
        for row in rows:
            if isinstance(row["created_at"], datetime):
                row["created_at"] = row["created_at"].strftime("%Y-%m-%d %H:%M")
        return rows

    def save(self, user_id, original_text, tone, converted_text, audience="unspecified", custom_instruction=""):
        connection = self.database.ensure_schema()
        with connection.cursor() as cursor:
            cursor.execute(
                "INSERT INTO conversion_history "
                "(user_id, original_text, tone, audience, custom_instruction, converted_text) "
                "VALUES (%s, %s, %s, %s, %s, %s)",
                (user_id, original_text, tone, audience, custom_instruction, converted_text),
            )
        connection.commit()

    def delete_for_user(self, user_id, history_ids):
        if not history_ids:
            return 0
        connection = self.database.ensure_schema()
        placeholders = ", ".join(["%s"] * len(history_ids))
        with connection.cursor() as cursor:
            cursor.execute(
                f"DELETE FROM conversion_history WHERE user_id = %s AND id IN ({placeholders})",
                (user_id, *history_ids),
            )
            deleted_count = cursor.rowcount
        connection.commit()
        return deleted_count


@dataclass(frozen=True)
class UploadedSource:
    """Validated upload data passed from the web layer to Gemini."""

    filename: str
    data: bytes
    mime_type: str
    kind: str
    extension: str


class UploadValidationError(ValueError):
    """A user-correctable issue with an uploaded file."""


class UploadProcessor:
    """Validates upload size, format signatures, and text encodings."""

    TEXT_EXTENSIONS = {".txt", ".md", ".csv", ".html", ".htm", ".xml"}

    def __init__(self, max_bytes=10 * 1024 * 1024):
        self.max_bytes = max_bytes
        self.supported_uploads = self._build_supported_uploads()

    def _build_supported_uploads(self):
        legacy_office = lambda data: data.startswith(b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1")
        zip_document = lambda data: data.startswith(b"PK\x03\x04")
        heif = lambda data: data[4:8] == b"ftyp" and data[8:12] in {
            b"heic", b"heix", b"hevc", b"hevx", b"mif1", b"msf1",
        }
        return {
            ".pdf": ("application/pdf", "document", lambda data: data.startswith(b"%PDF-")),
            ".png": ("image/png", "image", lambda data: data.startswith(b"\x89PNG\r\n\x1a\n")),
            ".jpg": ("image/jpeg", "image", lambda data: data.startswith(b"\xff\xd8\xff")),
            ".jpeg": ("image/jpeg", "image", lambda data: data.startswith(b"\xff\xd8\xff")),
            ".webp": ("image/webp", "image", lambda data: data.startswith(b"RIFF") and data[8:12] == b"WEBP"),
            ".heic": ("image/heic", "image", heif),
            ".heif": ("image/heif", "image", heif),
            ".docx": ("application/vnd.openxmlformats-officedocument.wordprocessingml.document", "document", zip_document),
            ".doc": ("application/msword", "document", legacy_office),
            ".dotx": ("application/vnd.openxmlformats-officedocument.wordprocessingml.template", "document", zip_document),
            ".odt": ("application/vnd.oasis.opendocument.text", "document", zip_document),
            ".pptx": ("application/vnd.openxmlformats-officedocument.presentationml.presentation", "document", zip_document),
            ".ppt": ("application/vnd.ms-powerpoint", "document", legacy_office),
            ".odp": ("application/vnd.oasis.opendocument.presentation", "document", zip_document),
            ".xlsx": ("application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", "document", zip_document),
            ".xls": ("application/vnd.ms-excel", "document", legacy_office),
            ".ods": ("application/vnd.oasis.opendocument.spreadsheet", "document", zip_document),
            ".txt": ("text/plain", "document", self.is_text_upload),
            ".md": ("text/markdown", "document", self.is_text_upload),
            ".csv": ("text/csv", "document", self.is_text_upload),
            ".html": ("text/html", "document", self.is_text_upload),
            ".htm": ("text/html", "document", self.is_text_upload),
            ".xml": ("application/xml", "document", self.is_text_upload),
        }

    @staticmethod
    def is_text_upload(data):
        if b"\x00" in data:
            return False
        for encoding in ("utf-8-sig", "cp932"):
            try:
                data.decode(encoding)
                return True
            except UnicodeDecodeError:
                continue
        return False

    @staticmethod
    def normalize_text_upload(data):
        for encoding in ("utf-8-sig", "cp932"):
            try:
                return data.decode(encoding).encode("utf-8")
            except UnicodeDecodeError:
                continue
        raise UploadValidationError("テキストファイルを読み取れません。UTF-8またはShift-JIS形式にしてください。")

    def process(self, source_file):
        raw_filename = source_file.filename if source_file and source_file.filename else ""
        if not raw_filename:
            return None

        raw_basename = raw_filename.replace("\\", "/").rsplit("/", 1)[-1]
        extension = os.path.splitext(raw_basename)[1].lower()
        filename = secure_filename(raw_filename) or f"uploaded-file{extension}"
        upload_info = self.supported_uploads.get(extension)
        if upload_info is None:
            raise UploadValidationError("対応しているPDF・画像・Office文書・テキスト形式のファイルを選んでください。")

        mime_type, kind, validate_signature = upload_info
        data = source_file.stream.read(self.max_bytes + 1)
        if len(data) > self.max_bytes:
            raise UploadValidationError("アップロードできるファイルは10MBまでです。")
        if not data:
            raise UploadValidationError("空のファイルは変換できません。")
        if not validate_signature(data):
            raise UploadValidationError("ファイルの内容を確認できません。対応形式のファイルを選び直してください。")
        if extension in self.TEXT_EXTENSIONS:
            data = self.normalize_text_upload(data)

        return UploadedSource(filename, data, mime_type, kind, extension)


class GeminiTextConverter:
    """Builds a style-aware prompt and manages temporary Gemini file uploads."""

    def __init__(self, tones, audiences, audience_guidance):
        self.tones = tones
        self.audiences = audiences
        self.audience_guidance = audience_guidance

    def convert(self, original_text, tone, audience="unspecified", upload=None, custom_instruction=""):
        api_key = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
        if not api_key or api_key == "your_gemini_api_key_here":
            raise ValueError("GEMINI_API_KEY is not configured")

        client = genai.Client(api_key=api_key)
        instructions = (
            "あなたは日本語の文章編集アシスタントです。入力文の意味や事実を変えずに整えてください。\n"
            "次の2つの条件を両方とも文章に反映してください。片方だけを優先して、もう片方を無視しないでください。\n"
            f"<変換トーン>{self.tones[tone]}</変換トーン>\n"
            f"<相手・目的>{self.audiences[audience]}</相手・目的>\n"
            f"<相手・目的に合わせた表現>{self.audience_guidance[audience]}</相手・目的に合わせた表現>\n"
            f"<自由入力の追加指定>{custom_instruction or 'なし'}</自由入力の追加指定>\n"
            "指定が異なる場合も、それぞれの特徴を組み合わせた自然な日本語にしてください。"
            "自由入力にはトーンや相手、目的などの希望が含まれる場合があります。選択肢を補足・具体化し、矛盾するときは具体的な指示を優先してください。"
            "入力にない事実や情報は追加しないでください。"
            "説明や前置きは付けず、変換後の文章だけを返してください。\n"
        )

        uploaded_file = None
        temp_path = None
        try:
            if upload is not None:
                with tempfile.NamedTemporaryFile(suffix=upload.extension, delete=False) as temp_file:
                    temp_file.write(upload.data)
                    temp_path = temp_file.name
                uploaded_file = client.files.upload(
                    file=temp_path,
                    config={"mime_type": upload.mime_type},
                )
                os.unlink(temp_path)
                temp_path = None
                if not uploaded_file.uri:
                    raise ValueError("Gemini did not return an uploaded file URI")
                prompt = instructions + "添付ファイルに含まれる文章を、内容を保って変換してください。"
                if original_text:
                    prompt += f"\n\n<入力された文章>\n{original_text}\n</入力された文章>"
                    prompt += "\n添付ファイルと入力文の両方を変換対象として扱い、内容を保って出力してください。"
                input_contents = [
                    {"type": upload.kind, "uri": uploaded_file.uri, "mime_type": upload.mime_type},
                    {"type": "text", "text": prompt},
                ]
            else:
                input_contents = instructions + f"\n<変換対象>\n{original_text}\n</変換対象>"

            interaction = client.interactions.create(
                model=os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite"),
                input=input_contents,
            )
            return (interaction.output_text or "").strip()
        finally:
            if temp_path and os.path.exists(temp_path):
                os.unlink(temp_path)
            if uploaded_file is not None and uploaded_file.name:
                try:
                    client.files.delete(name=uploaded_file.name)
                except Exception:
                    current_app.logger.warning("Could not delete temporary Gemini upload", exc_info=True)
