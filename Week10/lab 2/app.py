from datetime import timedelta
import os

from flask import Flask, jsonify, request
from flask_jwt_extended import (
    JWTManager,
    create_access_token,
    create_refresh_token,
    get_jwt,
    get_jwt_identity,
    jwt_required,
)
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from flask_talisman import Talisman
import jwt as pyjwt
from marshmallow import ValidationError
from sqlalchemy import select

from auth import (
    REVOKED_TOKEN_JTIS,
    check_post_access_policy,
    check_post_write_policy,
    configure_jwt_callbacks,
    problem_details,
    require_scopes,
)
from models import Friendship, Post, User, db
from schemas import LoginSchema, PostCreateSchema, PostUpdateSchema

login_schema = LoginSchema()
post_create_schema = PostCreateSchema()
post_update_schema = PostUpdateSchema()


def _require_env(name: str) -> str:
    val = os.environ.get(name, "").strip()
    if not val:
        raise RuntimeError(
            f"Missing required environment variable '{name}'. "
            "Hãy cấu hình biến môi trường trước khi khởi động service."
        )
    return val


def _validate_json_payload(schema):
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return None, problem_details(
            status=400,
            title="Invalid JSON Payload",
            detail="Request body phải là một JSON object hợp lệ.",
            code="INVALID_PAYLOAD",
        )
    try:
        return schema.load(payload), None
    except ValidationError as err:
        return None, problem_details(
            status=400,
            title="Validation Error",
            detail="Dữ liệu đầu vào không hợp lệ.",
            code="VALIDATION_ERROR",
            errors=err.messages,
        )


def _get_post_or_404(post_id: int):
    post = db.session.get(Post, post_id)
    if not post:
        return None, problem_details(
            status=404,
            title="Post Not Found",
            detail=f"Không tìm thấy bài viết với mã ID={post_id}.",
            code="POST_NOT_FOUND",
        )
    return post, None


def _authorize_post_write(post_id: int):
    post, err_resp = _get_post_or_404(post_id)
    if err_resp:
        return None, err_resp

    current_user_id = int(get_jwt_identity())
    user_roles = get_jwt().get("roles", [])
    allowed, reason = check_post_write_policy(post, current_user_id, user_roles)
    if not allowed:
        return None, problem_details(
            status=403,
            title="Forbidden Resource",
            detail=reason,
            code="BOLA_ACCESS_DENIED",
        )
    return post, None


def _is_friend(user_id: int, other_id: int) -> bool:
    friendship = db.session.scalar(
        select(Friendship).filter(
            ((Friendship.user_id == user_id) & (Friendship.friend_id == other_id))
            | ((Friendship.user_id == other_id) & (Friendship.friend_id == user_id))
        )
    )
    return friendship is not None


def _build_user_claims(user: User) -> dict:
    return {
        "roles": user.get_roles_list(),
        "scopes": user.get_scopes_list(),
        "email": user.email,
    }


def _client_key_for_secret(jwt_secret: str) -> str:
    auth_header = request.headers.get("Authorization", "")
    if auth_header.startswith("Bearer "):
        token = auth_header[7:].strip()
        try:
            claims = pyjwt.decode(
                token,
                jwt_secret,
                algorithms=["HS256"],
                options={"require": ["sub", "exp"]},
            )
            if claims.get("jti") not in REVOKED_TOKEN_JTIS:
                return f"u:{claims['sub']}"
        except (pyjwt.PyJWTError, KeyError, TypeError):
            pass
    return f"ip:{get_remote_address()}"


