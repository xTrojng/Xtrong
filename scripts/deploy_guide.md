# Hướng Dẫn Triển Khai (Deploy) Smart Contract Escrow Lên Blockchain Thật

Tài liệu này hướng dẫn bạn cách biên dịch (compile) và triển khai smart contract `DecentralizedEscrow` (`contracts/Escrow.sol`) lên các mạng Blockchain EVM phổ biến (Ethereum Sepolia Testnet, BNB Chain Testnet, Polygon Amoy, hoặc mạng Local Anvil/Hardhat).

---

## 1. Triển khai nhanh bằng Remix IDE (Không cần cài đặt gì thêm)

Đây là cách nhanh nhất và trực quan nhất để thử nghiệm trên mạng Testnet:

1. **Mở trình duyệt:** Truy cập [https://remix.ethereum.org](https://remix.ethereum.org).
2. **Tạo file mới:** Trong thư mục `contracts`, tạo file `Escrow.sol` và sao chép toàn bộ nội dung từ `contracts/Escrow.sol` trong dự án này vào.
3. **Biên dịch (Compile):**
   - Chọn tab **Solidity Compiler** (biểu tượng chữ S ở thanh bên trái).
   - Chọn phiên bản `0.8.20` hoặc `0.8.28`.
   - Bấm **Compile Escrow.sol** (màu xanh lá cây).
4. **Kết nối Ví MetaMask:**
   - Chọn tab **Deploy & Run Transactions**.
   - Mục **ENVIRONMENT**: Chọn `Injected Provider - MetaMask`.
   - MetaMask sẽ hiển thị popup yêu cầu kết nối với mạng bạn muốn (Ví dụ: `Sepolia` hoặc `Polygon Amoy`).
5. **Triển khai (Deploy):**
   - Chọn Contract: `DecentralizedEscrow`.
   - Bấm nút **Deploy** màu cam và ký xác nhận giao dịch trên MetaMask.
   - Sau khi hoàn thành, địa chỉ hợp đồng đã triển khai sẽ hiển thị tại mục **Deployed Contracts**!

---

## 2. Triển khai bằng Hardhat (Dành cho Developer)

Nếu bạn muốn quản lý mã nguồn bằng môi trường Node.js chuyên nghiệp:

### Bước 1: Khởi tạo Hardhat
```bash
npm init -y
npm install --save-dev hardhat @nomicfoundation/hardhat-toolbox dotenv
npx hardhat init
```

### Bước 2: Cấu hình `hardhat.config.js`
Tạo file `hardhat.config.js` như file mẫu `scripts/hardhat.config.example.js`.

### Bước 3: Viết Script Triển Khai (`scripts/deploy.js`)
```javascript
const hre = require("hardhat");

async function main() {
  console.log("Đang triển khai hợp đồng DecentralizedEscrow...");

  const Escrow = await hre.ethers.getContractFactory("DecentralizedEscrow");
  const escrow = await Escrow.deploy();

  await escrow.waitForDeployment();
  const address = await escrow.getAddress();

  console.log(`✅ Hợp đồng Escrow đã được triển khai tại địa chỉ: ${address}`);
}

main().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});
```

### Bước 4: Chạy lệnh Deploy
```bash
# Triển khai trên mạng nội bộ Localhost:
npx hardhat node
npx hardhat run scripts/deploy.js --network localhost

# Triển khai lên Sepolia Testnet:
npx hardhat run scripts/deploy.js --network sepolia
```

---

## 3. Các địa chỉ Faucet nhận ETH / MATIC Testnet miễn phí
- Sepolia ETH: [https://sepoliafaucet.com](https://sepoliafaucet.com) hoặc [https://cloud.google.com/application/web3/faucet/ethereum/sepolia](https://cloud.google.com/application/web3/faucet/ethereum/sepolia)
- Polygon Amoy POL: [https://faucet.polygon.technology](https://faucet.polygon.technology)
- BNB Chain Testnet: [https://www.bnbchain.org/en/testnet-faucet](https://www.bnbchain.org/en/testnet-faucet)
