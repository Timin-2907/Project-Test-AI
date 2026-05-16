/**
 * LEAF C++ - DASHBOARD CONTROLLER
 * Sắp xếp theo thứ tự: Cấu hình -> Khởi tạo -> Xử lý dữ liệu -> Sự kiện
 */

// --- 1. CẤU HÌNH & BIẾN TOÀN CỤC ---
const API_BASE_URL = "http://localhost:8000";
const userEmail = sessionStorage.getItem('userEmail');

let mainEditor;    // Editor nhập code
let exampleEditor; // Editor xem code mẫu

// --- 2. CÁC HÀM XỬ LÝ LOGOUT & AUTH ---

async function handleLogout() {
    sessionStorage.removeItem('userEmail');
    sessionStorage.removeItem('userName');
    sessionStorage.removeItem('userRole');
    window.location.replace('../index.html');
}

// --- 3. CÁC HÀM GỌI API & RENDER ---

/** Lấy tên người dùng từ MySQL */
async function fetchFullName(email) {
    const fullnameDisplay = document.getElementById('dashboard-fullname');
    try {
        const response = await fetch(`${API_BASE_URL}/get-name?email=${encodeURIComponent(email)}`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' }
        });
        const result = await response.json();
        if (result.status === "success" && fullnameDisplay) {
            fullnameDisplay.innerText = result.full_name;
        }
    } catch (error) {
        console.error("Lỗi khi lấy tên:", error);
        if (fullnameDisplay) fullnameDisplay.innerText = "Người dùng";
    }
}

/** Tải lịch sử chẩn đoán từ MongoDB */
async function loadUserHistory(email) {
    const historyContainer = document.getElementById('dashboard-history');
    if (!historyContainer) return;

    try {
        const response = await fetch(`${API_BASE_URL}/get-user-history/${encodeURIComponent(email)}`);
        const result = await response.json();

        if (result.status === "success" && result.data.length > 0) {
            const menuItems = historyContainer.querySelectorAll('li');
            // Xóa các mục lịch sử cũ (giữ lại 3 mục chức năng đầu)
            for (let i = 3; i < menuItems.length; i++) {
                menuItems[i].remove();
            }

            result.data.forEach(item => {
                const li = document.createElement('li');
                li.className = 'mt-2';
                li.innerHTML = `
                    <a href="#" class="nav-link px-3 d-flex align-items-center" onclick="viewHistoryDetail('${item.id}')">
                        <i class="fas fa-history me-2 flex-shrink-0"></i>
                        <span class="text-truncate d-inline-block fw-medium" style="max-width: 150px;" title="${item.problem_text}">
                            ${item.problem_text}
                        </span>
                    </a>
                `;
                historyContainer.appendChild(li);
            });
        }
    } catch (error) {
        console.error("Lỗi load lịch sử:", error);
    }
}

/** Hiển thị kết quả AI ra giao diện */
function renderInference(jsonResponse) {
    const inferenceContent = document.querySelector('.inference-content');
    const data = jsonResponse.data;
    if (!inferenceContent) return;

    // --- BỔ SUNG: Xóa instance cũ nếu đã tồn tại để tránh lỗi "Duplicate instance" ---
    if (exampleEditor) {
        const wrapper = exampleEditor.getWrapperElement();
        if (wrapper && wrapper.parentNode) {
            wrapper.parentNode.removeChild(wrapper);
        }
        exampleEditor = null;
    }

    // 1. Tạo HTML cho các phần (Analysis, Errors, Recommendations)
    const analysisHtml = data.problem_analysis.map(item =>
        `<li class="list-group-item small border-0 ps-0 text-dark">
            <i class="fas fa-check-circle text-success me-2"></i>${item}
        </li>`).join('');

    const errorsHtml = data.diagnostic_errors.map(err => `
        <div class="mt-3 p-3 border-start border-4 border-danger bg-light shadow-sm">
            <p class="fw-bold text-secondary mb-1 text-uppercase small">${err.type}</p>
            <p class="text-danger small mb-0 font-monospace">${err.content}</p>
        </div>`).join('');

    const recsHtml = data.recommendations.map((rec, index) =>
        `<li class="list-group-item small border-0 ps-0 text-dark">
            <span class="badge bg-success me-2">${index + 1}</span>${rec}
        </li>`).join('');

    // 2. Cập nhật vào Container
    inferenceContent.innerHTML = `
        <h6 class="text-secondary fw-bold border-bottom pb-2">TIẾN TRÌNH CHẨN ĐOÁN</h6>

        <!-- 🎯 PHÂN LOẠI -->
        <div class="mt-3">

            <!-- CHỦ ĐỀ -->
            <div class="mb-2">
                <span class="text-muted small fw-bold me-2">Chủ đề:</span>
                <span class="badge bg-primary fs-6 px-3 py-2 shadow-sm">
                    <i class="fas fa-book me-1"></i> ${data.topic}
                </span>
            </div>

            <!-- DẠNG BÀI -->
            <div>
                <span class="text-muted small fw-bold me-2">Dạng bài:</span>
                <span class="badge bg-warning text-dark fs-6 px-3 py-2 shadow-sm">
                    <i class="fas fa-puzzle-piece me-1"></i> ${data.problem_type}
                </span>
            </div>

        </div>

        <!-- ANALYSIS -->
        <div class="mt-4">
            <p class="text-success fw-bold mb-1 small">
                <i class="fas fa-search me-2"></i>Phân tích đề bài
            </p>
            <ul class="list-group list-group-flush">${analysisHtml}</ul>
        </div>

        <!-- ERRORS -->
        ${errorsHtml}

        <!-- RECOMMEND -->
        <div class="mt-4">
            <p class="text-success fw-bold mb-1 small">
                <i class="fas fa-lightbulb me-2"></i>Hướng khắc phục đề xuất
            </p>
            <ul class="list-group list-group-flush">${recsHtml}</ul>
        </div>

        <!-- CODE -->
        <div class="mt-4">
            <p class="text-success fw-bold mb-1 small">
                <i class="fas fa-code me-2"></i>Mã nguồn tham khảo chuẩn
            </p>
            <textarea id="code-example">${data.sample_code}</textarea>
        </div>

        <!-- SO SÁNH -->
        <div class="mt-4 p-3 bg-light border-start border-4 border-secondary rounded-end shadow-sm">
            <p class="small mb-0 text-muted">
                <i class="fas fa-robot me-2"></i>
                <strong>So sánh hiệu quả:</strong> ${data.llm_vs_expert}
            </p>
        </div>
    `;

    // --- BỔ SUNG: Dùng setTimeout để đảm bảo trình duyệt đã dựng xong DOM trước khi khởi tạo ---
    setTimeout(() => {
        const textArea = document.getElementById("code-example");
        if (textArea) {
            exampleEditor = CodeMirror.fromTextArea(textArea, {
                mode: "text/x-c++src",
                theme: "dracula",
                lineNumbers: true,
                autoCloseBrackets: true,
                readOnly: true,
            });
            exampleEditor.setSize("100%", "500");
        }
    }, 50); 
}

