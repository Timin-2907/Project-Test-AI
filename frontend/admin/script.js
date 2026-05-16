const ADMIN_API_URL = "http://localhost:8000/admin";
let currentEditEmail = ""; // Lưu email đang được chọn để sửa tên

// 1. Tải danh sách người dùng khi trang load
async function fetchUsers() {
    const tableBody = document.getElementById('user-table-body');
    try {
        const response = await fetch(`${ADMIN_API_URL}/users`);
        const users = await response.json();

        tableBody.innerHTML = '';
        users.forEach(user => {
            const roleBadge = user.role === 'Quản trị viên' ? 'bg-success-subtle text-success' : 'bg-secondary-subtle text-dark';
            tableBody.innerHTML += `
                <tr>
                    <td class="ps-4 fw-bold">${user.name}</td>
                    <td class="text-muted">${user.email}</td>
                    <td><span class="badge ${roleBadge} px-3 border">${user.role}</span></td>
                    <td class="text-center">
                        <div class="btn-group shadow-sm">
                            <button class="btn btn-white btn-sm border text-primary" onclick="openEditModal('${user.email}', '${user.name}')"><i class="fas fa-user-edit"></i></button>
                            <button class="btn btn-white btn-sm border text-warning" onclick="resetPassword('${user.email}')"><i class="fas fa-key"></i></button>
                            <button class="btn btn-white btn-sm border text-danger" onclick="deleteUser('${user.email}')"><i class="fas fa-trash-alt"></i></button>
                        </div>
                    </td>
                </tr>`;
        });
    } catch (error) { console.error("Lỗi tải danh sách:", error); }
}

// 2. Thêm người dùng mới
document.getElementById('admin-add-user-form').addEventListener('submit', async (e) => {
    e.preventDefault();
    const name = document.getElementById('add-name').value;
    const email = document.getElementById('add-email').value;
    const role = document.querySelector('input[name="roleOptions"]:checked').value;

    try {
        const response = await fetch(`${ADMIN_API_URL}/add-user`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ name, email, role })
        });
        if (response.ok) {
            alert("Thành công!");
            e.target.reset();
            fetchUsers();
        } else {
            const err = await response.json();
            alert(err.detail);
        }
    } catch (e) { alert("Lỗi kết nối!"); }
});

// 3. Reset mật khẩu về 123456
async function resetPassword(email) {
    if (!confirm(`Reset mật khẩu của ${email} về 123456?`)) return;
    const response = await fetch(`${ADMIN_API_URL}/reset-password/${encodeURIComponent(email)}`, { method: 'POST' });
    if (response.ok) alert("Đã reset mật khẩu!");
}

// 4. Xóa người dùng
async function deleteUser(email) {
    if (!confirm(`Xóa vĩnh viễn tài khoản ${email}?`)) return;
    const response = await fetch(`${ADMIN_API_URL}/delete-user/${encodeURIComponent(email)}`, { method: 'DELETE' });
    if (response.ok) fetchUsers();
}

// 5. Cập nhật tên
function openEditModal(email, name) {
    currentEditEmail = email;
    document.getElementById('edit-new-name').value = name;
    new bootstrap.Modal(document.getElementById('modalEditName')).show();
}

async function confirmEditName() {
    const newName = document.getElementById('edit-new-name').value;
    const response = await fetch(`${ADMIN_API_URL}/update-name`, {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ email: currentEditEmail, new_name: newName })
    });
    if (response.ok) {
        bootstrap.Modal.getInstance(document.getElementById('modalEditName')).hide();
        fetchUsers();
    }
}

// Khởi chạy khi vào trang
document.addEventListener('DOMContentLoaded', fetchUsers);

/**
 * Chức năng tìm kiếm người dùng trong bảng
 */
document.getElementById('admin-search-user')?.addEventListener('input', function (e) {
    const keyword = e.target.value.toLowerCase().trim(); // Lấy từ khóa và chuyển về chữ thường
    const tableRows = document.querySelectorAll('#user-table-body tr');

    tableRows.forEach(row => {
        // Lấy nội dung của cột Tên (cột 1) và cột Email (cột 2)
        const name = row.cells[0].innerText.toLowerCase();
        const email = row.cells[1].innerText.toLowerCase();

        // Nếu từ khóa xuất hiện trong tên HOẶC email thì hiện hàng, ngược lại ẩn
        if (name.includes(keyword) || email.includes(keyword)) {
            row.style.display = ""; // Hiển thị lại
        } else {
            row.style.display = "none"; // Ẩn đi
        }
    });
});

async function handleLogout() {
    sessionStorage.removeItem('userEmail');
    sessionStorage.removeItem('userName');
    sessionStorage.removeItem('userRole');
    window.location.replace('../index.html');
}

document.addEventListener('DOMContentLoaded', () => {
    const userEmail = sessionStorage.getItem('userEmail');
    if (!userEmail) {
        window.location.replace('../index.html');
        return; 
    }
});
