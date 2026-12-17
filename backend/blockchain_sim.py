"""
Bộ mô phỏng Blockchain và Smart Contract Escrow (Python State Machine Engine)
Mô phỏng 100% logic của hợp đồng Solidity Escrow.sol bao gồm:
- Sổ cái số dư đa tiền tệ (ETH và USDT)
- Khởi tạo đơn hàng, Nạp tiền (Lock funds)
- Bàn giao vận chuyển (Shipped)
- Nghiệm thu & Giải ngân (Release to Seller)
- Hoàn tiền (Refund)
- Khiếu nại tranh chấp (Dispute) kèm Bằng chứng on-chain (Evidence Proof) & Phán quyết trọng tài
- Trao đổi tin nhắn trong đơn hàng (Order Chat)
- Đánh giá uy tín & Xếp hạng sao (Rating & Review)
- Giả lập bước nhảy thời gian (Time-travel) để kiểm tra các điều kiện Timeout
"""

import time
import json
import hashlib
from typing import Dict, List, Any, Optional

class EscrowState:
    CREATED = 0
    FUNDED = 1
    SHIPPED = 2
    COMPLETED = 3
    REFUNDED = 4
    DISPUTED = 5
    RESOLVED = 6

    NAMES = {
        0: "Created",
        1: "Funded",
        2: "Shipped",
        3: "Completed",
        4: "Refunded",
        5: "Disputed",
        6: "Resolved"
    }

    NAMES_VI = {
        0: "Đã tạo",
        1: "Đã ký quỹ",
        2: "Đang giao hàng",
        3: "Hoàn tất",
        4: "Đã hoàn tiền",
        5: "Đang tranh chấp",
        6: "Đã phán quyết"
    }


