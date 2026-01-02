from app.ext.db import db

class FileUploads(db.Model):
    __tablename__ = 'tbl_files_uploads'

    id = db.Column(db.Integer, primary_key=True)
    file_name = db.Column(db.String(300), nullable=False)
    file_path = db.Column(db.String(500), nullable=False)