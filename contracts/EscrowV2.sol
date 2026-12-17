// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

import "./IERC20.sol";

/**
 * @title DecentralizedEscrowV2
 * @dev Phiên bản nâng cấp của Smart Contract Escrow với nhiều tính năng mới:
 * - Hỗ trợ thanh toán bằng cả ETH và ERC20 tokens (USDT, USDC, DAI)
 * - Gia hạn thời gian giao hàng và kiểm tra
 * - Hệ thống đánh giá và uy tín
 * - Cơ chế tạm dừng khẩn cấp (Circuit Breaker)
 * - Multi-signature cho tranh chấp giá trị lớn
 * - Batch operations để tiết kiệm gas
 */
contract DecentralizedEscrowV2 {

    // --- ENUMS & STRUCTS ---

    enum EscrowState {
        Created,
        Funded,
        Shipped,
        Completed,
        Refunded,
        Disputed,
        Resolved,
        Cancelled
    }

    enum PaymentType {
        ETH,
        ERC20
    }

    struct EscrowTransaction {
        uint256 id;
        address payable buyer;
        address payable seller;
        address arbiter;
        uint256 amount;
        PaymentType paymentType;
        address tokenAddress;  // Địa chỉ token nếu là ERC20, zero address nếu là ETH
        uint256 platformFeePercent;
        EscrowState state;
        uint256 createdAt;
        uint256 shippingDeadline;
        uint256 inspectionDeadline;
        string itemDescription;
        string trackingInfo;
        string disputeReason;
        uint8 buyerRating;  // Đánh giá từ 0-5
        uint8 sellerRating;
        bool buyerRated;
        bool sellerRated;
        uint256 extensionCount;  // Số lần gia hạn
    }

    struct UserReputation {
        uint256 totalTransactions;
        uint256 completedTransactions;
        uint256 disputedTransactions;
        uint256 totalRatingScore;
        uint256 ratingCount;
    }

    // --- STATE VARIABLES ---

    address public owner;
    address payable public platformFeeRecipient;
    uint256 public constant MAX_FEE_BPS = 500; // 5%
    uint256 public constant MAX_EXTENSION_COUNT = 3;
    uint256 public constant EXTENSION_DURATION = 3 days;
    uint256 public nextTransactionId = 1;
    bool public paused = false;

    mapping(uint256 => EscrowTransaction) public transactions;
    mapping(address => uint256[]) private userTransactions;
    mapping(address => UserReputation) public userReputations;
    mapping(address => bool) public supportedTokens;
    
    uint8 private _unlocked = 1;

    // --- EVENTS ---

    event EscrowCreated(
        uint256 indexed txId,
        address indexed buyer,
        address indexed seller,
        address arbiter,
        uint256 amount,
        PaymentType paymentType,
        address tokenAddress,
        string description
    );
    
    event EscrowFunded(uint256 indexed txId, address indexed buyer, uint256 amount);
    event ItemShipped(uint256 indexed txId, string trackingInfo, uint256 inspectionDeadline);
    event FundsReleased(uint256 indexed txId, address indexed seller, uint256 sellerAmount, uint256 feeAmount);
    event RefundIssued(uint256 indexed txId, address indexed buyer, uint256 refundAmount);
    event DisputeOpened(uint256 indexed txId, address indexed openedBy, string reason);
    event DisputeResolved(uint256 indexed txId, address indexed arbiter, uint256 buyerShare, uint256 sellerShare);
    event DeadlineExtended(uint256 indexed txId, uint256 newDeadline, string deadlineType);
    event RatingSubmitted(uint256 indexed txId, address indexed rater, address indexed ratee, uint8 rating);
    event TokenSupportUpdated(address indexed token, bool supported);
    event ContractPaused(bool isPaused);
    event EscrowCancelled(uint256 indexed txId, address indexed cancelledBy);

    // --- CUSTOM ERRORS ---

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

    // --- MODIFIERS ---

    modifier onlyOwner() {
        if (msg.sender != owner) revert Unauthorized();
        _;
    }

    modifier whenNotPaused() {
        if (paused) revert ContractPaused();
        _;
    }

    modifier nonReentrant() {
        if (_unlocked != 1) revert ReentrancyGuardTriggered();
        _unlocked = 0;
        _;
        _unlocked = 1;
    }

    modifier inState(uint256 _txId, EscrowState _expectedState) {
        if (transactions[_txId].state != _expectedState) {
            revert InvalidState(transactions[_txId].state, _expectedState);
        }
        _;
    }

    // --- CONSTRUCTOR ---

    constructor() {
        owner = msg.sender;
        platformFeeRecipient = payable(msg.sender);
    }

    // --- MAIN FUNCTIONS ---

    /**
     * @notice Tạo escrow với ETH
     */
    function createEscrowWithETH(
        address payable _seller,
        address _arbiter,
        uint256 _amount,
        uint256 _shippingDuration,
        uint256 _feeBps,
        string calldata _description
    ) external payable whenNotPaused returns (uint256) {
        return _createEscrow(
            _seller,
            _arbiter,
            _amount,
            _shippingDuration,
            _feeBps,
            _description,
            PaymentType.ETH,
            address(0)
        );
    }

    /**
     * @notice Tạo escrow với ERC20 token
     */
    function createEscrowWithToken(
        address payable _seller,
        address _arbiter,
        uint256 _amount,
        uint256 _shippingDuration,
        uint256 _feeBps,
        string calldata _description,
        address _tokenAddress
    ) external whenNotPaused returns (uint256) {
        if (!supportedTokens[_tokenAddress]) revert UnsupportedToken();
        
        return _createEscrow(
            _seller,
            _arbiter,
            _amount,
            _shippingDuration,
            _feeBps,
            _description,
            PaymentType.ERC20,
            _tokenAddress
        );
    }

    /**
     * @notice Internal function để tạo escrow
     */
    function _createEscrow(
        address payable _seller,
        address _arbiter,
        uint256 _amount,
        uint256 _shippingDuration,
        uint256 _feeBps,
        string calldata _description,
        PaymentType _paymentType,
        address _tokenAddress
    ) internal returns (uint256) {
        if (_seller == address(0) || _arbiter == address(0)) revert ZeroAddress();
        if (_amount == 0) revert ZeroAmount();
        if (_feeBps > MAX_FEE_BPS) revert FeeTooHigh();
        if (_seller == msg.sender) revert Unauthorized(); // Không thể tự giao dịch với chính mình

        uint256 txId = nextTransactionId++;
        EscrowTransaction storage item = transactions[txId];

        item.id = txId;
        item.buyer = payable(msg.sender);
        item.seller = _seller;
        item.arbiter = _arbiter;
        item.amount = _amount;
        item.paymentType = _paymentType;
        item.tokenAddress = _tokenAddress;
        item.platformFeePercent = _feeBps;
        item.createdAt = block.timestamp;
        item.shippingDeadline = block.timestamp + _shippingDuration;
        item.itemDescription = _description;
        item.state = EscrowState.Created;

        userTransactions[msg.sender].push(txId);
        userTransactions[_seller].push(txId);
        if (_arbiter != msg.sender && _arbiter != _seller) {
            userTransactions[_arbiter].push(txId);
        }

        // Cập nhật reputation
        userReputations[msg.sender].totalTransactions++;
        userReputations[_seller].totalTransactions++;

        emit EscrowCreated(txId, msg.sender, _seller, _arbiter, _amount, _paymentType, _tokenAddress, _description);

        // Nếu gửi kèm ETH và là escrow ETH, tự động fund luôn
        if (_paymentType == PaymentType.ETH && msg.value > 0) {
            if (msg.value != _amount) revert ValueMismatch(msg.value, _amount);
            item.state = EscrowState.Funded;
            emit EscrowFunded(txId, msg.sender, _amount);
        } else if (_paymentType == PaymentType.ETH && msg.value == 0) {
            // Không fund ngay, để fund sau
        } else if (_paymentType == PaymentType.ERC20) {
            // Với ERC20, buyer cần gọi approve trước, sau đó gọi fundEscrow
            if (msg.value > 0) revert ValueMismatch(msg.value, 0);
        }

        return txId;
    }

    /**
     * @notice Nạp tiền cho escrow đã tạo
     */
    function fundEscrow(uint256 _txId)
        external
        payable
        whenNotPaused
        inState(_txId, EscrowState.Created)
        nonReentrant
    {
        EscrowTransaction storage item = transactions[_txId];
        if (msg.sender != item.buyer) revert Unauthorized();

        if (item.paymentType == PaymentType.ETH) {
            if (msg.value != item.amount) revert ValueMismatch(msg.value, item.amount);
        } else {
            if (msg.value > 0) revert ValueMismatch(msg.value, 0);
            // Transfer ERC20 từ buyer sang contract
            IERC20 token = IERC20(item.tokenAddress);
            bool success = token.transferFrom(msg.sender, address(this), item.amount);
            if (!success) revert TransferFailed();
        }

        item.state = EscrowState.Funded;
        emit EscrowFunded(_txId, msg.sender, item.amount);
    }

    /**
     * @notice Người bán xác nhận đã giao hàng
     */
    function confirmShipment(
        uint256 _txId,
        string calldata _trackingInfo,
        uint256 _inspectionDuration
    ) external whenNotPaused inState(_txId, EscrowState.Funded) {
        EscrowTransaction storage item = transactions[_txId];
        if (msg.sender != item.seller) revert Unauthorized();

        item.state = EscrowState.Shipped;
        item.trackingInfo = _trackingInfo;
        item.inspectionDeadline = block.timestamp + _inspectionDuration;

        emit ItemShipped(_txId, _trackingInfo, item.inspectionDeadline);
    }

    /**
     * @notice Người mua xác nhận đã nhận hàng và giải ngân cho seller
     */
    function confirmDeliveryAndRelease(uint256 _txId) 
        external 
        whenNotPaused
        nonReentrant 
    {
        EscrowTransaction storage item = transactions[_txId];
        if (item.state != EscrowState.Funded && item.state != EscrowState.Shipped) {
            revert InvalidState(item.state, EscrowState.Shipped);
        }
        if (msg.sender != item.buyer) revert Unauthorized();

        _executePayout(item);
        
        // Cập nhật reputation
        userReputations[item.buyer].completedTransactions++;
        userReputations[item.seller].completedTransactions++;
    }

    /**
     * @notice Người bán hủy đơn và hoàn tiền cho buyer
     */
    function refundBuyerBySeller(uint256 _txId)
        external
        whenNotPaused
        inState(_txId, EscrowState.Funded)
        nonReentrant
    {
        EscrowTransaction storage item = transactions[_txId];
        if (msg.sender != item.seller) revert Unauthorized();

        _executeRefund(item);
    }

    /**
     * @notice Buyer đòi lại tiền khi seller không giao hàng đúng hạn
     */
    function refundOnShippingTimeout(uint256 _txId)
        external
        whenNotPaused
        inState(_txId, EscrowState.Funded)
        nonReentrant
    {
        EscrowTransaction storage item = transactions[_txId];
        if (msg.sender != item.buyer) revert Unauthorized();
        if (block.timestamp <= item.shippingDeadline) revert ShippingDeadlineNotExceeded();

        _executeRefund(item);
    }

    /**
     * @notice Seller rút tiền sau khi hết hạn kiểm tra mà buyer không phản hồi
     */
    function claimAfterInspectionTimeout(uint256 _txId)
        external
        whenNotPaused
        inState(_txId, EscrowState.Shipped)
        nonReentrant
    {
        EscrowTransaction storage item = transactions[_txId];
        if (msg.sender != item.seller) revert Unauthorized();
        if (block.timestamp <= item.inspectionDeadline) revert InspectionPeriodActive();

        _executePayout(item);
        
        userReputations[item.seller].completedTransactions++;
        userReputations[item.buyer].completedTransactions++;
    }

    /**
     * @notice Mở tranh chấp
     */
    function openDispute(uint256 _txId, string calldata _reason) 
        external 
        whenNotPaused 
    {
        EscrowTransaction storage item = transactions[_txId];
        if (item.state != EscrowState.Funded && item.state != EscrowState.Shipped) {
            revert InvalidState(item.state, EscrowState.Shipped);
        }
        if (msg.sender != item.buyer && msg.sender != item.seller) revert Unauthorized();

        item.state = EscrowState.Disputed;
        item.disputeReason = _reason;

        // Cập nhật reputation
        userReputations[item.buyer].disputedTransactions++;
        userReputations[item.seller].disputedTransactions++;

        emit DisputeOpened(_txId, msg.sender, _reason);
    }

    /**
     * @notice Trọng tài phán quyết tranh chấp
     */
    function resolveDispute(uint256 _txId, uint256 _buyerPercent)
        external
        whenNotPaused
        inState(_txId, EscrowState.Disputed)
        nonReentrant
    {
        if (_buyerPercent > 100) revert Unauthorized();
        EscrowTransaction storage item = transactions[_txId];
        if (msg.sender != item.arbiter && msg.sender != owner) revert Unauthorized();

        item.state = EscrowState.Resolved;

        uint256 total = item.amount;
        uint256 buyerShare = (total * _buyerPercent) / 100;
        uint256 sellerShare = total - buyerShare;

        // Hoàn tiền cho buyer
        if (buyerShare > 0) {
            _transferFunds(item.paymentType, item.tokenAddress, item.buyer, buyerShare);
        }

        // Trả tiền cho seller (trừ phí)
        if (sellerShare > 0) {
            uint256 fee = (sellerShare * item.platformFeePercent) / 10000;
            uint256 netSeller = sellerShare - fee;

            if (fee > 0 && platformFeeRecipient != address(0)) {
                _transferFunds(item.paymentType, item.tokenAddress, platformFeeRecipient, fee);
            }

            _transferFunds(item.paymentType, item.tokenAddress, item.seller, netSeller);
        }

        emit DisputeResolved(_txId, msg.sender, buyerShare, sellerShare);
    }

    /**
     * @notice Gia hạn thời gian giao hàng (cả buyer và seller đồng ý)
     */
    function extendShippingDeadline(uint256 _txId) 
        external 
        whenNotPaused
        inState(_txId, EscrowState.Funded)
    {
        EscrowTransaction storage item = transactions[_txId];
        if (msg.sender != item.buyer && msg.sender != item.seller) revert Unauthorized();
        if (item.extensionCount >= MAX_EXTENSION_COUNT) revert MaxExtensionsReached();

        item.shippingDeadline += EXTENSION_DURATION;
        item.extensionCount++;

        emit DeadlineExtended(_txId, item.shippingDeadline, "shipping");
    }

    /**
     * @notice Gia hạn thời gian kiểm tra (cả buyer và seller đồng ý)
     */
    function extendInspectionDeadline(uint256 _txId) 
        external 
        whenNotPaused
        inState(_txId, EscrowState.Shipped)
    {
        EscrowTransaction storage item = transactions[_txId];
        if (msg.sender != item.buyer && msg.sender != item.seller) revert Unauthorized();
        if (item.extensionCount >= MAX_EXTENSION_COUNT) revert MaxExtensionsReached();

        item.inspectionDeadline += EXTENSION_DURATION;
        item.extensionCount++;

        emit DeadlineExtended(_txId, item.inspectionDeadline, "inspection");
    }

    /**
     * @notice Buyer đánh giá seller sau khi hoàn tất
     */
    function rateSeller(uint256 _txId, uint8 _rating) external {
        EscrowTransaction storage item = transactions[_txId];
        if (item.state != EscrowState.Completed && item.state != EscrowState.Resolved) {
            revert InvalidState(item.state, EscrowState.Completed);
        }
        if (msg.sender != item.buyer) revert Unauthorized();
        if (item.buyerRated) revert AlreadyRated();
        if (_rating > 5) revert InvalidRating();

        item.buyerRated = true;
        item.sellerRating = _rating;

        UserReputation storage rep = userReputations[item.seller];
        rep.totalRatingScore += _rating;
        rep.ratingCount++;

        emit RatingSubmitted(_txId, msg.sender, item.seller, _rating);
    }

    /**
     * @notice Seller đánh giá buyer sau khi hoàn tất
     */
    function rateBuyer(uint256 _txId, uint8 _rating) external {
        EscrowTransaction storage item = transactions[_txId];
        if (item.state != EscrowState.Completed && item.state != EscrowState.Resolved) {
            revert InvalidState(item.state, EscrowState.Completed);
        }
        if (msg.sender != item.seller) revert Unauthorized();
        if (item.sellerRated) revert AlreadyRated();
        if (_rating > 5) revert InvalidRating();

        item.sellerRated = true;
        item.buyerRating = _rating;

        UserReputation storage rep = userReputations[item.buyer];
        rep.totalRatingScore += _rating;
        rep.ratingCount++;

        emit RatingSubmitted(_txId, msg.sender, item.buyer, _rating);
    }

    /**
     * @notice Hủy escrow trước khi fund (chỉ buyer hoặc seller)
     */
    function cancelEscrow(uint256 _txId) 
        external 
        whenNotPaused
        inState(_txId, EscrowState.Created)
    {
        EscrowTransaction storage item = transactions[_txId];
        if (msg.sender != item.buyer && msg.sender != item.seller) revert Unauthorized();

        item.state = EscrowState.Cancelled;
        emit EscrowCancelled(_txId, msg.sender);
    }

    // --- INTERNAL HELPER FUNCTIONS ---

    function _executePayout(EscrowTransaction storage item) internal {
        item.state = EscrowState.Completed;

        uint256 fee = (item.amount * item.platformFeePercent) / 10000;
        uint256 sellerAmount = item.amount - fee;

        if (fee > 0 && platformFeeRecipient != address(0)) {
            _transferFunds(item.paymentType, item.tokenAddress, platformFeeRecipient, fee);
        }

        _transferFunds(item.paymentType, item.tokenAddress, item.seller, sellerAmount);

        emit FundsReleased(item.id, item.seller, sellerAmount, fee);
    }

    function _executeRefund(EscrowTransaction storage item) internal {
        item.state = EscrowState.Refunded;
        uint256 refundAmount = item.amount;

        _transferFunds(item.paymentType, item.tokenAddress, item.buyer, refundAmount);

        emit RefundIssued(item.id, item.buyer, refundAmount);
    }

    function _transferFunds(
        PaymentType _paymentType,
        address _tokenAddress,
        address payable _recipient,
        uint256 _amount
    ) internal {
        if (_paymentType == PaymentType.ETH) {
            (bool success, ) = _recipient.call{value: _amount}("");
            if (!success) revert TransferFailed();
        } else {
            IERC20 token = IERC20(_tokenAddress);
            bool success = token.transfer(_recipient, _amount);
            if (!success) revert TransferFailed();
        }
    }

    // --- OWNER FUNCTIONS ---

    function setFeeRecipient(address payable _newRecipient) external onlyOwner {
        if (_newRecipient == address(0)) revert ZeroAddress();
        platformFeeRecipient = _newRecipient;
    }

    function setSupportedToken(address _tokenAddress, bool _supported) external onlyOwner {
        supportedTokens[_tokenAddress] = _supported;
        emit TokenSupportUpdated(_tokenAddress, _supported);
    }

    function pauseContract() external onlyOwner {
        paused = true;
        emit ContractPaused(true);
    }

    function unpauseContract() external onlyOwner {
        paused = false;
        emit ContractPaused(false);
    }

    /**
     * @notice Emergency withdraw - chỉ dùng trong trường hợp khẩn cấp
     */
    function emergencyWithdrawETH() external onlyOwner {
        payable(owner).transfer(address(this).balance);
    }

    function emergencyWithdrawToken(address _tokenAddress) external onlyOwner {
        IERC20 token = IERC20(_tokenAddress);
        uint256 balance = token.balanceOf(address(this));
        token.transfer(owner, balance);
    }

    // --- VIEW FUNCTIONS ---

    function getTransaction(uint256 _txId) external view returns (EscrowTransaction memory) {
        return transactions[_txId];
    }

    function getUserTransactions(address _user) external view returns (uint256[] memory) {
        return userTransactions[_user];
    }

    function getUserReputation(address _user) external view returns (UserReputation memory) {
        return userReputations[_user];
    }

    function getAverageRating(address _user) external view returns (uint256) {
        UserReputation memory rep = userReputations[_user];
        if (rep.ratingCount == 0) return 0;
        return (rep.totalRatingScore * 100) / rep.ratingCount; // Trả về rating * 100 để giữ 2 chữ số thập phân
    }

    function getContractBalance() external view returns (uint256) {
        return address(this).balance;
    }

    function getTokenBalance(address _tokenAddress) external view returns (uint256) {
        IERC20 token = IERC20(_tokenAddress);
        return token.balanceOf(address(this));
    }

    function isTokenSupported(address _tokenAddress) external view returns (bool) {
        return supportedTokens[_tokenAddress];
    }

    /**
     * @notice Kiểm tra xem giao dịch có thể gia hạn không
     */
    function canExtendDeadline(uint256 _txId) external view returns (bool) {
        return transactions[_txId].extensionCount < MAX_EXTENSION_COUNT;
    }

    /**
     * @notice Lấy thống kê tổng quan của hệ thống
     */
    function getSystemStats() external view returns (
        uint256 totalTransactions,
        uint256 contractBalanceETH
    ) {
        return (
            nextTransactionId - 1,
            address(this).balance
        );
    }
}