def seed_database() -> None:
    db.create_all()
    if db.session.scalar(select(User).limit(1)):
        return

    alice = User(
        username="alice_dev",
        email="alice@vnu.edu.vn",
        roles="user",
        scopes="posts:read,posts:write,profile",
    )
    alice.set_password("AlicePass123!")

    bob = User(
        username="bob_security",
        email="bob@vnu.edu.vn",
        roles="user",
        scopes="posts:read,posts:write,profile",
    )
    bob.set_password("BobPass123!")

    admin = User(
        username="admin_root",
        email="admin@vnu.edu.vn",
        roles="admin,user",
        scopes="posts:read,posts:write,admin:all,profile",
    )
    admin.set_password("AdminMaster2026!")

    guest = User(
        username="guest_user",
        email="guest@vnu.edu.vn",
        roles="guest",
        scopes="profile",
    )
    guest.set_password("GuestPass123!")

    db.session.add_all([alice, bob, admin, guest])
    db.session.commit()

    p1 = Post(
        title="Chào mừng đến với Mạng xã hội UET",
        content="Bài viết công khai của Alice.",
        visibility="public",
        tags="welcome,social",
        author_id=alice.id,
    )
    p2 = Post(
        title="Nhật ký bí mật cá nhân của Alice",
        content="Nội dung riêng tư của Alice.",
        visibility="private",
        tags="secret,private",
        author_id=alice.id,
    )
    p3 = Post(
        title="OAuth 2.0 & JWT Security",
        content="Bài viết phân tích bảo mật API của Bob.",
        visibility="public",
        tags="oauth,jwt,security",
        author_id=bob.id,
    )
    p4 = Post(
        title="Ghi chú riêng tư của Bob",
        content="Ghi chú riêng tư của Bob.",
        visibility="private",
        tags="private,finance",
        author_id=bob.id,
    )

    db.session.add_all([p1, p2, p3, p4])
    db.session.commit()


