const API_BASE = (window.location.hostname === "localhost")
    ? "http://localhost:8000"
    : "http://127.0.0.1:8000";

// --- Global State ---
let currentUserRole = null;
let currentUserEmail = null;
let currentUserId = null;

// --- DOM Elements ---
const appSidebar = document.getElementById("appSidebar");
const appTopbar = document.getElementById("appTopbar");
const topbarBreadcrumb = document.getElementById("topbarBreadcrumb");
const sidebarHeading = document.getElementById("sidebarHeading");
const sidebarFooterRole = document.getElementById("sidebarFooterRole");
const sidebarLogout = document.getElementById("sidebarLogout");
const sidebarLogin = document.getElementById("sidebarLogin");

const profileButton = document.getElementById("profileButton");
const profileMenu = document.getElementById("profileMenu");
const profileUserText = document.getElementById("profileUserText");
const profileLogin = document.getElementById("profileLogin");
const profileLogout = document.getElementById("profileLogout");

const landingLayout = document.querySelector(".landing-layout");
const workspaceSection = document.getElementById("workspaceSection");
const adminSection = document.getElementById("adminSection");

const loginForm = document.getElementById("loginForm");
const emailInput = document.getElementById("email");
const passwordInput = document.getElementById("password");
const loginButton = document.getElementById("loginButton");
const formMessage = document.getElementById("formMessage");
const togglePassword = document.getElementById("togglePassword");
const forgotPassword = document.getElementById("forgotPassword");

const otpForm = document.getElementById("otpForm");
const otpInput = document.getElementById("otp");
const verifyOtpButton = document.getElementById("verifyOtpButton");

// Forgot Password Flow Elements
const forgotPasswordForm = document.getElementById("forgotPasswordForm");
const forgotEmail = document.getElementById("forgotEmail");
const sendResetOtpBtn = document.getElementById("sendResetOtpBtn");
const forgotMessage = document.getElementById("forgotMessage");
const backToLoginFromForgot = document.getElementById("backToLoginFromForgot");

const forgotOtpForm = document.getElementById("forgotOtpForm");
const forgotOtp = document.getElementById("forgotOtp");
const verifyResetOtpBtn = document.getElementById("verifyResetOtpBtn");
const forgotOtpMessage = document.getElementById("forgotOtpMessage");
const resendResetOtpBtn = document.getElementById("resendResetOtpBtn");
const backToForgotEmail = document.getElementById("backToForgotEmail");

const resetPasswordForm = document.getElementById("resetPasswordForm");
const newPassword = document.getElementById("newPassword");
const confirmNewPassword = document.getElementById("confirmNewPassword");
const toggleNewPassword = document.getElementById("toggleNewPassword");
const toggleConfirmPassword = document.getElementById("toggleConfirmPassword");
const resetPasswordSubmitBtn = document.getElementById("resetPasswordSubmitBtn");
const resetPasswordMessage = document.getElementById("resetPasswordMessage");
const backToLoginFromReset = document.getElementById("backToLoginFromReset");

let currentResetEmail = "";
let currentResetToken = "";

// Admin Pages
const databasesPage = document.getElementById("databasesPage");
const createUsersPage = document.getElementById("createUsersPage");
const grantAccessPage = document.getElementById("grantAccessPage");

// Create User Form
const createUserForm = document.getElementById("createUserForm");
const newUserEmail = document.getElementById("newUserEmail");
const newUserPassword = document.getElementById("newUserPassword");
const newUserRole = document.getElementById("newUserRole");
const createUserMessage = document.getElementById("createUserMessage");

// Grant Access Form
const grantAccessForm = document.getElementById("grantAccessForm");
const grantUserEmail = document.getElementById("grantUserEmail");
const grantPdfSelect = document.getElementById("grantPdfSelect");
const grantAccessMessage = document.getElementById("grantAccessMessage");
const grantAccessBtn = document.getElementById("grantAccessBtn");

// Upload & Ask
const uploadForm = document.getElementById("uploadForm");
const pdfFiles = document.getElementById("pdfFiles");
const uploadButton = document.getElementById("uploadButton");
const uploadMessage = document.getElementById("uploadMessage");
const uploadResults = document.getElementById("uploadResults");

const askForm = document.getElementById("askForm");
const pdfSelector = document.getElementById("pdfSelector");
const databaseSelector = document.getElementById("databaseSelector");
const questionInput = document.getElementById("questionInput");
const askButton = document.getElementById("askButton");
const askMessage = document.getElementById("askMessage");
const answerBox = document.getElementById("answerBox");
const answerText = document.getElementById("answerText");
const sqlDetails = document.getElementById("sqlDetails");
const sqlText = document.getElementById("sqlText");
const conversationArea = document.getElementById("conversationArea");
const qaEmptyState = document.getElementById("qaEmptyState");
const chatThread = document.getElementById("chatThread");

const databaseForm = document.getElementById("databaseForm");


// =========================================================
// 1. View & UI State Management
// =========================================================

