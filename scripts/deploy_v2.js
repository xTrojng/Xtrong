/**
 * Deployment Script cho EscrowV2 + MultiSigArbiter + Factory
 * Hỗ trợ deploy lên: Hardhat Local, Sepolia, Polygon Mumbai, BSC Testnet
 * 
 * Usage:
 *   npx hardhat run scripts/deploy_v2.js --network sepolia
 *   npx hardhat run scripts/deploy_v2.js --network polygon_mumbai
 *   npx hardhat run scripts/deploy_v2.js --network bsc_testnet
 */

const hre = require("hardhat");

// Cấu hình addresses cho các mạng
const NETWORK_CONFIG = {
    sepolia: {
        usdt: "0x... (Mock USDT address trên Sepolia)",
        usdc: "0x... (Mock USDC address)",
        arbiters: [
            "0x...", // Arbiter 1
            "0x...", // Arbiter 2
            "0x..."  // Arbiter 3
        ]
    },
    polygon_mumbai: {
        usdt: "0x...",
        usdc: "0x...",
        arbiters: ["0x...", "0x...", "0x..."]
    },
    bsc_testnet: {
        usdt: "0x...",
        usdc: "0x...",
        arbiters: ["0x...", "0x...", "0x..."]
    },
    localhost: {
        usdt: null, // Sẽ deploy mock token
        usdc: null,
        arbiters: [] // Sẽ dùng default accounts
    }
};