class BlockchainSimulator:
    def __init__(self):
        # Thiết lập các tài khoản thử nghiệm chuẩn với tên rõ ràng, không kèm ngoặc thừa
        self.accounts: Dict[str, Dict[str, Any]] = {
            "0x90F8bf6A479f320ead074411a4B0e7944Ea8c9C1": {
                "name": "Người Mua",
                "role": "buyer",
                "balance": 10.0,       # 10 ETH
                "balance_usdt": 5000.0  # 5000 USDT
            },
            "0xFFcf8FDEE72ac11b5c542428B35EEF5769C409f0": {
                "name": "Người Bán",
                "role": "seller",
                "balance": 2.0,        # 2 ETH
                "balance_usdt": 1000.0  # 1000 USDT
            },
            "0x22d491Bde2303f2f43325b2108D26f1eAbA1e32b": {
                "name": "Trọng Tài",
                "role": "arbiter",
                "balance": 1.0,        # 1 ETH
                "balance_usdt": 500.0   # 500 USDT
            },
            "0xE11BA2b4D45Eaed5996Cd0823791E0C93114882d": {
                "name": "Sàn Giao Dịch",
                "role": "platform",
                "balance": 0.5,        # 0.5 ETH
                "balance_usdt": 200.0   # 200 USDT
            }
        }
        
        self.contract_address = "0x5FbDB2315678afecb367f032d93F642f64180aa3"
        self.contract_balance_eth = 0.0
        self.contract_balance_usdt = 0.0
        self.current_time_offset = 0  # Giây dịch chuyển để test timeout
        self.transactions: Dict[int, Dict[str, Any]] = {}
        self.next_tx_id = 1
        self.events: List[Dict[str, Any]] = []
        
        # Hệ thống đánh giá uy tín (Reputation System)
        self.userReputations: Dict[str, Dict[str, Any]] = {}
        for addr in self.accounts.keys():
            self.userReputations[addr] = {
                "totalTransactions": 0,
                "completedTransactions": 0,
                "disputedTransactions": 0,
                "totalRatingScore": 0,
                "ratingCount": 0
            }

    @property
    def contract_balance(self) -> float:
        """Để tương thích ngược với các hàm gọi cũ."""
        return self.contract_balance_eth

    def get_block_timestamp(self) -> int:
        return int(time.time()) + self.current_time_offset

    def advance_time(self, seconds: int) -> int:
        """Tua nhanh thời gian để kiểm tra logic quá hạn (shipping deadline, inspection deadline)."""
        self.current_time_offset += seconds
        return self.get_block_timestamp()

    def _log_event(self, event_name: str, tx_id: int, data: Dict[str, Any]):
        event = {
            "id": len(self.events) + 1,
            "event": event_name,
            "txId": tx_id,
            "timestamp": self.get_block_timestamp(),
            "data": data
        }
        self.events.insert(0, event)

    def create_escrow(self, buyer: str, seller: str, arbiter: str, amount: float,
                      shipping_duration: int, fee_bps: int, description: str, 
                      currency: str = "ETH", fund_now: bool = True) -> Dict[str, Any]:
        if buyer not in self.accounts or seller not in self.accounts or arbiter not in self.accounts:
            raise ValueError("Địa chỉ người tham gia không hợp lệ trong mạng!")
        if amount <= 0:
            raise ValueError("Số tiền ký quỹ phải lớn hơn 0")
        if fee_bps > 500:
            raise ValueError("Phí nền tảng không vượt quá 5% (500 bps)")
        
        currency = currency.upper()
        if currency not in ("ETH", "USDT"):
            currency = "ETH"

        tx_id = self.next_tx_id
        self.next_tx_id += 1

        now = self.get_block_timestamp()
        tx = {
            "id": tx_id,
            "buyer": buyer,
            "seller": seller,
            "arbiter": arbiter,
            "amount": amount,
            "currency": currency,
            "fee_bps": fee_bps,
            "state": EscrowState.CREATED,
            "created_at": now,
            "shipping_deadline": now + shipping_duration,
            "inspection_deadline": 0,
            "description": description,
            "tracking_info": "",
            "dispute_reason": "",
            "dispute_evidence": "",
            "seller_rating": 0,
            "buyer_rating": 0,
            "review_comment": "",
            "buyer_rated": False,
            "seller_rated": False,
            "extension_count": 0,
            "messages": []
        }

        self.transactions[tx_id] = tx
        
        # Cập nhật thống kê uy tín
        for addr in (buyer, seller):
            if addr not in self.userReputations:
                self.userReputations[addr] = {
                    "totalTransactions": 0, "completedTransactions": 0,
                    "disputedTransactions": 0, "totalRatingScore": 0, "ratingCount": 0
                }
            self.userReputations[addr]["totalTransactions"] += 1
        
        self._log_event("EscrowCreated", tx_id, {
            "buyer": buyer,
            "seller": seller,
            "arbiter": arbiter,
            "amount": amount,
            "currency": currency,
            "description": description
        })

        if fund_now:
            self.fund_escrow(tx_id, buyer)

        return self.get_transaction(tx_id)

    def fund_escrow(self, tx_id: int, caller: str) -> Dict[str, Any]:
        tx = self.transactions.get(tx_id)
        if not tx:
            raise ValueError(f"Không tìm thấy đơn hàng #{tx_id}")
        if tx["state"] != EscrowState.CREATED:
            raise ValueError(f"Đơn hàng không ở trạng thái Chờ nạp tiền (Hiện tại: {EscrowState.NAMES[tx['state']]})")
        if caller.lower() != tx["buyer"].lower():
            raise ValueError("Chỉ người mua mới có quyền nạp tiền ký quỹ")
        
        amount = tx["amount"]
        currency = tx.get("currency", "ETH")
        buyer_acc = self.accounts[tx["buyer"]]

        if currency == "USDT":
            if buyer_acc.get("balance_usdt", 0) < amount:
                raise ValueError(f"Số dư USDT không đủ ({buyer_acc.get('balance_usdt', 0):.2f} USDT < {amount:.2f} USDT)")
            buyer_acc["balance_usdt"] -= amount
            self.contract_balance_usdt += amount
        else:
            if buyer_acc["balance"] < amount:
                raise ValueError(f"Số dư ETH không đủ ({buyer_acc['balance']:.4f} ETH < {amount:.4f} ETH)")
            buyer_acc["balance"] -= amount
            self.contract_balance_eth += amount

        tx["state"] = EscrowState.FUNDED
        self._log_event("EscrowFunded", tx_id, {"buyer": caller, "amount": amount, "currency": currency})
        return self.get_transaction(tx_id)

    def confirm_shipment(self, tx_id: int, caller: str, tracking_info: str, inspection_duration: int = 86400 * 3) -> Dict[str, Any]:
        tx = self.transactions.get(tx_id)
        if not tx:
            raise ValueError(f"Không tìm thấy đơn hàng #{tx_id}")
        if tx["state"] != EscrowState.FUNDED:
            raise ValueError("Đơn hàng phải ở trạng thái Đã ký quỹ mới được giao hàng")
        if caller.lower() != tx["seller"].lower():
            raise ValueError("Chỉ người bán mới có quyền xác nhận giao hàng")

        now = self.get_block_timestamp()
        tx["state"] = EscrowState.SHIPPED
        tx["tracking_info"] = tracking_info
        tx["inspection_deadline"] = now + inspection_duration

        self._log_event("ItemShipped", tx_id, {
            "trackingInfo": tracking_info,
            "inspectionDeadline": tx["inspection_deadline"]
        })
        return self.get_transaction(tx_id)

    def confirm_delivery_and_release(self, tx_id: int, caller: str) -> Dict[str, Any]:
        tx = self.transactions.get(tx_id)
        if not tx:
            raise ValueError(f"Không tìm thấy đơn hàng #{tx_id}")
        if tx["state"] not in (EscrowState.FUNDED, EscrowState.SHIPPED):
            raise ValueError("Trạng thái đơn hàng không hợp lệ để giải ngân")
        if caller.lower() != tx["buyer"].lower():
            raise ValueError("Chỉ người mua mới có quyền nghiệm thu và giải ngân")

        result = self._payout(tx)
        
        # Cập nhật hoàn tất
        self.userReputations[tx["buyer"]]["completedTransactions"] += 1
        self.userReputations[tx["seller"]]["completedTransactions"] += 1
        
        return result

    def refund_by_seller(self, tx_id: int, caller: str) -> Dict[str, Any]:
        tx = self.transactions.get(tx_id)
        if not tx:
            raise ValueError(f"Không tìm thấy đơn hàng #{tx_id}")
        if tx["state"] != EscrowState.FUNDED:
            raise ValueError("Chỉ hoàn tiền được khi đơn hàng đang ở trạng thái Đã ký quỹ")
        if caller.lower() != tx["seller"].lower():
            raise ValueError("Chỉ người bán mới có thể chủ động hủy và hoàn tiền")

        amount = tx["amount"]
        currency = tx.get("currency", "ETH")
        buyer_addr = tx["buyer"]

        if currency == "USDT":
            self.contract_balance_usdt -= amount
            self.accounts[buyer_addr]["balance_usdt"] += amount
        else:
            self.contract_balance_eth -= amount
            self.accounts[buyer_addr]["balance"] += amount

        tx["state"] = EscrowState.REFUNDED

        self._log_event("RefundIssued", tx_id, {
            "recipient": buyer_addr,
            "amount": amount,
            "currency": currency,
            "reason": "Người bán chủ động hủy và hoàn tiền"
        })
        return self.get_transaction(tx_id)

    def refund_on_shipping_timeout(self, tx_id: int, caller: str) -> Dict[str, Any]:
        tx = self.transactions.get(tx_id)
        if not tx:
            raise ValueError(f"Không tìm thấy đơn hàng #{tx_id}")
        if tx["state"] != EscrowState.FUNDED:
            raise ValueError("Chỉ áp dụng khi đơn hàng đang ở trạng thái Đã ký quỹ và chưa giao")
        if caller.lower() != tx["buyer"].lower():
            raise ValueError("Chỉ người mua mới được yêu cầu hoàn tiền do quá hạn gửi hàng")
        
        now = self.get_block_timestamp()
        if now <= tx["shipping_deadline"]:
            remaining = tx["shipping_deadline"] - now
            raise ValueError(f"Chưa hết hạn gửi hàng! Còn {remaining} giây nữa.")

        amount = tx["amount"]
        currency = tx.get("currency", "ETH")
        buyer_addr = tx["buyer"]

        if currency == "USDT":
            self.contract_balance_usdt -= amount
            self.accounts[buyer_addr]["balance_usdt"] += amount
        else:
            self.contract_balance_eth -= amount
            self.accounts[buyer_addr]["balance"] += amount

        tx["state"] = EscrowState.REFUNDED

        self._log_event("RefundIssued", tx_id, {
            "recipient": buyer_addr,
            "amount": amount,
            "currency": currency,
            "reason": "Quá hạn người bán không giao hàng"
        })
        return self.get_transaction(tx_id)

    def claim_after_inspection_timeout(self, tx_id: int, caller: str) -> Dict[str, Any]:
        tx = self.transactions.get(tx_id)
        if not tx:
            raise ValueError(f"Không tìm thấy đơn hàng #{tx_id}")
        if tx["state"] != EscrowState.SHIPPED:
            raise ValueError("Chỉ áp dụng khi đơn hàng đã giao và hết thời gian kiểm tra")
        if caller.lower() != tx["seller"].lower():
            raise ValueError("Chỉ người bán mới được nhận tiền theo hạn kiểm tra")
        
        now = self.get_block_timestamp()
        if now <= tx["inspection_deadline"]:
            remaining = tx["inspection_deadline"] - now
            raise ValueError(f"Thời gian kiểm tra hàng vẫn còn hiệu lực! Còn {remaining} giây.")

        result = self._payout(tx)
        self.userReputations[tx["buyer"]]["completedTransactions"] += 1
        self.userReputations[tx["seller"]]["completedTransactions"] += 1
        return result

    def open_dispute(self, tx_id: int, caller: str, reason: str, evidence_url: str = "") -> Dict[str, Any]:
        tx = self.transactions.get(tx_id)
        if not tx:
            raise ValueError(f"Không tìm thấy đơn hàng #{tx_id}")
        if tx["state"] not in (EscrowState.FUNDED, EscrowState.SHIPPED):
            raise ValueError("Không thể mở tranh chấp ở trạng thái hiện tại")
        if caller.lower() not in (tx["buyer"].lower(), tx["seller"].lower()):
            raise ValueError("Chỉ Người mua hoặc Người bán mới có quyền mở tranh chấp")

        tx["state"] = EscrowState.DISPUTED
        tx["dispute_reason"] = reason
        tx["dispute_evidence"] = evidence_url
        
        self.userReputations[tx["buyer"]]["disputedTransactions"] += 1
        self.userReputations[tx["seller"]]["disputedTransactions"] += 1

        self._log_event("DisputeOpened", tx_id, {
            "openedBy": caller,
            "reason": reason,
            "evidence": evidence_url
        })
        return self.get_transaction(tx_id)

    def resolve_dispute(self, tx_id: int, caller: str, buyer_percent: int) -> Dict[str, Any]:
        tx = self.transactions.get(tx_id)
        if not tx:
            raise ValueError(f"Không tìm thấy đơn hàng #{tx_id}")
        if tx["state"] != EscrowState.DISPUTED:
            raise ValueError("Đơn hàng không ở trạng thái tranh chấp")
        if caller.lower() != tx["arbiter"].lower():
            raise ValueError("Chỉ Trọng tài mới có quyền phán quyết tranh chấp")
        if not (0 <= buyer_percent <= 100):
            raise ValueError("Tỷ lệ phân chia cho người mua phải từ 0% đến 100%")

        total = tx["amount"]
        currency = tx.get("currency", "ETH")
        buyer_share = (total * buyer_percent) / 100.0
        seller_share = total - buyer_share

        if currency == "USDT":
            self.contract_balance_usdt -= total
            if buyer_share > 0:
                self.accounts[tx["buyer"]]["balance_usdt"] += buyer_share
            if seller_share > 0:
                fee = (seller_share * tx["fee_bps"]) / 10000.0
                net_seller = seller_share - fee
                platform_addr = "0xE11BA2b4D45Eaed5996Cd0823791E0C93114882d"
                if fee > 0 and platform_addr in self.accounts:
                    self.accounts[platform_addr]["balance_usdt"] += fee
                self.accounts[tx["seller"]]["balance_usdt"] += net_seller
        else:
            self.contract_balance_eth -= total
            if buyer_share > 0:
                self.accounts[tx["buyer"]]["balance"] += buyer_share
            if seller_share > 0:
                fee = (seller_share * tx["fee_bps"]) / 10000.0
                net_seller = seller_share - fee
                platform_addr = "0xE11BA2b4D45Eaed5996Cd0823791E0C93114882d"
                if fee > 0 and platform_addr in self.accounts:
                    self.accounts[platform_addr]["balance"] += fee
                self.accounts[tx["seller"]]["balance"] += net_seller

        tx["state"] = EscrowState.RESOLVED
        self._log_event("DisputeResolved", tx_id, {
            "arbiter": caller,
            "buyerPercent": buyer_percent,
            "buyerShare": buyer_share,
            "sellerShare": seller_share,
            "currency": currency
        })
        return self.get_transaction(tx_id)

    def _payout(self, tx: Dict[str, Any]) -> Dict[str, Any]:
        tx["state"] = EscrowState.COMPLETED
        amount = tx["amount"]
        currency = tx.get("currency", "ETH")
        fee = (amount * tx["fee_bps"]) / 10000.0
        seller_amount = amount - fee
        platform_addr = "0xE11BA2b4D45Eaed5996Cd0823791E0C93114882d"

        if currency == "USDT":
            self.contract_balance_usdt -= amount
            if fee > 0 and platform_addr in self.accounts:
                self.accounts[platform_addr]["balance_usdt"] += fee
            self.accounts[tx["seller"]]["balance_usdt"] += seller_amount
        else:
            self.contract_balance_eth -= amount
            if fee > 0 and platform_addr in self.accounts:
                self.accounts[platform_addr]["balance"] += fee
            self.accounts[tx["seller"]]["balance"] += seller_amount

        self._log_event("FundsReleased", tx["id"], {
            "seller": tx["seller"],
            "sellerAmount": seller_amount,
            "feeAmount": fee,
            "currency": currency
        })
        return self.get_transaction(tx["id"])

    # === Chức năng Mới: Trao đổi tin nhắn trong đơn hàng (Order Chat) ===
    def add_message(self, tx_id: int, caller: str, text: str) -> Dict[str, Any]:
        tx = self.transactions.get(tx_id)
        if not tx:
            raise ValueError(f"Không tìm thấy đơn hàng #{tx_id}")
        if not text.strip():
            raise ValueError("Nội dung tin nhắn không được để trống")

        sender_name = self.accounts.get(caller, {}).get("name", "Người dùng")
        msg = {
            "id": len(tx["messages"]) + 1,
            "sender": caller,
            "sender_name": sender_name,
            "text": text.strip(),
            "timestamp": self.get_block_timestamp()
        }
        tx["messages"].append(msg)
        return self.get_transaction(tx_id)

    # === Chức năng Mới: Đánh giá uy tín & Nhận xét (Rating & Review) ===
    def rate_seller(self, tx_id: int, caller: str, rating: int, comment: str = "") -> Dict[str, Any]:
        tx = self.transactions.get(tx_id)
        if not tx:
            raise ValueError(f"Không tìm thấy đơn hàng #{tx_id}")
        if tx["state"] not in (EscrowState.COMPLETED, EscrowState.RESOLVED):
            raise ValueError("Chỉ có thể đánh giá sau khi đơn hàng hoàn tất")
        if caller.lower() != tx["buyer"].lower():
            raise ValueError("Chỉ người mua mới có quyền đánh giá người bán")
        if tx.get("buyer_rated", False):
            raise ValueError("Bạn đã gửi đánh giá cho đơn hàng này rồi")
        if rating < 1 or rating > 5:
            raise ValueError("Điểm đánh giá phải từ 1 đến 5 sao")

        tx["seller_rating"] = rating
        tx["review_comment"] = comment.strip()
        tx["buyer_rated"] = True

        seller_rep = self.userReputations[tx["seller"]]
        seller_rep["totalRatingScore"] += rating
        seller_rep["ratingCount"] += 1

        self._log_event("SellerRated", tx_id, {
            "rater": caller,
            "seller": tx["seller"],
            "rating": rating,
            "comment": comment
        })
        return self.get_transaction(tx_id)

    def rate_buyer(self, tx_id: int, caller: str, rating: int, comment: str = "") -> Dict[str, Any]:
        tx = self.transactions.get(tx_id)
        if not tx:
            raise ValueError(f"Không tìm thấy đơn hàng #{tx_id}")
        if tx["state"] not in (EscrowState.COMPLETED, EscrowState.RESOLVED):
            raise ValueError("Chỉ có thể đánh giá sau khi đơn hàng hoàn tất")
        if caller.lower() != tx["seller"].lower():
            raise ValueError("Chỉ người bán mới có quyền đánh giá người mua")
        if tx.get("seller_rated", False):
            raise ValueError("Bạn đã gửi đánh giá cho người mua rồi")
        if rating < 1 or rating > 5:
            raise ValueError("Điểm đánh giá phải từ 1 đến 5 sao")

        tx["buyer_rating"] = rating
        tx["seller_rated"] = True

        buyer_rep = self.userReputations[tx["buyer"]]
        buyer_rep["totalRatingScore"] += rating
        buyer_rep["ratingCount"] += 1

        self._log_event("BuyerRated", tx_id, {
            "rater": caller,
            "buyer": tx["buyer"],
            "rating": rating,
            "comment": comment
        })
        return self.get_transaction(tx_id)

    def get_transaction(self, tx_id: int) -> Optional[Dict[str, Any]]:
        tx = self.transactions.get(tx_id)
        if not tx:
            return None
        res = dict(tx)
        res["state_name"] = EscrowState.NAMES.get(tx["state"], "Unknown")
        res["state_name_vi"] = EscrowState.NAMES_VI.get(tx["state"], "Không xác định")
        return res

    def get_all_transactions(self) -> List[Dict[str, Any]]:
        return [self.get_transaction(tx_id) for tx_id in sorted(self.transactions.keys(), reverse=True)]

    def get_user_reputation(self, address: str) -> Dict[str, Any]:
        if address not in self.userReputations:
            return {
                "totalTransactions": 0, "completedTransactions": 0,
                "disputedTransactions": 0, "totalRatingScore": 0, "ratingCount": 0,
                "averageRating": 0.0
            }
        rep = self.userReputations[address].copy()
        if rep["ratingCount"] > 0:
            rep["averageRating"] = round(rep["totalRatingScore"] / rep["ratingCount"], 1)
        else:
            rep["averageRating"] = 5.0  # Mặc định 5 sao khởi đầu
        return rep

    def get_system_state(self) -> Dict[str, Any]:
        # Bổ sung reputation vào từng account
        accounts_with_rep = {}
        for addr, acc in self.accounts.items():
            acc_copy = dict(acc)
            acc_copy["reputation"] = self.get_user_reputation(addr)
            accounts_with_rep[addr] = acc_copy

        return {
            "current_time": self.get_block_timestamp(),
            "time_offset_seconds": self.current_time_offset,
            "contract_address": self.contract_address,
            "contract_balance_eth": round(self.contract_balance_eth, 4),
            "contract_balance_usdt": round(self.contract_balance_usdt, 2),
            "contract_balance": round(self.contract_balance_eth, 4),
            "accounts": accounts_with_rep,
            "transactions": self.get_all_transactions(),
            "events": self.events[:30]
        }
