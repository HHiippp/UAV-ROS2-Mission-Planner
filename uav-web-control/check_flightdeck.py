#!/usr/bin/env python3
"""Kiểm tra Flightdeck đang chạy. Không gửi lệnh điều khiển hoặc ghi dữ liệu."""
import argparse
import json
from urllib.error import HTTPError, URLError
from urllib.request import urlopen


def get_json(port, path):
    with urlopen(f"http://127.0.0.1:{port}{path}", timeout=5) as response:
        return json.load(response)


def check(port, require_postgres):
    try:
        status = get_json(port, "/api/status")
    except (HTTPError, URLError, TimeoutError, ValueError) as exc:
        print(f"[LỖI] Web API: {exc}. Kiểm tra terminal chạy start-web.sh.")
        return 1

    if not isinstance(status, dict) or "connected" not in status:
        print("[LỖI] /api/status không trả về trạng thái Flightdeck.")
        return 1

    print("[OK] Web API phản hồi.")
    telemetry_ok = status.get("connected") is True and status.get("clock_stalled") is False
    if telemetry_ok:
        print("[OK] Backend nhận trạng thái, vị trí và đồng hồ mô phỏng đang tiến.")
    elif status.get("simulation_paused") is True:
        print("[CHỜ] Mô phỏng đang Pause. Chuyển sang Play rồi chạy lại.")
    else:
        print("[LỖI] Chưa xác nhận được dữ liệu ROS 2 mới và /clock đang tiến.")
        if status.get("error"):
            print(f"Chi tiết từ backend: {status['error']}")

    postgres_ok = True
    try:
        get_json(port, "/api/plans")
        print("[OK] API đọc kế hoạch PostgreSQL phản hồi.")
    except HTTPError as exc:
        if exc.code == 404 and not require_postgres:
            print("[BỎ QUA] Phiên web này chưa bật API kế hoạch PostgreSQL.")
        else:
            postgres_ok = False
            print(f"[LỖI] API kế hoạch trả HTTP {exc.code}. Kiểm tra PostgreSQL và terminal web.")
    except (URLError, TimeoutError, ValueError) as exc:
        postgres_ok = False
        print(f"[LỖI] Không đọc được API kế hoạch: {exc}")

    return 0 if telemetry_ok and postgres_ok else 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8000, help="Cổng của Flightdeck")
    parser.add_argument("--require-postgres", action="store_true",
                        help="Báo lỗi nếu API kế hoạch PostgreSQL chưa bật")
    args = parser.parse_args()
    raise SystemExit(check(args.port, args.require_postgres))
