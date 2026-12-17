// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

import "./IERC20.sol";

/**
 * @title DecentralizedEscrow
 * @dev Hợp đồng thông minh Ký quỹ an toàn cho giao dịch trực tuyến trên Blockchain.
 * Hỗ trợ thanh toán cả Native Coin (ETH) và Stablecoin (USDT, USDC).
 * Tích hợp đầy đủ: Quản lý vòng đời đơn hàng, Giải quyết tranh chấp, Đánh giá uy tín & Bằng chứng on-chain.
 */
contract DecentralizedEscrow {

    enum EscrowState {
        Created,     // Đã khởi tạo
        Funded,      // Đã nạp tiền ký quỹ
        Shipped,     // Đang vận chuyển / bàn giao
        Completed,   // Hoàn tất và giải ngân
        Refunded,    // Đã hoàn tiền
        Disputed,    // Đang tranh chấp
        Resolved     // Đã phán quyết
    }

    struct EscrowTransaction {
        uint256 id;
        address payable buyer;
        address payable seller;
        address arbiter;
        address token;               // address(0) là Native ETH, khác 0 là ERC-20 (USDT, USDC)
        uint256 amount;              // Số tiền ký quỹ
        uint256 platformFeePercent;  // Tỷ lệ phí nền tảng tính theo phần vạn (100 = 1%)
        EscrowState state;
        uint256 createdAt;
        uint256 shippingDeadline;    // Hạn chót người bán phải giao hàng
        uint256 inspectionDeadline;  // Hạn chót người mua kiểm tra hàng
        string itemDescription;      // Mô tả đơn hàng
        string trackingInfo;        // Mã vận đơn hoặc liên kết bàn giao số
        string disputeReason;       // Lý do khiếu nại
        string disputeEvidence;     // Đường dẫn bằng chứng (Hình ảnh / Video / IPFS)
        uint8 rating;               // Đánh giá Người bán (1 đến 5 sao)
        string reviewComment;       // Nhận xét của Người mua
    }

    address public owner;
    address payable public platformFeeRecipient;
    uint256 public constant MAX_FEE_BPS = 500; // Tối đa 5%
    uint256 public nextTransactionId = 1;

    mapping(uint256 => EscrowTransaction) public transactions;
    mapping(address => uint256[]) private userTransactions;

    // Chống Reentrancy
    uint8 private _unlocked = 1;

    // Events
    event EscrowCreated(
        uint256 indexed txId,
        address indexed buyer,
        address indexed seller,
        address arbiter,
        address token,
        uint256 amount,
        string description
    );
    event EscrowFunded(uint256 indexed txId, address indexed buyer, uint256 amount);
    event ItemShipped(uint256 indexed txId, string trackingInfo, uint256 inspectionDeadline);
    event FundsReleased(uint256 indexed txId, address indexed seller, uint256 sellerAmount, uint256 feeAmount);
    event RefundIssued(uint256 indexed txId, address indexed buyer, uint256 refundAmount);
    event DisputeOpened(uint256 indexed txId, address indexed openedBy, string reason, string evidence);
    event DisputeResolved(
        uint256 indexed txId,
        address indexed arbiter,
        uint256 buyerShare,
        uint256 sellerShare
    );
    event SellerRated(uint256 indexed txId, uint8 rating, string comment);

    // Custom Errors
    error ZeroAddress();
    error ZeroAmount();
    error InvalidState(EscrowState current, EscrowState expected);
    error Unauthorized();
    error FeeTooHigh();
    error ValueMismatch(uint256 sent, uint256 expected);
    error ShippingDeadlineNotExceeded();
    error InspectionPeriodActive();
    error TransferFailed();
    error ReentrancyGuardTriggered();
    error InvalidRating();

    modifier onlyOwner() {
        if (msg.sender != owner) revert Unauthorized();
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

    constructor() {
        owner = msg.sender;
        platformFeeRecipient = payable(msg.sender);
    }

    /**
     * @notice Khởi tạo giao dịch ký quỹ mới.
     * @param _seller Địa chỉ Người bán
     * @param _arbiter Địa chỉ Trọng tài viên phân xử
     * @param _token Địa chỉ Token ERC20 (truyền address(0) nếu dùng ETH)
     * @param _amount Số tiền thanh toán
     * @param _shippingDuration Thời gian cho phép gửi hàng (tính bằng giây)
     * @param _feeBps Tỷ lệ phí sàn (100 = 1%)
     * @param _description Mô tả sản phẩm / dịch vụ
     */
    function createEscrow(
        address payable _seller,
        address _arbiter,
        address _token,
        uint256 _amount,
        uint256 _shippingDuration,
        uint256 _feeBps,
        string calldata _description
    ) external payable returns (uint256) {
        if (_seller == address(0) || _arbiter == address(0)) revert ZeroAddress();
        if (_amount == 0) revert ZeroAmount();
        if (_feeBps > MAX_FEE_BPS) revert FeeTooHigh();

        uint256 txId = nextTransactionId++;
        EscrowTransaction storage item = transactions[txId];

        item.id = txId;
        item.buyer = payable(msg.sender);
        item.seller = _seller;
        item.arbiter = _arbiter;
        item.token = _token;
        item.amount = _amount;
        item.platformFeePercent = _feeBps;
        item.createdAt = block.timestamp;
        item.shippingDeadline = block.timestamp + _shippingDuration;
        item.itemDescription = _description;

        userTransactions[msg.sender].push(txId);
        userTransactions[_seller].push(txId);
        if (_arbiter != msg.sender && _arbiter != _seller) {
            userTransactions[_arbiter].push(txId);
        }

        emit EscrowCreated(txId, msg.sender, _seller, _arbiter, _token, _amount, _description);

        // Xử lý nạp tiền ngay nếu có
        if (_token == address(0)) {
            if (msg.value == _amount) {
                item.state = EscrowState.Funded;
                emit EscrowFunded(txId, msg.sender, _amount);
            } else if (msg.value == 0) {
                item.state = EscrowState.Created;
            } else {
                revert ValueMismatch(msg.value, _amount);
            }
        } else {
            if (msg.value > 0) revert ValueMismatch(msg.value, 0);
            item.state = EscrowState.Created;
        }

        return txId;
    }

    /**
     * @notice Nạp tiền ký quỹ (Hỗ trợ ETH và Token ERC-20).
     */
    function fundEscrow(uint256 _txId)
        external
        payable
        inState(_txId, EscrowState.Created)
        nonReentrant
    {
        EscrowTransaction storage item = transactions[_txId];
        if (msg.sender != item.buyer) revert Unauthorized();

        if (item.token == address(0)) {
            if (msg.value != item.amount) revert ValueMismatch(msg.value, item.amount);
        } else {
            if (msg.value > 0) revert ValueMismatch(msg.value, 0);
            bool success = IERC20(item.token).transferFrom(msg.sender, address(this), item.amount);
            if (!success) revert TransferFailed();
        }

        item.state = EscrowState.Funded;
        emit EscrowFunded(_txId, msg.sender, item.amount);
    }

    /**
     * @notice Người bán xác nhận đã gửi hàng kèm mã vận đơn.
     */
    function confirmShipment(
        uint256 _txId,
        string calldata _trackingInfo,
        uint256 _inspectionDuration
    ) external inState(_txId, EscrowState.Funded) {
        EscrowTransaction storage item = transactions[_txId];
        if (msg.sender != item.seller) revert Unauthorized();

        item.state = EscrowState.Shipped;
        item.trackingInfo = _trackingInfo;
        item.inspectionDeadline = block.timestamp + _inspectionDuration;

        emit ItemShipped(_txId, _trackingInfo, item.inspectionDeadline);
    }

    /**
     * @notice Người mua nghiệm thu và giải ngân tiền cho Người bán.
     */
    function confirmDeliveryAndRelease(uint256 _txId) external nonReentrant {
        EscrowTransaction storage item = transactions[_txId];
        if (item.state != EscrowState.Funded && item.state != EscrowState.Shipped) {
            revert InvalidState(item.state, EscrowState.Shipped);
        }
        if (msg.sender != item.buyer) revert Unauthorized();

        _executePayout(item);
    }

    /**
     * @notice Người mua đánh giá chất lượng và để lại nhận xét sau khi hoàn tất.
     */
    function rateSeller(uint256 _txId, uint8 _rating, string calldata _comment) external {
        EscrowTransaction storage item = transactions[_txId];
        if (item.state != EscrowState.Completed) revert InvalidState(item.state, EscrowState.Completed);
        if (msg.sender != item.buyer) revert Unauthorized();
        if (_rating < 1 || _rating > 5) revert InvalidRating();

        item.rating = _rating;
        item.reviewComment = _comment;

        emit SellerRated(_txId, _rating, _comment);
    }

    /**
     * @notice Người bán chủ động hủy đơn và hoàn tiền cho Người mua.
     */
    function refundBuyerBySeller(uint256 _txId)
        external
        inState(_txId, EscrowState.Funded)
        nonReentrant
    {
        EscrowTransaction storage item = transactions[_txId];
        if (msg.sender != item.seller) revert Unauthorized();

        item.state = EscrowState.Refunded;
        _transferFund(item.token, item.buyer, item.amount);

        emit RefundIssued(_txId, item.buyer, item.amount);
    }

    /**
     * @notice Người mua đòi lại tiền khi quá thời hạn người bán không gửi hàng.
     */
    function refundOnShippingTimeout(uint256 _txId)
        external
        inState(_txId, EscrowState.Funded)
        nonReentrant
    {
        EscrowTransaction storage item = transactions[_txId];
        if (msg.sender != item.buyer) revert Unauthorized();
        if (block.timestamp <= item.shippingDeadline) revert ShippingDeadlineNotExceeded();

        item.state = EscrowState.Refunded;
        _transferFund(item.token, item.buyer, item.amount);

        emit RefundIssued(_txId, item.buyer, item.amount);
    }

    /**
     * @notice Người bán rút tiền khi hết hạn kiểm tra mà người mua không phản hồi.
     */
    function claimAfterInspectionTimeout(uint256 _txId)
        external
        inState(_txId, EscrowState.Shipped)
        nonReentrant
    {
        EscrowTransaction storage item = transactions[_txId];
        if (msg.sender != item.seller) revert Unauthorized();
        if (block.timestamp <= item.inspectionDeadline) revert InspectionPeriodActive();

        _executePayout(item);
    }

    /**
     * @notice Mở khiếu nại tranh chấp kèm đường dẫn bằng chứng.
     */
    function openDispute(
        uint256 _txId,
        string calldata _reason,
        string calldata _evidenceUri
    ) external {
        EscrowTransaction storage item = transactions[_txId];
        if (item.state != EscrowState.Funded && item.state != EscrowState.Shipped) {
            revert InvalidState(item.state, EscrowState.Shipped);
        }
        if (msg.sender != item.buyer && msg.sender != item.seller) revert Unauthorized();

        item.state = EscrowState.Disputed;
        item.disputeReason = _reason;
        item.disputeEvidence = _evidenceUri;

        emit DisputeOpened(_txId, msg.sender, _reason, _evidenceUri);
    }

    /**
     * @notice Trọng tài viên phán quyết phân chia tiền giữa Người mua và Người bán.
     */
    function resolveDispute(uint256 _txId, uint256 _buyerPercent)
        external
        inState(_txId, EscrowState.Disputed)
        nonReentrant
    {
        if (_buyerPercent > 100) revert Unauthorized();
        EscrowTransaction storage item = transactions[_txId];
        if (msg.sender != item.arbiter) revert Unauthorized();

        item.state = EscrowState.Resolved;

        uint256 total = item.amount;
        uint256 buyerShare = (total * _buyerPercent) / 100;
        uint256 sellerShare = total - buyerShare;

        if (buyerShare > 0) {
            _transferFund(item.token, item.buyer, buyerShare);
        }

        if (sellerShare > 0) {
            uint256 fee = (sellerShare * item.platformFeePercent) / 10000;
            uint256 netSeller = sellerShare - fee;

            if (fee > 0 && platformFeeRecipient != address(0)) {
                _transferFund(item.token, platformFeeRecipient, fee);
            }

            _transferFund(item.token, item.seller, netSeller);
        }

        emit DisputeResolved(_txId, msg.sender, buyerShare, sellerShare);
    }

    // Helpers
    function _executePayout(EscrowTransaction storage item) internal {
        item.state = EscrowState.Completed;

        uint256 fee = (item.amount * item.platformFeePercent) / 10000;
        uint256 sellerAmount = item.amount - fee;

        if (fee > 0 && platformFeeRecipient != address(0)) {
            _transferFund(item.token, platformFeeRecipient, fee);
        }

        _transferFund(item.token, item.seller, sellerAmount);

        emit FundsReleased(item.id, item.seller, sellerAmount, fee);
    }

    function _transferFund(address _token, address payable _to, uint256 _amount) internal {
        if (_amount == 0) return;
        if (_token == address(0)) {
            (bool success, ) = _to.call{value: _amount}("");
            if (!success) revert TransferFailed();
        } else {
            bool success = IERC20(_token).transfer(_to, _amount);
            if (!success) revert TransferFailed();
        }
    }

    function setFeeRecipient(address payable _newRecipient) external onlyOwner {
        if (_newRecipient == address(0)) revert ZeroAddress();
        platformFeeRecipient = _newRecipient;
    }

    function getTransaction(uint256 _txId) external view returns (EscrowTransaction memory) {
        return transactions[_txId];
    }

    function getUserTransactions(address _user) external view returns (uint256[] memory) {
        return userTransactions[_user];
    }
}
