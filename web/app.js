// State DApp Frontend
let systemState = null;
let currentAccount = null;
let soliditySource = "";
let currentSearchQuery = "";
let currentQuickFilter = "all";

// Khởi chạy khi load trang
document.addEventListener("DOMContentLoaded", async () => {
  await fetchState();
  await loadSolidityCode();
  setInterval(fetchState, 5000); // Polling đồng bộ trạng thái ngầm
});

// Toast notification
function showToast(message, isError = false) {
  const toast = document.getElementById("toast");
  toast.innerText = message;
  toast.style.display = "block";
  toast.style.borderLeftColor = isError ? "#ef4444" : "#10b981";
  setTimeout(() => {
    toast.style.display = "none";
  }, 4000);
}

// Sao chép văn bản 1-click
function copyText(text, label = "thông tin") {
  navigator.clipboard.writeText(text).then(() => {
    showToast(`Đã sao chép ${label} vào clipboard!`);
  }).catch(() => {
    showToast("Không thể sao chép văn bản", true);
  });
}

// Chuyển tab
function switchTab(tabId, btn) {
  document.querySelectorAll(".tab-pane").forEach(p => p.classList.remove("active"));
  document.querySelectorAll(".tab-btn").forEach(b => b.classList.remove("active"));
  document.getElementById(tabId).classList.add("active");
  btn.classList.add("active");
}

// Lấy trạng thái hệ thống từ Backend
async function fetchState() {
  try {
    const res = await fetch("/api/state");
    const json = await res.json();
    if (json.success) {
      systemState = json.data;
      updateUI();
    }
  } catch (err) {
    console.error("Lỗi kết nối Backend:", err);
  }
}

// Tải mã nguồn hợp đồng Solidity
async function loadSolidityCode() {
  try {
    const res = await fetch("/api/solidity");
    const json = await res.json();
    if (json.success) {
      soliditySource = json.code;
      document.getElementById("solidityCodeViewer").textContent = soliditySource;
    }
  } catch (err) {
    console.error("Lỗi tải Solidity code:", err);
  }
}

function copySolidityCode() {
  copyText(soliditySource, "mã nguồn Solidity");
}

// Cập nhật toàn bộ giao diện
function updateUI() {
  if (!systemState) return;

  // 1. Cập nhật thống kê
  const ethBal = systemState.contract_balance_eth || systemState.contract_balance || 0;
  const usdtBal = systemState.contract_balance_usdt || 0;
  document.getElementById("statContractBalance").textContent = `${ethBal.toFixed(3)} ETH / ${usdtBal.toFixed(0)} USDT`;
  document.getElementById("statTotalOrders").textContent = systemState.transactions.length;
  
  const activeOrdersCount = systemState.transactions.filter(t => t.state === 1 || t.state === 2 || t.state === 5).length;
  document.getElementById("statActiveOrders").textContent = activeOrdersCount;
  document.getElementById("statContractAddr").textContent = systemState.contract_address;

  // 2. Cập nhật thời gian khối
  const blockDate = new Date(systemState.current_time * 1000);
  document.getElementById("blockTimeDisplay").textContent = blockDate.toLocaleString("vi-VN");

  // 3. Cập nhật danh sách tài khoản nếu chưa có
  const selectAcc = document.getElementById("accountSelect");
  if (selectAcc.options.length === 0) {
    Object.keys(systemState.accounts).forEach(addr => {
      const acc = systemState.accounts[addr];
      const opt = document.createElement("option");
      opt.value = addr;
      // Tên tài khoản sạch sẽ, không dấu ngoặc thừa
      opt.textContent = `${acc.name} • ${addr.substring(0, 6)}...${addr.substring(38)}`;
      selectAcc.appendChild(opt);
    });
    currentAccount = selectAcc.value;
  }

  // Cập nhật badge người dùng hiện tại
  if (currentAccount && systemState.accounts[currentAccount]) {
    const acc = systemState.accounts[currentAccount];
    const rep = acc.reputation || { averageRating: 5.0, completedTransactions: 0 };
    document.getElementById("activeAccountBadge").innerHTML = `
      <span>👤 <b>${acc.name}</b></span>
      <span class="balance-pill">${acc.balance.toFixed(2)} ETH</span>
      <span class="balance-pill" style="color:#34d399">${(acc.balance_usdt || 0).toFixed(0)} USDT</span>
      <span class="rep-star" title="Đánh giá uy tín">⭐ ${rep.averageRating}</span>
    `;
    document.getElementById("inputBuyer").value = `${acc.name} • ${currentAccount}`;
  }

  // Cập nhật các select box ở form tạo đơn
  updateCreateFormDropdowns();

  // 4. Render danh sách đơn hàng
  renderOrders();

  // 5. Render danh sách sự kiện
  renderEvents();
}

