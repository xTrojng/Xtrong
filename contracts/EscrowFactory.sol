// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

/**
 * @title EscrowFactory
 * @dev Factory pattern để tạo và quản lý nhiều escrow contracts
 * Hữu ích cho các marketplace có nhiều người bán độc lập
 */
contract EscrowFactory {
    
    struct EscrowInfo {
        address escrowContract;
        address creator;
        uint256 createdAt;
        bool isActive;
        string marketplaceName;
    }

    address public owner;
    uint256 public nextEscrowId = 1;
    
    mapping(uint256 => EscrowInfo) public escrows;
    mapping(address => uint256[]) public userEscrows;
    mapping(address => bool) public isEscrowContract;
    
    event EscrowDeployed(
        uint256 indexed escrowId,
        address indexed escrowContract,
        address indexed creator,
        string marketplaceName
    );
    
    event EscrowDeactivated(uint256 indexed escrowId, address escrowContract);

    modifier onlyOwner() {
        require(msg.sender == owner, "Not owner");
        _;
    }

    constructor() {
        owner = msg.sender;
    }

    /**
     * @notice Tạo một escrow contract mới cho marketplace
     * @param _marketplaceName Tên của marketplace/seller
     */
    function createEscrowContract(string calldata _marketplaceName) 
        external 
        returns (uint256 escrowId, address escrowAddress) 
    {
        // Trong thực tế, sẽ deploy contract mới ở đây
        // Để đơn giản, chúng ta sẽ lưu thông tin reference
        
        escrowId = nextEscrowId++;
        
        // TODO: Deploy actual contract using CREATE2 or proxy pattern
        // For now, this is a placeholder structure
        
        EscrowInfo storage info = escrows[escrowId];
        info.creator = msg.sender;
        info.createdAt = block.timestamp;
        info.isActive = true;
        info.marketplaceName = _marketplaceName;
        
        userEscrows[msg.sender].push(escrowId);
        
        emit EscrowDeployed(escrowId, info.escrowContract, msg.sender, _marketplaceName);
        
        return (escrowId, info.escrowContract);
    }

    /**
     * @notice Vô hiệu hóa một escrow contract
     */
    function deactivateEscrow(uint256 _escrowId) external {
        EscrowInfo storage info = escrows[_escrowId];
        require(msg.sender == info.creator || msg.sender == owner, "Not authorized");
        require(info.isActive, "Already inactive");
        
        info.isActive = false;
        emit EscrowDeactivated(_escrowId, info.escrowContract);
    }

    /**
     * @notice Lấy danh sách escrow contracts của user
     */
    function getUserEscrows(address _user) external view returns (uint256[] memory) {
        return userEscrows[_user];
    }

    /**
     * @notice Lấy thông tin chi tiết của escrow
     */
    function getEscrowInfo(uint256 _escrowId) external view returns (EscrowInfo memory) {
        return escrows[_escrowId];
    }

    /**
     * @notice Kiểm tra xem address có phải là escrow contract hợp lệ không
     */
    function isValidEscrow(address _escrowAddress) external view returns (bool) {
        return isEscrowContract[_escrowAddress];
    }
}
