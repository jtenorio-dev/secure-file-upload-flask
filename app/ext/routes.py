from flask import Blueprint
import os

blueprint = Blueprint('file_upload', __name__)

def init(app):
    import app.routes as _
    app.register_blueprint(blueprint)