function updateCreateFormDropdowns() {
  const sellerSelect = document.getElementById("selectSeller");
  const arbiterSelect = document.getElementById("selectArbiter");
  
  const currentSellerVal = sellerSelect.value;
  const currentArbiterVal = arbiterSelect.value;

  sellerSelect.innerHTML = "";
  arbiterSelect.innerHTML = "";

  Object.keys(systemState.accounts).forEach(addr => {
    const acc = systemState.accounts[addr];
    const rep = acc.reputation || { averageRating: 5.0 };
    if (addr !== currentAccount) {
      const opt1 = new Option(`${acc.name} (⭐ ${rep.averageRating}) • ${addr.substring(0,6)}...${addr.substring(38)}`, addr);
      sellerSelect.add(opt1);
    }
    const opt2 = new Option(`${acc.name} • ${addr.substring(0,6)}...${addr.substring(38)}`, addr);
    arbiterSelect.add(opt2);
  });

  if (currentSellerVal && Array.from(sellerSelect.options).some(o => o.value === currentSellerVal)) {
    sellerSelect.value = currentSellerVal;
  }
  if (currentArbiterVal && Array.from(arbiterSelect.options).some(o => o.value === currentArbiterVal)) {
    arbiterSelect.value = currentArbiterVal;
  } else {
    // Mặc định chọn Trọng tài
    const arbiterEntry = Object.entries(systemState.accounts).find(([a, info]) => info.role === "arbiter");
    if (arbiterEntry) arbiterSelect.value = arbiterEntry[0];
  }
}

function onAccountChange() {
  currentAccount = document.getElementById("accountSelect").value;
  updateUI();
  showToast(`Đã chuyển sang: ${systemState.accounts[currentAccount].name}`);
}

// BỘ LỌC VÀ TÌM KIẾM
function onSearchFilterChange() {
  currentSearchQuery = document.getElementById("inputSearchOrders").value.toLowerCase().trim();
  renderOrders();
}

function setQuickFilter(filterType, btn) {
  currentQuickFilter = filterType;
  document.querySelectorAll(".filter-pills .pill-btn").forEach(b => b.classList.remove("active"));
  btn.classList.add("active");
  renderOrders();
}

