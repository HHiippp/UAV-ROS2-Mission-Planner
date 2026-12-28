# UAV Mission Core — Chương trình nhiệm vụ qua terminal

Mô-đun CLI cốt lõi cho nhiệm vụ giữ độ cao trong môi trường UAV Iris mô phỏng. Bản ứng dụng Web hoàn thiện nằm tại thư mục ngang cấp `uav-web-control/`, có bộ lõi điều khiển riêng đã được mở rộng.

## Yêu cầu

Ubuntu 22.04, ROS 2 Humble và workspace ArduPilot đã build, có `ardupilot_msgs`. Cần chuẩn bị Gazebo và ArduPilot SITL Iris với namespace mặc định `/ap/v1`. `run.sh` nạp `/opt/ros/humble/setup.bash` và `~/ardu_ws/install/setup.bash`. Các bộ cài và launcher mô phỏng bên ngoài không nằm trong ZIP.

## Sử dụng

Giải nén hai thư mục dự án vào `~/uav_project/`. Khởi động mô phỏng bằng cấu hình đã chuẩn bị. Trong terminal khác:

```bash
cd ~/uav_project/uav-mission-core
bash run.sh --help
bash run.sh
```

Lệnh không có cờ `--execute-sim` chỉ in kế hoạch, không gửi lệnh bay. Khi cần thực hiện nhiệm vụ trên SITL, đọc trợ giúp và kiểm tra trạng thái mô phỏng trước khi chạy. Không điều khiển UAV thật hoặc chạy đồng thời với nhiệm vụ đang thực hiện qua Web.

## Cấu trúc

- `run_mission.py`: xử lý tham số, khóa phiên và khởi tạo nhiệm vụ.
- `run.sh`: nạp môi trường ROS 2 và chạy CLI.
- `uav_core/bridge.py`: giao tiếp ROS 2.
- `uav_core/mission.py`: trình tự nhiệm vụ.
- `uav_core/policy.py`: quy tắc điều khiển và điều kiện ổn định.
- `uav_core/recorder.py`: ghi dữ liệu phiên.
- `tests/test_mission.py`: kiểm thử logic nhiệm vụ.
- `runs/`: thư mục đầu ra dùng chung với phiên bản Web.

## Dữ liệu và kiểm thử

Thư mục `runs/` trong bản nộp được để trống. Khi chạy sẽ phát sinh các thư mục phiên, có thể chứa `telemetry.csv`, `events.jsonl`, `summary.json` và các tệp hiệu năng do phiên bản Web ghi. Lịch sử cũ không được đóng gói.

Kiểm thử CLI:

```bash
cd ~/uav_project/uav-mission-core
python3 -m unittest discover -s tests -v
```

Bộ CLI không thay thế bộ kiểm thử của ứng dụng Web. Kiểm thử logic không thay thế kiểm thử tích hợp với SITL/Gazebo.
