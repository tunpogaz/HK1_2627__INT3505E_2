from functools import wraps
from flask import jsonify, request
from flask_jwt_extended import get_jwt, verify_jwt_in_request

REVOKED_TOKEN_JTIS: set[str] = set()


def problem_details(
    status: int,
    title: str,
    detail: str,
    code: str | None = None,
    instance: str | None = None,
    errors: dict | None = None,
):
    payload: dict = {
        "type": f"https://api.social.net/errors/{code.lower().replace('_', '-') if code else 'error'}",
        "title": title,
        "status": status,
        "detail": detail,
        "instance": instance or request.path,
    }
    if code:
        payload["code"] = code
    if errors:
        payload["errors"] = errors
    return jsonify(payload), status, {"Content-Type": "application/problem+json"}


def configure_jwt_callbacks(jwt) -> None:
    @jwt.token_in_blocklist_loader
    def check_if_token_revoked(_jwt_header, jwt_payload: dict) -> bool:
        return jwt_payload.get("jti") in REVOKED_TOKEN_JTIS

    @jwt.expired_token_loader
    def expired_token_callback(_jwt_header, jwt_payload: dict):
        return problem_details(
            status=401,
            title="Token Expired",
            detail=f"Token loại '{jwt_payload.get('type', 'token')}' đã hết hạn. Vui lòng refresh hoặc đăng nhập lại.",
            code="TOKEN_EXPIRED",
        )

    @jwt.invalid_token_loader
    def invalid_token_callback(_reason: str):
        return problem_details(
            status=401,
            title="Invalid Token",
            detail="Token không hợp lệ hoặc chữ ký số không chính xác.",
            code="TOKEN_INVALID",
        )

    @jwt.unauthorized_loader
    def unauthorized_callback(_reason: str):
        return problem_details(
            status=401,
            title="Unauthorized",
            detail="Thiếu thông tin chứng thực Bearer token trong header Authorization.",
            code="TOKEN_MISSING",
        )

    @jwt.revoked_token_loader
    def revoked_token_callback(_jwt_header, _jwt_payload: dict):
        return problem_details(
            status=401,
            title="Token Revoked",
            detail="Token này đã bị thu hồi. Vui lòng đăng nhập lại.",
            code="TOKEN_REVOKED",
        )


def require_roles(*allowed_roles: str):
    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            verify_jwt_in_request()
            user_roles = set(get_jwt().get("roles", []))
            if not user_roles.intersection(set(allowed_roles)):
                return problem_details(
                    status=403,
                    title="Forbidden Role",
                    detail=f"Tài khoản cần có một trong các vai trò: {list(allowed_roles)}.",
                    code="INSUFFICIENT_ROLE",
                )
            return fn(*args, **kwargs)

        return wrapper

    return decorator


def require_scopes(*needed_scopes: str):
    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            verify_jwt_in_request()
            granted_scopes = set(get_jwt().get("scopes", []))
            needed = set(needed_scopes)
            if not needed.issubset(granted_scopes):
                missing = sorted(needed.difference(granted_scopes))
                return problem_details(
                    status=403,
                    title="Insufficient Scope",
                    detail=f"Token thiếu scope bắt buộc: {missing}.",
                    code="INSUFFICIENT_SCOPE",
                )
            return fn(*args, **kwargs)

        return wrapper

    return decorator


def check_post_access_policy(
    post, current_user_id: int, user_roles: list[str], is_friend: bool = False
) -> tuple[bool, str]:
    if post.visibility == "public":
        return True, "OK"
    if "admin" in user_roles:
        return True, "OK"
    if post.author_id == current_user_id:
        return True, "OK"
    if post.visibility == "friends_only":
        if is_friend:
            return True, "OK"
        return False, "Bài viết này chỉ hiển thị cho bạn bè của tác giả."
    if post.visibility == "private":
        return False, "Bài viết này ở chế độ riêng tư, chỉ tác giả mới có quyền xem."
    return False, "Không có quyền truy cập bài viết này."


def check_post_write_policy(post, current_user_id: int, user_roles: list[str]) -> tuple[bool, str]:
    if "admin" in user_roles:
        return True, "OK"
    if post.author_id == current_user_id:
        return True, "OK"
    return False, "Bạn không có quyền chỉnh sửa hoặc xóa bài viết của người khác."
