// Navigation
document.querySelectorAll('.nav-btn').forEach(btn => {
    btn.addEventListener('click', () => {
        document.querySelectorAll('.nav-btn').forEach(b => b.classList.remove('active'));
        document.querySelectorAll('.view-section').forEach(s => s.classList.remove('active'));
        btn.classList.add('active');
        const target = btn.getAttribute('data-target');
        document.getElementById(target).classList.add('active');
    });
});

// Helper: switch view from Dashboard quick action cards
function switchView(targetId) {
    document.querySelectorAll('.nav-btn').forEach(b => b.classList.remove('active'));
    document.querySelectorAll('.view-section').forEach(s => s.classList.remove('active'));
    const targetBtn = document.querySelector(`.nav-btn[data-target="${targetId}"]`);
    if (targetBtn) targetBtn.classList.add('active');
    const targetSection = document.getElementById(targetId);
    if (targetSection) targetSection.classList.add('active');
}

// Toast Notification
function showToast(message, type = 'success') {
    const container = document.getElementById('toast-container');
    const toast = document.createElement('div');
    toast.className = `toast ${type}`;
    toast.textContent = message;
    container.appendChild(toast);
    setTimeout(() => {
        toast.style.animation = 'slideIn 0.3s ease reverse forwards';
        setTimeout(() => toast.remove(), 300);
    }, 3000);
}

// Function to handle API requests
async function fetchAPI(url, options = {}) {
    try {
        const response = await fetch(url, {
            headers: { 'Content-Type': 'application/json' },
            ...options
        });
        const data = await response.json();
        if (!response.ok) throw new Error(data.detail || 'Lỗi kết nối Server');
        return data;
    } catch (error) {
        throw error;
    }
}

function showMessage(elementId, text, type) {
    const el = document.getElementById(elementId);
    el.textContent = text;
    el.className = `message-box ${type}`;
}

// 1. Auth Logic Dual
async function checkAuthStatusDual() {
    try {
        const data = await fetchAPI('/api/auth/status-dual');
        const srcText = document.getElementById('settings-src-status');
        const destText = document.getElementById('settings-dest-status');
        const srcBadge = document.getElementById('cross-src-badge');
        const destBadge = document.getElementById('cross-dest-badge');

        if (data.src_authenticated) {
            srcText.textContent = '🟢 Đã kết nối Nguồn'; srcText.style.color = '#3fb950';
            srcBadge.textContent = 'Nguồn: Đã Auth'; srcBadge.className = 'badge success';
        } else {
            srcText.textContent = '🔴 Chưa kết nối Nguồn'; srcText.style.color = '#ff7b72';
            srcBadge.textContent = 'Nguồn: Chưa Auth'; srcBadge.className = 'badge danger';
        }
        if (data.dest_authenticated) {
            destText.textContent = '🟢 Đã kết nối Đích'; destText.style.color = '#3fb950';
            destBadge.textContent = 'Đích: Đã Auth'; destBadge.className = 'badge success';
        } else {
            destText.textContent = '🔴 Chưa kết nối Đích'; destText.style.color = '#ff7b72';
            destBadge.textContent = 'Đích: Chưa Auth'; destBadge.className = 'badge danger';
        }
    } catch (e) {
        console.error(e);
        showToast('Không thể kiểm tra trạng thái Auth', 'error');
    }
}

async function checkSAStatus() {
    try {
        const data = await fetchAPI('/api/sa/status');
        const saText = document.getElementById('settings-sa-status');
        saText.textContent = `Kích hoạt: ${data.count} Bots`;
        saText.style.color = data.count > 0 ? '#3fb950' : '#ff7b72';
    } catch (e) { console.error(e); }
}

document.getElementById('btn-add-sa')?.addEventListener('click', async () => {
    const text = document.getElementById('sa-input-text').value;
    if (!text.trim()) { showToast('Vui lòng nhập mã JSON!', 'error'); return; }
    const btn = document.getElementById('btn-add-sa');
    btn.disabled = true; btn.textContent = 'Đang xử lý...';
    try {
        const data = await fetchAPI('/api/sa/add', { method: 'POST', body: JSON.stringify({ sa_text: text }) });
        showToast(data.message, 'success');
        document.getElementById('sa-input-text').value = '';
        checkSAStatus();
    } catch (e) { showToast(e.message, 'error'); }
    finally { btn.disabled = false; btn.textContent = 'Lưu Bot Mới'; }
});

document.getElementById('btn-clear-sa')?.addEventListener('click', async () => {
    if (!confirm("Bạn có chắc chắn muốn xoá toàn bộ Bot SA khỏi hệ thống?")) return;
    try {
        const data = await fetchAPI('/api/sa/clear', { method: 'POST' });
        showToast(data.message, 'success'); checkSAStatus();
    } catch (e) { showToast(e.message, 'error'); }
});

async function handleLogin(type) {
    const btn = document.getElementById(`btn-login-${type}`);
    btn.disabled = true; btn.textContent = 'Đang chờ...';
    showMessage('auth-message', '', 'hidden');
    try {
        const data = await fetchAPI(`/api/auth/login-${type}`, { method: 'POST' });
        showToast(data.message, 'success');
        showMessage('auth-message', data.message, 'success');
        checkAuthStatusDual();
    } catch (e) {
        showToast(e.message, 'error');
        showMessage('auth-message', `Lỗi: ${e.message}`, 'error');
    } finally {
        btn.disabled = false;
        btn.textContent = type === 'src' ? 'Đăng nhập Nguồn' : 'Đăng nhập Đích';
    }
}

