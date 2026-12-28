# Phần mềm quản lý ROS 2 và mô phỏng UAV — Nhóm 6

Bản mã nguồn cuối cùng của đồ án Công nghệ phần mềm. Hệ thống cho phép lập kế hoạch, điều hành UAV Iris trong môi trường mô phỏng, theo dõi trạng thái và đánh giá kết quả chuyến bay trên giao diện Web.

## Cấu trúc

- `uav-web-control/`: ứng dụng chính gồm FastAPI, giao diện Web, bộ điều phối nhiệm vụ, quản lý dữ liệu và kiểm thử.
- `uav-mission-core/`: chương trình điều khiển nhiệm vụ qua terminal; thư mục `runs/` dùng chung để ghi dữ liệu phiên bay.
- [Hướng dẫn chạy ứng dụng Web](uav-web-control/README.md)
- [Hướng dẫn PostgreSQL](uav-web-control/POSTGRES.md)
- [Hướng dẫn chương trình CLI](uav-mission-core/README.md)

## Yêu cầu môi trường

- Ubuntu 22.04 (có thể sử dụng WSL2 trên Windows), Python 3 của Ubuntu.
- ROS 2 Humble; workspace ArduPilot đã được build, gồm gói `ardupilot_msgs`.
- Gazebo và ArduPilot SITL với mô hình Iris, cấu hình giao tiếp ROS 2 theo namespace `/ap/v1`.
- PostgreSQL cho chức năng lưu trữ và truy xuất dữ liệu.

Gói nộp không chứa bộ cài hệ thống, workspace ArduPilot, lệnh khởi tạo mô phỏng riêng của máy nhóm, môi trường Python ảo hay dữ liệu thực nghiệm cũ. Cần chuẩn bị môi trường mô phỏng tương thích trước khi chạy. Các script hiện tại nạp `/opt/ros/humble/setup.bash` và `~/ardu_ws/install/setup.bash`.

## Khởi động nhanh

Giải nén ZIP vào `~/uav_project/` trong Ubuntu sao cho hai thư mục ở trên nằm cạnh nhau. Sau khi chuẩn bị môi trường:

```bash
cd ~/uav_project/uav-web-control
sudo apt install -y python3-venv
bash setup.sh
bash setup-postgres.sh
```

Khởi động Gazebo và ArduPilot SITL theo cấu hình ROS 2 đã cài đặt. Sau đó, trong terminal khác:

```bash
cd ~/uav_project/uav-web-control
sudo service postgresql start
bash start-web.sh
```

Mở http://localhost:8000 trong trình duyệt. Chỉ sử dụng với UAV mô phỏng.

## Dữ liệu và kiểm thử

Thư mục `uav-mission-core/runs/` trong bản nộp được để trống. Dữ liệu chuyến bay mới sẽ được ghi khi chạy nhiệm vụ. Bản nộp không bao gồm bản sao cơ sở dữ liệu PostgreSQL cũ, cũng không xóa dữ liệu sẵn có trên máy người dùng.

Bộ kiểm thử phần Web gồm 13 tệp Python. Lệnh chạy và các điều kiện được ghi trong README của `uav-web-control`. Kết quả thực nghiệm và kiểm thử đã ghi nhận được trình bày trong báo cáo đồ án; không phải kết quả chạy lại từ gói nộp này.