function showUnauthenticatedView() {
    currentUserRole = null;
    currentUserEmail = null;
    currentUserId = null;

    // Completely hide sidebar & topbar on login page
    if (appSidebar) appSidebar.style.display = "none";
    if (appTopbar) appTopbar.style.display = "none";
    if (workspaceSection) workspaceSection.style.display = "none";
    if (adminSection) adminSection.style.display = "none";

    // Show landing login page
    if (landingLayout) landingLayout.style.display = "grid";
    if (loginForm) loginForm.style.display = "block";
    if (otpForm) otpForm.style.display = "none";
    if (forgotPasswordForm) forgotPasswordForm.style.display = "none";
    if (forgotOtpForm) forgotOtpForm.style.display = "none";
    if (resetPasswordForm) resetPasswordForm.style.display = "none";
    currentResetEmail = "";
    currentResetToken = "";

    // Profile menu state
    if (profileUserText) profileUserText.textContent = "Not signed in";
    if (profileLogin) profileLogin.style.display = "block";
    if (profileLogout) profileLogout.style.display = "none";
    if (profileMenu) profileMenu.hidden = true;
}

function showUserWorkspace() {
    if (landingLayout) landingLayout.style.display = "none";
    if (adminSection) adminSection.style.display = "none";
    if (workspaceSection) workspaceSection.style.display = "block";

    if (topbarBreadcrumb) {
        topbarBreadcrumb.innerHTML = `DocuMind <span>/</span> Workspace`;
    }

    // Update active nav button
    document.querySelectorAll(".nav-item").forEach(item => {
        item.classList.toggle("active", item.dataset.page === "workspace");
    });
}

function showAdminPage(pageName) {
    if (landingLayout) landingLayout.style.display = "none";
    if (workspaceSection) workspaceSection.style.display = "none";
    if (adminSection) adminSection.style.display = "block";

    // Hide all admin sub-pages first
    document.querySelectorAll(".admin-page").forEach(page => {
        page.style.display = "none";
    });

    if (pageName === "databases" && databasesPage) {
        databasesPage.style.display = "block";
        if (topbarBreadcrumb) topbarBreadcrumb.innerHTML = `DocuMind <span>/</span> Databases`;
    } else if (pageName === "grant-access" && grantAccessPage) {
        grantAccessPage.style.display = "block";
        if (topbarBreadcrumb) topbarBreadcrumb.innerHTML = `DocuMind <span>/</span> Grant Access`;
        loadAdminDocumentsForGrant();
    } else if (createUsersPage) {
        // Default admin page: create-users
        createUsersPage.style.display = "block";
        if (topbarBreadcrumb) topbarBreadcrumb.innerHTML = `DocuMind <span>/</span> Create Users`;
    }

    // Update active nav button
    document.querySelectorAll(".nav-item").forEach(item => {
        item.classList.toggle("active", item.dataset.page === pageName);
    });
}


// =========================================================
// 2. Session Check & Role-Based Routing
// =========================================================

async function checkLoginSession() {
    try {
        const response = await fetch(`${API_BASE}/auth/me`, {
            method: "GET",
            credentials: "include"
        });

        if (!response.ok) {
            showUnauthenticatedView();
            return;
        }

        const result = await response.json();
        currentUserRole = result.role || null;
        currentUserEmail = result.email || null;
        currentUserId = result.uid || null;

        // Show sidebar and topbar
        if (appSidebar) appSidebar.style.display = "flex";
        if (appTopbar) appTopbar.style.display = "flex";
        if (landingLayout) landingLayout.style.display = "none";

        // Update topbar profile info
        if (profileUserText) {
            profileUserText.textContent = currentUserEmail
                ? `${currentUserEmail} (${currentUserRole})`
                : `Signed in as ${currentUserRole}`;
        }
        if (profileLogin) profileLogin.style.display = "none";
        if (profileLogout) profileLogout.style.display = "block";

        if (currentUserRole === "admin") {
            // ADMIN DASHBOARD
            if (sidebarHeading) sidebarHeading.textContent = "ADMINISTRATION";
            if (sidebarFooterRole) sidebarFooterRole.textContent = "Admin Console";

            // Show admin nav items
            document.querySelectorAll(".admin-only").forEach(el => {
                el.style.display = "flex";
            });

            // Redirect admin to Admin Dashboard
            showAdminPage("create-users");
            loadAdminDocumentsForGrant();
            loadAccessibleDatabases();
            loadAccessiblePDFs();

        } else {
            // NORMAL USER DASHBOARD
            if (sidebarHeading) sidebarHeading.textContent = "WORKSPACE";
            if (sidebarFooterRole) sidebarFooterRole.textContent = `${currentUserRole}`;

            // Strictly hide admin-only nav items for normal users
            document.querySelectorAll(".admin-only").forEach(el => {
                el.style.display = "none";
            });

            // Redirect normal user to User Dashboard (Workspace)
            showUserWorkspace();
            loadAccessibleDatabases();
            loadAccessiblePDFs();
        }

    } catch (error) {
        console.error("Session check failed:", error);
        showUnauthenticatedView();
    }
}


// =========================================================
// 3. Logout Functionality
// =========================================================

