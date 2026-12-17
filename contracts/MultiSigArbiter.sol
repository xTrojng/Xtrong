// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

/**
 * @title MultiSigArbiter
 * @dev Multi-signature arbiter cho các tranh chấp escrow giá trị lớn
 * Yêu cầu đa số trọng tài viên phải đồng ý trước khi phán quyết
 */
contract MultiSigArbiter {
    
    struct Dispute {
        uint256 disputeId;
        address escrowContract;
        uint256 transactionId;
        uint256 disputeAmount;
        uint256 proposedBuyerPercent;
        address proposer;
        uint256 votesFor;
        uint256 votesAgainst;
        mapping(address => bool) hasVoted;
        bool executed;
        uint256 createdAt;
        uint256 deadline;
    }

    struct Arbiter {
        bool isActive;
        uint256 totalVotes;
        uint256 successfulVotes;
        uint256 joinedAt;
    }

    address public owner;
    uint256 public nextDisputeId = 1;
    uint256 public constant VOTING_PERIOD = 3 days;
    uint256 public constant HIGH_VALUE_THRESHOLD = 1 ether; // Ngưỡng cần multi-sig
    uint256 public requiredVotes = 3; // Số vote tối thiểu để thông qua

    mapping(uint256 => Dispute) public disputes;
    mapping(address => Arbiter) public arbiters;
    address[] public arbiterList;

    event ArbiterAdded(address indexed arbiter);
    event ArbiterRemoved(address indexed arbiter);
    event DisputeCreated(uint256 indexed disputeId, address indexed escrow, uint256 txId);
    event VoteCast(uint256 indexed disputeId, address indexed arbiter, bool support);
    event DisputeExecuted(uint256 indexed disputeId, uint256 buyerPercent);
    event RequiredVotesChanged(uint256 oldValue, uint256 newValue);

    modifier onlyOwner() {
        require(msg.sender == owner, "Not owner");
        _;
    }

    modifier onlyArbiter() {
        require(arbiters[msg.sender].isActive, "Not an active arbiter");
        _;
    }

    constructor(address[] memory _initialArbiters) {
        owner = msg.sender;
        
        for (uint256 i = 0; i < _initialArbiters.length; i++) {
            _addArbiter(_initialArbiters[i]);
        }
    }

    /**
     * @notice Thêm trọng tài viên mới
     */
    function addArbiter(address _arbiter) external onlyOwner {
        _addArbiter(_arbiter);
    }

    function _addArbiter(address _arbiter) internal {
        require(_arbiter != address(0), "Zero address");
        require(!arbiters[_arbiter].isActive, "Already arbiter");
        
        arbiters[_arbiter] = Arbiter({
            isActive: true,
            totalVotes: 0,
            successfulVotes: 0,
            joinedAt: block.timestamp
        });
        
        arbiterList.push(_arbiter);
        emit ArbiterAdded(_arbiter);
    }

    /**
     * @notice Xóa trọng tài viên
     */
    function removeArbiter(address _arbiter) external onlyOwner {
        require(arbiters[_arbiter].isActive, "Not an active arbiter");
        
        arbiters[_arbiter].isActive = false;
        
        // Xóa khỏi array (tốn gas nhưng cần thiết)
        for (uint256 i = 0; i < arbiterList.length; i++) {
            if (arbiterList[i] == _arbiter) {
                arbiterList[i] = arbiterList[arbiterList.length - 1];
                arbiterList.pop();
                break;
            }
        }
        
        emit ArbiterRemoved(_arbiter);
    }

    /**
     * @notice Tạo tranh chấp mới cần multi-sig
     */
    function createDispute(
        address _escrowContract,
        uint256 _transactionId,
        uint256 _disputeAmount,
        uint256 _proposedBuyerPercent
    ) external onlyArbiter returns (uint256) {
        require(_proposedBuyerPercent <= 100, "Invalid percentage");
        require(_disputeAmount >= HIGH_VALUE_THRESHOLD, "Below threshold");
        
        uint256 disputeId = nextDisputeId++;
        Dispute storage dispute = disputes[disputeId];
        
        dispute.disputeId = disputeId;
        dispute.escrowContract = _escrowContract;
        dispute.transactionId = _transactionId;
        dispute.disputeAmount = _disputeAmount;
        dispute.proposedBuyerPercent = _proposedBuyerPercent;
        dispute.proposer = msg.sender;
        dispute.createdAt = block.timestamp;
        dispute.deadline = block.timestamp + VOTING_PERIOD;
        
        // Proposer tự động vote FOR
        dispute.votesFor = 1;
        dispute.hasVoted[msg.sender] = true;
        arbiters[msg.sender].totalVotes++;
        
        emit DisputeCreated(disputeId, _escrowContract, _transactionId);
        emit VoteCast(disputeId, msg.sender, true);
        
        return disputeId;
    }

    /**
     * @notice Vote cho tranh chấp
     */
    function vote(uint256 _disputeId, bool _support) external onlyArbiter {
        Dispute storage dispute = disputes[_disputeId];
        
        require(!dispute.executed, "Already executed");
        require(block.timestamp <= dispute.deadline, "Voting period ended");
        require(!dispute.hasVoted[msg.sender], "Already voted");
        
        dispute.hasVoted[msg.sender] = true;
        arbiters[msg.sender].totalVotes++;
        
        if (_support) {
            dispute.votesFor++;
        } else {
            dispute.votesAgainst++;
        }
        
        emit VoteCast(_disputeId, msg.sender, _support);
    }

    /**
     * @notice Thực thi phán quyết nếu đủ votes
     */
    function executeDispute(uint256 _disputeId) external {
        Dispute storage dispute = disputes[_disputeId];
        
        require(!dispute.executed, "Already executed");
        require(
            dispute.votesFor >= requiredVotes || 
            block.timestamp > dispute.deadline,
            "Not enough votes or voting active"
        );
        
        dispute.executed = true;
        
        // Nếu đủ votes FOR, thực hiện phán quyết
        if (dispute.votesFor >= requiredVotes) {
            // Cập nhật thống kê cho các arbiter đã vote FOR
            for (uint256 i = 0; i < arbiterList.length; i++) {
                address arbiterAddr = arbiterList[i];
                if (dispute.hasVoted[arbiterAddr]) {
                    arbiters[arbiterAddr].successfulVotes++;
                }
            }
            
            // TODO: Gọi hàm resolveDispute của escrow contract
            // Cần interface của escrow contract
            
            emit DisputeExecuted(_disputeId, dispute.proposedBuyerPercent);
        }
        // Nếu không đủ votes, dispute bị reject (không làm gì)
    }

    /**
     * @notice Thay đổi số votes cần thiết
     */
    function setRequiredVotes(uint256 _newRequired) external onlyOwner {
        require(_newRequired > 0, "Must be > 0");
        require(_newRequired <= arbiterList.length, "Too many required");
        
        uint256 oldValue = requiredVotes;
        requiredVotes = _newRequired;
        
        emit RequiredVotesChanged(oldValue, _newRequired);
    }

    /**
     * @notice Lấy thông tin tranh chấp
     */
    function getDisputeInfo(uint256 _disputeId) external view returns (
        address escrowContract,
        uint256 transactionId,
        uint256 disputeAmount,
        uint256 proposedBuyerPercent,
        address proposer,
        uint256 votesFor,
        uint256 votesAgainst,
        bool executed,
        uint256 deadline
    ) {
        Dispute storage dispute = disputes[_disputeId];
        return (
            dispute.escrowContract,
            dispute.transactionId,
            dispute.disputeAmount,
            dispute.proposedBuyerPercent,
            dispute.proposer,
            dispute.votesFor,
            dispute.votesAgainst,
            dispute.executed,
            dispute.deadline
        );
    }

    /**
     * @notice Kiểm tra xem arbiter đã vote chưa
     */
    function hasVoted(uint256 _disputeId, address _arbiter) external view returns (bool) {
        return disputes[_disputeId].hasVoted[_arbiter];
    }

    /**
     * @notice Lấy danh sách tất cả arbiters
     */
    function getArbiters() external view returns (address[] memory) {
        return arbiterList;
    }

    /**
     * @notice Lấy số lượng arbiters đang hoạt động
     */
    function getActiveArbiterCount() external view returns (uint256) {
        return arbiterList.length;
    }

    /**
     * @notice Lấy thống kê của arbiter
     */
    function getArbiterStats(address _arbiter) external view returns (
        bool isActive,
        uint256 totalVotes,
        uint256 successfulVotes,
        uint256 successRate
    ) {
        Arbiter memory arbiter = arbiters[_arbiter];
        uint256 rate = arbiter.totalVotes > 0 
            ? (arbiter.successfulVotes * 100) / arbiter.totalVotes 
            : 0;
            
        return (
            arbiter.isActive,
            arbiter.totalVotes,
            arbiter.successfulVotes,
            rate
        );
    }
}