document.getElementById('btn-login-src')?.addEventListener('click', () => handleLogin('src'));
document.getElementById('btn-login-dest')?.addEventListener('click', () => handleLogin('dest'));

// 2. GDrive Copy Logic
document.getElementById('btn-start-copy').addEventListener('click', async () => {
    const url = document.getElementById('copy-url').value;
    const threads = parseInt(document.getElementById('copy-threads').value);
    let dest_folder = document.getElementById('copy-dest').value.trim();
    const use_sa = document.getElementById('copy-use-sa').checked;

    if (dest_folder.includes('folders/')) { dest_folder = dest_folder.split('folders/')[1].split('?')[0]; }
    else if (dest_folder.includes('id=')) { dest_folder = dest_folder.split('id=')[1].split('&')[0]; }

    if (!url) { showToast('Vui lòng nhập Link hoặc ID!', 'error'); return; }

    const btn = document.getElementById('btn-start-copy');
    btn.disabled = true; btn.textContent = 'Đang Gửi Lệnh...';
    showMessage('copy-message', '', 'hidden');
    try {
        const bodyData = { url, threads, use_sa };
        if (dest_folder) bodyData.dest_folder_id = dest_folder;
        const data = await fetchAPI('/api/drive/copy-fast', { method: 'POST', body: JSON.stringify(bodyData) });
        showToast('Đã bắt đầu trình ẩn!', 'success');
        showMessage('copy-message', data.message, 'success');
    } catch (e) {
        showToast(e.message, 'error');
        showMessage('copy-message', `Lỗi: ${e.message}`, 'error');
    } finally { btn.disabled = false; btn.textContent = 'Bắt đầu Copy Siêu Tốc'; }
});

// 3. Universal Downloader Logic
document.getElementById('btn-start-dl').addEventListener('click', async () => {
    const url = document.getElementById('dl-url').value;
    const output = document.getElementById('dl-output').value;
    const threads = parseInt(document.getElementById('dl-threads').value);
    if (!url) { showToast('Vui lòng nhập URL!', 'error'); return; }
    const btn = document.getElementById('btn-start-dl');
    btn.disabled = true; btn.textContent = 'Đang Gửi Lệnh...';
    showMessage('dl-message', '', 'hidden');
    try {
        const data = await fetchAPI('/api/download/universal', { method: 'POST', body: JSON.stringify({ url, output, threads }) });
        showToast('Đã bắt đầu trình ẩn!', 'success');
        showMessage('dl-message', data.message, 'success');
    } catch (e) {
        showToast(e.message, 'error');
        showMessage('dl-message', `Lỗi: ${e.message}`, 'error');
    } finally { btn.disabled = false; btn.textContent = 'Bắt đầu Tải File'; }
});

// 4. Cross-Account Copy Logic
document.getElementById('btn-start-cross')?.addEventListener('click', async () => {
    const url = document.getElementById('cross-url').value;
    const threads = parseInt(document.getElementById('cross-threads').value);
    if (!url) { showToast('Vui lòng nhập Link hoặc ID!', 'error'); return; }
    const btn = document.getElementById('btn-start-cross');
    btn.disabled = true; btn.textContent = 'Đang Gửi Lệnh...';
    showMessage('cross-message', '', 'hidden');
    try {
        const data = await fetchAPI('/api/drive/copy-cross', { method: 'POST', body: JSON.stringify({ url, threads }) });
        showToast('Đã bắt đầu chuỗi Cross-Copy!', 'success');
        showMessage('cross-message', data.message, 'success');
    } catch (e) {
        showToast(e.message, 'error');
        showMessage('cross-message', `Lỗi: ${e.message}`, 'error');
    } finally { btn.disabled = false; btn.textContent = 'Bắt đầu Cross-Copy'; }
});

// 5. Course Export Logic
document.getElementById('btn-start-export')?.addEventListener('click', async () => {
    const url = document.getElementById('export-url').value;
    const sheet_name = document.getElementById('export-sheet-name').value;
    if (!url) { showToast('Vui lòng nhập Link hoặc ID Thư mục!', 'error'); return; }
    const btn = document.getElementById('btn-start-export');
    btn.disabled = true; btn.textContent = 'Đang quét & tạo Sheets...';
    showMessage('export-message', 'Hệ thống đang quét toàn bộ thư mục Drive. Quá trình này có thể mất vài phút nếu khoá học lớn...', 'success');
    try {
        const data = await fetchAPI('/api/drive/export-sheet', { method: 'POST', body: JSON.stringify({ url, sheet_name }) });
        showToast('Xuất Google Sheets thành công!', 'success');
        const resultHtml = `
            <p>${data.message}</p>
            <a href="${data.url}" target="_blank" style="display: inline-block; margin-top: 10px; color: #58a6ff; font-weight: bold; text-decoration: underline;">
                👉 Click vào đây để mở Google Sheet lộ trình
            </a>
        `;
        const msgBox = document.getElementById('export-message');
        msgBox.innerHTML = resultHtml;
        msgBox.className = 'message-box success';
    } catch (e) {
        showToast(e.message, 'error');
        showMessage('export-message', `Lỗi: ${e.message}`, 'error');
    } finally { btn.disabled = false; btn.textContent = 'Bắt đầu Quét & Xuất Sheets'; }
});

// Init
window.addEventListener('DOMContentLoaded', () => {
    checkAuthStatusDual();
    checkSAStatus();
});
