"""
Máy chủ Backend Escrow Web Server (Python Standard Library)
Chạy trên cổng 8000, cung cấp:
- REST API xử lý các nghiệp vụ Smart Contract Escrow
- Phục vụ Web UI DApp trực quan
- Cung cấp ABI và mã nguồn hợp đồng Solidity
- Bộ mô phỏng Blockchain đa tài khoản (Người Mua, Người Bán, Trọng Tài, Sàn Giao Dịch)
"""

import sys
import os
import json
import urllib.parse
from http.server import HTTPServer, BaseHTTPRequestHandler
from typing import Dict, Any

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
from backend.blockchain_sim import BlockchainSimulator, EscrowState

simulator = BlockchainSimulator()

# Khởi tạo các giao dịch mẫu ban đầu phong phú và thực tế
def seed_sample_data():
    buyer = "0x90F8bf6A479f320ead074411a4B0e7944Ea8c9C1"
    seller = "0xFFcf8FDEE72ac11b5c542428B35EEF5769C409f0"
    arbiter = "0x22d491Bde2303f2f43325b2108D26f1eAbA1e32b"

    # Đơn hàng 1: Đang nạp tiền (Funded) - ETH
    simulator.create_escrow(
        buyer=buyer, seller=seller, arbiter=arbiter,
        amount=1.5, shipping_duration=86400 * 3, fee_bps=150,
        description="Laptop Dell XPS 15 2026 Core Ultra 9",
        currency="ETH", fund_now=True
    )

    # Đơn hàng 2: Đang giao hàng (Shipped) - USDT kèm tin nhắn trao đổi
    tx2 = simulator.create_escrow(
        buyer=buyer, seller=seller, arbiter=arbiter,
        amount=800.0, shipping_duration=86400 * 2, fee_bps=100,
        description="Mã nguồn bản quyền Website Thương Mại Điện Tử",
        currency="USDT", fund_now=True
    )
    simulator.confirm_shipment(tx2["id"], caller=seller, tracking_info="https://github.com/tech-corp/ecommerce-pro")
    simulator.add_message(tx2["id"], caller=seller, text="Chào bạn, tôi đã cấp quyền truy cập repository GitHub cho email của bạn.")
    simulator.add_message(tx2["id"], caller=buyer, text="Cảm ơn bạn, tôi đã nhận được thư mời và đang kiểm tra mã nguồn.")

    # Đơn hàng 3: Đã hoàn tất và có đánh giá 5 sao
    tx3 = simulator.create_escrow(
        buyer=buyer, seller=seller, arbiter=arbiter,
        amount=350.0, shipping_duration=86400 * 2, fee_bps=100,
        description="Thiết kế Bộ nhận diện thương hiệu & Logo doanh nghiệp",
        currency="USDT", fund_now=True
    )
    simulator.confirm_shipment(tx3["id"], caller=seller, tracking_info="https://drive.google.com/drive/folders/brand-kit-final")
    simulator.confirm_delivery_and_release(tx3["id"], caller=buyer)
    simulator.rate_seller(tx3["id"], caller=buyer, rating=5, comment="Thiết kế cực kỳ chuyên nghiệp, bàn giao đúng hẹn. Rất hài lòng!")

seed_sample_data()

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
WEB_DIR = os.path.join(PROJECT_ROOT, "web")
CONTRACTS_DIR = os.path.join(PROJECT_ROOT, "contracts")