async function handleLogout() {
    try {
        await fetch(`${API_BASE}/auth/logout`, {
            method: "POST",
            credentials: "include"
        });
    } catch (err) {
        console.warn("Logout request completed with warning:", err);
    } finally {
        showUnauthenticatedView();
        if (formMessage) {
            formMessage.style.color = "#169c6b";
            formMessage.textContent = "You have been logged out successfully.";
        }
        // Prevent navigating back to protected pages
        window.history.replaceState({}, document.title, window.location.pathname);
    }
}

if (sidebarLogout) {
    sidebarLogout.addEventListener("click", handleLogout);
}
if (sidebarLogin) {
    sidebarLogin.addEventListener("click", handleLogout);
}
if (profileLogout) {
    profileLogout.addEventListener("click", handleLogout);
}


// =========================================================
// 4. Sidebar Navigation
// =========================================================

document.querySelectorAll(".nav-item").forEach(button => {
    button.addEventListener("click", (e) => {
        if (button.id === "sidebarLogout" || button.id === "sidebarLogin") return;

        if (!currentUserRole) {
            if (formMessage) formMessage.textContent = "Please sign in first.";
            return;
        }

        const page = button.dataset.page;

        // Security check on client side
        if (["grant-access", "create-users"].includes(page) && currentUserRole !== "admin") {
            return;
        }

        if (page === "workspace") {
            showUserWorkspace();
            loadAccessiblePDFs();
            loadAccessibleDatabases();
        } else if (page === "databases") {
            if (currentUserRole === "admin") {
                showAdminPage("databases");
            } else {
                showUserWorkspace();
                if (databaseSelector) databaseSelector.focus();
            }
        } else if (page === "grant-access") {
            showAdminPage("grant-access");
        } else if (page === "create-users") {
            showAdminPage("create-users");
        }
    });
});


// =========================================================
// 5. Authentication (Login & OTP Verification)
// =========================================================

if (togglePassword && passwordInput) {
    togglePassword.addEventListener("click", () => {
        const isHidden = passwordInput.type === "password";
        passwordInput.type = isHidden ? "text" : "password";
        togglePassword.textContent = isHidden ? "Hide" : "Show";
        togglePassword.setAttribute("aria-label", isHidden ? "Hide password" : "Show password");
    });
}

if (profileButton && profileMenu) {
    profileButton.addEventListener("click", () => {
        profileMenu.hidden = !profileMenu.hidden;
        profileButton.setAttribute("aria-expanded", String(!profileMenu.hidden));
    });
}

if (profileLogin) {
    profileLogin.addEventListener("click", () => {
        if (profileMenu) profileMenu.hidden = true;
        if (emailInput) emailInput.focus();
    });
}

if (loginForm) {
    loginForm.addEventListener("submit", async (event) => {
        event.preventDefault();
        if (formMessage) formMessage.textContent = "";
        loginButton.disabled = true;
        loginButton.querySelector("span").textContent = "Signing in...";

        try {
            const response = await fetch(`${API_BASE}/auth/login`, {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                credentials: "include",
                body: JSON.stringify({
                    email: emailInput.value.trim(),
                    password: passwordInput.value
                })
            });

            const result = await response.json();
            if (!response.ok) {
                throw new Error(result.detail || "Login failed. Please check your credentials.");
            }

            if (!result.otp_required) {
                throw new Error("The server did not request OTP verification.");
            }

            if (formMessage) {
                formMessage.style.color = "#169c6b";
                formMessage.textContent = result.message || "OTP sent to your registered email.";
            }

            loginForm.style.display = "none";
            otpForm.style.display = "block";
            if (otpInput) otpInput.focus();

        } catch (error) {
            if (formMessage) {
                formMessage.style.color = "#d43e51";
                formMessage.textContent = error.message || "Unable to connect to the server.";
            }
        } finally {
            loginButton.disabled = false;
            loginButton.querySelector("span").textContent = "Sign in to your account";
        }
    });
}

if (otpForm) {
    otpForm.addEventListener("submit", async (event) => {
        event.preventDefault();
        const otp = otpInput.value.trim();

        if (!/^\d{6}$/.test(otp)) {
            if (formMessage) {
                formMessage.style.color = "#d43e51";
                formMessage.textContent = "Please enter a valid 6-digit OTP.";
            }
            return;
        }

        verifyOtpButton.disabled = true;
        verifyOtpButton.querySelector("span").textContent = "Verifying...";
        if (formMessage) formMessage.textContent = "";

        try {
            const response = await fetch(`${API_BASE}/auth/verify-otp`, {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                credentials: "include",
                body: JSON.stringify({
                    email: emailInput.value.trim(),
                    otp: otp
                })
            });

            const result = await response.json();
            if (!response.ok) {
                throw new Error(result.detail || "OTP verification failed.");
            }

            if (formMessage) {
                formMessage.style.color = "#169c6b";
                formMessage.textContent = "Email verified. You are now logged in successfully.";
            }

            otpForm.style.display = "none";
            await checkLoginSession();

        } catch (error) {
            if (formMessage) {
                formMessage.style.color = "#d43e51";
                formMessage.textContent = error.message || "Unable to verify OTP.";
            }
        } finally {
            verifyOtpButton.disabled = false;
            verifyOtpButton.querySelector("span").textContent = "Verify OTP";
        }
    });
}

