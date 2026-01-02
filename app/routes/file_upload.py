import os
from flask import render_template, request, send_file, current_app
from app.ext.routes import blueprint
from werkzeug.utils import secure_filename
from cryptography.hazmat.primitives.ciphers import (
    Cipher, algorithms, modes
)
from cryptography.hazmat.backends import default_backend
from app.models.file_uploads import FileUploads
from app.ext.db import db

MAX_CHUNCK_SIZE = 64 * 1024 # 64 KB
NONCE_SIZE = 12
TAG_SIZE = 16

def generate_key():
    key = nonce =  ''
    if not os.path.exists('secret.key'):
        with open('secret.key', 'wb') as key_file:
            key_file.write(os.urandom(32))
            key_file.write(os.urandom(12))
    with open('secret.key', 'rb') as key_file:
        key = key_file.read(32)
        nonce = key_file.read(12)
    return key, nonce

KEY, NONCE = generate_key()

@blueprint.route('/')
def index():
    page = request.args.get('page', 1, type=int)
    per_page = min(request.args.get("per_page", 30, type=int), 31)
    pagination = FileUploads.query.paginate(page=page, per_page=per_page, error_out=False)

    return render_template("file_uploads/index.html", files=pagination.items, pagination=pagination)

@blueprint.route('/upload', methods=['POST'])
def upload(filename=None):
    page = request.args.get('page', 1, type=int)
    per_page = min(request.args.get("per_page", 10, type=int), 31)
    file = request.files.get("file")

    if not file:
        return render_template("file_uploads/index.html", error='Please upload a file.')

    CIPHER = Cipher(
        algorithms.AES(KEY),
        modes.GCM(NONCE),
        backend=default_backend()
    )
    ENCRYPTOR = CIPHER.encryptor()

    filename = secure_filename(file.filename)
    path = os.path.join('uploads', filename)

    with open(path, 'wb') as fout:
        fout.write(NONCE)
        while True:
            chunck = file.read(MAX_CHUNCK_SIZE)
            if not chunck:
                break
            ciphertext = ENCRYPTOR.update(chunck)
            fout.write(ciphertext)
        fout.write(ENCRYPTOR.finalize())
        fout.write(ENCRYPTOR.tag)

    record = FileUploads()
    record.file_name = filename
    record.file_path = path
    db.session.add(record)
    db.session.commit()

    pagination = FileUploads.query.paginate(page=page, per_page=per_page, error_out=False)
    data = pagination.items
    files = []
    
    return render_template("file_uploads/index.html", files=files)

@blueprint.route('/download/<filename>')
def download(filename):
    path = os.path.join('uploads', filename)
    if not os.path.exists(path):
        return render_template("file_uploads/index.html", error='File not found in the server.')
    
    if os.path.exists(os.path.join('uploads', 'temp_'+filename)):
        return send_file('../uploads/temp_'+filename , as_attachment=True)

    with open(path, 'rb') as fin, open('uploads/temp_'+filename, 'wb') as fout:
        NONCE = fin.read(NONCE_SIZE)

        fin.seek(-TAG_SIZE, 2)
        TAG = fin.read(TAG_SIZE)

        # Go back to start of encrypted_data
        fin.seek(NONCE_SIZE)

        CIPHER = Cipher(
            algorithms.AES(KEY),
            modes.GCM(NONCE,TAG),
            backend=default_backend()
        )

        DECRYPTOR = CIPHER.decryptor()

        remaining = fin.tell()
        file_size = fin.seek(0, 2)
        encrypted_data_size = file_size - NONCE_SIZE - TAG_SIZE
        fin.seek(NONCE_SIZE)

        while encrypted_data_size > 0:
            read_len = min(MAX_CHUNCK_SIZE, encrypted_data_size)
            chunck = fin.read(read_len)
            encrypted_data_size -= len(chunck)
            fout.write(DECRYPTOR.update(chunck))
        fout.write(DECRYPTOR.finalize())

    return send_file('../uploads/temp_'+filename, as_attachment=True)