class EscrowHTTPRequestHandler(BaseHTTPRequestHandler):
    def _send_json(self, status_code: int, data: Any):
        body = json.dumps(data, ensure_ascii=False, indent=2).encode("utf-8")
        self.send_response(status_code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()
        self.wfile.write(body)

    def _serve_file(self, filepath: str, content_type: str):
        if not os.path.exists(filepath):
            self.send_error(404, "File Not Found")
            return
        with open(filepath, "rb") as f:
            content = f.read()
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(content)))
        self.end_headers()
        self.wfile.write(content)

    def do_OPTIONS(self):
        self.send_response(200)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path

        if path == "/api/state":
            self._send_json(200, {
                "success": True,
                "data": simulator.get_system_state()
            })
            return

        if path == "/api/abi":
            abi_path = os.path.join(CONTRACTS_DIR, "EscrowABI.json")
            if os.path.exists(abi_path):
                with open(abi_path, "r", encoding="utf-8") as f:
                    abi = json.load(f)
                self._send_json(200, {"success": True, "abi": abi})
            else:
                self._send_json(404, {"success": False, "error": "ABI file not found"})
            return

        if path == "/api/solidity":
            sol_path = os.path.join(CONTRACTS_DIR, "Escrow.sol")
            if os.path.exists(sol_path):
                with open(sol_path, "r", encoding="utf-8") as f:
                    code = f.read()
                self._send_json(200, {"success": True, "code": code})
            else:
                self._send_json(404, {"success": False, "error": "Escrow.sol not found"})
            return

        if path == "/" or path == "/index.html":
            self._serve_file(os.path.join(WEB_DIR, "index.html"), "text/html; charset=utf-8")
        elif path == "/styles.css":
            self._serve_file(os.path.join(WEB_DIR, "styles.css"), "text/css; charset=utf-8")
        elif path == "/app.js":
            self._serve_file(os.path.join(WEB_DIR, "app.js"), "application/javascript; charset=utf-8")
        elif path == "/contracts/Escrow.sol":
            self._serve_file(os.path.join(CONTRACTS_DIR, "Escrow.sol"), "text/plain; charset=utf-8")
        else:
            self.send_error(404, "Page Not Found")

    def do_POST(self):
        global simulator
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path

        content_length = int(self.headers.get("Content-Length", 0))
        post_data = self.rfile.read(content_length)
        payload = {}
        if post_data:
            try:
                payload = json.loads(post_data.decode("utf-8"))
            except Exception as e:
                self._send_json(400, {"success": False, "error": f"JSON parse error: {str(e)}"})
                return

        try:
            if path == "/api/escrow/create":
                buyer = payload.get("buyer")
                seller = payload.get("seller")
                arbiter = payload.get("arbiter")
                amount = float(payload.get("amount", 0))
                shipping_duration = int(payload.get("shipping_duration", 86400 * 3))
                fee_bps = int(payload.get("fee_bps", 100))
                description = payload.get("description", "Giao dịch Escrow")
                currency = payload.get("currency", "ETH")
                fund_now = bool(payload.get("fund_now", True))

                tx = simulator.create_escrow(buyer, seller, arbiter, amount, shipping_duration, fee_bps, description, currency, fund_now)
                self._send_json(200, {"success": True, "transaction": tx, "system": simulator.get_system_state()})

            elif path == "/api/escrow/fund":
                tx_id = int(payload.get("txId"))
                caller = payload.get("caller")
                tx = simulator.fund_escrow(tx_id, caller)
                self._send_json(200, {"success": True, "transaction": tx, "system": simulator.get_system_state()})

            elif path == "/api/escrow/ship":
                tx_id = int(payload.get("txId"))
                caller = payload.get("caller")
                tracking_info = payload.get("trackingInfo", "TRACK-DEFAULT-123")
                inspection_duration = int(payload.get("inspectionDuration", 86400 * 3))
                tx = simulator.confirm_shipment(tx_id, caller, tracking_info, inspection_duration)
                self._send_json(200, {"success": True, "transaction": tx, "system": simulator.get_system_state()})

            elif path == "/api/escrow/release":
                tx_id = int(payload.get("txId"))
                caller = payload.get("caller")
                tx = simulator.confirm_delivery_and_release(tx_id, caller)
                self._send_json(200, {"success": True, "transaction": tx, "system": simulator.get_system_state()})

            elif path == "/api/escrow/refund-seller":
                tx_id = int(payload.get("txId"))
                caller = payload.get("caller")
                tx = simulator.refund_by_seller(tx_id, caller)
                self._send_json(200, {"success": True, "transaction": tx, "system": simulator.get_system_state()})

            elif path == "/api/escrow/refund-shipping-timeout":
                tx_id = int(payload.get("txId"))
                caller = payload.get("caller")
                tx = simulator.refund_on_shipping_timeout(tx_id, caller)
                self._send_json(200, {"success": True, "transaction": tx, "system": simulator.get_system_state()})

            elif path == "/api/escrow/claim-inspection-timeout":
                tx_id = int(payload.get("txId"))
                caller = payload.get("caller")
                tx = simulator.claim_after_inspection_timeout(tx_id, caller)
                self._send_json(200, {"success": True, "transaction": tx, "system": simulator.get_system_state()})

            elif path == "/api/escrow/dispute":
                tx_id = int(payload.get("txId"))
                caller = payload.get("caller")
                reason = payload.get("reason", "Hàng hóa có tranh chấp")
                evidence = payload.get("evidence", "")
                tx = simulator.open_dispute(tx_id, caller, reason, evidence)
                self._send_json(200, {"success": True, "transaction": tx, "system": simulator.get_system_state()})

            elif path == "/api/escrow/resolve":
                tx_id = int(payload.get("txId"))
                caller = payload.get("caller")
                buyer_percent = int(payload.get("buyerPercent", 100))
                tx = simulator.resolve_dispute(tx_id, caller, buyer_percent)
                self._send_json(200, {"success": True, "transaction": tx, "system": simulator.get_system_state()})

            elif path == "/api/escrow/message":
                tx_id = int(payload.get("txId"))
                caller = payload.get("caller")
                text = payload.get("text", "")
                tx = simulator.add_message(tx_id, caller, text)
                self._send_json(200, {"success": True, "transaction": tx, "system": simulator.get_system_state()})

            elif path == "/api/escrow/rate":
                tx_id = int(payload.get("txId"))
                caller = payload.get("caller")
                rating = int(payload.get("rating", 5))
                comment = payload.get("comment", "")
                tx = simulator.rate_seller(tx_id, caller, rating, comment)
                self._send_json(200, {"success": True, "transaction": tx, "system": simulator.get_system_state()})

            elif path == "/api/sim/advance-time":
                seconds = int(payload.get("seconds", 86400))
                simulator.advance_time(seconds)
                self._send_json(200, {"success": True, "system": simulator.get_system_state()})

            elif path == "/api/sim/reset":
                simulator = BlockchainSimulator()
                seed_sample_data()
                self._send_json(200, {"success": True, "system": simulator.get_system_state()})

            else:
                self._send_json(404, {"success": False, "error": f"API endpoint không tồn tại: {path}"})

        except ValueError as ve:
            self._send_json(400, {"success": False, "error": str(ve)})
        except Exception as e:
            self._send_json(500, {"success": False, "error": f"Lỗi nội bộ máy chủ: {str(e)}"})

def run_server(port=8000):
    server_address = ('', port)
    httpd = HTTPServer(server_address, EscrowHTTPRequestHandler)
    print("=" * 60)
    print("   HỆ THỐNG SMART CONTRACT ESCROW BLOCKCHAIN ĐÃ SẴN SÀNG")
    print(f"   Địa chỉ truy cập: http://localhost:{port}")
    print("=" * 60)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nĐang tắt máy chủ...")
        httpd.server_close()

if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8000
    run_server(port)