// Render Orders có áp dụng Bộ lọc & Tìm kiếm
function renderOrders() {
  const container = document.getElementById("ordersList");
  const countBadge = document.getElementById("ordersCountBadge");
  const allOrders = systemState.transactions || [];
  countBadge.textContent = allOrders.length;

  // Lọc dữ liệu
  let filtered = allOrders.filter(tx => {
    // 1. Lọc theo tìm kiếm từ khóa
    if (currentSearchQuery) {
      const q = currentSearchQuery;
      const matchId = tx.id.toString() === q || `#${tx.id}` === q;
      const matchDesc = (tx.description || "").toLowerCase().includes(q);
      const matchTracking = (tx.tracking_info || "").toLowerCase().includes(q);
      const matchBuyer = tx.buyer.toLowerCase().includes(q);
      const matchSeller = tx.seller.toLowerCase().includes(q);
      if (!matchId && !matchDesc && !matchTracking && !matchBuyer && !matchSeller) {
        return false;
      }
    }

    // 2. Lọc theo loại đơn
    if (currentQuickFilter === "mine") {
      const isMine = (currentAccount.toLowerCase() === tx.buyer.toLowerCase()) ||
                     (currentAccount.toLowerCase() === tx.seller.toLowerCase()) ||
                     (currentAccount.toLowerCase() === tx.arbiter.toLowerCase());
      if (!isMine) return false;
    } else if (currentQuickFilter === "funded") {
      if (tx.state !== 1) return false;
    } else if (currentQuickFilter === "shipped") {
      if (tx.state !== 2) return false;
    } else if (currentQuickFilter === "disputed") {
      if (tx.state !== 5) return false;
    } else if (currentQuickFilter === "completed") {
      if (tx.state !== 3 && tx.state !== 6) return false;
    }

    return true;
  });

  if (filtered.length === 0) {
    container.innerHTML = `
      <div style="text-align: center; padding: 3rem; background: var(--bg-secondary); border-radius: 12px; color: var(--text-muted);">
        Không tìm thấy đơn hàng nào phù hợp với bộ lọc hiện tại.
      </div>
    `;
    return;
  }

  let html = "";
  filtered.forEach(tx => {
    const state = tx.state;
    const now = systemState.current_time;
    const isBuyer = currentAccount.toLowerCase() === tx.buyer.toLowerCase();
    const isSeller = currentAccount.toLowerCase() === tx.seller.toLowerCase();
    const isArbiter = currentAccount.toLowerCase() === tx.arbiter.toLowerCase();
    const currency = tx.currency || "ETH";

    // Badge trạng thái
    let badgeClass = "badge-created";
    if (state === 1) badgeClass = "badge-funded";
    if (state === 2) badgeClass = "badge-shipped";
    if (state === 3) badgeClass = "badge-completed";
    if (state === 4) badgeClass = "badge-refunded";
    if (state === 5) badgeClass = "badge-disputed";
    if (state === 6) badgeClass = "badge-resolved";

    // Stepper
    const step1Class = state >= 0 ? (state > 0 ? "completed" : "active") : "";
    const step2Class = state >= 1 ? (state > 1 && state !== 4 ? "completed" : (state === 1 ? "active" : "")) : "";
    const step3Class = state >= 2 && state !== 4 ? (state > 2 && state !== 5 ? "completed" : (state === 2 ? "active" : "")) : "";
    const step4Class = (state === 3 || state === 6) ? "completed" : (state === 5 ? "active" : "");

    // Thời hạn
    const shippingDate = new Date(tx.shipping_deadline * 1000).toLocaleString("vi-VN");
    const isShippingOverdue = now > tx.shipping_deadline;
    
    let inspectionDateStr = "Chưa gửi hàng";
    let isInspectionOverdue = false;
    if (tx.inspection_deadline > 0) {
      inspectionDateStr = new Date(tx.inspection_deadline * 1000).toLocaleString("vi-VN");
      isInspectionOverdue = now > tx.inspection_deadline;
    }

    // Các nút hành động
    let actionButtons = "";

    // 1. Người mua
    if (isBuyer) {
      if (state === 0) {
        actionButtons += `<button class="btn-action btn-success" onclick="fundEscrow(${tx.id})">💳 Nạp tiền ký quỹ</button>`;
      }
      if (state === 1 || state === 2) {
        actionButtons += `<button class="btn-action btn-success" onclick="confirmRelease(${tx.id})">✅ Nghiệm thu & Giải ngân</button>`;
        actionButtons += `<button class="btn-action btn-danger" onclick="openDisputeModal(${tx.id})">🚨 Khiếu nại tranh chấp</button>`;
      }
      if (state === 1 && isShippingOverdue) {
        actionButtons += `<button class="btn-action btn-warning" onclick="refundShippingTimeout(${tx.id})">⏰ Quá hạn giao • Rút tiền</button>`;
      }
      if ((state === 3 || state === 6) && !tx.buyer_rated) {
        actionButtons += `<button class="btn-action btn-warning" onclick="openRateModal(${tx.id})">⭐ Đánh giá Người Bán</button>`;
      }
    }

    // 2. Người bán
    if (isSeller) {
      if (state === 1) {
        actionButtons += `<button class="btn-action btn-primary" onclick="openShipModal(${tx.id})">📦 Xác nhận đã giao hàng</button>`;
        actionButtons += `<button class="btn-action btn-danger" onclick="refundSeller(${tx.id})">❌ Hủy đơn & Hoàn tiền</button>`;
      }
      if (state === 1 || state === 2) {
        actionButtons += `<button class="btn-action btn-danger" onclick="openDisputeModal(${tx.id})">🚨 Khiếu nại tranh chấp</button>`;
      }
      if (state === 2 && isInspectionOverdue) {
        actionButtons += `<button class="btn-action btn-success" onclick="claimInspectionTimeout(${tx.id})">⏰ Hết hạn kiểm tra • Nhận tiền</button>`;
      }
    }

    // 3. Trọng tài
    if (isArbiter && state === 5) {
      actionButtons += `<button class="btn-action btn-purple" onclick="openResolveModal(${tx.id})">⚖️ Phán quyết tranh chấp</button>`;
    }

    // Nút in biên lai luôn có sẵn cho mọi bên
    actionButtons += `<button class="btn-action btn-outline" onclick="openReceiptModal(${tx.id})">🧾 Xem Biên Lai</button>`;

    // Chat Messages list
    const messages = tx.messages || [];
    let chatHtml = "";
    if (messages.length > 0) {
      messages.forEach(m => {
        const isMine = m.sender.toLowerCase() === currentAccount.toLowerCase();
        const timeStr = new Date(m.timestamp * 1000).toLocaleTimeString("vi-VN", { hour: '2-digit', minute: '2-digit' });
        chatHtml += `
          <div class="chat-msg ${isMine ? 'mine' : 'other'}">
            <div class="chat-sender-name">${escapeHtml(m.sender_name)} <span class="chat-time">${timeStr}</span></div>
            <div>${escapeHtml(m.text)}</div>
          </div>
        `;
      });
    } else {
      chatHtml = `<div style="color: var(--text-muted); font-size: 0.8rem; text-align: center; padding: 0.5rem;">Chưa có trao đổi nào trong đơn này.</div>`;
    }

    html += `
      <div class="order-card">
        <div class="order-header">
          <div>
            <div class="order-title">
              <span>Đơn #${tx.id}: ${escapeHtml(tx.description)}</span>
              <span class="currency-tag currency-${currency.toLowerCase()}">${currency}</span>
            </div>
            <div style="font-size: 0.8rem; color: var(--text-muted); margin-top: 0.2rem;">
              Tạo lúc: ${new Date(tx.created_at * 1000).toLocaleString("vi-VN")}
            </div>
          </div>
          <div style="text-align: right;">
            <span class="badge ${badgeClass}">${tx.state_name_vi}</span>
            <div style="font-size: 1.25rem; font-weight: 700; color: #60a5fa; margin-top: 0.3rem;">
              ${tx.amount} ${currency}
            </div>
          </div>
        </div>

        <!-- Stepper -->
        <div class="stepper">
          <div class="step-item ${step1Class}">
            <div class="step-circle">1</div>
            <div class="step-title">Khởi Tạo</div>
          </div>
          <div class="step-item ${step2Class}">
            <div class="step-circle">2</div>
            <div class="step-title">Đã Ký Quỹ</div>
          </div>
          <div class="step-item ${step3Class}">
            <div class="step-circle">3</div>
            <div class="step-title">Đang Giao</div>
          </div>
          <div class="step-item ${step4Class}">
            <div class="step-circle">4</div>
            <div class="step-title">${state === 5 ? "Tranh Chấp" : "Hoàn Tất"}</div>
          </div>
        </div>

        <!-- Chi tiết (Address Chip sạch sẽ) -->
        <div class="order-details-grid">
          <div>
            <div class="detail-label">Người Mua:</div>
            <div class="detail-value">
              ${renderCleanAddressChip(tx.buyer, isBuyer)}
            </div>
          </div>
          <div>
            <div class="detail-label">Người Bán:</div>
            <div class="detail-value">
              ${renderCleanAddressChip(tx.seller, isSeller)}
            </div>
          </div>
          <div>
            <div class="detail-label">Trọng Tài:</div>
            <div class="detail-value">
              ${renderCleanAddressChip(tx.arbiter, isArbiter)}
            </div>
          </div>
          <div>
            <div class="detail-label">Phí Sàn:</div>
            <div class="detail-value">
              ${(tx.fee_bps / 100).toFixed(1)}% • ${((tx.amount * tx.fee_bps) / 10000).toFixed(3)} ${currency}
            </div>
          </div>
          <div>
            <div class="detail-label">Hạn Gửi Hàng:</div>
            <div class="detail-value" style="${isShippingOverdue && state === 1 ? 'color: #ef4444;' : ''}">
              ${shippingDate} ${isShippingOverdue && state === 1 ? '⚠️ Quá hạn' : ''}
            </div>
          </div>
          <div>
            <div class="detail-label">Hạn Kiểm Tra:</div>
            <div class="detail-value" style="${isInspectionOverdue && state === 2 ? 'color: #10b981;' : ''}">
              ${inspectionDateStr} ${isInspectionOverdue && state === 2 ? '⏳ Hết hạn kiểm tra' : ''}
            </div>
          </div>
        </div>

        ${tx.tracking_info ? `
          <div style="background: rgba(59, 130, 246, 0.08); border-left: 3px solid var(--primary); padding: 0.6rem 0.9rem; border-radius: 6px; font-size: 0.85rem; margin-bottom: 0.85rem; display: flex; justify-content: space-between; align-items: center;">
            <div>
              <b>🚚 Vận chuyển / Bàn giao:</b> <code>${escapeHtml(tx.tracking_info)}</code>
            </div>
            <button class="btn-copy-chip" onclick="copyText('${escapeHtml(tx.tracking_info)}', 'mã vận đơn')">📋 Sao chép</button>
          </div>
        ` : ''}

        ${tx.dispute_reason ? `
          <div style="background: rgba(239, 68, 68, 0.1); border-left: 3px solid var(--danger); padding: 0.75rem 0.9rem; border-radius: 6px; font-size: 0.85rem; margin-bottom: 0.85rem;">
            <div style="font-weight: 700; color: #f87171; margin-bottom: 0.3rem;">🚨 Lý do tranh chấp: ${escapeHtml(tx.dispute_reason)}</div>
            ${tx.dispute_evidence ? `
              <div style="margin-top: 0.3rem; font-size: 0.8rem;">
                <b>📎 Bằng chứng:</b> <a href="${escapeHtml(tx.dispute_evidence)}" target="_blank" style="color: #60a5fa; text-decoration: underline;">Xem tài liệu / hình ảnh đính kèm ↗</a>
              </div>
            ` : ''}
          </div>
        ` : ''}

        ${tx.seller_rating > 0 ? `
          <div style="background: rgba(245, 158, 11, 0.1); border-left: 3px solid var(--warning); padding: 0.6rem 0.9rem; border-radius: 6px; font-size: 0.85rem; margin-bottom: 0.85rem;">
            <b>⭐ Đánh giá:</b> ${'★'.repeat(tx.seller_rating)}${'☆'.repeat(5 - tx.seller_rating)}
            ${tx.review_comment ? `<span style="color: var(--text-muted); margin-left: 0.5rem;">"${escapeHtml(tx.review_comment)}"</span>` : ''}
          </div>
        ` : ''}

        <!-- Hộp thoại trao đổi đơn hàng (Order Chat) -->
        <div class="order-chat-section">
          <div class="chat-header">
            <span>💬 Trao đổi giao dịch (${messages.length})</span>
            <span style="font-size: 0.75rem; color: var(--text-muted);">Trực tiếp giữa Người mua & Người bán</span>
          </div>
          <div class="chat-messages-box">
            ${chatHtml}
          </div>
          <form class="chat-input-bar" onsubmit="handleSendChatMessage(event, ${tx.id})">
            <input type="text" id="chatInput_${tx.id}" placeholder="Nhập tin nhắn gửi cho đối tác..." required>
            <button type="submit">Gửi</button>
          </form>
        </div>

        <!-- Thanh nút bấm hành động -->
        <div class="order-actions">
          ${actionButtons}
        </div>
      </div>
    `;
  });

  container.innerHTML = html;
}

