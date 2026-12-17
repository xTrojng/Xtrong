"""
Bộ kiểm thử tự động (Unit Tests) cho Smart Contract Escrow
Kiểm tra tất cả kịch bản kinh doanh và an ninh:
1. Luồng thành công chuẩn (Happy Path)
2. Luồng Người bán chủ động hủy & hoàn tiền
3. Luồng Người mua rút tiền do Người bán trễ hạn giao hàng (Shipping Timeout)
4. Luồng Người bán tự động nhận tiền khi Người mua không phản hồi (Inspection Timeout)
5. Luồng Khiếu nại và Trọng tài hoàn 100% cho Người mua
6. Luồng Khiếu nại và Trọng tài chia tỷ lệ 60/40 giữa Người mua và Người bán
7. Kiểm thử bảo mật phân quyền (Unauthorized caller, Invalid state transition)
8. Luồng giao dịch bằng USDT (Stablecoin Escrow)
9. Trao đổi tin nhắn trong đơn hàng (Order Chat)
10. Tranh chấp kèm bằng chứng on-chain (Dispute with Evidence)
11. Đánh giá uy tín & Xếp hạng sao (Rating & Review)
"""

import unittest
import sys
import os

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from backend.blockchain_sim import BlockchainSimulator, EscrowState

class TestEscrowLifecycle(unittest.TestCase):
    def setUp(self):
        self.sim = BlockchainSimulator()
        self.buyer = "0x90F8bf6A479f320ead074411a4B0e7944Ea8c9C1"
        self.seller = "0xFFcf8FDEE72ac11b5c542428B35EEF5769C409f0"
        self.arbiter = "0x22d491Bde2303f2f43325b2108D26f1eAbA1e32b"
        self.platform = "0xE11BA2b4D45Eaed5996Cd0823791E0C93114882d"

    def test_happy_path(self):
        """Kịch bản 1: Luồng giao dịch thuận lợi đầy đủ các bước"""
        buyer_init_bal = self.sim.accounts[self.buyer]["balance"]
        seller_init_bal = self.sim.accounts[self.seller]["balance"]
        platform_init_bal = self.sim.accounts[self.platform]["balance"]

        tx = self.sim.create_escrow(
            buyer=self.buyer,
            seller=self.seller,
            arbiter=self.arbiter,
            amount=2.0,
            shipping_duration=86400 * 3,
            fee_bps=200,
            description="Laptop Dell XPS 15 2026",
            fund_now=True
        )
        tx_id = tx["id"]

        self.assertEqual(tx["state"], EscrowState.FUNDED)
        self.assertEqual(self.sim.contract_balance_eth, 2.0)
        self.assertAlmostEqual(self.sim.accounts[self.buyer]["balance"], buyer_init_bal - 2.0)

        tx = self.sim.confirm_shipment(tx_id, caller=self.seller, tracking_info="VNPOST-TRACK-998811")
        self.assertEqual(tx["state"], EscrowState.SHIPPED)
        self.assertEqual(tx["tracking_info"], "VNPOST-TRACK-998811")

        tx = self.sim.confirm_delivery_and_release(tx_id, caller=self.buyer)
        self.assertEqual(tx["state"], EscrowState.COMPLETED)
        self.assertEqual(self.sim.contract_balance_eth, 0.0)

        expected_fee = 2.0 * 0.02
        expected_seller = 2.0 - expected_fee
        self.assertAlmostEqual(self.sim.accounts[self.seller]["balance"], seller_init_bal + expected_seller)
        self.assertAlmostEqual(self.sim.accounts[self.platform]["balance"], platform_init_bal + expected_fee)
        print("✓ Test 1: Happy Path hoàn tất xuất sắc!")

    def test_seller_refund(self):
        """Kịch bản 2: Người bán hết hàng và chủ động hủy hoàn tiền"""
        buyer_init_bal = self.sim.accounts[self.buyer]["balance"]
        
        tx = self.sim.create_escrow(
            buyer=self.buyer, seller=self.seller, arbiter=self.arbiter,
            amount=1.5, shipping_duration=86400, fee_bps=100, description="iPhone 15 Pro", fund_now=True
        )
        tx_id = tx["id"]

        tx = self.sim.refund_by_seller(tx_id, caller=self.seller)
        self.assertEqual(tx["state"], EscrowState.REFUNDED)
        self.assertAlmostEqual(self.sim.accounts[self.buyer]["balance"], buyer_init_bal)
        self.assertEqual(self.sim.contract_balance_eth, 0.0)
        print("✓ Test 2: Seller Refund hoạt động chính xác!")

    def test_shipping_timeout(self):
        """Kịch bản 3: Người bán không gửi hàng đúng hạn, Người mua đòi lại tiền"""
        buyer_init_bal = self.sim.accounts[self.buyer]["balance"]
        
        tx = self.sim.create_escrow(
            buyer=self.buyer, seller=self.seller, arbiter=self.arbiter,
            amount=1.0, shipping_duration=3600, fee_bps=100, description="Đồng hồ thông minh", fund_now=True
        )
        tx_id = tx["id"]

        with self.assertRaises(ValueError):
            self.sim.refund_on_shipping_timeout(tx_id, caller=self.buyer)

        self.sim.advance_time(3700)

        tx = self.sim.refund_on_shipping_timeout(tx_id, caller=self.buyer)
        self.assertEqual(tx["state"], EscrowState.REFUNDED)
        self.assertAlmostEqual(self.sim.accounts[self.buyer]["balance"], buyer_init_bal)
        print("✓ Test 3: Shipping Timeout bảo vệ quyền lợi Người mua chính xác!")

    def test_inspection_timeout(self):
        """Kịch bản 4: Người mua nhận hàng nhưng im lặng, quá hạn Người bán tự nhận tiền"""
        seller_init_bal = self.sim.accounts[self.seller]["balance"]
        
        tx = self.sim.create_escrow(
            buyer=self.buyer, seller=self.seller, arbiter=self.arbiter,
            amount=2.0, shipping_duration=86400, fee_bps=100, description="Khóa học Blockchain Master", fund_now=True
        )
        tx_id = tx["id"]

        self.sim.confirm_shipment(tx_id, caller=self.seller, tracking_info="LINK-COURSE-ACCESS", inspection_duration=259200)

        with self.assertRaises(ValueError):
            self.sim.claim_after_inspection_timeout(tx_id, caller=self.seller)

        self.sim.advance_time(259300)

        tx = self.sim.claim_after_inspection_timeout(tx_id, caller=self.seller)
        self.assertEqual(tx["state"], EscrowState.COMPLETED)
        expected_seller = 2.0 - (2.0 * 0.01)
        self.assertAlmostEqual(self.sim.accounts[self.seller]["balance"], seller_init_bal + expected_seller)
        print("✓ Test 4: Inspection Timeout bảo vệ quyền lợi Người bán thành công!")

    def test_dispute_full_refund_to_buyer(self):
        """Kịch bản 5: Tranh chấp hàng giả/hỏng, Trọng tài phán quyết hoàn 100% cho Buyer"""
        buyer_init_bal = self.sim.accounts[self.buyer]["balance"]
        
        tx = self.sim.create_escrow(
            buyer=self.buyer, seller=self.seller, arbiter=self.arbiter,
            amount=1.2, shipping_duration=86400, fee_bps=100, description="Giày sneaker chính hãng", fund_now=True
        )
        tx_id = tx["id"]
        self.sim.confirm_shipment(tx_id, caller=self.seller, tracking_info="FEDEX-554433")

        self.sim.open_dispute(tx_id, caller=self.buyer, reason="Hàng giả, không đúng cam kết tem mác", evidence_url="https://drive.google.com/proof1")
        self.assertEqual(self.sim.transactions[tx_id]["state"], EscrowState.DISPUTED)
        self.assertEqual(self.sim.transactions[tx_id]["dispute_evidence"], "https://drive.google.com/proof1")

        tx = self.sim.resolve_dispute(tx_id, caller=self.arbiter, buyer_percent=100)
        self.assertEqual(tx["state"], EscrowState.RESOLVED)
        self.assertAlmostEqual(self.sim.accounts[self.buyer]["balance"], buyer_init_bal)
        print("✓ Test 5: Dispute xử lý hoàn 100% cho Người mua thành công!")

    def test_dispute_split_resolution(self):
        """Kịch bản 6: Trọng tài phán quyết chia 60% cho Buyer và 40% cho Seller"""
        buyer_init_bal = self.sim.accounts[self.buyer]["balance"]
        seller_init_bal = self.sim.accounts[self.seller]["balance"]

        tx = self.sim.create_escrow(
            buyer=self.buyer, seller=self.seller, arbiter=self.arbiter,
            amount=1.0, shipping_duration=86400, fee_bps=100, description="Dự án Thiết kế Website", fund_now=True
        )
        tx_id = tx["id"]
        self.sim.confirm_shipment(tx_id, caller=self.seller, tracking_info="GITHUB-REPO-PULL")

        self.sim.open_dispute(tx_id, caller=self.buyer, reason="Bàn giao thiếu 2 trang giao diện")
        
        self.sim.resolve_dispute(tx_id, caller=self.arbiter, buyer_percent=60)

        self.assertAlmostEqual(self.sim.accounts[self.buyer]["balance"], buyer_init_bal - 1.0 + 0.6)
        seller_net = 0.4 - (0.4 * 0.01)
        self.assertAlmostEqual(self.sim.accounts[self.seller]["balance"], seller_init_bal + seller_net)
        print("✓ Test 6: Dispute chia tỷ lệ 60/40 thành công!")

    def test_security_authorization(self):
        """Kịch bản 7: Kiểm tra an ninh phân quyền và phòng chống thao túng trạng thái"""
        tx = self.sim.create_escrow(
            buyer=self.buyer, seller=self.seller, arbiter=self.arbiter,
            amount=0.5, shipping_duration=86400, fee_bps=100, description="Vật phẩm Game", fund_now=True
        )
        tx_id = tx["id"]

        attacker = "0xE11BA2b4D45Eaed5996Cd0823791E0C93114882d"
        with self.assertRaises(ValueError):
            self.sim.confirm_delivery_and_release(tx_id, caller=attacker)

        with self.assertRaises(ValueError):
            self.sim.confirm_delivery_and_release(tx_id, caller=self.seller)

        self.sim.open_dispute(tx_id, caller=self.buyer, reason="Trục trặc")
        with self.assertRaises(ValueError):
            self.sim.resolve_dispute(tx_id, caller=attacker, buyer_percent=100)

        print("✓ Test 7: Phân quyền bảo mật hoạt động an toàn tuyệt đối!")

    def test_usdt_escrow(self):
        """Kịch bản 8: Giao dịch ký quỹ bằng USDT Stablecoin"""
        buyer_usdt = self.sim.accounts[self.buyer]["balance_usdt"]
        seller_usdt = self.sim.accounts[self.seller]["balance_usdt"]

        tx = self.sim.create_escrow(
            buyer=self.buyer, seller=self.seller, arbiter=self.arbiter,
            amount=500.0, shipping_duration=86400, fee_bps=100,
            description="Dịch vụ SEO Website", currency="USDT", fund_now=True
        )
        tx_id = tx["id"]

        self.assertEqual(self.sim.contract_balance_usdt, 500.0)
        self.assertEqual(self.sim.accounts[self.buyer]["balance_usdt"], buyer_usdt - 500.0)

        self.sim.confirm_shipment(tx_id, caller=self.seller, tracking_info="SEO-AUDIT-REPORT")
        self.sim.confirm_delivery_and_release(tx_id, caller=self.buyer)

        expected_seller = 500.0 - (500.0 * 0.01)
        self.assertEqual(self.sim.accounts[self.seller]["balance_usdt"], seller_usdt + expected_seller)
        self.assertEqual(self.sim.contract_balance_usdt, 0.0)
        print("✓ Test 8: USDT Escrow hoạt động hoàn hảo!")

    def test_order_chat(self):
        """Kịch bản 9: Trao đổi tin nhắn trong đơn hàng"""
        tx = self.sim.create_escrow(
            buyer=self.buyer, seller=self.seller, arbiter=self.arbiter,
            amount=1.0, shipping_duration=86400, fee_bps=100, description="Máy ảnh Sony A7 IV", fund_now=True
        )
        tx_id = tx["id"]

        self.sim.add_message(tx_id, caller=self.buyer, text="Bạn đã đóng gói hàng chưa?")
        self.sim.add_message(tx_id, caller=self.seller, text="Tôi đang đóng gói và sẽ gửi ngay chiều nay.")

        tx_updated = self.sim.get_transaction(tx_id)
        self.assertEqual(len(tx_updated["messages"]), 2)
        self.assertEqual(tx_updated["messages"][0]["text"], "Bạn đã đóng gói hàng chưa?")
        print("✓ Test 9: Chat trao đổi giao dịch hoạt động chuẩn xác!")

    def test_rating_and_reputation(self):
        """Kịch bản 10: Đánh giá uy tín Người bán sau khi hoàn tất"""
        tx = self.sim.create_escrow(
            buyer=self.buyer, seller=self.seller, arbiter=self.arbiter,
            amount=1.0, shipping_duration=86400, fee_bps=100, description="Tai nghe Sony XM5", fund_now=True
        )
        tx_id = tx["id"]
        self.sim.confirm_shipment(tx_id, caller=self.seller, tracking_info="VNPOST-XM5")
        self.sim.confirm_delivery_and_release(tx_id, caller=self.buyer)

        # Đánh giá 5 sao
        self.sim.rate_seller(tx_id, caller=self.buyer, rating=5, comment="Sản phẩm rất tốt, giao nhanh!")
        
        rep = self.sim.get_user_reputation(self.seller)
        self.assertEqual(rep["ratingCount"], 1)
        self.assertEqual(rep["averageRating"], 5.0)
        print("✓ Test 10: Đánh giá uy tín & xếp hạng sao hoạt động chính xác!")

if __name__ == '__main__':
    unittest.main()
