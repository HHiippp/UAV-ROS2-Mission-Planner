# Hướng dẫn PostgreSQL

Ứng dụng sử dụng cơ sở dữ liệu PostgreSQL cục bộ tên `flightdeck`. Schema được định nghĩa trong `webapp/schema.sql`.

## Cài đặt và kiểm tra

Trong Ubuntu, sau khi chuẩn bị Python và giải nén mã nguồn:

```bash
cd ~/uav_project/uav-web-control
bash setup.sh
bash setup-postgres.sh
```

Script tạo vai trò theo tài khoản Ubuntu hiện tại và database nếu chưa tồn tại, cài driver psycopg, chạy kiểm tra và khởi tạo schema. File `.postgres-enabled` bật chế độ PostgreSQL khi chạy `start-web.sh`.

Sau khi khởi động lại Ubuntu:

```bash
sudo service postgresql start
psql -d flightdeck -c '\dt'
```

Có thể chạy kiểm tra riêng:

```bash
cd ~/uav_project/uav-web-control
.venv/bin/python -m webapp.check_database
```

## Dữ liệu

Các bảng chính: missions, waypoints, flight_sessions, flight_results, telemetry, flight_events, performance_metrics.

Kế hoạch bay được lưu cùng waypoint theo thứ tự. Khi chạy chuyến bay, tệp dữ liệu phiên được ghi trong thư mục runs; bộ đồng bộ nhập các phiên có tổng kết vào PostgreSQL. Cần giữ tệp gốc để tải dữ liệu từ lịch sử. Các phiên thiếu dữ liệu có thể không hiển thị đầy đủ biểu đồ.

Bản ZIP nộp bài không chứa dữ liệu lịch sử chuyến bay hoặc bản dump PostgreSQL. Trên database mới và thư mục runs trống, chưa có lịch sử thực nghiệm; phiên mới sẽ được ghi sau khi thực thi. Nếu database đã tồn tại, script không xóa dữ liệu sẵn có. Không cần xóa cơ sở dữ liệu đang sử dụng để cài gói này.

Truy vấn minh họa trong psql:

```sql
SELECT id, name, altitude, hold_s FROM missions;
SELECT session_id, outcome FROM flight_results ORDER BY session_id DESC LIMIT 10;
SELECT session_id, count(*) FROM telemetry GROUP BY session_id;
```

Có thể đổi cấu hình kết nối bằng biến môi trường FLIGHTDECK_DSN nếu cần. Không đưa thông tin xác thực vào mã nguồn nộp bài.