// Render Chip địa chỉ sạch sẽ, không dấu ngoặc thừa
function renderCleanAddressChip(addr, isCurrent) {
  if (!addr) return "";
  const acc = systemState && systemState.accounts[addr] ? systemState.accounts[addr] : null;
  const name = acc ? acc.name : "Ví ngoài";
  const short = `${addr.substring(0, 6)}...${addr.substring(38)}`;
  
  return `
    <span class="addr-chip" title="${addr}">
      <span style="color: #cbd5e1; font-weight: 700;">${name}</span>
      <span style="opacity: 0.6;">•</span>
      <code style="color: #93c5fd;">${short}</code>
      <button class="btn-copy-chip" onclick="copyText('${addr}', 'địa chỉ ví')" title="Sao chép địa chỉ">📋</button>
      ${isCurrent ? '<span class="badge-you">Bạn</span>' : ''}
    </span>
  `;
}

// Render Events
function renderEvents() {
  const container = document.getElementById("eventsList");
  const events = systemState.events || [];

  if (events.length === 0) {
    container.innerHTML = `<p style="color: var(--text-muted);">Chưa có sự kiện nào được ghi nhận trên Blockchain.</p>`;
    return;
  }

  let html = "";
  events.forEach(ev => {
    let typeClass = "";
    if (ev.event.includes("Dispute")) typeClass = "dispute";
    if (ev.event.includes("Released") || ev.event.includes("Funded")) typeClass = "success";

    const timeStr = new Date(ev.timestamp * 1000).toLocaleTimeString("vi-VN");
    html += `
      <div class="event-log-item ${typeClass}">
        <div>
          <span style="font-weight: 700; color: #60a5fa;">#${ev.txId} [${ev.event}]</span>
          <span style="color: var(--text-muted); margin-left: 0.5rem; font-size: 0.8rem;">${JSON.stringify(ev.data)}</span>
        </div>
        <div style="color: var(--text-muted); font-size: 0.8rem; white-space: nowrap;">
          ${timeStr}
        </div>
      </div>
    `;
  });
  container.innerHTML = html;
}

