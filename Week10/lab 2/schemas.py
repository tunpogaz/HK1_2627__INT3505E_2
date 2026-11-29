from marshmallow import Schema, fields, validate, validates, ValidationError, RAISE


class StrictString(fields.String):
    def _deserialize(self, value, attr, data, **kwargs):
        if not isinstance(value, str):
            raise ValidationError("Trường này phải là chuỗi ký tự.")
        return super()._deserialize(value, attr, data, **kwargs).strip()


class LoginSchema(Schema):
    class Meta:
        unknown = RAISE

    email = fields.Email(required=True, validate=validate.Length(min=3, max=120))
    password = StrictString(required=True, validate=validate.Length(min=1, max=128))


class PostCreateSchema(Schema):
    class Meta:
        unknown = RAISE

    title = StrictString(required=True, validate=validate.Length(min=1, max=200))
    content = StrictString(required=True, validate=validate.Length(min=1, max=5000))
    visibility = StrictString(
        load_default="public",
        validate=validate.OneOf(["public", "private", "friends_only"]),
    )
    tags = StrictString(
        load_default="general",
        validate=validate.Length(min=1, max=150),
    )

    @validates("title")
    def validate_title_not_blank(self, value: str, **kwargs):
        if not value:
            raise ValidationError("Tiêu đề không được để trống.")

    @validates("content")
    def validate_content_not_blank(self, value: str, **kwargs):
        if not value:
            raise ValidationError("Nội dung bài viết không được để trống.")


class PostUpdateSchema(Schema):
    class Meta:
        unknown = RAISE

    title = StrictString(validate=validate.Length(min=1, max=200))
    content = StrictString(validate=validate.Length(min=1, max=5000))
    visibility = StrictString(validate=validate.OneOf(["public", "private", "friends_only"]))
    tags = StrictString(validate=validate.Length(min=1, max=150))

    @validates("title")
    def validate_title_not_blank(self, value: str, **kwargs):
        if not value:
            raise ValidationError("Tiêu đề không được để trống.")

    @validates("content")
    def validate_content_not_blank(self, value: str, **kwargs):
        if not value:
            raise ValidationError("Nội dung bài viết không được để trống.")
