import os
import re
import secrets
import sqlite3

from flask import Flask, request
from flask_restful import Api, Resource, abort, fields, marshal_with
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy.exc import IntegrityError

app = Flask(__name__)
app.config.update(
    SQLALCHEMY_DATABASE_URI="sqlite:///" + os.path.join(app.root_path, "database.db"),
    MAX_CONTENT_LENGTH=16 * 1024,
    VIDEO_API_TOKEN=os.environ.get("VIDEO_API_TOKEN"),
)
api = Api(app)
db = SQLAlchemy(app, session_options={"expire_on_commit": False})

MAX_SQLITE_INTEGER = 2**63 - 1


class VideoModel(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    views = db.Column(db.Integer, nullable=False)
    likes = db.Column(db.Integer, nullable=False)


@app.cli.command("init-db")
def init_db():
    """Create the video table if it does not exist."""
    db.create_all()


@app.before_request
def authorize_video_writes():
    if request.endpoint != "video" or request.method not in ("PUT", "PATCH", "DELETE"):
        return

    expected = app.config["VIDEO_API_TOKEN"]
    scheme, _, token = request.headers.get("Authorization", "").partition(" ")
    if (
        expected
        and scheme.lower() == "bearer"
        and secrets.compare_digest(token.encode("utf-8"), expected.encode("utf-8"))
    ):
        return

    return {"message": "Bearer token required"}, 401, {"WWW-Authenticate": "Bearer"}


resource_fields = {
    "id": fields.Integer,
    "name": fields.String,
    "views": fields.Integer,
    "likes": fields.Integer,
}


def parse_video_fields(*, require_all=False):
    if request.is_json:
        try:
            data = request.get_json()
        except RecursionError:
            abort(400, message="JSON body is nested too deeply")
        if not isinstance(data, dict):
            abort(400, message="Expected a JSON object")
    elif request.mimetype in ("application/x-www-form-urlencoded", "multipart/form-data"):
        data = request.form
    else:
        abort(415, message="Expected JSON or form data")

    values = {}
    for field in ("name", "views", "likes"):
        if field not in data:
            if require_all:
                abort(400, message=f"{field} is required")
            continue

        value = data[field]
        if field == "name":
            if (
                not isinstance(value, str)
                or not value.strip()
                or len(value) > 100
                or "\x00" in value
                or re.search(r"[\ud800-\udfff]", value)
            ):
                abort(400, message="name must contain 1 to 100 valid characters")
        else:
            if not request.is_json and re.fullmatch(r"[0-9]{1,19}", value):
                value = int(value)
            if type(value) is not int or not 0 <= value <= MAX_SQLITE_INTEGER:
                abort(400, message=f"{field} must be a nonnegative 64-bit integer")

        values[field] = value

    return values


def video_or_404(video_id):
    video = db.session.get(VideoModel, video_id)
    if video is None:
        abort(404, message="Video not found")
    return video


class Video(Resource):
    @marshal_with(resource_fields)
    def get(self, video_id):
        return video_or_404(video_id)

    @marshal_with(resource_fields)
    def put(self, video_id):
        video = VideoModel(id=video_id, **parse_video_fields(require_all=True))
        db.session.add(video)
        try:
            db.session.commit()
        except IntegrityError as error:
            db.session.rollback()
            if getattr(error.orig, "sqlite_errorcode", None) == sqlite3.SQLITE_CONSTRAINT_PRIMARYKEY:
                abort(409, message="Video ID taken")
            raise

        return video, 201

    @marshal_with(resource_fields)
    def patch(self, video_id):
        values = parse_video_fields()
        if values:
            updated = db.session.execute(
                db.update(VideoModel).where(VideoModel.id == video_id).values(**values)
            )
            if updated.rowcount == 0:
                abort(404, message="Video not found")

        video = video_or_404(video_id)
        db.session.commit()
        return video

    def delete(self, video_id):
        deleted = db.session.execute(db.delete(VideoModel).where(VideoModel.id == video_id))
        if deleted.rowcount == 0:
            abort(404, message="Video not found")
        db.session.commit()
        return "", 204


api.add_resource(Video, f"/video/<int(max={MAX_SQLITE_INTEGER}):video_id>", endpoint="video")


if __name__ == "__main__":
    app.run(debug=False)