// API CALLS

// Gửi tin nhắn trong đơn hàng
async function handleSendChatMessage(e, txId) {
  e.preventDefault();
  const input = document.getElementById(`chatInput_${txId}`);
  const text = input.value.trim();
  if (!text) return;

  try {
    const res = await fetch("/api/escrow/message", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ txId: txId, caller: currentAccount, text: text })
    });
    const data = await res.json();
    if (!data.success) throw new Error(data.error);

    input.value = "";
    systemState = data.system;
    renderOrders();
    showToast("Đã gửi tin nhắn!");
  } catch (err) {
    showToast(err.message, true);
  }
}

// Tạo đơn hàng
async function handleCreateEscrow(e) {
  e.preventDefault();
  const desc = document.getElementById("inputDesc").value;
  const seller = document.getElementById("selectSeller").value;
  const arbiter = document.getElementById("selectArbiter").value;
  const currency = document.getElementById("selectCurrency").value;
  const amount = parseFloat(document.getElementById("inputAmount").value);
  const shippingDays = parseInt(document.getElementById("inputShippingDays").value);
  const feePercent = parseFloat(document.getElementById("inputFeePercent").value);
  const fundNow = document.getElementById("checkFundNow").checked;

  try {
    const res = await fetch("/api/escrow/create", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        buyer: currentAccount,
        seller: seller,
        arbiter: arbiter,
        currency: currency,
        amount: amount,
        shipping_duration: shippingDays * 86400,
        fee_bps: Math.round(feePercent * 100),
        description: desc,
        fund_now: fundNow
      })
    });
    const data = await res.json();
    if (!data.success) throw new Error(data.error);

    showToast("🎉 Khởi tạo đơn hàng ký quỹ thành công!");
    systemState = data.system;
    updateUI();
    document.querySelector(".tabs-nav button:first-child").click();
    document.getElementById("inputDesc").value = "";
  } catch (err) {
    showToast(err.message, true);
  }
}

