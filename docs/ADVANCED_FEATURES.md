# Hướng Dẫn Sử Dụng Các Tính Năng Nâng Cao

## Mục lục
1. [Thanh toán bằng ERC20 Tokens](#1-thanh-toán-bằng-erc20-tokens)
2. [Hệ thống Đánh giá & Uy tín](#2-hệ-thống-đánh-giá--uy-tín)
3. [Gia hạn Thời gian](#3-gia-hạn-thời-gian)
4. [Multi-Signature Arbiter](#4-multi-signature-arbiter)
5. [Emergency Operations](#5-emergency-operations)
6. [Factory Pattern](#6-factory-pattern)

---

## 1. Thanh toán bằng ERC20 Tokens

### 1.1. Setup Token Support (Owner only)

```solidity
// Thêm USDT vào whitelist
address usdtAddress = 0xdAC17F958D2ee523a2206206994597C13D831ec7;
escrow.setSupportedToken(usdtAddress, true);

// Thêm USDC
address usdcAddress = 0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48;
escrow.setSupportedToken(usdcAddress, true);
```

### 1.2. Tạo Escrow với Token

```solidity
// Bước 1: Buyer approve token cho escrow contract
IERC20 usdt = IERC20(usdtAddress);
usdt.approve(address(escrow), 1000 * 10**6); // 1000 USDT (6 decimals)

// Bước 2: Tạo escrow
uint256 txId = escrow.createEscrowWithToken(
    sellerAddress,      // Seller
    arbiterAddress,     // Arbiter
    1000 * 10**6,       // 1000 USDT
    3 days,             // Shipping duration
    100,                // 1% fee
    "MacBook Pro 16",   // Description
    usdtAddress         // USDT address
);

// Bước 3: Fund escrow (sẽ tự động transfer token)
escrow.fundEscrow(txId);
```

### 1.3. Kiểm tra Token Balance

```solidity
uint256 balance = escrow.getTokenBalance(usdtAddress);
bool isSupported = escrow.isTokenSupported(usdtAddress);
```

---

## 2. Hệ thống Đánh giá & Uy tín

### 2.1. Đánh giá sau khi Hoàn tất

```solidity
// Buyer đánh giá Seller (5 sao)
escrow.rateSeller(txId, 5);

// Seller đánh giá Buyer (4 sao)
escrow.rateBuyer(txId, 4);
```

### 2.2. Xem Reputation của User

```solidity
// Lấy thông tin reputation
(
    uint256 totalTx,
    uint256 completedTx,
    uint256 disputedTx,
    uint256 totalRating,
    uint256 ratingCount
) = escrow.getUserReputation(userAddress);

// Tính completion rate
uint256 completionRate = (completedTx * 100) / totalTx;

// Lấy average rating (kết quả x100 để giữ 2 chữ số thập phân)
uint256 avgRating = escrow.getAverageRating(userAddress);
// Ví dụ: 450 = 4.50 sao
```

### 2.3. Hiển thị Rating trên UI

```javascript
// JavaScript example
async function displayUserReputation(address) {
    const rep = await escrow.getUserReputation(address);
    const avgRating = await escrow.getAverageRating(address);
    
    console.log({
        totalTransactions: rep.totalTransactions.toString(),
        completed: rep.completedTransactions.toString(),
        disputed: rep.disputedTransactions.toString(),
        averageRating: (avgRating / 100).toFixed(2), // 4.50
        completionRate: ((rep.completedTransactions * 100) / rep.totalTransactions).toFixed(1) + '%'
    });
}
```

---

## 3. Gia hạn Thời gian

### 3.1. Gia hạn Shipping Deadline

```solidity
// Cả Buyer hoặc Seller đều có thể gọi
// Mỗi lần gia hạn thêm 3 ngày
escrow.extendShippingDeadline(txId);

// Kiểm tra còn gia hạn được không (max 3 lần)
bool canExtend = escrow.canExtendDeadline(txId);
```

### 3.2. Gia hạn Inspection Deadline

```solidity
// Gia hạn thời gian kiểm tra hàng
escrow.extendInspectionDeadline(txId);
```

### 3.3. Lắng nghe Event

```javascript
escrow.on("DeadlineExtended", (txId, newDeadline, deadlineType) => {
    console.log(`Transaction ${txId} extended`);
    console.log(`New ${deadlineType} deadline: ${new Date(newDeadline * 1000)}`);
});
```

---

## 4. Multi-Signature Arbiter

### 4.1. Deploy Multi-Sig Arbiter

```solidity
// Deploy với 5 arbiters ban đầu
address[] memory initialArbiters = [
    arbiter1, arbiter2, arbiter3, arbiter4, arbiter5
];
MultiSigArbiter multiSig = new MultiSigArbiter(initialArbiters);

// Set required votes (ví dụ: 3/5)
multiSig.setRequiredVotes(3);
```

### 4.2. Tạo Dispute cần Multi-Sig

```solidity
// Arbiter tạo dispute proposal
uint256 disputeId = multiSig.createDispute(
    escrowAddress,      // Địa chỉ escrow contract
    txId,               // Transaction ID
    5 ether,            // Số tiền tranh chấp (>1 ETH threshold)
    60                  // Đề xuất: Buyer nhận 60%, Seller 40%
);
```

### 4.3. Vote cho Dispute

```solidity
// Các arbiters khác vote
multiSig.vote(disputeId, true);  // Vote FOR
multiSig.vote(disputeId, false); // Vote AGAINST

// Kiểm tra status
(
    address escrowAddr,
    uint256 txId,
    uint256 amount,
    uint256 buyerPercent,
    address proposer,
    uint256 votesFor,
    uint256 votesAgainst,
    bool executed,
    uint256 deadline
) = multiSig.getDisputeInfo(disputeId);

console.log(`Votes: ${votesFor} FOR, ${votesAgainst} AGAINST`);
console.log(`Required: ${await multiSig.requiredVotes()}`);
```

### 4.4. Execute Dispute

```solidity
// Bất kỳ ai cũng có thể execute nếu đủ votes
multiSig.executeDispute(disputeId);
```

### 4.5. Xem Stats của Arbiter

```solidity
(
    bool isActive,
    uint256 totalVotes,
    uint256 successfulVotes,
    uint256 successRate
) = multiSig.getArbiterStats(arbiterAddress);

console.log(`Success rate: ${successRate}%`);
```

---

## 5. Emergency Operations

### 5.1. Pause Contract (Khẩn cấp)

```solidity
// Owner pause khi phát hiện vấn đề
escrow.pauseContract();

// Unpause sau khi fix
escrow.unpauseContract();
```

### 5.2. Emergency Withdrawal

```solidity
// Rút ETH khẩn cấp (chỉ khi absolutely necessary)
escrow.emergencyWithdrawETH();

// Rút token khẩn cấp
escrow.emergencyWithdrawToken(usdtAddress);
```

**⚠️ LUU Ý**: Emergency functions chỉ nên dùng trong các trường hợp:
- Phát hiện critical bug
- Contract bị stuck
- Sau khi đã thông báo cho users
- Có audit report xác nhận vấn đề

---

## 6. Factory Pattern

### 6.1. Tạo Escrow Instance mới

```solidity
EscrowFactory factory = EscrowFactory(factoryAddress);

// Mỗi marketplace/seller có thể tạo escrow riêng
(uint256 escrowId, address escrowAddress) = factory.createEscrowContract(
    "MyMarketplace"  // Tên marketplace
);

console.log(`Created escrow #${escrowId} at ${escrowAddress}`);
```

### 6.2. Quản lý Escrows

```solidity
// Lấy danh sách escrows của user
uint256[] memory myEscrows = factory.getUserEscrows(msg.sender);

// Lấy thông tin chi tiết
EscrowFactory.EscrowInfo memory info = factory.getEscrowInfo(escrowId);
console.log(`Marketplace: ${info.marketplaceName}`);
console.log(`Active: ${info.isActive}`);

// Deactivate escrow
factory.deactivateEscrow(escrowId);
```

---

## 7. Best Practices

### 7.1. Security Checklist

- ✅ Luôn check `isTokenSupported()` trước khi dùng token
- ✅ Approve chính xác số lượng token cần thiết
- ✅ Verify arbiter address trước khi tạo escrow
- ✅ Set reasonable shipping/inspection durations
- ✅ Monitor reputation score của counterparty
- ✅ Sử dụng multi-sig cho giao dịch lớn

### 7.2. Gas Optimization

```solidity
// BAD: Multiple calls
escrow.getTransaction(1);
escrow.getTransaction(2);
escrow.getTransaction(3);

// GOOD: Batch read với view function
uint256[] memory txIds = [1, 2, 3];
// Implement batch getter trong contract nếu cần
```

### 7.3. Error Handling

```javascript
try {
    await escrow.confirmDeliveryAndRelease(txId);
} catch (error) {
    if (error.message.includes("InvalidState")) {
        console.log("Wrong state for this operation");
    } else if (error.message.includes("Unauthorized")) {
        console.log("You don't have permission");
    } else if (error.message.includes("ContractPaused")) {
        console.log("Contract is paused for maintenance");
    }
}
```

### 7.4. Event Monitoring

```javascript
// Subscribe to all important events
escrow.on("EscrowCreated", (txId, buyer, seller, amount) => {
    // Log or notify
});

escrow.on("DisputeOpened", (txId, openedBy, reason) => {
    // Alert admins
});

escrow.on("FundsReleased", (txId, seller, amount, fee) => {
    // Update UI
});
```

---

## 8. Testing Scenarios

### 8.1. Happy Path với Token

```javascript
describe("ERC20 Token Escrow Happy Path", () => {
    it("should complete escrow with USDT", async () => {
        // 1. Setup token
        await escrow.setSupportedToken(usdt.address, true);
        
        // 2. Buyer approves
        await usdt.connect(buyer).approve(escrow.address, 1000e6);
        
        // 3. Create & fund
        const txId = await escrow.connect(buyer).createEscrowWithToken(
            seller.address, arbiter.address, 1000e6, 
            3*24*3600, 100, "Product", usdt.address
        );
        await escrow.connect(buyer).fundEscrow(txId);
        
        // 4. Ship
        await escrow.connect(seller).confirmShipment(txId, "TRACK123", 5*24*3600);
        
        // 5. Confirm & Release
        await escrow.connect(buyer).confirmDeliveryAndRelease(txId);
        
        // 6. Rate each other
        await escrow.connect(buyer).rateSeller(txId, 5);
        await escrow.connect(seller).rateBuyer(txId, 5);
    });
});
```

### 8.2. Dispute với Multi-Sig

```javascript
describe("Multi-Sig Dispute Resolution", () => {
    it("should resolve high-value dispute with votes", async () => {
        // 1. Create dispute
        const disputeId = await multiSig.connect(arbiter1).createDispute(
            escrow.address, txId, ethers.utils.parseEther("5"), 70
        );
        
        // 2. Vote (need 3 votes)
        await multiSig.connect(arbiter2).vote(disputeId, true);
        await multiSig.connect(arbiter3).vote(disputeId, true);
        
        // 3. Execute
        await multiSig.executeDispute(disputeId);
        
        // 4. Verify balances
        // Buyer should receive 70%, Seller 30%
    });
});
```

---

## 9. Troubleshooting

### Common Errors

| Error | Nguyên nhân | Giải pháp |
|-------|------------|-----------|
| `UnsupportedToken` | Token chưa được whitelist | Gọi `setSupportedToken()` |
| `ValueMismatch` | Gửi sai số ETH | Check `amount` parameter |
| `MaxExtensionsReached` | Đã gia hạn 3 lần | Không thể gia hạn thêm |
| `AlreadyRated` | Đã đánh giá rồi | Mỗi bên chỉ rate 1 lần |
| `ContractPaused` | Contract đang pause | Đợi owner unpause |

### Debug Tips

```javascript
// Check transaction state
const tx = await escrow.getTransaction(txId);
console.log("State:", tx.state); // 0=Created, 1=Funded, etc.

// Check deadlines
console.log("Shipping deadline:", new Date(tx.shippingDeadline * 1000));
console.log("Current time:", new Date());

// Check balances
const ethBalance = await escrow.getContractBalance();
const usdtBalance = await escrow.getTokenBalance(usdt.address);
```

---

## 10. Integration Examples

### 10.1. React Component

```jsx
import { ethers } from 'ethers';
import EscrowV2ABI from './EscrowV2.json';

function EscrowComponent() {
    const [escrow, setEscrow] = useState(null);
    
    useEffect(() => {
        const provider = new ethers.providers.Web3Provider(window.ethereum);
        const signer = provider.getSigner();
        const contract = new ethers.Contract(ESCROW_ADDRESS, EscrowV2ABI, signer);
        setEscrow(contract);
    }, []);
    
    const createTokenEscrow = async (seller, amount, token) => {
        // Approve first
        const tokenContract = new ethers.Contract(token, ERC20_ABI, signer);
        await tokenContract.approve(ESCROW_ADDRESS, amount);
        
        // Create escrow
        const tx = await escrow.createEscrowWithToken(
            seller, ARBITER, amount, 3*24*3600, 100, "Product", token
        );
        const receipt = await tx.wait();
        
        // Get txId from event
        const event = receipt.events.find(e => e.event === 'EscrowCreated');
        return event.args.txId;
    };
    
    return (
        <div>
            <button onClick={() => createTokenEscrow(seller, amount, USDT_ADDRESS)}>
                Create USDT Escrow
            </button>
        </div>
    );
}
```

---

**Cần hỗ trợ thêm?** Xem thêm:
- [Deployment Guide](../scripts/deploy_guide.md)
- [API Reference](./API_REFERENCE.md)
- [Security Audit Report](./SECURITY_AUDIT.md)
