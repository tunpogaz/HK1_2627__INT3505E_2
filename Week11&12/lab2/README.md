# Week 11 - Lab 2: Filtering, Cursor Pagination và Batch Operations

Minh họa các pattern đọc tập dữ liệu lớn và thao tác hàng loạt của Buổi 11 & 12:
- Lọc qua query parameters với danh sách trường được phép
- Phân trang bằng cursor ổn định khi dữ liệu thay đổi
- Thao tác hàng loạt nguyên tử với `POST /users:batchDelete` tự động rollback toàn bộ nếu có bản ghi không tồn tại

## Chạy kiểm thử

```bash
cd Week11
.venv/bin/pytest lab2/tests/ -v
```
