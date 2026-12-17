"""
File khởi chạy chính của Hệ thống Smart Contract Escrow
Chỉ cần chạy lệnh:
    python run.py
"""

import sys
import os
import webbrowser
import socket

# Đảm bảo đường dẫn import
PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, PROJECT_ROOT)

from backend.server import run_server

def is_port_in_use(port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        return s.connect_ex(('localhost', port)) == 0

def main():
    port = 8000
    if len(sys.argv) > 1:
        try:
            port = int(sys.argv[1])
        except ValueError:
            pass

    print("=" * 65)
    print(" 🚀  HỆ THỐNG SMART CONTRACT ESCROW GIAO DỊCH TRỰC TUYẾN BLOCKCHAIN")
    print("=" * 65)
    print(f" [*] Đang khởi tạo máy chủ tại: http://localhost:{port}")
    print(f" [*] Mã nguồn Smart Contract : contracts/Escrow.sol")
    print(f" [*] Bộ mô phỏng Blockchain  : backend/blockchain_sim.py")
    print(f" [*] Giao diện DApp Web      : web/index.html")
    print("=" * 65)
    print(f" 🌐 Mở trình duyệt tại: http://localhost:{port}")
    print(" Nhấn Ctrl + C để dừng máy chủ bất cứ lúc nào.")
    print("=" * 65)

    # Thử mở trình duyệt tự động
    try:
        webbrowser.open(f"http://localhost:{port}")
    except Exception:
        pass

    run_server(port)

if __name__ == "__main__":
    main()
