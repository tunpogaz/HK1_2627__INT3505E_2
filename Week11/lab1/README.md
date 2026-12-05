# Week 11 - Lab 1: Core CRUD, Field Mask, PATCH và Long-Running Operations

Minh họa các pattern Phần 1 của Buổi 11 & 12:
- Standard HTTP methods trên tài nguyên phòng chat và tin nhắn
- Field mask qua query parameter `fields`
- Cập nhật một phần với `PATCH` so với thay thế toàn bộ với `PUT`
- Custom method `:export` và xử lý bất đồng bộ với `202 Accepted` kèm polling `/operations/{id}`

## Chạy kiểm thử

```bash
cd Week11
.venv/bin/pytest lab1/tests/ -v
```
