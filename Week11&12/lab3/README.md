# Week 11 - Lab 3: Resource Relationships và Rerunnable Jobs

Minh họa các pattern Phần 2 của Buổi 11 & 12:
- Cross-references và nhúng có chọn lọc qua `?embed=user`
- Association resource `memberships` cho quan hệ nhiều-nhiều có metadata `role` và `since`
- Custom methods `:add` và `:remove` cho quan hệ không có metadata
- Rerunnable jobs với cấu hình lưu lâu dài và `:run` tạo từng execution độc lập

## Chạy kiểm thử

```bash
cd Week11
.venv/bin/pytest lab3/tests/ -v
```