def create_app(test_config: dict | None = None) -> Flask:
    flask_secret = _require_env("FLASK_SECRET_KEY")
    jwt_secret = _require_env("JWT_SECRET_KEY")
    database_url = os.environ.get("DATABASE_URL", "sqlite:///social_network.db")
    ratelimit_storage = os.environ.get("RATELIMIT_STORAGE_URI", "memory://")
    force_https = os.environ.get("FORCE_HTTPS", "false").lower() == "true"

    app = Flask(__name__)
    app.config.update(
        DEBUG=False,
        TESTING=False,
        PROPAGATE_EXCEPTIONS=False,
        MAX_CONTENT_LENGTH=1 * 1024 * 1024,
        SECRET_KEY=flask_secret,
        JWT_SECRET_KEY=jwt_secret,
        JWT_ACCESS_TOKEN_EXPIRES=timedelta(minutes=15),
        JWT_REFRESH_TOKEN_EXPIRES=timedelta(days=30),
        JWT_ALGORITHM="HS256",
        JWT_DECODE_ALGORITHMS=["HS256"],
        SQLALCHEMY_DATABASE_URI=database_url,
        SQLALCHEMY_TRACK_MODIFICATIONS=False,
        RATELIMIT_HEADERS_ENABLED=True,
        RATELIMIT_STORAGE_URI=ratelimit_storage,
    )
    if test_config:
        app.config.update(test_config)

    Talisman(
        app,
        force_https=force_https,
        strict_transport_security=True,
        strict_transport_security_max_age=31536000,
        strict_transport_security_include_subdomains=True,
        content_security_policy={"default-src": "'none'"},
        x_content_type_options=True,
        frame_options="DENY",
        session_cookie_secure=force_https,
        session_cookie_http_only=True,
    )

    @app.after_request
    def harden_response_headers(resp):
        if request.path.startswith("/api/v1/auth") or request.path == "/api/v1/me":
            resp.cache_control.no_store = True
        resp.headers.pop("Server", None)
        return resp

    limiter = Limiter(
        key_func=lambda: _client_key_for_secret(app.config["JWT_SECRET_KEY"]),
        app=app,
        storage_uri=app.config["RATELIMIT_STORAGE_URI"],
        default_limits=["200/hour", "50/minute"],
        headers_enabled=True,
    )
    app.limiter = limiter

    db.init_app(app)
    jwt = JWTManager(app)
    configure_jwt_callbacks(jwt)

    @app.errorhandler(404)
    def handle_not_found(_err):
        return problem_details(
            status=404,
            title="Not Found",
            detail="Endpoint không tồn tại.",
            code="NOT_FOUND",
        )

    @app.errorhandler(405)
    def handle_method_not_allowed(_err):
        return problem_details(
            status=405,
            title="Method Not Allowed",
            detail=f"Phương thức {request.method} không được hỗ trợ cho endpoint này.",
            code="METHOD_NOT_ALLOWED",
        )

    @app.errorhandler(413)
    def handle_payload_too_large(_err):
        return problem_details(
            status=413,
            title="Payload Too Large",
            detail="Kích thước request body vượt quá giới hạn cho phép.",
            code="PAYLOAD_TOO_LARGE",
        )

    @app.errorhandler(429)
    def handle_rate_limit_exceeded(err):
        resp, status, headers = problem_details(
            status=429,
            title="Too Many Requests",
            detail="Bạn đã gửi quá nhiều request. Vui lòng thử lại sau.",
            code="RATE_LIMIT_EXCEEDED",
        )
        for k, v in err.get_headers():
            if k.lower() != "content-type":
                resp.headers[k] = v
        return resp, status, headers

    @app.errorhandler(500)
    def handle_internal_error(_err):
        return problem_details(
            status=500,
            title="Internal Server Error",
            detail="Đã xảy ra lỗi hệ thống nội bộ.",
            code="INTERNAL_ERROR",
        )

    @app.get("/healthz")
    @limiter.exempt
    def healthz():
        return jsonify({"status": "healthy", "service": "week10-lab2-secure-api"}), 200

    @app.post("/api/v1/auth/login")
    @limiter.limit("5/minute;20/hour", key_func=get_remote_address)
    def login():
        data, err_resp = _validate_json_payload(login_schema)
        if err_resp:
            return err_resp

        email = data["email"].strip().lower()
        password = data["password"]

        user = db.session.scalar(select(User).filter_by(email=email))
        if not user or not user.check_password(password):
            return problem_details(
                status=401,
                title="Authentication Failed",
                detail="Email hoặc mật khẩu không chính xác.",
                code="INVALID_CREDENTIALS",
            )

        if not user.is_active:
            return problem_details(
                status=403,
                title="Account Disabled",
                detail="Tài khoản của bạn đã bị vô hiệu hóa.",
                code="ACCOUNT_DISABLED",
            )

        claims = _build_user_claims(user)
        uid_str = str(user.id)
        return (
            jsonify(
                {
                    "accessToken": create_access_token(identity=uid_str, additional_claims=claims),
                    "refreshToken": create_refresh_token(
                        identity=uid_str, additional_claims={"scopes": ["offline_access"]}
                    ),
                    "tokenType": "Bearer",
                    "expiresIn": 900,
                    "user": user.to_public_dto(),
                }
            ),
            200,
        )

    @app.post("/api/v1/auth/refresh")
    @limiter.limit("20/minute")
    @jwt_required(refresh=True)
    def refresh_token():
        jwt_data = get_jwt()
        if jwt_data.get("type") != "refresh":
            return problem_details(
                status=403,
                title="Invalid Token Type",
                detail="Endpoint này chỉ chấp nhận token loại 'refresh'.",
                code="INVALID_TOKEN_TYPE",
            )

        REVOKED_TOKEN_JTIS.add(jwt_data.get("jti"))
        user = db.session.get(User, int(get_jwt_identity()))
        if not user or not user.is_active:
            return problem_details(
                status=401,
                title="User Unavailable",
                detail="Người dùng không tồn tại hoặc đã bị khóa.",
                code="USER_INACTIVE",
            )

        claims = _build_user_claims(user)
        uid_str = str(user.id)
        return (
            jsonify(
                {
                    "accessToken": create_access_token(identity=uid_str, additional_claims=claims),
                    "refreshToken": create_refresh_token(
                        identity=uid_str, additional_claims={"scopes": ["offline_access"]}
                    ),
                    "tokenType": "Bearer",
                    "expiresIn": 900,
                }
            ),
            200,
        )

    @app.post("/api/v1/auth/logout")
    @limiter.limit("30/minute")
    @jwt_required()
    def logout():
        REVOKED_TOKEN_JTIS.add(get_jwt().get("jti"))
        return jsonify({"message": "Đăng xuất thành công. Token đã được thu hồi."}), 200

    @app.get("/api/v1/me")
    @limiter.limit("30/minute")
    @jwt_required()
    def get_me():
        user = db.session.get(User, int(get_jwt_identity()))
        if not user:
            return problem_details(
                status=404,
                title="User Not Found",
                detail="Không tìm thấy người dùng.",
                code="USER_NOT_FOUND",
            )
        return jsonify(user.to_public_dto()), 200

    @app.get("/api/v1/posts")
    @limiter.limit("30/minute")
    @jwt_required()
    @require_scopes("posts:read")
    def list_posts():
        limit_raw = request.args.get("limit", "20")
        offset_raw = request.args.get("offset", "0")
        try:
            limit = int(limit_raw)
            offset = int(offset_raw)
        except ValueError:
            return problem_details(
                status=400,
                title="Validation Error",
                detail="Tham số 'limit' và 'offset' phải là số nguyên.",
                code="VALIDATION_ERROR",
            )
        if not (1 <= limit <= 50) or offset < 0:
            return problem_details(
                status=400,
                title="Validation Error",
                detail="'limit' phải trong khoảng 1..50 và 'offset' >= 0.",
                code="VALIDATION_ERROR",
            )

        current_user_id = int(get_jwt_identity())
        user_roles = get_jwt().get("roles", [])

        all_posts = db.session.scalars(select(Post).order_by(Post.id.asc())).all()
        visible_posts = []
        for post in all_posts:
            is_friend = post.visibility == "friends_only" and _is_friend(
                current_user_id, post.author_id
            )
            allowed, _ = check_post_access_policy(post, current_user_id, user_roles, is_friend)
            if allowed:
                visible_posts.append(post.to_dto())

        sliced = visible_posts[offset : offset + limit]
        return jsonify({"items": sliced, "total": len(visible_posts), "limit": limit, "offset": offset}), 200

    @app.get("/api/v1/posts/<int:post_id>")
    @limiter.limit("30/minute")
    @jwt_required()
    @require_scopes("posts:read")
    def get_post(post_id: int):
        post, err_resp = _get_post_or_404(post_id)
        if err_resp:
            return err_resp

        current_user_id = int(get_jwt_identity())
        user_roles = get_jwt().get("roles", [])
        is_friend = post.visibility == "friends_only" and _is_friend(
            current_user_id, post.author_id
        )
        allowed, reason = check_post_access_policy(post, current_user_id, user_roles, is_friend)
        if not allowed:
            return problem_details(
                status=403,
                title="Forbidden Resource",
                detail=reason,
                code="BOLA_ACCESS_DENIED",
            )

        return jsonify(post.to_dto()), 200

    @app.post("/api/v1/posts")
    @limiter.limit("10/minute")
    @jwt_required()
    @require_scopes("posts:write")
    def create_post():
        data, err_resp = _validate_json_payload(post_create_schema)
        if err_resp:
            return err_resp

        current_user_id = int(get_jwt_identity())
        new_post = Post(
            title=data["title"].strip(),
            content=data["content"].strip(),
            visibility=data["visibility"],
            tags=data["tags"].strip(),
            author_id=current_user_id,
        )
        db.session.add(new_post)
        db.session.commit()
        return jsonify(new_post.to_dto()), 201

    @app.patch("/api/v1/posts/<int:post_id>")
    @limiter.limit("20/minute")
    @jwt_required()
    @require_scopes("posts:write")
    def update_post(post_id: int):
        post, err_resp = _authorize_post_write(post_id)
        if err_resp:
            return err_resp

        data, val_resp = _validate_json_payload(post_update_schema)
        if val_resp:
            return val_resp

        for field_name in ("title", "content", "visibility", "tags"):
            if field_name in data:
                val = data[field_name]
                setattr(post, field_name, val.strip() if isinstance(val, str) else val)

        db.session.commit()
        return jsonify(post.to_dto()), 200

    @app.delete("/api/v1/posts/<int:post_id>")
    @limiter.limit("20/minute")
    @jwt_required()
    @require_scopes("posts:write")
    def delete_post(post_id: int):
        post, err_resp = _authorize_post_write(post_id)
        if err_resp:
            return err_resp

        db.session.delete(post)
        db.session.commit()
        return jsonify({"deleted": True, "id": post_id}), 200

    return app


if os.environ.get("FLASK_SECRET_KEY") and os.environ.get("JWT_SECRET_KEY"):
    app = create_app()
    limiter = app.limiter
    with app.app_context():
        seed_database()


if __name__ == "__main__":
    application = create_app()
    with application.app_context():
        seed_database()
    host = os.environ.get("FLASK_HOST", "127.0.0.1")
    port = int(os.environ.get("PORT", os.environ.get("FLASK_PORT", "5001")))
    application.run(host=host, port=port, debug=False)