// =========================================================
// 5b. Forgot Password & OTP Password Reset (Normal User Only)
// =========================================================

function showLoginStep() {
    if (forgotPasswordForm) forgotPasswordForm.style.display = "none";
    if (forgotOtpForm) forgotOtpForm.style.display = "none";
    if (resetPasswordForm) resetPasswordForm.style.display = "none";
    if (otpForm) otpForm.style.display = "none";
    if (loginForm) loginForm.style.display = "block";
    if (formMessage) formMessage.textContent = "";
}

function showForgotEmailStep() {
    if (loginForm) loginForm.style.display = "none";
    if (otpForm) otpForm.style.display = "none";
    if (forgotOtpForm) forgotOtpForm.style.display = "none";
    if (resetPasswordForm) resetPasswordForm.style.display = "none";
    if (forgotPasswordForm) forgotPasswordForm.style.display = "block";
    if (forgotMessage) {
        forgotMessage.textContent = "";
        forgotMessage.style.color = "#d43e51";
    }
    if (forgotEmail) {
        if (!forgotEmail.value && emailInput && emailInput.value) {
            forgotEmail.value = emailInput.value.trim();
        }
        forgotEmail.focus();
    }
}

function showForgotOtpStep() {
    if (loginForm) loginForm.style.display = "none";
    if (otpForm) otpForm.style.display = "none";
    if (forgotPasswordForm) forgotPasswordForm.style.display = "none";
    if (resetPasswordForm) resetPasswordForm.style.display = "none";
    if (forgotOtpForm) forgotOtpForm.style.display = "block";
    if (forgotOtp) {
        forgotOtp.value = "";
        forgotOtp.focus();
    }
}

function showResetPasswordStep() {
    if (loginForm) loginForm.style.display = "none";
    if (otpForm) otpForm.style.display = "none";
    if (forgotPasswordForm) forgotPasswordForm.style.display = "none";
    if (forgotOtpForm) forgotOtpForm.style.display = "none";
    if (resetPasswordForm) resetPasswordForm.style.display = "block";
    if (newPassword) {
        newPassword.value = "";
        newPassword.focus();
    }
    if (confirmNewPassword) confirmNewPassword.value = "";
}

if (forgotPassword) {
    forgotPassword.addEventListener("click", () => {
        showForgotEmailStep();
    });
}

if (backToLoginFromForgot) {
    backToLoginFromForgot.addEventListener("click", () => {
        showLoginStep();
    });
}

if (backToLoginFromReset) {
    backToLoginFromReset.addEventListener("click", () => {
        showLoginStep();
    });
}

if (backToForgotEmail) {
    backToForgotEmail.addEventListener("click", () => {
        showForgotEmailStep();
    });
}

if (toggleNewPassword && newPassword) {
    toggleNewPassword.addEventListener("click", () => {
        const isHidden = newPassword.type === "password";
        newPassword.type = isHidden ? "text" : "password";
        toggleNewPassword.textContent = isHidden ? "Hide" : "Show";
        toggleNewPassword.setAttribute("aria-label", isHidden ? "Hide password" : "Show password");
    });
}

if (toggleConfirmPassword && confirmNewPassword) {
    toggleConfirmPassword.addEventListener("click", () => {
        const isHidden = confirmNewPassword.type === "password";
        confirmNewPassword.type = isHidden ? "text" : "password";
        toggleConfirmPassword.textContent = isHidden ? "Hide" : "Show";
        toggleConfirmPassword.setAttribute("aria-label", isHidden ? "Hide password" : "Show password");
    });
}

// 1. Submit email to request OTP
if (forgotPasswordForm) {
    forgotPasswordForm.addEventListener("submit", async (event) => {
        event.preventDefault();

        const email = forgotEmail.value.trim().toLowerCase();
        if (!email || !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) {
            if (forgotMessage) {
                forgotMessage.style.color = "#d43e51";
                forgotMessage.textContent = "Please enter a valid registered email address.";
            }
            return;
        }

        if (sendResetOtpBtn) sendResetOtpBtn.disabled = true;
        if (forgotMessage) {
            forgotMessage.style.color = "#3568e8";
            forgotMessage.textContent = "Generating and sending reset OTP...";
        }

        try {
            const response = await fetch(`${API_BASE}/auth/forgot-password/request-otp`, {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ email: email })
            });

            const result = await response.json();

            if (!response.ok) {
                throw new Error(result.detail || "Unable to send password reset OTP.");
            }

            currentResetEmail = email;
            showForgotOtpStep();
            if (forgotOtpMessage) {
                forgotOtpMessage.style.color = "#169c6b";
                forgotOtpMessage.textContent = result.message || "OTP has been sent to your registered email address.";
            }

        } catch (error) {
            console.error("Forgot password request error:", error);
            if (forgotMessage) {
                forgotMessage.style.color = "#d43e51";
                forgotMessage.textContent = error.message || "Failed to process request.";
            }
        } finally {
            if (sendResetOtpBtn) sendResetOtpBtn.disabled = false;
        }
    });
}

