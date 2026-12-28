# Web điều hành và đánh giá mô phỏng UAV — Nhóm 6

Đây là ứng dụng chính của đồ án, vận hành cục bộ trên Ubuntu 22.04/WSL2. Backend dùng FastAPI và ROS 2 Humble, frontend dùng HTML/CSS/JavaScript và Three.js. ArduPilot SITL đảm nhiệm điều khiển bay trong môi trường Gazebo; PostgreSQL lưu kế hoạch và dữ liệu lịch sử.

## 1. Chức năng

- Tổng quan và giám sát trạng thái UAV, vị trí, kết nối, quỹ đạo 3D và độ cao.
- Lập kế hoạch waypoint 3D, lưu và mở lại kế hoạch; điều hành các nhiệm vụ như giữ độ cao, hình vuông, hình chữ nhật, vòng tròn, quét khu vực và thay đổi mức cao.
- Ghi kết quả chuyến bay, phát lại dữ liệu đã ghi và so sánh hai phiên.
- Tính các chỉ số đánh giá sai số, quãng đường, thời gian; giám sát CPU, RAM, tốc độ mô phỏng và kết nối ROS 2.

## 2. Chuẩn bị môi trường

Ứng dụng cần Ubuntu 22.04, Python 3 hệ thống, ROS 2 Humble, workspace ArduPilot đã build (có `ardupilot_msgs`) và Gazebo tương thích với SITL Iris. Cấu hình mô phỏng phải cung cấp đúng các topic/service ROS 2, mặc định namespace `/ap/v1`. Workspace và launcher mô phỏng không nằm trong ZIP này.

Kiểm tra các đường dẫn môi trường trước khi chạy:

```bash
test -f /opt/ros/humble/setup.bash && echo "ROS 2: OK"
test -f "$HOME/ardu_ws/install/setup.bash" && echo "Workspace: OK"
```

Nếu môi trường sử dụng đường dẫn khác, điều chỉnh script nạp môi trường cho tương ứng. Không cài ROS bằng pip.

## 3. Cài đặt lần đầu

Giải nén hai thư mục cạnh nhau trong `~/uav_project/` hoặc điều chỉnh thư mục dữ liệu bằng biến `UAV_RUNS_DIR`.

```bash
cd ~/uav_project/uav-web-control
sudo apt install -y python3-venv
bash setup.sh
bash setup-postgres.sh
```

`setup.sh` tạo `.venv` bằng Python hệ thống và cài thư viện trong `requirements.txt`. Script `setup-postgres.sh` cài/khởi động PostgreSQL, tạo database `flightdeck` nếu chưa có, cài driver psycopg và httpx, kiểm tra/chạy khởi tạo schema. Tham khảo [POSTGRES.md](POSTGRES.md).

## 4. Khởi động

- Terminal 1: mở môi trường mô phỏng Gazebo và ArduPilot SITL Iris theo cấu hình ROS 2 đã chuẩn bị. Trên máy nhóm, launcher từng được đặt tại `~/bin/start-uav-nvidia`; tệp này không được đóng gói.
- Terminal 2: khởi động ứng dụng Web.

```bash
cd ~/uav_project/uav-web-control
sudo service postgresql start
bash start-web.sh
```

Mở http://localhost:8000. Backend lắng nghe trên 127.0.0.1:8000 với một worker. Không cần npm để chạy giao diện chính; không mở trực tiếp file HTML.

Chỉ thử trên UAV mô phỏng. Kiểm tra kết nối, trạng thái động cơ và môi trường mô phỏng đang chạy trước khi thực hiện nhiệm vụ. Không chạy CLI và Web để điều khiển cùng một UAV đồng thời.

## 5. Sử dụng giao diện

1. Tổng quan: kiểm tra kết nối và trạng thái hệ thống.
2. Kế hoạch bay: nhập các điểm X, Y, Z, độ cao cất cánh và thời gian giữ; đặt tên và lưu nếu cần.
3. Điều hành: chọn nhiệm vụ và thông số hợp lệ; theo dõi trạng thái và quỹ đạo trong môi trường mô phỏng.
4. Lịch sử chuyến bay: chọn phiên đã kết thúc, xem dữ liệu, biểu đồ và phát lại nếu có mẫu đo.
5. So sánh kết quả: ưu tiên hai phiên có cùng cấu hình nhiệm vụ; so sánh sai số, thời gian và tài nguyên.
6. Hiệu năng và quản lý ROS: kiểm tra CPU, RAM, RTF, node và topic.