// Áp dụng mẫu nhanh
function applyPreset(type) {
  const desc = document.getElementById("inputDesc");
  const amount = document.getElementById("inputAmount");
  const currency = document.getElementById("selectCurrency");
  const days = document.getElementById("inputShippingDays");

  if (type === 'tech') {
    desc.value = "Laptop Asus ROG Zephyrus G16 (2026)";
    amount.value = "1.8";
    currency.value = "ETH";
    days.value = "3";
  } else if (type === 'freelance') {
    desc.value = "Thiết kế & Lập trình Website DApp Web3";
    amount.value = "1200";
    currency.value = "USDT";
    days.value = "7";
  } else if (type === 'license') {
    desc.value = "Bản quyền trọn đời Enterprise Software License";
    amount.value = "500";
    currency.value = "USDT";
    days.value = "1";
  }
  showToast("Đã điền thông tin mẫu!");
}

function onCurrencyChange() {
  const curr = document.getElementById("selectCurrency").value;
  const amountInput = document.getElementById("inputAmount");
  if (curr === "USDT" && amountInput.value === "1.0") {
    amountInput.value = "500";
  } else if (curr === "ETH" && amountInput.value === "500") {
    amountInput.value = "1.0";
  }
}

async function fundEscrow(txId) {
  try {
    const res = await fetch("/api/escrow/fund", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ txId: txId, caller: currentAccount })
    });
    const data = await res.json();
    if (!data.success) throw new Error(data.error);
    showToast("Đã nạp tiền ký quỹ thành công!");
    systemState = data.system;
    updateUI();
  } catch (err) {
    showToast(err.message, true);
  }
}

async function confirmRelease(txId) {
  if (!confirm("Bạn có chắc chắn muốn xác nhận nhận hàng và giải ngân tiền cho Người Bán?")) return;
  try {
    const res = await fetch("/api/escrow/release", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ txId: txId, caller: currentAccount })
    });
    const data = await res.json();
    if (!data.success) throw new Error(data.error);
    showToast("Đã giải ngân tiền thành công cho Người Bán!");
    systemState = data.system;
    updateUI();
  } catch (err) {
    showToast(err.message, true);
  }
}

async function refundSeller(txId) {
  if (!confirm("Bạn có chắc chắn muốn hủy đơn và hoàn trả toàn bộ tiền cho Người Mua?")) return;
  try {
    const res = await fetch("/api/escrow/refund-seller", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ txId: txId, caller: currentAccount })
    });
    const data = await res.json();
    if (!data.success) throw new Error(data.error);
    showToast("Đã hoàn trả 100% tiền cho Người Mua!");
    systemState = data.system;
    updateUI();
  } catch (err) {
    showToast(err.message, true);
  }
}

async function refundShippingTimeout(txId) {
  try {
    const res = await fetch("/api/escrow/refund-shipping-timeout", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ txId: txId, caller: currentAccount })
    });
    const data = await res.json();
    if (!data.success) throw new Error(data.error);
    showToast("Đã rút tiền về ví thành công do Người Bán trễ hạn giao!");
    systemState = data.system;
    updateUI();
  } catch (err) {
    showToast(err.message, true);
  }
}

async function claimInspectionTimeout(txId) {
  try {
    const res = await fetch("/api/escrow/claim-inspection-timeout", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ txId: txId, caller: currentAccount })
    });
    const data = await res.json();
    if (!data.success) throw new Error(data.error);
    showToast("Đã rút tiền giải ngân thành công sau thời hạn kiểm tra!");
    systemState = data.system;
    updateUI();
  } catch (err) {
    showToast(err.message, true);
  }
}

// Modal Giao hàng
function openShipModal(txId) {
  document.getElementById("shipTxId").value = txId;
  document.getElementById("modalShip").style.display = "flex";
}