// 2. Resend OTP button
if (resendResetOtpBtn) {
    resendResetOtpBtn.addEventListener("click", async () => {
        if (!currentResetEmail) {
            showForgotEmailStep();
            return;
        }

        resendResetOtpBtn.disabled = true;
        if (forgotOtpMessage) {
            forgotOtpMessage.style.color = "#3568e8";
            forgotOtpMessage.textContent = "Resending OTP...";
        }

        try {
            const response = await fetch(`${API_BASE}/auth/forgot-password/request-otp`, {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ email: currentResetEmail })
            });

            const result = await response.json();

            if (!response.ok) {
                throw new Error(result.detail || "Unable to resend OTP.");
            }

            if (forgotOtpMessage) {
                forgotOtpMessage.style.color = "#169c6b";
                forgotOtpMessage.textContent = result.message || "A new OTP has been sent to your email.";
            }

        } catch (error) {
            console.error("Resend OTP error:", error);
            if (forgotOtpMessage) {
                forgotOtpMessage.style.color = "#d43e51";
                forgotOtpMessage.textContent = error.message || "Failed to resend OTP.";
            }
        } finally {
            resendResetOtpBtn.disabled = false;
        }
    });
}

// 3. Verify OTP
if (forgotOtpForm) {
    forgotOtpForm.addEventListener("submit", async (event) => {
        event.preventDefault();

        const otp = forgotOtp.value.trim();
        if (!/^\d{6}$/.test(otp)) {
            if (forgotOtpMessage) {
                forgotOtpMessage.style.color = "#d43e51";
                forgotOtpMessage.textContent = "Please enter a valid 6-digit OTP.";
            }
            return;
        }

        if (verifyResetOtpBtn) verifyResetOtpBtn.disabled = true;
        if (forgotOtpMessage) {
            forgotOtpMessage.style.color = "#3568e8";
            forgotOtpMessage.textContent = "Verifying OTP...";
        }

        try {
            const response = await fetch(`${API_BASE}/auth/forgot-password/verify-otp`, {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({
                    email: currentResetEmail,
                    otp: otp
                })
            });

            const result = await response.json();

            if (!response.ok) {
                throw new Error(result.detail || "Invalid or expired OTP.");
            }

            currentResetToken = result.reset_token;
            showResetPasswordStep();
            if (resetPasswordMessage) {
                resetPasswordMessage.style.color = "#169c6b";
                resetPasswordMessage.textContent = "Code verified. Please set your new password.";
            }

        } catch (error) {
            console.error("Verify reset OTP error:", error);
            if (forgotOtpMessage) {
                forgotOtpMessage.style.color = "#d43e51";
                forgotOtpMessage.textContent = error.message || "Failed to verify OTP.";
            }
        } finally {
            if (verifyResetOtpBtn) verifyResetOtpBtn.disabled = false;
        }
    });
}

// 4. Reset Password
if (resetPasswordForm) {
    resetPasswordForm.addEventListener("submit", async (event) => {
        event.preventDefault();

        const pass = newPassword.value;
        const confirmPass = confirmNewPassword.value;

        if (pass.length < 6) {
            if (resetPasswordMessage) {
                resetPasswordMessage.style.color = "#d43e51";
                resetPasswordMessage.textContent = "Password must be at least 6 characters long.";
            }
            return;
        }

        if (pass !== confirmPass) {
            if (resetPasswordMessage) {
                resetPasswordMessage.style.color = "#d43e51";
                resetPasswordMessage.textContent = "New password and confirmation do not match.";
            }
            return;
        }

        if (resetPasswordSubmitBtn) resetPasswordSubmitBtn.disabled = true;
        if (resetPasswordMessage) {
            resetPasswordMessage.style.color = "#3568e8";
            resetPasswordMessage.textContent = "Updating password...";
        }

        try {
            const response = await fetch(`${API_BASE}/auth/forgot-password/reset-password`, {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({
                    email: currentResetEmail,
                    reset_token: currentResetToken,
                    new_password: pass,
                    confirm_password: confirmPass
                })
            });

            const result = await response.json();

            if (!response.ok) {
                throw new Error(result.detail || "Unable to reset password.");
            }

            const savedEmail = currentResetEmail;
            currentResetEmail = "";
            currentResetToken = "";

            showLoginStep();
            if (formMessage) {
                formMessage.style.color = "#169c6b";
                formMessage.textContent = result.message || "Password updated successfully! Please sign in.";
            }
            if (emailInput) emailInput.value = savedEmail;
            if (passwordInput) {
                passwordInput.value = "";
                passwordInput.focus();
            }

        } catch (error) {
            console.error("Reset password error:", error);
            if (resetPasswordMessage) {
                resetPasswordMessage.style.color = "#d43e51";
                resetPasswordMessage.textContent = error.message || "Failed to reset password.";
            }
        } finally {
            if (resetPasswordSubmitBtn) resetPasswordSubmitBtn.disabled = false;
        }
    });
}


// =========================================================
// 6. Admin: Create New User
// =========================================================

