import io
import os
import re
import sqlite3
import time
import uuid
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path
from secrets import compare_digest

from flask import Flask, jsonify, request, send_file, send_from_directory
from PIL import Image, ImageOps, UnidentifiedImageError

app = Flask(__name__, static_folder='static')
app.config['MAX_CONTENT_LENGTH'] = 4 * 1024 * 1024
CATEGORIES = ('勉強', '進路', '学校生活', '部活')
CONNECTION = os.getenv('AZURE_STORAGE_CONNECTION_STRING', '').strip()
DATA = Path(os.getenv('STUDYLOOP_DATA', str(Path.home() / 'data' / 'studyloop') if os.getenv('WEBSITE_SITE_NAME') else 'local_data'))
Image.MAX_IMAGE_PIXELS = 12_000_000


@lru_cache(maxsize=1)
def table():
    from azure.data.tables import TableServiceClient
    service = TableServiceClient.from_connection_string(CONNECTION)
    return service.create_table_if_not_exists('StudyLoopPosts')


@lru_cache(maxsize=1)
def blobs():
    from azure.storage.blob import BlobServiceClient
    from azure.core.exceptions import ResourceExistsError
    client = BlobServiceClient.from_connection_string(CONNECTION).get_container_client('studyloop-images')
    try:
        client.create_container()  # private container by default
    except ResourceExistsError:
        pass
    return client


def database():
    DATA.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(DATA / 'posts.db', timeout=10)
    db.row_factory = sqlite3.Row
    db.execute('CREATE TABLE IF NOT EXISTS posts (id TEXT PRIMARY KEY, nickname TEXT, category TEXT, grade TEXT, title TEXT, body TEXT, created TEXT, image TEXT)')
    return db


def public_post(row):
    return {k: row.get(k, '') for k in ('id', 'nickname', 'category', 'grade', 'title', 'body', 'created', 'image')}


def list_posts():
    if CONNECTION:
        # RowKey begins with reverse timestamp, so ascending Table order is newest first.
        rows = table().query_entities("PartitionKey eq 'posts'", results_per_page=100)
        from itertools import islice
        return [public_post(dict(r)) for r in islice(rows, 100)]
    db = database()
    try:
        return [public_post(dict(r)) for r in db.execute('SELECT * FROM posts ORDER BY id LIMIT 100')]
    finally:
        db.close()


def save_post(post):
    if CONNECTION:
        table().create_entity({'PartitionKey': 'posts', 'RowKey': post['id'], **post})
    else:
        db = database()
        try:
            with db:
                db.execute('INSERT INTO posts VALUES (:id,:nickname,:category,:grade,:title,:body,:created,:image)', post)
        finally:
            db.close()


def save_image(file, key):
    try:
        if len(file.read(3 * 1024 * 1024 + 1)) > 3 * 1024 * 1024:
            raise ValueError('画像は3MB以内にしてください。')
        file.seek(0)
        with Image.open(file) as original:
            if original.format not in ('JPEG', 'PNG', 'WEBP'):
                raise ValueError('JPEG・PNG・WebP画像のみ投稿できます。')
            if original.width * original.height > 12_000_000:
                raise ValueError('画像の解像度が大きすぎます。')
            img = ImageOps.exif_transpose(original).convert('RGB')
            img.thumbnail((1200, 1200))
            clean = Image.new('RGB', img.size)
            clean.paste(img)
            out = io.BytesIO()
            clean.save(out, format='JPEG', quality=85)
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError) as exc:
        raise ValueError('画像を読み込めませんでした。') from exc
    name = key + '.jpg'
    if CONNECTION:
        from azure.storage.blob import ContentSettings
        blobs().upload_blob(name, out.getvalue(), content_settings=ContentSettings(content_type='image/jpeg'))
    else:
        (DATA / 'images').mkdir(parents=True, exist_ok=True)
        (DATA / 'images' / name).write_bytes(out.getvalue())
    return name


def delete_image(name):
    if not name:
        return
    if CONNECTION:
        from azure.core.exceptions import ResourceNotFoundError
        try:
            blobs().delete_blob(name)
        except ResourceNotFoundError:
            pass
    else:
        (DATA / 'images' / name).unlink(missing_ok=True)