async function handleShipSubmit(e) {
  e.preventDefault();
  const txId = document.getElementById("shipTxId").value;
  const tracking = document.getElementById("shipTracking").value;
  const days = parseInt(document.getElementById("shipInspectionDays").value);

  try {
    const res = await fetch("/api/escrow/ship", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        txId: txId,
        caller: currentAccount,
        trackingInfo: tracking,
        inspectionDuration: days * 86400
      })
    });
    const data = await res.json();
    if (!data.success) throw new Error(data.error);
    showToast("Đã cập nhật giao hàng và thiết lập thời hạn kiểm tra!");
    closeModal("modalShip");
    systemState = data.system;
    updateUI();
  } catch (err) {
    showToast(err.message, true);
  }
}

// Modal Tranh chấp
function openDisputeModal(txId) {
  document.getElementById("disputeTxId").value = txId;
  document.getElementById("modalDispute").style.display = "flex";
}

async function handleDisputeSubmit(e) {
  e.preventDefault();
  const txId = document.getElementById("disputeTxId").value;
  const reason = document.getElementById("disputeReason").value;
  const evidence = document.getElementById("disputeEvidence").value;

  try {
    const res = await fetch("/api/escrow/dispute", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        txId: txId,
        caller: currentAccount,
        reason: reason,
        evidence: evidence
      })
    });
    const data = await res.json();
    if (!data.success) throw new Error(data.error);
    showToast("Đã mở tranh chấp! Tiền đã được phong tỏa chờ Trọng tài phân xử.");
    closeModal("modalDispute");
    systemState = data.system;
    updateUI();
  } catch (err) {
    showToast(err.message, true);
  }
}

// Modal Phán quyết Tranh chấp
function openResolveModal(txId) {
  document.getElementById("resolveTxId").value = txId;
  updateSliderLabels(50);
  document.getElementById("buyerPercentSlider").value = 50;

  const tx = systemState.transactions.find(t => t.id === txId);
  const box = document.getElementById("resolveEvidenceBox");
  if (tx && (tx.dispute_reason || tx.dispute_evidence)) {
    box.style.display = "block";
    box.innerHTML = `
      <div style="background: rgba(239, 68, 68, 0.1); border: 1px solid var(--danger); padding: 0.75rem; border-radius: 8px; font-size: 0.85rem;">
        <b>Lý do khiếu nại:</b> ${escapeHtml(tx.dispute_reason)}
        ${tx.dispute_evidence ? `<br><b>Bằng chứng đính kèm:</b> <a href="${escapeHtml(tx.dispute_evidence)}" target="_blank" style="color:#60a5fa">Xem link bằng chứng ↗</a>` : ''}
      </div>
    `;
  } else {
    box.style.display = "none";
  }

  document.getElementById("modalResolve").style.display = "flex";
}

function updateSliderLabels(val) {
  const buyerVal = parseInt(val);
  const sellerVal = 100 - buyerVal;
  document.getElementById("buyerPercentLabel").textContent = `Người Mua: ${buyerVal}%`;
  document.getElementById("sellerPercentLabel").textContent = `Người Bán: ${sellerVal}%`;
}

async function handleResolveSubmit(e) {
  e.preventDefault();
  const txId = document.getElementById("resolveTxId").value;
  const buyerPercent = parseInt(document.getElementById("buyerPercentSlider").value);

  try {
    const res = await fetch("/api/escrow/resolve", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        txId: txId,
        caller: currentAccount,
        buyerPercent: buyerPercent
      })
    });
    const data = await res.json();
    if (!data.success) throw new Error(data.error);
    showToast("Phán quyết đã được thực thi và tiền đã được phân chia on-chain!");
    closeModal("modalResolve");
    systemState = data.system;
    updateUI();
  } catch (err) {
    showToast(err.message, true);
  }
}

// Modal Đánh giá (Rating)
function openRateModal(txId) {
  document.getElementById("rateTxId").value = txId;
  setRatingStars(5);
  document.getElementById("inputRatingComment").value = "";
  document.getElementById("modalRate").style.display = "flex";
}

function setRatingStars(score) {
  document.getElementById("inputRatingScore").value = score;
  const stars = document.querySelectorAll("#starRatingBox span");
  stars.forEach((s, idx) => {
    if (idx < score) {
      s.classList.add("active");
    } else {
      s.classList.remove("active");
    }
  });
}

async function handleRateSubmit(e) {
  e.preventDefault();
  const txId = document.getElementById("rateTxId").value;
  const rating = parseInt(document.getElementById("inputRatingScore").value);
  const comment = document.getElementById("inputRatingComment").value;

  try {
    const res = await fetch("/api/escrow/rate", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        txId: txId,
        caller: currentAccount,
        rating: rating,
        comment: comment
      })
    });
    const data = await res.json();
    if (!data.success) throw new Error(data.error);
    showToast("Cảm ơn bạn đã đánh giá uy tín on-chain!");
    closeModal("modalRate");
    systemState = data.system;
    updateUI();
  } catch (err) {
    showToast(err.message, true);
  }
}

