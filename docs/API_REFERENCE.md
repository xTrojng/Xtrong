# API Reference - DecentralizedEscrowV2

Tài liệu tham khảo đầy đủ về các functions và events của Smart Contract EscrowV2.

## Table of Contents
- [Core Functions](#core-functions)
- [Rating Functions](#rating-functions)
- [Deadline Extension Functions](#deadline-extension-functions)
- [Admin Functions](#admin-functions)
- [View Functions](#view-functions)
- [Events](#events)
- [Errors](#errors)

---

## Core Functions

### createEscrowWithETH
Tạo escrow transaction mới với thanh toán bằng ETH.

```solidity
function createEscrowWithETH(
    address payable _seller,
    address _arbiter,
    uint256 _amount,
    uint256 _shippingDuration,
    uint256 _feeBps,
    string calldata _description
) external payable returns (uint256 txId)
```

**Parameters:**
- `_seller`: Địa chỉ ví người bán
- `_arbiter`: Địa chỉ ví trọng tài viên
- `_amount`: Số tiền escrow (Wei)
- `_shippingDuration`: Thời gian cho phép giao hàng (giây)
- `_feeBps`: Phí nền tảng (basis points, 100 = 1%)
- `_description`: Mô tả sản phẩm/dịch vụ

**Returns:**
- `txId`: ID của giao dịch escrow vừa tạo

**Modifiers:** `whenNotPaused`

**Events Emitted:** `EscrowCreated`, `EscrowFunded` (nếu gửi kèm ETH)

**Example:**
```javascript
const tx = await escrow.createEscrowWithETH(
    sellerAddress,
    arbiterAddress,
    ethers.utils.parseEther("1.0"),
    3 * 24 * 3600, // 3 days
    100, // 1% fee
    "MacBook Pro 16-inch",
    { value: ethers.utils.parseEther("1.0") }
);
```

---

### createEscrowWithToken
Tạo escrow transaction mới với thanh toán bằng ERC20 token.

```solidity
function createEscrowWithToken(
    address payable _seller,
    address _arbiter,
    uint256 _amount,
    uint256 _shippingDuration,
    uint256 _feeBps,
    string calldata _description,
    address _tokenAddress
) external returns (uint256 txId)
```

**Parameters:**
- Tương tự `createEscrowWithETH` nhưng thêm:
- `_tokenAddress`: Địa chỉ của ERC20 token contract

**Requires:**
- Token phải được whitelist (`supportedTokens[_tokenAddress] == true`)
- Buyer phải approve token trước cho escrow contract

**Example:**
```javascript
// Step 1: Approve
const usdt = new ethers.Contract(USDT_ADDRESS, ERC20_ABI, signer);
await usdt.approve(ESCROW_ADDRESS, amount);

// Step 2: Create escrow
const tx = await escrow.createEscrowWithToken(
    sellerAddress,
    arbiterAddress,
    amount,
    3 * 24 * 3600,
    100,
    "Product description",
    USDT_ADDRESS
);
```

---

### fundEscrow
Nạp tiền cho escrow đã tạo (nếu chưa fund lúc create).

```solidity
function fundEscrow(uint256 _txId) external payable
```

**Parameters:**
- `_txId`: ID của escrow transaction

**Requires:**
- Trạng thái phải là `Created`
- Chỉ buyer mới được gọi
- ETH escrow: phải gửi đúng `msg.value == amount`
- ERC20 escrow: phải approve trước, `msg.value == 0`

**Modifiers:** `whenNotPaused`, `inState(Created)`, `nonReentrant`

---

### confirmShipment
Người bán xác nhận đã giao hàng.

```solidity
function confirmShipment(
    uint256 _txId,
    string calldata _trackingInfo,
    uint256 _inspectionDuration
) external
```

**Parameters:**
- `_txId`: ID của escrow transaction
- `_trackingInfo`: Mã vận đơn hoặc tracking link
- `_inspectionDuration`: Thời gian cho buyer kiểm tra (giây)

**Requires:**
- Trạng thái phải là `Funded`
- Chỉ seller mới được gọi

**Modifiers:** `whenNotPaused`, `inState(Funded)`

**Events Emitted:** `ItemShipped`

---

### confirmDeliveryAndRelease
Buyer xác nhận đã nhận hàng và giải ngân cho seller.

```solidity
function confirmDeliveryAndRelease(uint256 _txId) external
```

**Parameters:**
- `_txId`: ID của escrow transaction

**Requires:**
- Trạng thái phải là `Funded` hoặc `Shipped`
- Chỉ buyer mới được gọi

**Effects:**
- Chuyển tiền cho seller (trừ phí)
- Chuyển phí cho platform
- Update reputation (completedTransactions++)
- Set state = `Completed`

**Modifiers:** `whenNotPaused`, `nonReentrant`

**Events Emitted:** `FundsReleased`

---

### refundBuyerBySeller
Seller chủ động hủy đơn và hoàn tiền cho buyer.

```solidity
function refundBuyerBySeller(uint256 _txId) external
```

**Parameters:**
- `_txId`: ID của escrow transaction

**Requires:**
- Trạng thái phải là `Funded`
- Chỉ seller mới được gọi

**Modifiers:** `whenNotPaused`, `inState(Funded)`, `nonReentrant`

**Events Emitted:** `RefundIssued`

---

### refundOnShippingTimeout
Buyer đòi lại tiền khi seller không giao hàng đúng hạn.

```solidity
function refundOnShippingTimeout(uint256 _txId) external
```

**Parameters:**
- `_txId`: ID của escrow transaction

**Requires:**
- Trạng thái phải là `Funded`
- Chỉ buyer mới được gọi
- `block.timestamp > shippingDeadline`

**Modifiers:** `whenNotPaused`, `inState(Funded)`, `nonReentrant`

**Events Emitted:** `RefundIssued`

---

### claimAfterInspectionTimeout
Seller rút tiền sau khi hết hạn kiểm tra mà buyer không phản hồi.

```solidity
function claimAfterInspectionTimeout(uint256 _txId) external
```

**Parameters:**
- `_txId`: ID của escrow transaction

**Requires:**
- Trạng thái phải là `Shipped`
- Chỉ seller mới được gọi
- `block.timestamp > inspectionDeadline`

**Modifiers:** `whenNotPaused`, `inState(Shipped)`, `nonReentrant`

**Events Emitted:** `FundsReleased`

---

### openDispute
Mở tranh chấp khi có vấn đề.

```solidity
function openDispute(uint256 _txId, string calldata _reason) external
```

**Parameters:**
- `_txId`: ID của escrow transaction
- `_reason`: Lý do tranh chấp

**Requires:**
- Trạng thái phải là `Funded` hoặc `Shipped`
- Buyer hoặc Seller có thể gọi

**Effects:**
- Set state = `Disputed`
- Update reputation (disputedTransactions++)

**Modifiers:** `whenNotPaused`

**Events Emitted:** `DisputeOpened`

---

### resolveDispute
Arbiter phán quyết tranh chấp.

```solidity
function resolveDispute(uint256 _txId, uint256 _buyerPercent) external
```

**Parameters:**
- `_txId`: ID của escrow transaction
- `_buyerPercent`: Phần trăm tiền cho buyer (0-100)

**Requires:**
- Trạng thái phải là `Disputed`
- Chỉ arbiter hoặc owner mới được gọi

**Effects:**
- Chia tiền theo tỷ lệ
- Seller nhận phần của mình (trừ phí)
- Set state = `Resolved`

**Modifiers:** `whenNotPaused`, `inState(Disputed)`, `nonReentrant`

**Events Emitted:** `DisputeResolved`

---

## Rating Functions

### rateSeller
Buyer đánh giá seller sau khi hoàn tất.

```solidity
function rateSeller(uint256 _txId, uint8 _rating) external
```

**Parameters:**
- `_txId`: ID của escrow transaction
- `_rating`: Điểm đánh giá (0-5 sao)

**Requires:**
- Trạng thái phải là `Completed` hoặc `Resolved`
- Chỉ buyer mới được gọi
- Chưa rate trước đó
- Rating phải từ 0-5

**Events Emitted:** `RatingSubmitted`

---

### rateBuyer
Seller đánh giá buyer sau khi hoàn tất.

```solidity
function rateBuyer(uint256 _txId, uint8 _rating) external
```

**Parameters:**
- Tương tự `rateSeller`

**Requires:**
- Chỉ seller mới được gọi

---

## Deadline Extension Functions

### extendShippingDeadline
Gia hạn thời gian giao hàng.

```solidity
function extendShippingDeadline(uint256 _txId) external
```

**Parameters:**
- `_txId`: ID của escrow transaction

**Requires:**
- Trạng thái phải là `Funded`
- Buyer hoặc Seller có thể gọi
- extensionCount < MAX_EXTENSION_COUNT (3)

**Effects:**
- Tăng shippingDeadline thêm EXTENSION_DURATION (3 ngày)
- extensionCount++

**Modifiers:** `whenNotPaused`, `inState(Funded)`

**Events Emitted:** `DeadlineExtended`

---

### extendInspectionDeadline
Gia hạn thời gian kiểm tra.

```solidity
function extendInspectionDeadline(uint256 _txId) external
```

**Parameters:**
- Tương tự `extendShippingDeadline`

**Requires:**
- Trạng thái phải là `Shipped`

---

### cancelEscrow
Hủy escrow trước khi fund.

```solidity
function cancelEscrow(uint256 _txId) external
```

**Parameters:**
- `_txId`: ID của escrow transaction

**Requires:**
- Trạng thái phải là `Created`
- Buyer hoặc Seller có thể gọi

**Modifiers:** `whenNotPaused`, `inState(Created)`

**Events Emitted:** `EscrowCancelled`

---

## Admin Functions

### setFeeRecipient
Thay đổi địa chỉ nhận phí platform.

```solidity
function setFeeRecipient(address payable _newRecipient) external
```

**Modifiers:** `onlyOwner`

---

### setSupportedToken
Thêm/xóa token khỏi whitelist.

```solidity
function setSupportedToken(address _tokenAddress, bool _supported) external
```

**Parameters:**
- `_tokenAddress`: Địa chỉ token contract
- `_supported`: true = whitelist, false = remove

**Modifiers:** `onlyOwner`

**Events Emitted:** `TokenSupportUpdated`

---

### pauseContract / unpauseContract
Tạm dừng hoặc kích hoạt lại contract.

```solidity
function pauseContract() external
function unpauseContract() external
```

**Modifiers:** `onlyOwner`

**Events Emitted:** `ContractPaused`

---

### emergencyWithdrawETH / emergencyWithdrawToken
Rút tiền khẩn cấp (chỉ dùng khi absolutely necessary).

```solidity
function emergencyWithdrawETH() external
function emergencyWithdrawToken(address _tokenAddress) external
```

**Modifiers:** `onlyOwner`

---

## View Functions

### getTransaction
Lấy thông tin chi tiết của escrow transaction.

```solidity
function getTransaction(uint256 _txId) external view returns (EscrowTransaction memory)
```

**Returns:**
```solidity
struct EscrowTransaction {
    uint256 id;
    address payable buyer;
    address payable seller;
    address arbiter;
    uint256 amount;
    PaymentType paymentType;
    address tokenAddress;
    uint256 platformFeePercent;
    EscrowState state;
    uint256 createdAt;
    uint256 shippingDeadline;
    uint256 inspectionDeadline;
    string itemDescription;
    string trackingInfo;
    string disputeReason;
    uint8 buyerRating;
    uint8 sellerRating;
    bool buyerRated;
    bool sellerRated;
    uint256 extensionCount;
}
```

---

### getUserTransactions
Lấy danh sách ID các giao dịch của user.

```solidity
function getUserTransactions(address _user) external view returns (uint256[] memory)
```

---

### getUserReputation
Lấy reputation của user.

```solidity
function getUserReputation(address _user) external view returns (UserReputation memory)
```

**Returns:**
```solidity
struct UserReputation {
    uint256 totalTransactions;
    uint256 completedTransactions;
    uint256 disputedTransactions;
    uint256 totalRatingScore;
    uint256 ratingCount;
}
```

---

### getAverageRating
Tính average rating của user.

```solidity
function getAverageRating(address _user) external view returns (uint256)
```

**Returns:**
- Rating * 100 (ví dụ: 450 = 4.50 sao)

---

### getContractBalance
Lấy số dư ETH của contract.

```solidity
function getContractBalance() external view returns (uint256)
```

---

### getTokenBalance
Lấy số dư token của contract.

```solidity
function getTokenBalance(address _tokenAddress) external view returns (uint256)
```

---

### isTokenSupported
Kiểm tra xem token có được whitelist không.

```solidity
function isTokenSupported(address _tokenAddress) external view returns (bool)
```

---

### canExtendDeadline
Kiểm tra xem giao dịch còn có thể gia hạn không.

```solidity
function canExtendDeadline(uint256 _txId) external view returns (bool)
```

---

### getSystemStats
Lấy thống kê tổng quan của hệ thống.

```solidity
function getSystemStats() external view returns (
    uint256 totalTransactions,
    uint256 contractBalanceETH
)
```

---

## Events

### EscrowCreated
```solidity
event EscrowCreated(
    uint256 indexed txId,
    address indexed buyer,
    address indexed seller,
    address arbiter,
    uint256 amount,
    PaymentType paymentType,
    address tokenAddress,
    string description
)
```

### EscrowFunded
```solidity
event EscrowFunded(
    uint256 indexed txId,
    address indexed buyer,
    uint256 amount
)
```

### ItemShipped
```solidity
event ItemShipped(
    uint256 indexed txId,
    string trackingInfo,
    uint256 inspectionDeadline
)
```

### FundsReleased
```solidity
event FundsReleased(
    uint256 indexed txId,
    address indexed seller,
    uint256 sellerAmount,
    uint256 feeAmount
)
```

### RefundIssued
```solidity
event RefundIssued(
    uint256 indexed txId,
    address indexed buyer,
    uint256 refundAmount
)
```

### DisputeOpened
```solidity
event DisputeOpened(
    uint256 indexed txId,
    address indexed openedBy,
    string reason
)
```

### DisputeResolved
```solidity
event DisputeResolved(
    uint256 indexed txId,
    address indexed arbiter,
    uint256 buyerShare,
    uint256 sellerShare
)
```

### DeadlineExtended
```solidity
event DeadlineExtended(
    uint256 indexed txId,
    uint256 newDeadline,
    string deadlineType
)
```

### RatingSubmitted
```solidity
event RatingSubmitted(
    uint256 indexed txId,
    address indexed rater,
    address indexed ratee,
    uint8 rating
)
```

### EscrowCancelled
```solidity
event EscrowCancelled(
    uint256 indexed txId,
    address indexed cancelledBy
)
```

### TokenSupportUpdated
```solidity
event TokenSupportUpdated(
    address indexed token,
    bool supported
)
```

### ContractPaused
```solidity
event ContractPaused(bool isPaused)
```

---

## Errors

### Custom Errors (Gas efficient)

```solidity
error ZeroAddress();
error ZeroAmount();
error InvalidState(EscrowState current, EscrowState expected);
error Unauthorized();
error FeeTooHigh();
error ValueMismatch(uint256 sent, uint256 expected);
error ShippingDeadlineNotExceeded();
error InspectionPeriodActive();
error InspectionPeriodExceeded();
error TransferFailed();
error ReentrancyGuardTriggered();
error ContractPaused();
error UnsupportedToken();
error MaxExtensionsReached();
error InvalidRating();
error AlreadyRated();
error CannotRateSelf();
```

---

## Constants

```solidity
uint256 public constant MAX_FEE_BPS = 500;  // 5%
uint256 public constant MAX_EXTENSION_COUNT = 3;
uint256 public constant EXTENSION_DURATION = 3 days;
```

---

## Enums

### EscrowState
```solidity
enum EscrowState {
    Created,    // 0
    Funded,     // 1
    Shipped,    // 2
    Completed,  // 3
    Refunded,   // 4
    Disputed,   // 5
    Resolved,   // 6
    Cancelled   // 7
}
```

### PaymentType
```solidity
enum PaymentType {
    ETH,    // 0
    ERC20   // 1
}
```

---

## Gas Estimates

Ước tính gas cost cho các operations (testnet):

| Operation | Gas Cost (approx) |
|-----------|-------------------|
| createEscrowWithETH (fund now) | ~150,000 |
| createEscrowWithToken | ~100,000 |
| fundEscrow (ETH) | ~50,000 |
| fundEscrow (ERC20) | ~80,000 |
| confirmShipment | ~60,000 |
| confirmDeliveryAndRelease | ~80,000 |
| openDispute | ~50,000 |
| resolveDispute | ~100,000 |
| rateSeller/rateBuyer | ~40,000 |
| extendDeadline | ~30,000 |

*Lưu ý: Gas cost thực tế phụ thuộc vào network congestion và state changes.*

---

**Version:** 2.0.0  
**Solidity Version:** ^0.8.20  
**License:** MIT