if (createUserForm) {
    createUserForm.addEventListener("submit", async (event) => {
        event.preventDefault();

        const email = newUserEmail.value.trim();
        const password = newUserPassword.value;
        const role = newUserRole.value;
        const submitBtn = createUserForm.querySelector("button[type='submit']");

        if (!email || !password || !role) {
            createUserMessage.style.color = "#d43e51";
            createUserMessage.textContent = "All fields are required.";
            return;
        }

        if (password.length < 6) {
            createUserMessage.style.color = "#d43e51";
            createUserMessage.textContent = "Password must be at least 6 characters long.";
            return;
        }

        submitBtn.disabled = true;
        createUserMessage.style.color = "#3568e8";
        createUserMessage.textContent = "Creating new user account...";

        try {
            const response = await fetch(`${API_BASE}/admin/create-user`, {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                credentials: "include",
                body: JSON.stringify({
                    email: email,
                    password: password,
                    role: role
                })
            });

            const result = await response.json();

            if (!response.ok) {
                throw new Error(result.detail || "Failed to create user.");
            }

            createUserMessage.style.color = "#169c6b";
            createUserMessage.textContent = `User ${result.email} (${result.role}) created successfully!`;
            createUserForm.reset();

        } catch (error) {
            console.error("Create user error:", error);
            createUserMessage.style.color = "#d43e51";
            createUserMessage.textContent = error.message || "Failed to create user.";
        } finally {
            submitBtn.disabled = false;
        }
    });
}


// =========================================================
// 7. Admin: Grant Access to Documents
// =========================================================

async function loadAdminDocumentsForGrant() {
    if (!grantPdfSelect) return;

    try {
        const response = await fetch(`${API_BASE}/admin/documents`, {
            method: "GET",
            credentials: "include"
        });

        if (!response.ok) return;

        const result = await response.json();
        grantPdfSelect.innerHTML = '<option value="">Select a document</option>';

        if (Array.isArray(result.documents) && result.documents.length > 0) {
            result.documents.forEach(doc => {
                const opt = document.createElement("option");
                opt.value = doc.pdf_id;
                opt.textContent = `${doc.filename} (ID: ${doc.pdf_id} — Uploaded by: ${doc.uploader_email})`;
                grantPdfSelect.appendChild(opt);
            });
        } else {
            grantPdfSelect.innerHTML = '<option value="">No documents uploaded yet</option>';
        }

    } catch (err) {
        console.error("Error loading admin documents for grant:", err);
    }
}

if (grantAccessForm) {
    grantAccessForm.addEventListener("submit", async (event) => {
        event.preventDefault();

        const email = grantUserEmail.value.trim();
        const pdfId = parseInt(grantPdfSelect.value, 10);

        if (!email) {
            grantAccessMessage.style.color = "#d43e51";
            grantAccessMessage.textContent = "Please enter the user's registered email.";
            return;
        }

        if (!pdfId) {
            grantAccessMessage.style.color = "#d43e51";
            grantAccessMessage.textContent = "Please select a PDF document.";
            return;
        }

        if (grantAccessBtn) grantAccessBtn.disabled = true;
        grantAccessMessage.style.color = "#3568e8";
        grantAccessMessage.textContent = "Granting document access...";

        try {
            const response = await fetch(`${API_BASE}/admin/grant-access`, {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                credentials: "include",
                body: JSON.stringify({
                    email: email,
                    pdf_id: pdfId
                })
            });

            const result = await response.json();

            if (!response.ok) {
                throw new Error(result.detail || "Failed to grant access.");
            }

            grantAccessMessage.style.color = "#169c6b";
            grantAccessMessage.textContent = result.message || "Document access granted successfully!";
            grantAccessForm.reset();

        } catch (error) {
            console.error("Grant access error:", error);
            grantAccessMessage.style.color = "#d43e51";
            grantAccessMessage.textContent = error.message || "Failed to grant access.";
        } finally {
            if (grantAccessBtn) grantAccessBtn.disabled = false;
        }
    });
}

async function loadAccessiblePDFs() {
    if (!pdfSelector) return;

    pdfSelector.innerHTML = '<option value="">All accessible PDFs</option>';

    try {
        const response = await fetch(`${API_BASE}/documents/accessible`, {
            method: "GET",
            credentials: "include"
        });

        if (!response.ok) return;

        const result = await response.json();

        if (Array.isArray(result.documents) && result.documents.length > 0) {
            result.documents.forEach(doc => {
                const opt = document.createElement("option");
                opt.value = doc.pdf_id;
                const badge = doc.access_type === "granted" ? " [Granted]" : "";
                opt.textContent = `${doc.filename}${badge}`;
                pdfSelector.appendChild(opt);
            });
        }
    } catch (err) {
        console.error("Error loading accessible PDFs:", err);
    }
}

