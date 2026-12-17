# Hệ Thống Smart Contract Escrow Cho Giao Dịch Trực Tuyến Trên Blockchain

Hệ thống phần mềm Ký quỹ phi tập trung (**Decentralized Escrow**) toàn diện, phục vụ các giao dịch thương mại điện tử, mua bán hàng hóa vật lý và bàn giao dịch vụ/tài sản số trực tuyến thông qua công nghệ Hợp đồng thông minh (Smart Contract).

---

## 🌟 1. Cải Tiến & Tính Năng Mới Bổ Sung

### 🧼 Tinh Chỉnh Giao Diện Trực Quan (Gọn Gàng & Chuyên Nghiệp)
- **Loại bỏ toàn bộ các từ thừa trong ngoặc**: Xóa sạch các thẻ thừa như `(Buyer)`, `(Seller)`, `(Arbiter)`, `(0x90F8...c9C1)`.
- **Thẻ định danh ví thông minh (Address Chip)**: Hiển thị tên tài khoản thuần Việt, kèm mã ví rút gọn, nút **Sao chép 1-click** (📋) và huy hiệu **Bạn** nếu là ví đang đăng nhập.

### 🚀 Các Chức Năng Cần Thiết Được Thêm Mới:
1. **🔍 Thanh Tìm Kiếm & Bộ Lọc Nhanh (Search & Filter Bar)**:
   - Tìm kiếm tức thì theo: Mã đơn `#ID`, Tên sản phẩm, Mã vận đơn hoặc Địa chỉ ví.
   - Các nút lọc trạng thái 1-click: *Tất Cả, Đơn Của Tôi, Đang Khóa Tiền, Đang Giao Hàng, Tranh Chấp, Hoàn Tất*.
2. **💬 Hộp Thoại Trao Đổi Giao Dịch (In-App Order Chat)**:
   - Tích hợp ngay dưới mỗi thẻ đơn hàng cho phép Người mua và Người bán nhắn tin trao đổi thỏa thuận, gửi tài liệu, thông báo giao nhận.
3. **📎 Tranh Chấp Kèm Bằng Chứng On-Chain (Dispute with Evidence Proof)**:
   - Khi khiếu nại, có thể đính kèm liên kết hình ảnh/video bằng chứng (link Google Drive, Imgur, IPFS).
   - Trọng tài viên xem trực tiếp bằng chứng trước khi đưa ra phán quyết phân chia tiền.
4. **⭐ Đánh Giá Uy Tín & Xếp Hạng Sao (Rating & Reputation System)**:
   - Sau khi hoàn tất đơn hàng, Người mua đánh giá chất lượng từ 1 đến 5 sao ⭐ kèm nhận xét.
   - Điểm uy tín trung bình được hiển thị trực tiếp trên hồ sơ ví của Người bán.
5. **🧾 Xem & In Biên Lai Giao Dịch Ký Quỹ (Printable Escrow Receipt)**:
   - Nút bấm xuất hóa đơn giao dịch ký quỹ on-chain với đầy đủ chi tiết: Mã đơn, Thời gian khối, Các bên tham gia, Số tiền, Phí sàn, Dấu xác thực Blockchain.
6. **💵 Hỗ Trợ Đa Tiền Tệ (ETH & USDT / Stablecoin)**:
   - Hỗ trợ thanh toán cả Native Coin (ETH) và Stablecoin (USDT) để tránh biến động tỷ giá.
7. **⚡ Mẫu Đơn Hàng Nhanh (Quick Presets)**:
   - 1-click điền nhanh các mẫu đơn phổ biến: *Đồ công nghệ, Thiết kế & Lập trình, Bản quyền số*.

---

## 📁 2. Cấu Trúc Dự Án

```
WelcomeScreen/
│
├── contracts/
│   ├── Escrow.sol               # Core Smart Contract Solidity (^0.8.20)
│   ├── IERC20.sol               # Chuẩn giao diện token ERC20 (hỗ trợ USDT/USDC)
│   └── EscrowABI.json           # ABI chuẩn cho tích hợp Web3 / MetaMask
│
├── backend/
│   ├── server.py                # Máy chủ Web Server & REST API (Python Stdlib)
│   └── blockchain_sim.py        # Động cơ mô phỏng trạng thái Blockchain & Time-travel
│
├── web/
│   ├── index.html               # Giao diện Web DApp trực quan, hiện đại
│   ├── styles.css               # Thiết kế Glassmorphism & Responsive UI
│   └── app.js                   # Xử lý logic DApp, bộ lọc, chat, rating, biên lai
│
├── tests/
│   ├── test_escrow.py           # Bộ kiểm thử 10 kịch bản Escrow Core
│   └── test_escrow_v2.py        # Bộ kiểm thử 10 kịch bản nâng cao & Reputation
│
├── scripts/
│   ├── deploy_guide.md          # Cẩm nang deploy lên Sepolia, BSC, Polygon
│   └── hardhat.config.example.js# Cấu hình Hardhat mẫu
│
├── run.py                       # File chạy nhanh ứng dụng chỉ với 1 lệnh
└── README.md                    # Tài liệu hướng dẫn chi tiết
```

---

## 🚀 3. Hướng Dẫn Cài Đặt & Khởi Chạy

Chỉ cần chạy lệnh duy nhất với Python có sẵn:
```bash
.\.venv\Scripts\python.exe run.py
# Hoặc: python run.py
```
Sau đó truy cập trình duyệt tại: **`http://localhost:8000`**

---

## 🧪 4. Chạy Kiểm Thử Tự Động (Unit Tests)

Chạy toàn bộ 20/20 unit tests tự động:
```bash
.\.venv\Scripts\python.exe -m unittest discover -s tests -p "test_*.py" -v
```
Toàn bộ kiểm thử bao gồm:
- Luồng giao dịch chuẩn (Happy path)
- Hủy đơn và hoàn tiền
- Shipping timeout & Inspection timeout
- Khiếu nại và phán quyết trọng tài
- An ninh phân quyền
- Giao dịch bằng USDT Stablecoin
- Chat trao đổi đơn hàng
- Đánh giá uy tín & xếp hạng sao
- Gia hạn thời hạn và kiểm soát giới hạn gia hạn
