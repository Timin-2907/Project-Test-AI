document.addEventListener('DOMContentLoaded', function() {
    const loginBtn = document.getElementById('login-submit');
    const emailInput = document.getElementById('login-email');
    const passwordInput = document.getElementById('login-password');

    if (loginBtn) {
        loginBtn.addEventListener('click', handleLogin);
    }

    const handleEnterKey = (event) => {
        if (event.key === 'Enter') {
            event.preventDefault();

            if (!emailInput.value.trim()) {
                emailInput.focus();
            } else if (!passwordInput.value.trim()) {
                passwordInput.focus();
            } else {
                handleLogin();
            }
        }
    };

    emailInput.addEventListener('keydown', handleEnterKey);
    passwordInput.addEventListener('keydown', handleEnterKey);

});

async function handleLogin() {
    const emailInput = document.getElementById('login-email');
    const passwordInput = document.getElementById('login-password');
    
    const emailValue = emailInput.value.trim();
    const passwordValue = passwordInput.value.trim();

    if (!emailValue) {
        alert("Vui lòng nhập email!");
        emailInput.focus();
        return;
    }
    if (!passwordValue) {
        alert("Vui lòng nhập mật khẩu!");
        passwordInput.focus();
        return;
    }

    try {
        const response = await fetch('http://localhost:8000/login', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ email: emailValue, password: passwordValue })
        });

        const result = await response.json();
        if (response.ok) {
            sessionStorage.setItem('userEmail', result.user.email);
            alert("Đăng nhập thành công!");
            if (result.user.role == "Người dùng") {
                window.location.href = 'dashboard/index.html';
            } else if (result.user.role == "Quản trị viên") {
                window.location.href = 'admin/index.html';
            }
        } else {
            alert("Lỗi: " + (result.detail || "Sai thông tin đăng nhập"));
        }
    } catch (error) {
        console.error("Lỗi kết nối:", error);
        alert("Không thể kết nối tới server backend!");
    }
}