async function loadAccessibleDatabases() {
    if (!databaseSelector) return;

    databaseSelector.innerHTML = '<option value="">Loading databases...</option>';

    try {
        const response = await fetch(`${API_BASE}/databases/accessible`, {
            method: "GET",
            credentials: "include"
        });

        const result = await response.json();

        if (!response.ok) {
            throw new Error(result.detail || "Unable to fetch databases");
        }

        databaseSelector.innerHTML = '<option value="">Select a database</option>';

        if (Array.isArray(result.databases) && result.databases.length > 0) {
            result.databases.forEach(database => {
                const option = document.createElement("option");
                option.value = database.database_id;
                option.textContent = database.db_name || database.database_name;
                databaseSelector.appendChild(option);
            });
        } else {
            databaseSelector.innerHTML = '<option value="">No databases available</option>';
        }

    } catch (error) {
        console.error("Database loading error:", error);
        databaseSelector.innerHTML = '<option value="">Unable to load databases</option>';
    }
}


if (uploadForm) {
    uploadForm.addEventListener("submit", async function (event) {
        event.preventDefault();

        const files = Array.from(pdfFiles.files);

        if (files.length === 0) {
            uploadMessage.textContent = "Please select at least one PDF.";
            return;
        }

        const invalidFiles = files.filter(
            file => !file.name.toLowerCase().endsWith(".pdf")
        );

        if (invalidFiles.length > 0) {
            uploadMessage.textContent = "Please select PDF files only.";
            return;
        }

        const formData = new FormData();
        files.forEach(file => {
            formData.append("files", file);
        });

        uploadButton.disabled = true;
        uploadMessage.textContent = "Uploading and processing PDFs...";
        uploadResults.replaceChildren();

        try {
            const response = await fetch(`${API_BASE}/upload`, {
                method: "POST",
                credentials: "include",
                body: formData
            });

            const result = await response.json();

            if (!response.ok) {
                throw new Error(result.detail || "Unable to upload the PDFs.");
            }

            uploadMessage.textContent = result.message || "Upload completed successfully.";

            if (Array.isArray(result.files)) {
                result.files.forEach(file => {
                    const item = document.createElement("p");
                    const filename = document.createElement("strong");
                    filename.textContent = file.filename || "PDF document";

                    const status = document.createElement("span");
                    status.textContent = file.status === "processed"
                        ? " — Uploaded and processed successfully"
                        : file.status === "processing_failed"
                            ? " — Uploaded, but processing failed"
                            : " — Uploaded";

                    item.append(filename, status);
                    uploadResults.appendChild(item);
                });
            }

            pdfFiles.value = "";
            await loadAccessiblePDFs();

        } catch (error) {
            uploadMessage.textContent = error.message;
        } finally {
            uploadButton.disabled = false;
        }
    });
}


function scrollToBottom() {
    if (conversationArea) {
        conversationArea.scrollTop = conversationArea.scrollHeight;
    }
}

function appendUserMessage(text) {
    if (!chatThread) return;
    if (qaEmptyState) qaEmptyState.style.display = "none";

    const bubble = document.createElement("div");
    bubble.className = "chat-bubble user-bubble";

    const header = document.createElement("div");
    header.className = "bubble-header";
    header.textContent = "You";

    const content = document.createElement("div");
    content.className = "bubble-text";
    content.textContent = text;

    bubble.append(header, content);
    chatThread.appendChild(bubble);
    scrollToBottom();
}

function appendAssistantMessage(text, sqlQuery = null) {
    if (!chatThread) return;
    if (qaEmptyState) qaEmptyState.style.display = "none";

    const bubble = document.createElement("div");
    bubble.className = "chat-bubble ai-bubble";

    const header = document.createElement("div");
    header.className = "bubble-header";
    header.textContent = "DocuMind Assistant";
    bubble.appendChild(header);

    const content = document.createElement("div");
    content.className = "bubble-text";
    content.textContent = text;
    bubble.appendChild(content);

    if (sqlQuery) {
        const details = document.createElement("details");
        details.className = "sql-expandable";

        const summary = document.createElement("summary");
        summary.textContent = "View Generated SQL Query";
        details.appendChild(summary);

        const pre = document.createElement("pre");
        pre.className = "bubble-sql";
        pre.textContent = sqlQuery;
        details.appendChild(pre);

        bubble.appendChild(details);
    }

    chatThread.appendChild(bubble);
    scrollToBottom();
}

if (questionInput && askForm) {
    questionInput.addEventListener("keydown", (e) => {
        if (e.key === "Enter" && !e.shiftKey) {
            e.preventDefault();
            askForm.dispatchEvent(new Event("submit", { cancelable: true }));
        }
    });
}