@app.after_request
def headers(response):
    response.headers['X-Content-Type-Options'] = 'nosniff'
    response.headers['Referrer-Policy'] = 'no-referrer'
    response.headers['X-Frame-Options'] = 'DENY'
    response.headers['Content-Security-Policy'] = "default-src 'self'; img-src 'self' blob:; style-src 'self'; script-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'"
    if request.path.startswith('/api/'):
        response.headers['Cache-Control'] = 'no-store'
    return response


@app.get('/')
def home():
    return send_from_directory(app.static_folder, 'index.html')


@app.get('/style.css')
@app.get('/app.js')
def assets():
    return send_from_directory(app.static_folder, request.path.lstrip('/'))


@app.get('/api/posts')
def posts():
    return jsonify(posts=list_posts(), storage='azure' if CONNECTION else 'local', code_required=bool(os.getenv('POST_CODE')))


@app.post('/api/posts')
def create_post():
    code = os.getenv('POST_CODE', '')
    if code and not compare_digest(request.form.get('code', '').encode(), code.encode()):
        return jsonify(error='投稿コードが違います。'), 403
    values = {k: request.form.get(k, '').strip() for k in ('nickname', 'category', 'grade', 'title', 'body')}
    values['nickname'] = values['nickname'] or '名無しの高校生'
    if values['category'] not in CATEGORIES or values['grade'] not in ('高校1年', '高校2年', '高校3年', '指定なし'):
        return jsonify(error='カテゴリと学年を選択してください。'), 400
    if not 1 <= len(values['title']) <= 60 or not 1 <= len(values['body']) <= 800 or len(values['nickname']) > 20:
        return jsonify(error='タイトル・本文・ニックネームの文字数を確認してください。'), 400
    if request.form.get('agree') != 'yes':
        return jsonify(error='投稿ルールに同意してください。'), 400
    # Reverse timestamp plus random suffix; newer items have smaller keys.
    key = f'{9999999999999 - int(time.time() * 1000):013d}-{uuid.uuid4().hex}'
    image = ''
    file = request.files.get('image')
    if file and file.filename:
        try:
            image = save_image(file, key)
        except ValueError as exc:
            return jsonify(error=str(exc)), 400
    post = dict(values, id=key, created=datetime.now(timezone.utc).isoformat(), image=image)
    try:
        save_post(post)
    except Exception:
        if image:
            delete_image(image)
        raise
    return jsonify(post=post), 201


@app.get('/images/<name>')
def image(name):
    if not re.fullmatch(r'\d{13}-[a-f0-9]{32}\.jpg', name):
        return '', 404
    if CONNECTION:
        from azure.core.exceptions import ResourceNotFoundError
        try:
            data = blobs().download_blob(name).readall()
        except ResourceNotFoundError:
            return '', 404
        return send_file(io.BytesIO(data), mimetype='image/jpeg', max_age=3600)
    return send_from_directory(DATA.resolve() / 'images', name, mimetype='image/jpeg')


@app.delete('/api/posts/<key>')
def remove_post(key):
    secret = os.getenv('ADMIN_KEY', '')
    if not secret or not compare_digest(request.headers.get('X-Admin-Key', '').encode(), secret.encode()):
        return jsonify(error='管理者認証が必要です。'), 403
    if not re.fullmatch(r'\d{13}-[a-f0-9]{32}', key):
        return jsonify(error='投稿がありません。'), 404
    if CONNECTION:
        from azure.core.exceptions import ResourceNotFoundError
        try:
            row = table().get_entity('posts', key)
            delete_image(row.get('image', ''))
            table().delete_entity('posts', key)
        except ResourceNotFoundError:
            return jsonify(error='投稿がありません。'), 404
    else:
        db = database()
        try:
            with db:
                row = db.execute('SELECT image FROM posts WHERE id=?', (key,)).fetchone()
                if not row:
                    return jsonify(error='投稿がありません。'), 404
                delete_image(row['image'])
                db.execute('DELETE FROM posts WHERE id=?', (key,))
        finally:
            db.close()
    return jsonify(ok=True)


@app.errorhandler(413)
def too_large(_):
    return jsonify(error='ファイルが大きすぎます。画像は3MB以内にしてください。'), 413


@app.errorhandler(500)
def server_error(_):
    return jsonify(error='サーバーでエラーが発生しました。管理者に連絡してください。'), 500


if __name__ == '__main__':
    app.run(host='127.0.0.1', port=5000)