async function main() {
    const [deployer, arbiter1, arbiter2, arbiter3] = await hre.ethers.getSigners();
    const network = hre.network.name;
    
    console.log("\n===============================================");
    console.log("🚀 ESCROW V2 DEPLOYMENT SCRIPT");
    console.log("===============================================\n");
    console.log("Network:", network);
    console.log("Deployer:", deployer.address);
    console.log("Balance:", hre.ethers.utils.formatEther(await deployer.getBalance()), "ETH\n");

    // ===================================
    // 1. Deploy Mock ERC20 Tokens (nếu localhost)
    // ===================================
    let usdtAddress, usdcAddress;
    
    if (network === "localhost" || network === "hardhat") {
        console.log("📝 Deploying Mock ERC20 Tokens...");
        
        const MockERC20 = await hre.ethers.getContractFactory("MockERC20");
        
        const usdt = await MockERC20.deploy("Mock USDT", "USDT", 6);
        await usdt.deployed();
        usdtAddress = usdt.address;
        console.log("✅ Mock USDT deployed:", usdtAddress);
        
        const usdc = await MockERC20.deploy("Mock USDC", "USDC", 6);
        await usdc.deployed();
        usdcAddress = usdc.address;
        console.log("✅ Mock USDC deployed:", usdcAddress);
        console.log("");
    } else {
        const config = NETWORK_CONFIG[network];
        usdtAddress = config.usdt;
        usdcAddress = config.usdc;
        console.log("Using existing tokens on", network);
        console.log("USDT:", usdtAddress);
        console.log("USDC:", usdcAddress);
        console.log("");
    }

    // ===================================
    // 2. Deploy Main Escrow Contract
    // ===================================
    console.log("📝 Deploying DecentralizedEscrowV2...");
    
    const EscrowV2 = await hre.ethers.getContractFactory("DecentralizedEscrowV2");
    const escrow = await EscrowV2.deploy();
    await escrow.deployed();
    
    console.log("✅ EscrowV2 deployed:", escrow.address);
    console.log("");

    // ===================================
    // 3. Setup Supported Tokens
    // ===================================
    console.log("📝 Setting up supported tokens...");
    
    if (usdtAddress) {
        const tx1 = await escrow.setSupportedToken(usdtAddress, true);
        await tx1.wait();
        console.log("✅ USDT whitelisted");
    }
    
    if (usdcAddress) {
        const tx2 = await escrow.setSupportedToken(usdcAddress, true);
        await tx2.wait();
        console.log("✅ USDC whitelisted");
    }
    console.log("");

    // ===================================
    // 4. Deploy Multi-Sig Arbiter
    // ===================================
    console.log("📝 Deploying MultiSigArbiter...");
    
    let arbiterAddresses;
    if (network === "localhost" || network === "hardhat") {
        arbiterAddresses = [arbiter1.address, arbiter2.address, arbiter3.address];
    } else {
        arbiterAddresses = NETWORK_CONFIG[network].arbiters;
    }
    
    const MultiSigArbiter = await hre.ethers.getContractFactory("MultiSigArbiter");
    const multiSig = await MultiSigArbiter.deploy(arbiterAddresses);
    await multiSig.deployed();
    
    console.log("✅ MultiSigArbiter deployed:", multiSig.address);
    console.log("   Initial arbiters:", arbiterAddresses.length);
    console.log("");

    // ===================================
    // 5. Deploy Factory
    // ===================================
    console.log("📝 Deploying EscrowFactory...");
    
    const Factory = await hre.ethers.getContractFactory("EscrowFactory");
    const factory = await Factory.deploy();
    await factory.deployed();
    
    console.log("✅ EscrowFactory deployed:", factory.address);
    console.log("");

    // ===================================
    // 6. Verification Info
    // ===================================
    console.log("===============================================");
    console.log("✅ DEPLOYMENT COMPLETED SUCCESSFULLY");
    console.log("===============================================\n");
    
    console.log("📋 Contract Addresses:");
    console.log("   EscrowV2:", escrow.address);
    console.log("   MultiSigArbiter:", multiSig.address);
    console.log("   Factory:", factory.address);
    if (usdtAddress) console.log("   USDT:", usdtAddress);
    if (usdcAddress) console.log("   USDC:", usdcAddress);
    console.log("");

    // ===================================
    // 7. Save Deployment Info
    // ===================================
    const deploymentInfo = {
        network: network,
        timestamp: new Date().toISOString(),
        deployer: deployer.address,
        contracts: {
            escrowV2: escrow.address,
            multiSigArbiter: multiSig.address,
            factory: factory.address,
            usdt: usdtAddress,
            usdc: usdcAddress
        },
        arbiters: arbiterAddresses
    };

    const fs = require("fs");
    const path = require("path");
    
    const deploymentsDir = path.join(__dirname, "..", "deployments");
    if (!fs.existsSync(deploymentsDir)) {
        fs.mkdirSync(deploymentsDir);
    }
    
    const filename = `${network}_${Date.now()}.json`;
    const filepath = path.join(deploymentsDir, filename);
    fs.writeFileSync(filepath, JSON.stringify(deploymentInfo, null, 2));
    
    console.log("💾 Deployment info saved to:", filepath);
    console.log("");

    // ===================================
    // 8. Verification Commands (if not localhost)
    // ===================================
    if (network !== "localhost" && network !== "hardhat") {
        console.log("📝 To verify contracts on Etherscan/BSCScan/PolygonScan:");
        console.log("");
        console.log(`npx hardhat verify --network ${network} ${escrow.address}`);
        console.log(`npx hardhat verify --network ${network} ${multiSig.address} "[${arbiterAddresses.map(a => `"${a}"`).join(",")}]"`);
        console.log(`npx hardhat verify --network ${network} ${factory.address}`);
        console.log("");
    }

    // ===================================
    // 9. Next Steps
    // ===================================
    console.log("🎯 Next Steps:");
    console.log("   1. Verify contracts on block explorer");
    console.log("   2. Update frontend config with new addresses");
    console.log("   3. Test basic escrow flow on testnet");
    console.log("   4. Setup monitoring and alerts");
    console.log("   5. Prepare for mainnet deployment");
    console.log("");
}

main()
    .then(() => process.exit(0))
    .catch((error) => {
        console.error(error);
        process.exit(1);
    });