Khi muốn dừng, yêu cầu hạ cánh và chờ xác nhận UAV đã ở mặt đất, động cơ tắt trước khi dừng Web và Gazebo. Việc đóng tab trình duyệt không dừng tác vụ đang chạy.

## 6. Dữ liệu chuyến bay

Mặc định: `~/uav_project/uav-mission-core/runs/`.

Mỗi phiên mới có thể sinh các tệp:
- `telemetry.csv`: mẫu thời gian, vị trí và trạng thái.
- `events.jsonl`: sự kiện và chuyển pha.
- `summary.json`: cấu hình và kết quả phiên.
- `performance.csv`, `performance_summary.json`: mẫu và tổng hợp hiệu năng nếu được ghi.

Có thể đổi thư mục lưu bằng:

```bash
UAV_RUNS_DIR="$HOME/uav_data/runs" bash start-web.sh
```

Bản nộp không kèm lịch sử cũ. Lịch sử được tạo khi thực hiện nhiệm vụ hoặc đồng bộ dữ liệu đã có trong môi trường người dùng. PostgreSQL lưu cấu hình, mẫu đo, sự kiện, kết quả và kế hoạch. Database cũ của người dùng không bị xóa khi cài đặt.

## 7. Cấu trúc mã nguồn

| Đường dẫn | Vai trò |
|---|---|
| `uav_core/bridge.py` | Giao tiếp ROS 2 |
| `uav_core/mission.py`, `policy.py` | Trình tự nhiệm vụ, quy tắc điều khiển |
| `uav_core/waypoints.py`, `patterns.py`, `pattern_mission.py` | Xử lý các loại đường bay |
| `uav_core/recorder.py`, `evaluation.py` | Ghi dữ liệu và đánh giá |
| `webapp/app.py`, `manager.py` | API và điều phối nhiệm vụ |
| `webapp/history.py`, `database.py`, `schema.sql` | Lịch sử, đồng bộ và cơ sở dữ liệu |
| `webapp/performance.py`, `connections.py` | Tài nguyên và kết nối |
| `webapp/static/` | Giao diện Web; Three.js và giấy phép đi kèm |
| `tests/` | Kiểm thử tự động |
| `tools/` | Công cụ hỗ trợ |

## 8. Kiểm thử

Sau khi cài phụ thuộc:

```bash
cd ~/uav_project/uav-web-control
.venv/bin/python -m pip install 'httpx>=0.27,<0.29'
.venv/bin/python -m unittest discover -s tests -v
```

Bộ Web gồm 13 tệp test Python; kết quả báo cáo trước đó là 66/66 ca đạt. Không đồng nghĩa với kiểm thử tích hợp đầy đủ Gazebo hoặc CI/CD. Gói này được kiểm tra cấu trúc và làm sạch dữ liệu; chưa chạy lại kiểm thử trong môi trường mô phỏng sạch. Kiểm tra PostgreSQL riêng theo POSTGRES.md.

## 9. Xử lý lỗi và giới hạn

- Thiếu `rclpy` hoặc `ardupilot_msgs`: kiểm tra ROS 2 và workspace đã build, chạy qua `start-web.sh`.
- API không mở: kiểm tra terminal, cổng 8000 và dịch vụ PostgreSQL.
- UAV không kết nối: kiểm tra topic ROS 2, dữ liệu trạng thái và môi trường Gazebo không bị tạm dừng.
- Hiệu năng phụ thuộc cấu hình máy; RTF không phải độ trễ mạng. CPU tiến trình có thể vượt 100% theo cách tính trên một lõi.
- Phiên bản đồ án vận hành cục bộ, chưa triển khai CI/CD hoặc hosting toàn bộ môi trường mô phỏng.