/** Xem chi tiết lịch sử */
window.viewHistoryDetail = async function(id) {
    const btnRun = document.getElementById('dashboard-run');
    const inferenceContent = document.querySelector('.inference-content');

    // 1. Hiệu ứng loading
    inferenceContent.innerHTML = `
        <div class="text-center mt-5">
            <div class="spinner-border text-success" role="status"></div>
            <p class="mt-2 text-secondary">Đang tải lại lịch sử...</p>
        </div>`;

    try {
        // 2. Gọi API lấy chi tiết theo ID
        const response = await fetch(`${API_BASE_URL}/get-history-detail/${id}`);
        if (!response.ok) throw new Error("Không thể lấy dữ liệu lịch sử");

        const result = await response.json();

        if (result.status === "success") {
            // --- BỔ SUNG CÁC THUỘC TÍNH VÀO CÁC Ô NHẬP LIỆU ---
            
            // Đổ lại Đề bài
            const probElem = document.getElementById('problem');
            if (probElem) probElem.value = result.problem_text || "";

            // Đổ lại Input/Output mong đợi
            const inputElem = document.getElementById('problem-input');
            const outputElem = document.getElementById('problem-output');
            if (inputElem) inputElem.value = result.problem_input || "";
            if (outputElem) outputElem.value = result.problem_output || "";

            // Đổ lại Mã nguồn vào CodeMirror Editor (Quan trọng)
            if (mainEditor) {
                mainEditor.setValue(result.student_code || "");
            }

            // --- HIỂN THỊ KẾT QUẢ AI Ở BÊN PHẢI ---
            renderInference(result);
            
            // Cuộn màn hình về đầu trang để người dùng thấy bối cảnh bài làm đã được tải lại
            window.scrollTo({ top: 0, behavior: 'smooth' });
        }
    } catch (error) {
        console.error("Lỗi khi xem lịch sử:", error);
        inferenceContent.innerHTML = `<div class="alert alert-danger">Lỗi: ${error.message}</div>`;
    }
};

// --- 4. KHỞI TẠO DOM & SỰ KIỆN ---

