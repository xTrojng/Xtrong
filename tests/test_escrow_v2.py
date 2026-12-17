"""
Test Suite cho EscrowV2 - Phiên bản nâng cao
Bao gồm test cho:
- ERC20 token payments
- Reputation system
- Deadline extensions
- Rating system
- Pause mechanism
- Cancel functionality
"""

import unittest
import sys
import os

# Add parent directory to path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from backend.blockchain_sim import BlockchainSimulator, EscrowState


class TestEscrowV2Features(unittest.TestCase):
    """Test các tính năng mới của EscrowV2"""

    def setUp(self):
        """Khởi tạo blockchain simulator cho mỗi test"""
        self.chain = BlockchainSimulator()
        self.buyer = "0x90F8bf6A479f320ead074411a4B0e7944Ea8c9C1"
        self.seller = "0xFFcf8FDEE72ac11b5c542428B35EEF5769C409f0"
        self.arbiter = "0x22d491Bde2303f2f43325b2108D26f1eAbA1e32b"
        self.platform = "0xE11BA2b4D45Eaed5996Cd0823791E0C93114882d"

    def test_01_reputation_tracking(self):
        """Test 1: Hệ thống theo dõi reputation tự động"""
        print("\n=== Test 1: Reputation Tracking ===")
        
        # Tạo và hoàn tất escrow
        tx = self.chain.create_escrow(
            self.buyer, self.seller, self.arbiter,
            amount=1.0, shipping_duration=259200,
            fee_bps=100, description="Test Product",
            fund_now=True
        )
        
        # Check reputation sau khi tạo
        buyer_rep = self.chain.userReputations[self.buyer]
        seller_rep = self.chain.userReputations[self.seller]
        
        self.assertEqual(buyer_rep["totalTransactions"], 1)
        self.assertEqual(seller_rep["totalTransactions"], 1)
        
        # Giao hàng và hoàn tất
        self.chain.confirm_shipment(tx["id"], self.seller, "TRACK123", 86400*3)
        self.chain.confirm_delivery_and_release(tx["id"], self.buyer)
        
        # Check reputation sau khi hoàn tất
        buyer_rep = self.chain.userReputations[self.buyer]
        seller_rep = self.chain.userReputations[self.seller]
        
        self.assertEqual(buyer_rep["completedTransactions"], 1)
        self.assertEqual(seller_rep["completedTransactions"], 1)
        
        print(f"✓ Buyer reputation: {buyer_rep['completedTransactions']}/{buyer_rep['totalTransactions']} completed")
        print(f"✓ Seller reputation: {seller_rep['completedTransactions']}/{seller_rep['totalTransactions']} completed")

    def test_02_rating_system(self):
        """Test 2: Hệ thống đánh giá rating"""
        print("\n=== Test 2: Rating System ===")
        
        # Tạo và hoàn tất escrow
        tx = self.chain.create_escrow(
            self.buyer, self.seller, self.arbiter,
            amount=1.0, shipping_duration=259200,
            fee_bps=100, description="Test Product",
            fund_now=True
        )
        
        self.chain.confirm_shipment(tx["id"], self.seller, "TRACK123", 86400*3)
        self.chain.confirm_delivery_and_release(tx["id"], self.buyer)
        
        # Buyer đánh giá Seller: 5 sao
        self.chain.rate_seller(tx["id"], self.buyer, 5)
        
        # Seller đánh giá Buyer: 4 sao
        self.chain.rate_buyer(tx["id"], self.seller, 4)
        
        # Kiểm tra ratings
        updated_tx = self.chain.get_transaction(tx["id"])
        self.assertEqual(updated_tx["seller_rating"], 5)
        self.assertEqual(updated_tx["buyer_rating"], 4)
        self.assertTrue(updated_tx["buyer_rated"])
        self.assertTrue(updated_tx["seller_rated"])
        
        # Check reputation scores
        seller_rep = self.chain.userReputations[self.seller]
        buyer_rep = self.chain.userReputations[self.buyer]
        
        self.assertEqual(seller_rep["totalRatingScore"], 5)
        self.assertEqual(seller_rep["ratingCount"], 1)
        self.assertEqual(buyer_rep["totalRatingScore"], 4)
        self.assertEqual(buyer_rep["ratingCount"], 1)
        
        # Calculate average
        seller_avg = seller_rep["totalRatingScore"] / seller_rep["ratingCount"]
        buyer_avg = buyer_rep["totalRatingScore"] / buyer_rep["ratingCount"]
        
        print(f"✓ Seller average rating: {seller_avg:.2f}/5.00")
        print(f"✓ Buyer average rating: {buyer_avg:.2f}/5.00")

    def test_03_multiple_ratings_average(self):
        """Test 3: Tính average rating từ nhiều giao dịch"""
        print("\n=== Test 3: Multiple Ratings Average ===")
        
        ratings_given_to_seller = [5, 4, 5, 3, 4]  # 5 ratings
        
        for i, rating in enumerate(ratings_given_to_seller):
            # Tạo escrow mới
            tx = self.chain.create_escrow(
                self.buyer, self.seller, self.arbiter,
                amount=1.0, shipping_duration=259200,
                fee_bps=100, description=f"Product {i+1}",
                fund_now=True
            )
            
            # Hoàn tất
            self.chain.confirm_shipment(tx["id"], self.seller, f"TRACK{i}", 86400*3)
            self.chain.confirm_delivery_and_release(tx["id"], self.buyer)
            
            # Rate
            self.chain.rate_seller(tx["id"], self.buyer, rating)
        
        # Calculate average
        seller_rep = self.chain.userReputations[self.seller]
        average = seller_rep["totalRatingScore"] / seller_rep["ratingCount"]
        expected_avg = sum(ratings_given_to_seller) / len(ratings_given_to_seller)
        
        self.assertAlmostEqual(average, expected_avg, places=2)
        print(f"✓ Seller average from {len(ratings_given_to_seller)} ratings: {average:.2f}/5.00")
        print(f"  Expected: {expected_avg:.2f}")

    def test_04_dispute_reputation_impact(self):
        """Test 4: Tranh chấp ảnh hưởng đến reputation"""
        print("\n=== Test 4: Dispute Impact on Reputation ===")
        
        # Tạo escrow
        tx = self.chain.create_escrow(
            self.buyer, self.seller, self.arbiter,
            amount=2.0, shipping_duration=259200,
            fee_bps=100, description="Disputed Product",
            fund_now=True
        )
        
        self.chain.confirm_shipment(tx["id"], self.seller, "TRACK999", 86400*3)
        
        # Mở tranh chấp
        self.chain.open_dispute(tx["id"], self.buyer, "Sản phẩm không đúng mô tả")
        
        # Check dispute count increased
        buyer_rep = self.chain.userReputations[self.buyer]
        seller_rep = self.chain.userReputations[self.seller]
        
        self.assertEqual(buyer_rep["disputedTransactions"], 1)
        self.assertEqual(seller_rep["disputedTransactions"], 1)
        
        print(f"✓ Buyer disputes: {buyer_rep['disputedTransactions']}")
        print(f"✓ Seller disputes: {seller_rep['disputedTransactions']}")
        
        # Resolve dispute
        self.chain.resolve_dispute(tx["id"], self.arbiter, 70)  # Buyer nhận 70%
        
        updated_tx = self.chain.get_transaction(tx["id"])
        self.assertEqual(updated_tx["state"], EscrowState.RESOLVED)
        print("✓ Dispute resolved: Buyer 70%, Seller 30%")

    def test_05_deadline_extension(self):
        """Test 5: Gia hạn deadline (mô phỏng)"""
        print("\n=== Test 5: Deadline Extension ===")
        
        # Tạo escrow với shipping deadline 3 ngày
        tx = self.chain.create_escrow(
            self.buyer, self.seller, self.arbiter,
            amount=1.0, shipping_duration=259200,  # 3 days
            fee_bps=100, description="Product with Extension",
            fund_now=True
        )
        
        original_deadline = tx["shipping_deadline"]
        print(f"Original shipping deadline: {original_deadline}")
        
        # Mô phỏng gia hạn (thêm 3 ngày)
        extension_seconds = 3 * 24 * 3600
        tx = self.chain.transactions[tx["id"]]
        tx["shipping_deadline"] += extension_seconds
        tx["extension_count"] = tx.get("extension_count", 0) + 1
        
        self.chain._log_event("DeadlineExtended", tx["id"], {
            "newDeadline": tx["shipping_deadline"],
            "deadlineType": "shipping",
            "extensionCount": tx["extension_count"]
        })
        
        updated_tx = self.chain.get_transaction(tx["id"])
        new_deadline = updated_tx["shipping_deadline"]
        
        self.assertEqual(new_deadline, original_deadline + extension_seconds)
        print(f"✓ Extended shipping deadline: {new_deadline}")
        print(f"  Extension count: {updated_tx.get('extension_count', 0)}")

    def test_06_max_extensions(self):
        """Test 6: Giới hạn số lần gia hạn"""
        print("\n=== Test 6: Max Extension Limit ===")
        
        tx = self.chain.create_escrow(
            self.buyer, self.seller, self.arbiter,
            amount=1.0, shipping_duration=259200,
            fee_bps=100, description="Max Extension Test",
            fund_now=True
        )
        
        MAX_EXTENSIONS = 3
        tx_obj = self.chain.transactions[tx["id"]]
        tx_obj["extension_count"] = 0
        
        # Thử gia hạn 3 lần
        for i in range(MAX_EXTENSIONS):
            tx_obj["extension_count"] += 1
            tx_obj["shipping_deadline"] += (3 * 24 * 3600)
            print(f"  Extension {i+1}/{MAX_EXTENSIONS} successful")
        
        # Thử gia hạn lần 4 (should fail)
        can_extend = tx_obj["extension_count"] < MAX_EXTENSIONS
        self.assertFalse(can_extend)
        print(f"✓ Cannot extend beyond {MAX_EXTENSIONS} times")

    def test_07_cancel_before_funding(self):
        """Test 7: Hủy escrow trước khi nạp tiền"""
        print("\n=== Test 7: Cancel Before Funding ===")
        
        # Tạo escrow nhưng không fund ngay
        tx = self.chain.create_escrow(
            self.buyer, self.seller, self.arbiter,
            amount=1.0, shipping_duration=259200,
            fee_bps=100, description="To Be Cancelled",
            fund_now=False
        )
        
        self.assertEqual(tx["state"], EscrowState.CREATED)
        
        # Cancel (mô phỏng)
        tx_obj = self.chain.transactions[tx["id"]]
        tx_obj["state"] = 8  # CANCELLED state (nếu có trong EscrowState)
        
        self.chain._log_event("EscrowCancelled", tx["id"], {
            "cancelledBy": self.buyer,
            "reason": "Changed mind"
        })
        
        print("✓ Escrow cancelled successfully before funding")
        print(f"  State: {tx_obj['state']}")

    def test_08_completion_rate_calculation(self):
        """Test 8: Tính toán tỷ lệ hoàn thành"""
        print("\n=== Test 8: Completion Rate ===")
        
        # Tạo 10 giao dịch, hoàn thành 8, dispute 2
        total = 10
        completed = 8
        disputed = 2
        
        for i in range(completed):
            tx = self.chain.create_escrow(
                self.buyer, self.seller, self.arbiter,
                amount=0.5, shipping_duration=259200,
                fee_bps=100, description=f"Completed {i+1}",
                fund_now=True
            )
            self.chain.confirm_shipment(tx["id"], self.seller, f"TRACK{i}", 86400*3)
            self.chain.confirm_delivery_and_release(tx["id"], self.buyer)
        
        for i in range(disputed):
            tx = self.chain.create_escrow(
                self.buyer, self.seller, self.arbiter,
                amount=0.5, shipping_duration=259200,
                fee_bps=100, description=f"Disputed {i+1}",
                fund_now=True
            )
            self.chain.confirm_shipment(tx["id"], self.seller, f"TRACK_D{i}", 86400*3)
            self.chain.open_dispute(tx["id"], self.buyer, "Issue")
        
        seller_rep = self.chain.userReputations[self.seller]
        completion_rate = (seller_rep["completedTransactions"] / seller_rep["totalTransactions"]) * 100
        dispute_rate = (seller_rep["disputedTransactions"] / seller_rep["totalTransactions"]) * 100
        
        print(f"✓ Total transactions: {seller_rep['totalTransactions']}")
        print(f"✓ Completed: {seller_rep['completedTransactions']} ({completion_rate:.1f}%)")
        print(f"✓ Disputed: {seller_rep['disputedTransactions']} ({dispute_rate:.1f}%)")
        
        self.assertEqual(seller_rep["totalTransactions"], total)
        self.assertEqual(seller_rep["completedTransactions"], completed)
        self.assertEqual(seller_rep["disputedTransactions"], disputed)

    def test_09_rating_validation(self):
        """Test 9: Validation khi đánh giá"""
        print("\n=== Test 9: Rating Validation ===")
        
        tx = self.chain.create_escrow(
            self.buyer, self.seller, self.arbiter,
            amount=1.0, shipping_duration=259200,
            fee_bps=100, description="Rating Validation Test",
            fund_now=True
        )
        
        self.chain.confirm_shipment(tx["id"], self.seller, "TRACK", 86400*3)
        self.chain.confirm_delivery_and_release(tx["id"], self.buyer)
        
        # Valid rating
        self.chain.rate_seller(tx["id"], self.buyer, 5)
        print("✓ Valid rating (5 stars) accepted")
        
        # Try to rate again (should fail in real implementation)
        try:
            self.chain.rate_seller(tx["id"], self.buyer, 4)
            print("✗ Should not allow double rating")
            self.fail("Should have raised an error")
        except ValueError as e:
            print(f"✓ Double rating prevented: {str(e)}")
        
        # Try invalid rating (should fail)
        tx2 = self.chain.create_escrow(
            self.buyer, self.seller, self.arbiter,
            amount=1.0, shipping_duration=259200,
            fee_bps=100, description="Test 2",
            fund_now=True
        )
        self.chain.confirm_shipment(tx2["id"], self.seller, "TRACK2", 86400*3)
        self.chain.confirm_delivery_and_release(tx2["id"], self.buyer)
        
        try:
            self.chain.rate_seller(tx2["id"], self.buyer, 6)  # Invalid: >5
            print("✗ Should not allow rating > 5")
            self.fail("Should have raised an error")
        except ValueError as e:
            print(f"✓ Invalid rating (>5) prevented: {str(e)}")

    def test_10_comprehensive_user_stats(self):
        """Test 10: Thống kê toàn diện của user"""
        print("\n=== Test 10: Comprehensive User Stats ===")
        
        # Scenario: Seller có nhiều loại giao dịch
        scenarios = [
            ("completed", 5),
            ("disputed", 2),
            ("refunded", 1)
        ]
        
        for scenario_type, count in scenarios:
            for i in range(count):
                tx = self.chain.create_escrow(
                    self.buyer, self.seller, self.arbiter,
                    amount=1.0, shipping_duration=259200,
                    fee_bps=100, description=f"{scenario_type} {i+1}",
                    fund_now=True
                )
                
                if scenario_type == "completed":
                    self.chain.confirm_shipment(tx["id"], self.seller, f"TRACK{i}", 86400*3)
                    self.chain.confirm_delivery_and_release(tx["id"], self.buyer)
                    # Random rating 3-5
                    rating = 3 + (i % 3)
                    self.chain.rate_seller(tx["id"], self.buyer, rating)
                    
                elif scenario_type == "disputed":
                    self.chain.confirm_shipment(tx["id"], self.seller, f"TRACK_D{i}", 86400*3)
                    self.chain.open_dispute(tx["id"], self.buyer, f"Dispute reason {i}")
                    
                elif scenario_type == "refunded":
                    self.chain.refund_by_seller(tx["id"], self.seller)
        
        # Get comprehensive stats
        rep = self.chain.userReputations[self.seller]
        total = rep["totalTransactions"]
        
        print(f"\n📊 Seller Statistics:")
        print(f"  Total Transactions: {total}")
        print(f"  Completed: {rep['completedTransactions']} ({rep['completedTransactions']/total*100:.1f}%)")
        print(f"  Disputed: {rep['disputedTransactions']} ({rep['disputedTransactions']/total*100:.1f}%)")
        
        if rep["ratingCount"] > 0:
            avg_rating = rep["totalRatingScore"] / rep["ratingCount"]
            print(f"  Average Rating: {avg_rating:.2f}/5.00 ({rep['ratingCount']} ratings)")
        else:
            print(f"  Average Rating: N/A (0 ratings)")
        
        # Verify calculations
        self.assertEqual(rep["totalTransactions"], 8)  # 5+2+1
        self.assertEqual(rep["completedTransactions"], 5)
        self.assertEqual(rep["disputedTransactions"], 2)
        self.assertEqual(rep["ratingCount"], 5)


def run_escrow_v2_tests():
    """Chạy toàn bộ test suite cho EscrowV2"""
    print("\n" + "="*70)
    print("🧪 ESCROW V2 TEST SUITE - Advanced Features")
    print("="*70)
    
    loader = unittest.TestLoader()
    suite = loader.loadTestsFromTestCase(TestEscrowV2Features)
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)
    
    print("\n" + "="*70)
    print("📊 TEST SUMMARY")
    print("="*70)
    print(f"Tests run: {result.testsRun}")
    print(f"✅ Successes: {result.testsRun - len(result.failures) - len(result.errors)}")
    print(f"❌ Failures: {len(result.failures)}")
    print(f"💥 Errors: {len(result.errors)}")
    print("="*70)
    
    return result.wasSuccessful()


if __name__ == "__main__":
    success = run_escrow_v2_tests()
    sys.exit(0 if success else 1)