// Modal Xem & In Biên lai giao dịch (Receipt)
function openReceiptModal(txId) {
  const tx = systemState.transactions.find(t => t.id === txId);
  if (!tx) return;

  const currency = tx.currency || "ETH";
  const feeAmount = ((tx.amount * tx.fee_bps) / 10000).toFixed(4);
  const sellerNet = (tx.amount - feeAmount).toFixed(4);
  const dateStr = new Date(tx.created_at * 1000).toLocaleString("vi-VN");

  const html = `
    <div class="receipt-header">
      <div class="receipt-title">BIÊN LAI KÝ QUỸ BLOCKCHAIN</div>
      <div style="font-size: 0.8rem; color: #6b7280; margin-top: 0.2rem;">Hợp Đồng Thông Minh Ký Quỹ Phi Tập Trung</div>
      <div style="font-size: 0.75rem; color: #9ca3af; font-family: monospace;">MÃ ĐƠN HÀNG: #ESCROW-${tx.id.toString().padStart(6, '0')}</div>
    </div>

    <div class="receipt-row">
      <span>Thời Gian Khởi Tạo:</span>
      <b>${dateStr}</b>
    </div>
    <div class="receipt-row">
      <span>Sản Phẩm / Dịch Vụ:</span>
      <b>${escapeHtml(tx.description)}</b>
    </div>
    <div class="receipt-row">
      <span>Người Mua:</span>
      <b style="font-family: monospace;">${tx.buyer.substring(0, 10)}...${tx.buyer.substring(34)}</b>
    </div>
    <div class="receipt-row">
      <span>Người Bán:</span>
      <b style="font-family: monospace;">${tx.seller.substring(0, 10)}...${tx.seller.substring(34)}</b>
    </div>
    <div class="receipt-row">
      <span>Trọng Tài:</span>
      <b style="font-family: monospace;">${tx.arbiter.substring(0, 10)}...${tx.arbiter.substring(34)}</b>
    </div>
    
    <hr style="border: none; border-top: 1px dashed #e5e7eb; margin: 0.8rem 0;">

    <div class="receipt-row">
      <span>Số Tiền Ký Quỹ:</span>
      <b style="font-size: 1.1rem; color: #1e40af;">${tx.amount} ${currency}</b>
    </div>
    <div class="receipt-row">
      <span>Phí Nền Tảng:</span>
      <span>${(tx.fee_bps / 100).toFixed(1)}% (${feeAmount} ${currency})</span>
    </div>
    <div class="receipt-row">
      <span>Người Bán Thực Nhận:</span>
      <b style="color: #059669;">${sellerNet} ${currency}</b>
    </div>
    <div class="receipt-row">
      <span>Trạng Thái Hiện Tại:</span>
      <b style="text-transform: uppercase;">${tx.state_name_vi}</b>
    </div>

    ${tx.tracking_info ? `
      <div class="receipt-row">
        <span>Mã Vận Đơn:</span>
        <span style="font-family: monospace;">${escapeHtml(tx.tracking_info)}</span>
      </div>
    ` : ''}

    <div class="receipt-stamp">
      ✓ XÁC THỰC BẢO MẬT TRÊN SMART CONTRACT BLOCKCHAIN
    </div>
  `;

  document.getElementById("receiptContent").innerHTML = html;
  document.getElementById("modalReceipt").style.display = "flex";
}

// Time travel
async function advanceTime(seconds) {
  try {
    const res = await fetch("/api/sim/advance-time", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ seconds: seconds })
    });
    const data = await res.json();
    if (data.success) {
      systemState = data.system;
      updateUI();
      const hours = (seconds / 3600).toFixed(0);
      showToast(`Đã tua nhanh thời gian khối thêm ${hours} giờ!`);
    }
  } catch (err) {
    showToast(err.message, true);
  }
}

async function resetSimulator() {
  if (!confirm("Bạn có chắc chắn muốn đặt lại mạng Blockchain về trạng thái ban đầu?")) return;
  try {
    const res = await fetch("/api/sim/reset", {
      method: "POST",
      headers: { "Content-Type": "application/json" }
    });
    const data = await res.json();
    if (data.success) {
      systemState = data.system;
      updateUI();
      showToast("Đã reset mạng thử nghiệm về trạng thái ban đầu!");
    }
  } catch (err) {
    showToast(err.message, true);
  }
}

function closeModal(id) {
  document.getElementById(id).style.display = "none";
}

function escapeHtml(str) {
  if (!str) return "";
  return str.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
}