document.addEventListener('DOMContentLoaded', () => {
    // A. Kiểm tra Auth Guard
    if (!userEmail) {
        window.location.replace('../index.html');
        return;
    }

    // B. Khởi tạo UI ban đầu
    fetchFullName(userEmail);
    loadUserHistory(userEmail);

    mainEditor = CodeMirror.fromTextArea(document.getElementById("code"), {
        mode: "text/x-c++src",
        theme: "dracula",
        lineNumbers: true,
        autoCloseBrackets: true,
    });
    mainEditor.setSize("100%", "500");

    // C. Khai báo các nút bấm
    const logoutBtn = document.getElementById('dashboard-logout');
    const btnRun = document.getElementById('dashboard-run');
    const inferenceContent = document.querySelector('.inference-content');

    // D. Đăng ký sự kiện
    if (logoutBtn) logoutBtn.addEventListener('click', handleLogout);

    if (btnRun) {
        btnRun.addEventListener('click', async () => {
            const problem = document.getElementById('problem').value;
            const pInput = document.getElementById('problem-input').value;
            const pOutput = document.getElementById('problem-output').value;
            const code = mainEditor.getValue(); // Lấy code từ editor

            if (!problem.trim()) {
                alert("Vui lòng nhập đầy đủ Đề bài để hệ thống phân tích!");
                return;
            }

            // Trạng thái Loading
            btnRun.disabled = true;
            btnRun.innerHTML = '<span class="spinner-border spinner-border-sm"></span> Đang xử lý...';

            try {
                const response = await fetch(`${API_BASE_URL}/analyze-intelligent`, {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({
                        userEmail: userEmail,
                        problem_text: problem,
                        problem_input: pInput,
                        problem_output: pOutput,
                        student_code: code
                    })
                });

                const result = await response.json();
                renderInference(result);
                loadUserHistory(userEmail); // Cập nhật lại sidebar sau khi chạy

            } catch (error) {
                console.error("Lỗi kết nối API:", error);
                inferenceContent.innerHTML = `<div class="alert alert-danger shadow-sm">Lỗi kết nối máy chủ!</div>`;
            } finally {
                btnRun.disabled = false;
                btnRun.innerHTML = 'CHẠY SUY LUẬN';
            }
        });
    }
});

/**
 * 1. Hàm load lịch sử vào bảng trong Modal
 */
async function loadHistoryToModal() {
    const tableBody = document.getElementById('modal-history-table');
    const historyCount = document.getElementById('modal-history-count');
    const email = sessionStorage.getItem('userEmail');

    if (!tableBody || !email) return;

    try {
        const response = await fetch(`${API_BASE_URL}/get-user-history/${encodeURIComponent(email)}`);
        const result = await response.json();

        if (result.status === "success") {
            tableBody.innerHTML = ''; // Xóa trạng thái loading
            historyCount.innerText = result.count;

            if (result.data.length === 0) {
                tableBody.innerHTML = '<tr><td colspan="3" class="text-center py-4 text-muted">Chưa có lịch sử nào.</td></tr>';
                return;
            }

            result.data.forEach(item => {
                const tr = document.createElement('tr');
                tr.innerHTML = `
                    <td class="ps-3">
                        <div class="text-truncate fw-medium" style="max-width: 350px;" title="${item.problem_text}">
                            ${item.problem_text}
                        </div>
                    </td>
                    <td class="text-muted small">${item.timestamp || 'Vừa xong'}</td>
                    <td class="text-center">
                        <button class="btn btn-link text-success p-0 border-0 shadow-none" 
                                onclick="handleDeleteHistoryInModal(event, '${item.id}')">
                            <i class="fas fa-times"></i>
                        </button>
                    </td>
                `;
                tableBody.appendChild(tr);
            });
        }
    } catch (error) {
        console.error("Lỗi load bảng modal:", error);
        tableBody.innerHTML = '<tr><td colspan="3" class="text-center text-danger">Lỗi tải dữ liệu</td></tr>';
    }
}

/**
 * 2. Xử lý đổi mật khẩu
 */
document.getElementById('btn-save-password')?.addEventListener('click', async () => {
    const oldPass = document.getElementById('old-password').value;
    const newPass = document.getElementById('new-password').value;
    const confirmPass = document.getElementById('confirm-password').value;
    const email = sessionStorage.getItem('userEmail');

    if (!oldPass || !newPass || !confirmPass) {
        alert("Vui lòng nhập đầy đủ các trường mật khẩu!");
        return;
    }

    if (newPass !== confirmPass) {
        alert("Mật khẩu mới và xác nhận không khớp!");
        return;
    }

    try {
        const response = await fetch(`${API_BASE_URL}/change-password`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                email: email,
                old_password: oldPass,
                new_password: newPass
            })
        });

        const result = await response.json();
        if (response.ok) {
            alert("Đổi mật khẩu thành công!");
            document.getElementById('form-change-password').reset();
        } else {
            alert(result.detail || "Lỗi đổi mật khẩu");
        }
    } catch (error) {
        alert("Không thể kết nối máy chủ");
    }
});

/**
 * 3. Hàm xóa lịch sử từ trong Modal
 */
window.handleDeleteHistoryInModal = async function(event, id) {
    event.stopPropagation();
    if (!confirm("Bạn có chắc chắn muốn xóa mục này?")) return;

    try {
        const response = await fetch(`${API_BASE_URL}/delete-history/${id}`, { method: 'DELETE' });
        if (response.ok) {
            // Sau khi xóa, load lại cả bảng trong modal và sidebar bên ngoài
            loadHistoryToModal();
            if (typeof loadUserHistory === 'function') {
                loadUserHistory(sessionStorage.getItem('userEmail'));
            }
        }
    } catch (error) {
        console.error("Lỗi xóa:", error);
    }
};

/**
 * 4. Kích hoạt load dữ liệu khi Modal mở
 */
const settingsModal = document.getElementById('dashboard-settings');
if (settingsModal) {
    settingsModal.addEventListener('shown.bs.modal', () => {
        loadHistoryToModal();
    });
}