if (askForm) {
    askForm.addEventListener("submit", async (event) => {
        event.preventDefault();

        const question = questionInput.value.trim();

        if (!question) {
            askMessage.style.color = "#b91c1c";
            askMessage.textContent = "Please enter a question.";
            return;
        }

        const selectedDatabaseId = databaseSelector ? databaseSelector.value : "";
        const selectedDatabaseName = (databaseSelector && databaseSelector.selectedIndex >= 0)
            ? (databaseSelector.options[databaseSelector.selectedIndex].textContent || "").trim()
            : "";
        const isStudentRagDb = selectedDatabaseName.toLowerCase().includes("student") || selectedDatabaseName.toLowerCase() === "rag";
        const selectedPdfId = pdfSelector && pdfSelector.value ? parseInt(pdfSelector.value, 10) : null;

        // Render user question bubble and reset input box
        appendUserMessage(question);
        questionInput.value = "";

        askButton.disabled = true;
        if (answerBox) answerBox.style.display = "none";
        if (sqlDetails) {
            sqlDetails.style.display = "none";
            sqlDetails.removeAttribute("open");
        }

        // 1. Relational SQL Databases (e.g. Netflix) -> /ask-database
        if (selectedDatabaseId && !isStudentRagDb) {
            askButton.textContent = "Processing...";
            askMessage.style.color = "#3568e8";
            askMessage.textContent = "Analyzing question and generating SQL...";

            const progressTimers = [
                setTimeout(() => {
                    if (askButton.disabled) askMessage.textContent = "Executing database query...";
                }, 2500),
                setTimeout(() => {
                    if (askButton.disabled) askMessage.textContent = "Generating natural language answer...";
                }, 5000)
            ];

            try {
                const response = await fetch(`${API_BASE}/ask-database`, {
                    method: "POST",
                    credentials: "include",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({
                        database_id: selectedDatabaseId,
                        question: question
                    })
                });

                const result = await response.json();

                if (!response.ok) {
                    throw new Error(result.detail || result.message || "Could not answer your question.");
                }

                appendAssistantMessage(result.answer, result.sql_query);

                if (answerText) answerText.textContent = result.answer;
                if (result.sql_query && sqlDetails && sqlText) {
                    sqlText.textContent = result.sql_query;
                    sqlDetails.style.display = "block";
                }
                if (answerBox) answerBox.style.display = "block";

                askMessage.style.color = "#15803d";
                askMessage.textContent = "Answer generated successfully.";

            } catch (error) {
                console.error("Database question failed:", error);
                askMessage.style.color = "#b91c1c";
                askMessage.textContent = error.message || "Something went wrong.";
            } finally {
                progressTimers.forEach(timer => clearTimeout(timer));
                askButton.disabled = false;
                askButton.textContent = "Ask";
                scrollToBottom();
            }
            return;
        }

        // 2. Student Database / Document RAG Pipeline -> /ask
        askButton.textContent = "Searching...";
        askMessage.style.color = "#3568e8";
        askMessage.textContent = (selectedDatabaseId && isStudentRagDb)
            ? "Searching documents in Student database..."
            : "Searching your accessible documents...";

        try {
            const response = await fetch(`${API_BASE}/ask`, {
                method: "POST",
                credentials: "include",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({
                    question: question,
                    pdf_id: selectedPdfId,
                    database_id: selectedDatabaseId || null
                })
            });

            const result = await response.json();

            if (!response.ok) {
                throw new Error(result.detail || result.message || "Could not answer your question.");
            }

            appendAssistantMessage(result.answer);

            if (answerText) answerText.textContent = result.answer;
            if (answerBox) answerBox.style.display = "block";

            askMessage.style.color = "#15803d";
            askMessage.textContent = "Answer generated successfully.";

        } catch (error) {
            console.error("Document question failed:", error);
            askMessage.style.color = "#b91c1c";
            askMessage.textContent = error.message || "Could not answer your question.";
        } finally {
            askButton.disabled = false;
            askButton.textContent = "Ask";
            scrollToBottom();
        }
    });
}


if (databaseForm) {
    databaseForm.addEventListener("submit", async (event) => {
        event.preventDefault();

        const databaseName = document.getElementById("databaseName").value.trim();
        const databaseHost = document.getElementById("databaseHost").value.trim();
        const databasePort = parseInt(document.getElementById("databasePort").value, 10) || 5432;
        const databaseDbName = document.getElementById("databaseDbName").value.trim();
        const databaseUsername = document.getElementById("databaseUsername").value.trim();
        const databasePassword = document.getElementById("databasePassword").value;
        const submitBtn = document.getElementById("testSaveDatabase");
        const messageEl = document.getElementById("databaseMessage");

        messageEl.style.color = "#3568e8";
        messageEl.textContent = "Testing connection and saving database...";
        submitBtn.disabled = true;

        const payload = {
            database_name: databaseName,
            db_type: "postgresql",
            host: databaseHost,
            port: databasePort,
            db_name: databaseDbName,
            username: databaseUsername,
            password: databasePassword,
            assigned_user_ids: []
        };

        try {
            const response = await fetch(`${API_BASE}/admin/databases`, {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                credentials: "include",
                body: JSON.stringify(payload)
            });

            const result = await response.json();

            if (!response.ok) {
                throw new Error(result.detail || "Failed to register database.");
            }

            messageEl.style.color = "#169c6b";
            messageEl.textContent = result.message || "Database tested and registered successfully!";
            databaseForm.reset();
            const portInput = document.getElementById("databasePort");
            if (portInput) portInput.value = "5432";

            await loadAccessibleDatabases();

        } catch (error) {
            console.error("Database registration error:", error);
            messageEl.style.color = "#d43e51";
            messageEl.textContent = error.message || "Failed to register database.";
        } finally {
            submitBtn.disabled = false;
        }
    });
}


window.addEventListener("pageshow", async (event) => {
    await checkLoginSession();
});

window.addEventListener("popstate", async () => {
    await checkLoginSession();
});

checkLoginSession();
