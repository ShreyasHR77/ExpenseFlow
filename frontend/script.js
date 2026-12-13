// ==========================================
// EXPENSEFLOW - MAIN JAVASCRIPT
// ==========================================


// ==========================================
// EXPENSEFLOW CUSTOM NOTIFICATIONS & DIALOGS
// ==========================================
(function installExpenseFlowFeedbackUI() {
    if (document.getElementById("efToastRegion")) return;

    const toastRegion = document.createElement("div");
    toastRegion.id = "efToastRegion";
    toastRegion.className = "ef-toast-region";
    toastRegion.setAttribute("aria-live", "polite");
    toastRegion.setAttribute("aria-atomic", "false");
    document.body.appendChild(toastRegion);

    const dialog = document.createElement("dialog");
    dialog.id = "efPromptDialog";
    dialog.className = "ef-dialog";
    dialog.innerHTML = `
        <form method="dialog" class="ef-dialog-card" id="efPromptForm">
            <div class="ef-dialog-heading">
                <span class="ef-dialog-icon" id="efDialogIcon" aria-hidden="true">✉</span>
                <button type="button" class="ef-dialog-close" id="efDialogClose" aria-label="Close">×</button>
            </div>
            <h2 id="efDialogTitle">Enter details</h2>
            <p id="efDialogDescription"></p>
            <label class="ef-dialog-label" id="efDialogLabel" for="efDialogInput">Value</label>
            <input class="ef-dialog-input" id="efDialogInput" autocomplete="off">
            <p class="ef-dialog-error" id="efDialogError" role="alert"></p>
            <div class="ef-dialog-actions">
                <button type="button" class="ef-dialog-secondary" id="efDialogCancel">Cancel</button>
                <button type="submit" class="ef-dialog-primary" id="efDialogSubmit">Continue</button>
            </div>
        </form>`;
    document.body.appendChild(dialog);

    window.showToast = function(message, type = "info", duration = 3400) {
        if (!message) return;
        const toast = document.createElement("div");
        toast.className = `ef-toast ef-toast-${type}`;
        const icon = type === "success" ? "✓" : type === "error" ? "!" : type === "warning" ? "⚠" : "i";
        const content = document.createElement("span");
        content.className = "ef-toast-message";
        content.textContent = String(message);
        const mark = document.createElement("span");
        mark.className = "ef-toast-mark";
        mark.setAttribute("aria-hidden", "true");
        mark.textContent = icon;
        const close = document.createElement("button");
        close.className = "ef-toast-close";
        close.type = "button";
        close.setAttribute("aria-label", "Dismiss notification");
        close.textContent = "×";
        close.addEventListener("click", () => toast.remove());
        toast.append(mark, content, close);
        toastRegion.appendChild(toast);
        window.setTimeout(() => {
            toast.classList.add("ef-toast-leave");
            window.setTimeout(() => toast.remove(), 220);
        }, duration);
    };

    window.showInputDialog = function({
        title = "Enter details", description = "", label = "Value",
        placeholder = "", value = "", type = "text", autocomplete = "off",
        submitText = "Continue", required = true, minLength = 0
    } = {}) {
        return new Promise(resolve => {
            const input = dialog.querySelector("#efDialogInput");
            const form = dialog.querySelector("#efPromptForm");
            const finish = result => {
                dialog.close();
                resolve(result);
            };
            dialog.querySelector("#efDialogTitle").textContent = title;
            dialog.querySelector("#efDialogDescription").textContent = description;
            dialog.querySelector("#efDialogLabel").textContent = label;
            dialog.querySelector("#efDialogSubmit").textContent = submitText;
            input.type = type;
            input.autocomplete = autocomplete;
            input.placeholder = placeholder;
            input.value = value;
            input.required = required;
            input.minLength = minLength;
            dialog.querySelector("#efDialogError").textContent = "";
            if (typeof dialog.showModal === "function") dialog.showModal();
            else dialog.setAttribute("open", "");
            window.setTimeout(() => input.focus(), 30);

            const onSubmit = event => {
                event.preventDefault();
                const entered = input.value.trim();
                if (required && !entered) {
                    dialog.querySelector("#efDialogError").textContent = "This field is required.";
                    input.focus();
                    return;
                }
                if (minLength && entered.length < minLength) {
                    dialog.querySelector("#efDialogError").textContent = `Enter at least ${minLength} characters.`;
                    input.focus();
                    return;
                }
                cleanup();
                finish(entered);
            };
            const onCancel = () => { cleanup(); finish(null); };
            const cleanup = () => {
                form.removeEventListener("submit", onSubmit);
                dialog.querySelector("#efDialogCancel").removeEventListener("click", onCancel);
                dialog.querySelector("#efDialogClose").removeEventListener("click", onCancel);
                dialog.removeEventListener("cancel", onNativeCancel);
            };
            const onNativeCancel = () => { cleanup(); resolve(null); };
            form.addEventListener("submit", onSubmit);
            dialog.querySelector("#efDialogCancel").addEventListener("click", onCancel);
            dialog.querySelector("#efDialogClose").addEventListener("click", onCancel);
            dialog.addEventListener("cancel", onNativeCancel, { once: true });
        });
    };

    window.showConfirmDialog = function({
        title = "Are you sure?", description = "This action cannot be undone.",
        confirmText = "Confirm", danger = false
    } = {}) {
        return new Promise(resolve => {
            const content = document.createElement("div");
            content.className = "ef-confirm-card";
            const heading = document.createElement("h2");
            heading.textContent = title;
            const message = document.createElement("p");
            message.textContent = description;
            const actions = document.createElement("div");
            actions.className = "ef-dialog-actions";
            const cancel = document.createElement("button");
            cancel.type = "button";
            cancel.className = "ef-dialog-secondary";
            cancel.textContent = "Cancel";
            const confirm = document.createElement("button");
            confirm.type = "button";
            confirm.className = danger ? "ef-dialog-danger" : "ef-dialog-primary";
            confirm.textContent = confirmText;
            actions.append(cancel, confirm);
            content.append(heading, message, actions);
            const confirmDialog = document.createElement("dialog");
            confirmDialog.className = "ef-dialog";
            confirmDialog.appendChild(content);
            document.body.appendChild(confirmDialog);
            const finish = value => {
                confirmDialog.close();
                confirmDialog.remove();
                resolve(value);
            };
            cancel.addEventListener("click", () => finish(false));
            confirm.addEventListener("click", () => finish(true));
            confirmDialog.addEventListener("cancel", () => finish(false), { once: true });
            confirmDialog.showModal();
            confirm.focus();
        });
    };
})();

// Attach the session-bound CSRF token to every state-changing API request.
// GET requests remain unchanged; the token is fetched lazily and refreshed if needed.
const expenseFlowNativeFetch = window.fetch.bind(window);
let expenseFlowCsrfToken = null;
let expenseFlowCsrfRequest = null;

async function getExpenseFlowCsrfToken(forceRefresh = false) {
    if (forceRefresh) expenseFlowCsrfToken = null;
    if (expenseFlowCsrfToken) return expenseFlowCsrfToken;
    if (!expenseFlowCsrfRequest) {
        expenseFlowCsrfRequest = expenseFlowNativeFetch("/csrf-token", {
            method: "GET",
            credentials: "same-origin",
            headers: { "Accept": "application/json" }
        }).then(async response => {
            if (!response.ok) throw new Error("Unable to initialize the security token. Refresh the page.");
            const data = await response.json();
            if (!data.csrf_token) throw new Error("The server did not provide a security token.");
            expenseFlowCsrfToken = data.csrf_token;
            return expenseFlowCsrfToken;
        }).finally(() => {
            expenseFlowCsrfRequest = null;
        });
    }
    return expenseFlowCsrfRequest;
}

window.fetch = async (resource, options = {}) => {
    const method = String(options.method || "GET").toUpperCase();
    if (["GET", "HEAD", "OPTIONS"].includes(method)) {
        return expenseFlowNativeFetch(resource, options);
    }

    const token = await getExpenseFlowCsrfToken();
    const headers = new Headers(options.headers || {});
    headers.set("X-CSRF-Token", token);
    const response = await expenseFlowNativeFetch(resource, {
        ...options,
        headers,
        credentials: options.credentials || "same-origin"
    });

    const requestUrl = typeof resource === "string" ? resource : resource.url;
    const sessionChangingRoute = /\/(login|google-login|logout|verify-registration-otp|delete-account)$/.test(new URL(requestUrl, window.location.origin).pathname);
    if (response.ok && sessionChangingRoute) {
        // These routes may clear or replace the Flask session. Fetch a fresh token
        // before the next state-changing request.
        expenseFlowCsrfToken = null;
    }

    if (response.status === 403) {
        // A stale token is discarded; the next state-changing request fetches a new one.
        const responseCopy = response.clone();
        let body = {};
        try { body = await responseCopy.json(); } catch (_) {}
        if (body.error && /security token|csrf/i.test(body.error)) {
            expenseFlowCsrfToken = null;
        }
    }
    return response;
};

const authScreen = document.getElementById("authScreen");
const appShell = document.getElementById("appShell");

const loginForm = document.getElementById("loginForm");
const registerForm = document.getElementById("registerForm");
const registrationOtpForm = document.getElementById("registrationOtpForm");
const registrationOtpMessage = document.getElementById("registrationOtpMessage");
let pendingRegistrationEmail = "";

const loginMessage = document.getElementById("loginMessage");
const registerMessage = document.getElementById("registerMessage");

const expenseForm = document.getElementById("expenseForm");
const expenseList = document.getElementById("expenseList");

const budgetForm = document.getElementById("budgetForm");
const budgetList = document.getElementById("budgetList");
const budgetMessage = document.getElementById("budgetMessage");

let allExpenses = [];
let monthlyChart = null;
let categoryChart = null;
let currentBudgets = [];

const categories = [
    "Food",
    "Travel",
    "Shopping",
    "Education",
    "Entertainment",
    "Other"
];

const categoryIcons = {
    Food: "utensils",
    Travel: "plane",
    Shopping: "shopping-bag",
    Education: "graduation-cap",
    Entertainment: "clapperboard",
    Other: "shapes"
};

const chartColors = [
    "#2868d8",
    "#4b8cf0",
    "#6f9fe8",
    "#2456a6",
    "#91baff",
    "#b7d0f5"
];


// ==========================================
// COMMON HELPERS
// ==========================================

function getSelectedCurrency() {
    const code = String(cachedProfile?.currency || "INR").trim().toUpperCase();
    return /^[A-Z]{3}$/.test(code) ? code : "INR";
}

function getCurrencySymbol() {
    try {
        return new Intl.NumberFormat("en-IN", {
            style: "currency",
            currency: getSelectedCurrency(),
            currencyDisplay: "narrowSymbol"
        }).formatToParts(0).find(part => part.type === "currency")?.value || getSelectedCurrency();
    } catch {
        return "₹";
    }
}

function formatCurrency(amount) {
    const value = Number(amount);
    try {
        return new Intl.NumberFormat("en-IN", {
            style: "currency",
            currency: getSelectedCurrency(),
            minimumFractionDigits: 2,
            maximumFractionDigits: 2
        }).format(Number.isFinite(value) ? value : 0);
    } catch {
        return new Intl.NumberFormat("en-IN", {
            style: "currency", currency: "INR", minimumFractionDigits: 2
        }).format(Number.isFinite(value) ? value : 0);
    }
}

function formatDate(dateString) {
    if (!dateString) return "—";
    const parts = String(dateString).slice(0, 10).split("-");
    if (parts.length !== 3 || parts.some(part => !/^\d+$/.test(part))) return String(dateString);
    const [year, month, day] = parts;
    const format = cachedProfile?.date_format || "DD-MM-YYYY";
    if (format === "MM-DD-YYYY") return `${month}-${day}-${year}`;
    if (format === "YYYY-MM-DD") return `${year}-${month}-${day}`;
    return `${day}-${month}-${year}`;
}

function updateCurrencySymbols() {
    const symbol = getCurrencySymbol();
    ["expenseCurrencySymbol", "editCurrencySymbol", "budgetCurrencySymbol"].forEach(id => {
        const element = document.getElementById(id);
        if (element) element.textContent = symbol;
    });
}

function refreshLocalizedUI() {
    updateCurrencySymbols();
    updateDashboard(allExpenses);
    renderCharts(allExpenses);
    applyFilters();
    displayBudgets(currentBudgets);
    generateMonthlyReport();
}

function getToday() {
    const date = new Date();

    return new Date(
        date.getTime() - date.getTimezoneOffset() * 60000
    ).toISOString().split("T")[0];
}

function setDefaultExpenseDate() {
    const dateInput = document.getElementById("expense_date");

    if (dateInput) {
        dateInput.value = getToday();
    }
}

function refreshIcons() {
    if (window.lucide) {
        window.lucide.createIcons();
    }
}

function escapeHtml(value) {
    return String(value ?? "").replace(/[&<>"']/g, character => ({
        "&": "&amp;",
        "<": "&lt;",
        ">": "&gt;",
        '"': "&quot;",
        "'": "&#39;"
    })[character]);
}

async function readResponse(response) {
    const text = await response.text();

    if (!text) return {};

    try {
        return JSON.parse(text);
    } catch {
        throw new Error("The server returned an invalid response.");
    }
}

function showMessage(element, message, success = false) {
    element.textContent = message;
    element.style.color = success ? "#087747" : "#d14343";
}

function getMonthYear(dateString) {
    const date = new Date(dateString + "T00:00:00");

    return {
        month: date.getMonth() + 1,
        year: date.getFullYear()
    };
}


// ==========================================
// AUTHENTICATION
// ==========================================

function showAuthScreen() {
    authScreen.hidden = false;
    appShell.hidden = true;

    loginForm.hidden = false;
    registerForm.hidden = true;
    registrationOtpForm.hidden = true;

    loginMessage.textContent = "";
    registerMessage.textContent = "";

    document.getElementById("authTitle").textContent =
        "Welcome back";

    document.getElementById("authSubtitle").textContent =
        "Log in to manage your expenses.";

    refreshIcons();
}


// Switch to registration
document.getElementById("showRegister").addEventListener("click", () => {
    loginForm.hidden = true;
    registerForm.hidden = false;
    registrationOtpForm.hidden = true;

    document.getElementById("authTitle").textContent =
        "Create your account";

    document.getElementById("authSubtitle").textContent =
        "Sign up to manage your expenses.";

    loginMessage.textContent = "";
    registerMessage.textContent = "";
});


// Switch to login
document.getElementById("showLogin").addEventListener("click", () => {
    loginForm.hidden = false;
    registerForm.hidden = true;
    registrationOtpForm.hidden = true;

    document.getElementById("authTitle").textContent =
        "Welcome back";

    document.getElementById("authSubtitle").textContent =
        "Log in to manage your expenses.";

    loginMessage.textContent = "";
    registerMessage.textContent = "";
});


// Start registration and send the email verification code.
registerForm.addEventListener("submit", async event => {
    event.preventDefault();
    showMessage(registerMessage, "Sending verification code...", true);

    const data = {
        name: document.getElementById("registerName").value.trim(),
        email: document.getElementById("registerEmail").value.trim(),
        password: document.getElementById("registerPassword").value
    };

    if (data.password.length < 8) {
        showMessage(registerMessage, "Password must contain at least 8 characters.");
        return;
    }
    if (data.password !== document.getElementById("confirmPassword").value) {
        showMessage(registerMessage, "Passwords do not match.");
        return;
    }

    try {
        const response = await fetch("/register", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            credentials: "same-origin",
            body: JSON.stringify(data)
        });
        const result = await readResponse(response);
        if (!response.ok) {
            showMessage(registerMessage, result.error || "Unable to start registration.");
            return;
        }

        pendingRegistrationEmail = data.email.toLowerCase();
        registrationOtpForm.hidden = false;
        registerForm.hidden = true;
        document.getElementById("authTitle").textContent = "Verify your email";
        document.getElementById("authSubtitle").textContent = `Enter the code sent to ${pendingRegistrationEmail}. It expires in 5 minutes.`;
        document.getElementById("registrationOtp").value = "";
        showMessage(registrationOtpMessage, result.message || "Verification code sent.", true);
    } catch (error) {
        console.error("Registration error:", error);
        showMessage(registerMessage, error.message || "Unable to connect to the server.");
    }
});

// Verify the code; account creation happens only after successful verification.
registrationOtpForm.addEventListener("submit", async event => {
    event.preventDefault();
    const otp = document.getElementById("registrationOtp").value.trim();
    if (!/^\d{6}$/.test(otp)) {
        showMessage(registrationOtpMessage, "Enter the 6-digit code from your email.");
        return;
    }
    showMessage(registrationOtpMessage, "Verifying code...", true);
    try {
        const response = await fetch("/verify-registration-otp", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            credentials: "same-origin",
            body: JSON.stringify({ email: pendingRegistrationEmail, otp })
        });
        const result = await readResponse(response);
        if (!response.ok) {
            showMessage(registrationOtpMessage, result.error || "Verification failed.");
            return;
        }
        registrationOtpForm.reset();
        registrationOtpForm.hidden = true;
        registerForm.reset();
        loginForm.hidden = false;
        document.getElementById("authTitle").textContent = "Welcome back";
        document.getElementById("authSubtitle").textContent = "Your email is verified. Log in to ExpenseFlow.";
        document.getElementById("loginEmail").value = pendingRegistrationEmail;
        document.getElementById("loginPassword").value = "";
        pendingRegistrationEmail = "";
        showMessage(loginMessage, result.message || "Account created. Please log in.", true);
    } catch (error) {
        console.error("OTP verification error:", error);
        showMessage(registrationOtpMessage, error.message || "Unable to connect to the server.");
    }
});

// Resend code (server enforces cooldown and hourly limit).
document.getElementById("resendRegistrationOtp").addEventListener("click", async () => {
    if (!pendingRegistrationEmail) return;
    showMessage(registrationOtpMessage, "Requesting a new code...", true);
    try {
        const response = await fetch("/resend-registration-otp", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            credentials: "same-origin",
            body: JSON.stringify({ email: pendingRegistrationEmail })
        });
        const result = await readResponse(response);
        showMessage(registrationOtpMessage, result.message || result.error || "Unable to resend code.", response.ok);
    } catch (error) {
        showMessage(registrationOtpMessage, error.message || "Unable to connect to the server.");
    }
});

document.getElementById("backToRegistration").addEventListener("click", () => {
    registrationOtpForm.hidden = true;
    registerForm.hidden = false;
    document.getElementById("authTitle").textContent = "Create your account";
    document.getElementById("authSubtitle").textContent = "Start managing your expenses with ExpenseFlow.";
    showMessage(registerMessage, "You can edit your details and request a new code.");
});

// Login
loginForm.addEventListener("submit", async event => {
    event.preventDefault();

    showMessage(loginMessage, "Logging in...", true);

    const data = {
        email: document.getElementById("loginEmail").value.trim(),
        password: document.getElementById("loginPassword").value
    };

    try {
        const response = await fetch("/login", {
            method: "POST",
            headers: {
                "Content-Type": "application/json"
            },
            credentials: "same-origin",
            body: JSON.stringify(data)
        });

        const result = await readResponse(response);

        if (!response.ok) {
            showMessage(
                loginMessage,
                result.error || result.message || "Invalid email or password."
            );
            return;
        }

        loginForm.reset();

        const userName =
            result.user?.name ||
            result.name ||
            "User";

        await showDashboard(userName);

    } catch (error) {
        console.error("Login error:", error);
        showMessage(loginMessage, error.message || "Unable to connect to the server.");
    }
});


// Google Identity Services: the ID token is verified by Flask, never trusted in the browser.
const googleLoginMessage = document.getElementById("googleLoginMessage");
const googleSignInSection = document.getElementById("googleSignInSection");

async function handleGoogleCredential(response) {
    showMessage(googleLoginMessage, "Signing in with Google...", true);
    try {
        const result = await fetch("/google-login", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            credentials: "same-origin",
            body: JSON.stringify({ credential: response.credential })
        });
        const data = await readResponse(result);
        if (!result.ok) {
            showMessage(googleLoginMessage, data.error || "Google sign-in failed.");
            return;
        }
        showMessage(googleLoginMessage, "");
        await showDashboard(data.user?.name || "User");
    } catch (error) {
        console.error("Google sign-in error:", error);
        showMessage(googleLoginMessage, error.message || "Unable to connect to the server.");
    }
}
window.handleGoogleCredential = handleGoogleCredential;
async function handleGoogleLinkCredential(response) {
    const message = document.getElementById("googleLinkMessage");

    message.textContent = "Verifying your Google account...";
    message.className = "account-form-message";

    try {
        const result = await fetch("/link-google-account", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            credentials: "same-origin",
            body: JSON.stringify({
                credential: response.credential
            })
        });

        const data = await readResponse(result);

        if (!result.ok) {
            throw new Error(data.error || "Unable to link Google account.");
        }

        message.textContent = data.message || "Google account linked successfully!";
        message.className = "account-form-message success";

    } catch (error) {
        console.error("Google account linking error:", error);
        message.textContent = error.message;
        message.className = "account-form-message error";
    }
}

window.handleGoogleLinkCredential = handleGoogleLinkCredential;
async function initializeGoogleSignIn() {
    if (!googleSignInSection) return;

    const googleButtonHost = document.getElementById("googleSignInButton");
    const setGoogleMessage = (message) => {
        if (googleLoginMessage) {
            googleLoginMessage.textContent = message || "";
            googleLoginMessage.hidden = !message;
        }
    };

    try {
        const configResponse = await fetch("/google-client-config", {
            credentials: "same-origin",
            cache: "no-store"
        });
        const config = await readResponse(configResponse);
        if (!configResponse.ok || !config.client_id) {
            throw new Error(config.error || "Google Sign-In is not configured.");
        }

        // A previous script tag may already have fired its load event. Poll for
        // the GIS API as well, so initialization cannot get stuck on that event.
        const waitForGoogleIdentity = () => new Promise((resolve, reject) => {
            const ready = () => Boolean(window.google?.accounts?.id);
            if (ready()) return resolve();

            let script = document.querySelector('script[src*="accounts.google.com/gsi/client"]');
            if (!script) {
                script = document.createElement("script");
                script.src = "https://accounts.google.com/gsi/client";
                script.async = true;
                script.defer = true;
                script.dataset.googleIdentity = "true";
                document.head.appendChild(script);
            }

            const startedAt = Date.now();
            const check = window.setInterval(() => {
                if (ready()) {
                    window.clearInterval(check);
                    window.clearTimeout(timeout);
                    resolve();
                } else if (Date.now() - startedAt > 10000) {
                    window.clearInterval(check);
                    reject(new Error("Google Sign-In could not load. Check your internet connection or browser console."));
                }
            }, 100);
            const timeout = window.setTimeout(() => {
                window.clearInterval(check);
                reject(new Error("Google Sign-In took too long to load."));
            }, 10500);
        });

        await waitForGoogleIdentity();
        window.googleClientId = config.client_id;
        window.google.accounts.id.initialize({
            client_id: config.client_id,
            callback: window.handleGoogleCredential,
            auto_select: false,
            cancel_on_tap_outside: true
        });

        const renderGoogleButton = () => {
            if (!googleButtonHost || !window.google?.accounts?.id) return;
            googleButtonHost.replaceChildren();

            // Always render the full Google button, including on phones.
            // The host width is measured after layout so the iframe fits the card.
            const availableWidth = Math.floor(
                googleButtonHost.getBoundingClientRect().width ||
                googleButtonHost.parentElement?.getBoundingClientRect().width ||
                320
            );
            const buttonWidth = Math.max(200, Math.min(availableWidth, 400));

            window.google.accounts.id.renderButton(googleButtonHost, {
                type: "standard",
                theme: "outline",
                size: "large",
                shape: "rectangular",
                text: "continue_with",
                width: buttonWidth
            });
        };

        googleSignInSection.hidden = false;
        setGoogleMessage("");
        renderGoogleButton();

        if (!window.expenseFlowGoogleResizeBound) {
            let resizeTimer;
            window.addEventListener("resize", () => {
                window.clearTimeout(resizeTimer);
                resizeTimer = window.setTimeout(renderGoogleButton, 180);
            }, { passive: true });
            window.expenseFlowGoogleResizeBound = true;
        }
    } catch (error) {
        console.error("Google Sign-In initialization failed:", error);
        googleSignInSection.hidden = false;
        setGoogleMessage("Google Sign-In is temporarily unavailable. Please use email and password.");
    }
}
initializeGoogleSignIn();


// Logout
document.getElementById("logoutButton").addEventListener("click", async () => {
    try {
        const response = await fetch("/logout", {
            method: "POST",
            credentials: "same-origin"
        });

        if (!response.ok) {
            showToast("Unable to log out. Please try again.", "error");
            return;
        }

        allExpenses = [];
        currentBudgets = [];

        if (monthlyChart) {
            monthlyChart.destroy();
            monthlyChart = null;
        }

        if (categoryChart) {
            categoryChart.destroy();
            categoryChart = null;
        }

        loginForm.reset();
        registerForm.reset();
        expenseForm.reset();

        showAuthScreen();

    } catch (error) {
        console.error("Logout error:", error);
        showToast("Unable to connect to the server.", "error");
    }
});


// Check existing session
async function checkSession() {
    try {
        const response = await fetch("/check-session", {
            credentials: "same-origin"
        });

        const result = await readResponse(response);

        if (response.ok && result.logged_in) {
            await showDashboard(result.name || "User");
        } else {
            showAuthScreen();
        }

    } catch (error) {
        console.error("Session check error:", error);
        showAuthScreen();

        showMessage(
            loginMessage,
            "Unable to connect to the server. Please try again."
        );
    }
}


// Show dashboard
async function showDashboard(name) {
    authScreen.hidden = true;
    appShell.hidden = false;

    document.getElementById("sidebarUserName").textContent = name;
    document.getElementById("topbarUserName").textContent = name;


    setDefaultExpenseDate();
    refreshIcons();

    // Process due recurring items once when the authenticated dashboard opens.
    try {
        await fetch("/recurring-expenses/process-due", { method: "POST" });
    } catch (error) {
        console.warn("Recurring expense processing could not run.", error);
    }

    await Promise.all([
        loadExpenses(),
        loadBudgets(),
        loadIncome()
    ]);

    generateMonthlyReport();
}


// ==========================================
// DASHBOARD SUMMARY
// ==========================================

function updateDashboard(expenses) {
    const total = expenses.reduce(
        (sum, expense) => sum + Number(expense.amount),
        0
    );

    const now = new Date();

    const monthly = expenses
        .filter(expense => {
            const date = new Date(expense.expense_date + "T00:00:00");

            return date.getMonth() === now.getMonth() &&
                date.getFullYear() === now.getFullYear();
        })
        .reduce(
            (sum, expense) => sum + Number(expense.amount),
            0
        );

    const count = expenses.length;
    const average = count ? total / count : 0;

    document.getElementById("totalExpenses").textContent =
        formatCurrency(total);

    document.getElementById("monthlyExpenses").textContent =
        formatCurrency(monthly);

    document.getElementById("totalTransactions").textContent = count;

    document.getElementById("averageExpense").textContent =
        formatCurrency(average);

    document.getElementById("transactionCount").textContent = count;
}


// ==========================================
// CHARTS
// ==========================================

function renderCharts(expenses) {
    const monthlyTotals = {};
    const now = new Date();

    for (let i = 5; i >= 0; i--) {
        const date = new Date(
            now.getFullYear(),
            now.getMonth() - i,
            1
        );

        const key =
            `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, "0")}`;

        monthlyTotals[key] = {
            label: date.toLocaleString("en-IN", {
                month: "short"
            }),
            amount: 0
        };
    }

    expenses.forEach(expense => {
        const date = new Date(expense.expense_date + "T00:00:00");

        const key =
            `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, "0")}`;

        if (monthlyTotals[key]) {
            monthlyTotals[key].amount += Number(expense.amount);
        }
    });

    const monthlyLabels = Object.values(monthlyTotals).map(item => item.label);
    const monthlyValues = Object.values(monthlyTotals).map(item => item.amount);

    const categoryTotals = {};

    expenses.forEach(expense => {
        categoryTotals[expense.category] =
            (categoryTotals[expense.category] || 0) +
            Number(expense.amount);
    });

    if (monthlyChart) monthlyChart.destroy();
    if (categoryChart) categoryChart.destroy();

    if (!window.Chart) {
        console.error("Chart.js could not be loaded.");
        return;
    }

    // Monthly chart
    const monthlyCanvas = document.getElementById("monthlyChart");

    monthlyChart = new Chart(monthlyCanvas, {
        type: "bar",

        data: {
            labels: monthlyLabels,

            datasets: [{
                label: "Monthly spending",
                data: monthlyValues,
                backgroundColor: "#2868d8",
                hoverBackgroundColor: "#1d55b5",
                borderRadius: 7,
                maxBarThickness: 42
            }]
        },

        options: {
            responsive: true,
            maintainAspectRatio: false,

            plugins: {
                legend: {
                    display: false
                },

                tooltip: {
                    callbacks: {
                        label: context => formatCurrency(context.raw)
                    }
                }
            },

            scales: {
                x: {
                    grid: {
                        display: false
                    },
                    ticks: {
                        color: document.documentElement.dataset.theme === "dark" ? "#bfcee2" : "#71819a"
                    }
                },

                y: {
                    beginAtZero: true,
                    grid: {
                        color: document.documentElement.dataset.theme === "dark" ? "#405571" : "#e7eef9"
                    },
                    ticks: {
                        color: document.documentElement.dataset.theme === "dark" ? "#bfcee2" : "#71819a",
                        callback: value => formatCurrency(value)
                    }
                }
            }
        }
    });


    // Category chart
    const hasCategories = Object.keys(categoryTotals).length > 0;

    categoryChart = new Chart(
        document.getElementById("categoryChart"),
        {
            type: "doughnut",

            data: {
                labels: hasCategories
                    ? Object.keys(categoryTotals)
                    : ["No expenses yet"],

                datasets: [{
                    data: hasCategories
                        ? Object.values(categoryTotals)
                        : [1],

                    backgroundColor: hasCategories
                        ? chartColors
                        : [document.documentElement.dataset.theme === "dark" ? "#405571" : "#e7eef9"],

                    borderColor: document.documentElement.dataset.theme === "dark" ? "#1b2638" : "#ffffff",
                    borderWidth: 4,
                    hoverOffset: 7
                }]
            },

            options: {
                responsive: true,
                maintainAspectRatio: false,
                cutout: "70%",

                plugins: {
                    legend: {
                        display: hasCategories,
                        position: "bottom",
                        labels: {
                            color: document.documentElement.dataset.theme === "dark" ? "#bfcee2" : "#64748b",
                            padding: 15,
                            usePointStyle: true
                        }
                    },

                    tooltip: {
                        enabled: hasCategories,
                        callbacks: {
                            label: context =>
                                `${context.label}: ${formatCurrency(context.raw)}`
                        }
                    }
                }
            }
        }
    );
}


// ==========================================
// EXPENSE DISPLAY AND FILTERING
// ==========================================

function displayExpenses(expenses) {
    expenseList.innerHTML = "";

    if (!expenses.length) {
        expenseList.innerHTML = `
            <tr>
                <td colspan="5" class="empty-message">
                    No matching expenses found.
                </td>
            </tr>
        `;
        return;
    }

    expenses.forEach(expense => {
        const row = document.createElement("tr");

        const titleCell = document.createElement("td");
        const titleWrapper = document.createElement("div");
        titleWrapper.className = "expense-title-cell";

        const iconWrapper = document.createElement("span");
        iconWrapper.className = "expense-icon";

        const iconName = categoryIcons[expense.category] || "receipt";

        iconWrapper.innerHTML = `<i data-lucide="${iconName}"></i>`;

        const titleText = document.createElement("span");
        titleText.textContent = expense.title;

        titleWrapper.append(iconWrapper, titleText);
        titleCell.appendChild(titleWrapper);


        const categoryCell = document.createElement("td");
        const categoryBadge = document.createElement("span");

        categoryBadge.className = "category-badge";
        categoryBadge.textContent = expense.category;

        categoryCell.appendChild(categoryBadge);


        const dateCell = document.createElement("td");
        dateCell.textContent = formatDate(expense.expense_date);


        const amountCell = document.createElement("td");
        amountCell.className = "amount-cell";
        amountCell.textContent = formatCurrency(expense.amount);


        const actionCell = document.createElement("td");
        const actionWrapper = document.createElement("div");
        actionWrapper.className = "row-actions";


        const editButton = document.createElement("button");
        editButton.type = "button";
        editButton.className = "row-action";
        editButton.setAttribute("aria-label", "Edit expense");
        editButton.innerHTML = '<i data-lucide="pencil"></i>';

        editButton.addEventListener("click", () => {
            openEditDialog(expense);
        });


        const deleteButton = document.createElement("button");
        deleteButton.type = "button";
        deleteButton.className = "row-action delete";
        deleteButton.setAttribute("aria-label", "Delete expense");
        deleteButton.innerHTML = '<i data-lucide="trash-2"></i>';

        deleteButton.addEventListener("click", () => {
            deleteExpense(expense.id);
        });


        actionWrapper.append(editButton, deleteButton);
        actionCell.appendChild(actionWrapper);

        row.append(
            titleCell,
            categoryCell,
            dateCell,
            amountCell,
            actionCell
        );

        expenseList.appendChild(row);
    });

    refreshIcons();
}


// Apply search, category, date and sorting
function applyFilters() {
    const search = document.getElementById("searchExpense")
        .value.trim().toLowerCase();

    const category = document.getElementById("filterCategory").value;
    const date = document.getElementById("filterDate").value;
    const sortMode = document.getElementById("sortExpenses").value;

    const filtered = allExpenses.filter(expense => {
        const title = String(expense.title || "").toLowerCase();
        const description = String(expense.description || "").toLowerCase();

        const matchesSearch =
            title.includes(search) || description.includes(search);

        const matchesCategory =
            !category || expense.category === category;

        const matchesDate =
            !date || expense.expense_date === date;

        return matchesSearch && matchesCategory && matchesDate;
    });

    filtered.sort((a, b) => {
        if (sortMode === "oldest") {
            return new Date(a.expense_date) - new Date(b.expense_date);
        }

        if (sortMode === "high") {
            return Number(b.amount) - Number(a.amount);
        }

        if (sortMode === "low") {
            return Number(a.amount) - Number(b.amount);
        }

        return new Date(b.expense_date) - new Date(a.expense_date);
    });

    displayExpenses(filtered);
}


// Load expenses from Flask
async function loadExpenses() {
    try {
        const response = await fetch("/expenses", {
            credentials: "same-origin"
        });

        if (response.status === 401) {
            showAuthScreen();
            return;
        }

        if (!response.ok) {
            throw new Error("Unable to fetch expenses.");
        }

        const result = await readResponse(response);

        // Support either a plain array or the common { expenses: [...] } API shape.
        const expenseRows = Array.isArray(result)
            ? result
            : Array.isArray(result.expenses)
                ? result.expenses
                : Array.isArray(result.data)
                    ? result.data
                    : null;

        if (!expenseRows) {
            console.error("Unexpected /expenses response:", result);
            throw new Error("The server response did not contain an expense list. Please check the /expenses API.");
        }

        allExpenses = expenseRows;

        updateDashboard(allExpenses);
        renderCharts(allExpenses);
        applyFilters();

        displayBudgets(currentBudgets);

    } catch (error) {
        console.error("Loading expenses error:", error);

        expenseList.innerHTML = `
            <tr>
                <td colspan="5" class="empty-message">
                    Unable to load transactions.
                </td>
            </tr>
        `;
    }
}


// ==========================================
// ADD EXPENSE
// ==========================================

expenseForm.addEventListener("submit", async event => {
    event.preventDefault();

    const submitButton = expenseForm.querySelector('button[type="submit"]');
    if (submitButton?.disabled) return;
    if (submitButton) {
        submitButton.disabled = true;
        submitButton.dataset.originalText = submitButton.textContent.trim();
    }

    const data = {
        title: document.getElementById("title").value.trim(),
        amount: document.getElementById("amount").value,
        category: document.getElementById("category").value,
        expense_date: document.getElementById("expense_date").value,
        description: document.getElementById("description").value.trim(),
        payment_method: document.getElementById("paymentMethod").value,
        tags: document.getElementById("expenseTags").value.trim()
    };

    if (!data.title || Number(data.amount) <= 0 || !data.category || !data.expense_date) {
        showToast("Please enter valid expense details.", "error");
        return;
    }

    try {
        const response = await fetch("/add-expense", {
            method: "POST",
            headers: {
                "Content-Type": "application/json"
            },
            credentials: "same-origin",
            body: JSON.stringify(data)
        });

        const result = await readResponse(response);

        if (!response.ok) {
            showToast(result.error || result.message || "Could not add expense.", "error");
            return;
        }

        showToast("Expense added successfully!", "success");

        expenseForm.reset();
        setDefaultExpenseDate();

        await loadExpenses();

    } catch (error) {
        console.error("Add expense error:", error);
        showToast(error.message || "Unable to connect to the server.", "error");
    } finally {
        if (submitButton) {
            submitButton.disabled = false;
            delete submitButton.dataset.originalText;
        }
    }
});


// ==========================================
// EDIT EXPENSE
// ==========================================

function openEditDialog(expense) {
    document.getElementById("editId").value = expense.id;
    document.getElementById("editTitle").value = expense.title;
    document.getElementById("editAmount").value = expense.amount;
    document.getElementById("editCategory").value = expense.category;
    document.getElementById("editDate").value = expense.expense_date;

    document.getElementById("editDescription").value = expense.description || "";
    document.getElementById("editPaymentMethod").value = expense.payment_method || "Cash";
    document.getElementById("editTags").value = expense.tags || "";

    document.getElementById("editDialog").showModal();
}

function closeEditDialog() {
    document.getElementById("editDialog").close();
}

document.getElementById("closeEditDialog")
    .addEventListener("click", closeEditDialog);

document.getElementById("cancelEdit")
    .addEventListener("click", closeEditDialog);


document.getElementById("editExpenseForm")
    .addEventListener("submit", async event => {
        event.preventDefault();

        const id = document.getElementById("editId").value;

        const data = {
            title: document.getElementById("editTitle").value.trim(),
            amount: document.getElementById("editAmount").value,
            category: document.getElementById("editCategory").value,
            expense_date: document.getElementById("editDate").value,
            description: document.getElementById("editDescription").value.trim(),
            payment_method: document.getElementById("editPaymentMethod").value,
            tags: document.getElementById("editTags").value.trim()
        };

        try {
            const response = await fetch(`/update-expense/${id}`, {
                method: "PUT",
                headers: {
                    "Content-Type": "application/json"
                },
                credentials: "same-origin",
                body: JSON.stringify(data)
            });

            const result = await readResponse(response);

            if (!response.ok) {
                showToast(result.error || result.message || "Could not update expense.", "error");
                return;
            }

            closeEditDialog();
            await loadExpenses();

            showToast("Expense updated successfully!", "success");

        } catch (error) {
            console.error("Update expense error:", error);
            showToast(error.message || "Unable to update expense.", "error");
        }
    });


// ==========================================
// DELETE EXPENSE
// ==========================================

async function deleteExpense(id) {
    const confirmed = await showConfirmDialog({
        title: "Delete this expense?",
        description: "This transaction will be permanently removed.",
        confirmText: "Delete expense",
        danger: true
    });

    if (!confirmed) return;

    try {
        const response = await fetch(`/delete-expense/${id}`, {
            method: "DELETE",
            credentials: "same-origin"
        });

        const result = await readResponse(response);

        if (!response.ok) {
            showToast(result.error || result.message || "Could not delete expense.", "error");
            return;
        }

        await loadExpenses();

        showToast("Expense deleted successfully!", "success");

    } catch (error) {
        console.error("Delete expense error:", error);
        showToast(error.message || "Unable to connect to the server.", "error");
    }
}


// ==========================================
// BUDGET MANAGEMENT
// ==========================================

// Save budget for current month
budgetForm.addEventListener("submit", async event => {
    event.preventDefault();

    showMessage(budgetMessage, "Saving budget...", true);

    const today = new Date();

    const data = {
        category: document.getElementById("budgetCategory").value,
        budget_amount: document.getElementById("budgetAmount").value,
        budget_month: today.getMonth() + 1,
        budget_year: today.getFullYear()
    };

    if (!data.category || Number(data.budget_amount) <= 0) {
        showMessage(budgetMessage, "Enter a valid category and budget amount.");
        return;
    }

    try {
        const response = await fetch("/budgets", {
            method: "POST",
            headers: {
                "Content-Type": "application/json"
            },
            credentials: "same-origin",
            body: JSON.stringify(data)
        });

        const result = await readResponse(response);

        if (!response.ok) {
            showMessage(
                budgetMessage,
                result.error || result.message || "Could not save budget."
            );
            return;
        }

        showMessage(budgetMessage, "Budget saved successfully!", true);

        budgetForm.reset();

        await loadBudgets();

    } catch (error) {
        console.error("Budget save error:", error);
        showMessage(budgetMessage, error.message || "Unable to connect to the server.");
    }
});


// Load budgets
async function loadBudgets() {
    try {
        const response = await fetch("/budgets", {
            credentials: "same-origin"
        });

        if (response.status === 401) {
            showAuthScreen();
            return;
        }

        if (!response.ok) {
            throw new Error("Unable to load budgets.");
        }

        const result = await readResponse(response);

        currentBudgets = Array.isArray(result) ? result : [];

        displayBudgets(currentBudgets);

    } catch (error) {
        console.error("Loading budgets error:", error);
        budgetList.innerHTML =
            '<p class="empty-message">Unable to load budgets.</p>';
    }
}


// Display budget progress
function displayBudgets(budgets) {
    budgetList.innerHTML = "";

    if (!budgets || budgets.length === 0) {
        budgetList.innerHTML =
            '<p class="empty-message">No budgets created for this month.</p>';
        return;
    }

    const now = new Date();

    budgets.forEach(budget => {
        const budgetMonth = Number(budget.budget_month);
        const budgetYear = Number(budget.budget_year);

        // Display only the current month's budgets
        if (
            budgetMonth &&
            budgetYear &&
            (budgetMonth !== now.getMonth() + 1 || budgetYear !== now.getFullYear())
        ) {
            return;
        }

        const limit = Number(budget.budget_amount) || 0;

        const spent = allExpenses
            .filter(expense => {
                const date = new Date(expense.expense_date + "T00:00:00");

                return expense.category === budget.category &&
                    date.getMonth() === now.getMonth() &&
                    date.getFullYear() === now.getFullYear();
            })
            .reduce((sum, expense) => sum + Number(expense.amount), 0);

        const percent = limit > 0 ? (spent / limit) * 100 : 0;
        const safePercent = Math.min(percent, 100);

        let status = "Within budget";
        let statusClass = "";
        let progressClass = "";

        if (percent >= 100) {
            status = "Budget exceeded";
            statusClass = "exceeded";
            progressClass = "exceeded";
        } else if (percent >= 80) {
            status = "Approaching limit";
            statusClass = "warning";
            progressClass = "warning";
        }

        const remaining = Math.max(limit - spent, 0);

        const card = document.createElement("article");
        card.className = "budget-card";

        card.innerHTML = `
            <div class="budget-card-header">
                <div class="budget-card-title">
                    <i data-lucide="${categoryIcons[budget.category] || "wallet"}"></i>
                    ${escapeHtml(budget.category)}
                </div>

                <div class="budget-amounts">
                    <strong>${formatCurrency(spent)}</strong>
                    / ${formatCurrency(limit)}
                </div>
            </div>

            <div class="budget-progress-track">
                <div
                    class="budget-progress-fill ${progressClass}"
                    style="width: ${safePercent}%"
                ></div>
            </div>

            <div class="budget-card-footer">
                <span class="budget-status ${statusClass}">
                    ${status}
                </span>

                <span>
                    ${percent.toFixed(0)}% used ·
                    ${formatCurrency(remaining)} remaining
                </span>
            </div>
            <div class="budget-actions" style="display:flex;gap:8px;margin-top:12px">
                <button type="button" class="secondary-button budget-edit-button">Edit limit</button>
                <button type="button" class="secondary-button budget-delete-button">Delete</button>
            </div>
        `;

        card.querySelector(".budget-edit-button").addEventListener("click", async () => {
            const entered = await showInputDialog({
                title: `Edit ${budget.category} budget`,
                description: "Set a new monthly spending limit.",
                label: "Monthly limit",
                value: String(limit),
                type: "number",
                placeholder: "Enter amount",
                submitText: "Save limit"
            });
            if (entered === null) return;
            const newAmount = Number(entered);
            if (!Number.isFinite(newAmount) || newAmount <= 0) {
                showToast("Enter a valid amount greater than zero.", "error");
                return;
            }
            try {
                const response = await fetch(`/budgets/${budget.id}`, {
                    method: "PUT",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({ budget_amount: newAmount })
                });
                const result = await readResponse(response);
                showMessage(budgetMessage, result.message || "Budget updated.", true);
                await loadBudgets();
            } catch (error) {
                showMessage(budgetMessage, error.message, false);
            }
        });
        card.querySelector(".budget-delete-button").addEventListener("click", async () => {
            if (!await showConfirmDialog({
                title: "Delete budget?",
                description: `The ${budget.category} budget for this month will be removed.`,
                confirmText: "Delete budget",
                danger: true
            })) return;
            try {
                const response = await fetch(`/budgets/${budget.id}`, { method: "DELETE" });
                const result = await readResponse(response);
                showMessage(budgetMessage, result.message || "Budget deleted.", true);
                await loadBudgets();
            } catch (error) {
                showMessage(budgetMessage, error.message, false);
            }
        });

        budgetList.appendChild(card);
    });

    if (!budgetList.children.length) {
        budgetList.innerHTML =
            '<p class="empty-message">No budgets created for this month.</p>';
    }

    refreshIcons();
}


// ==========================================
// SEARCH, FILTER AND SORT EVENTS
// ==========================================

document.getElementById("searchExpense")
    .addEventListener("input", applyFilters);

document.getElementById("filterCategory")
    .addEventListener("change", applyFilters);

document.getElementById("filterDate")
    .addEventListener("change", applyFilters);

document.getElementById("sortExpenses")
    .addEventListener("change", applyFilters);


document.getElementById("clearFilters")
    .addEventListener("click", () => {
        document.getElementById("searchExpense").value = "";
        document.getElementById("filterCategory").value = "";
        document.getElementById("filterDate").value = "";
        document.getElementById("sortExpenses").value = "newest";

        applyFilters();
    });


// ==========================================
// MONTHLY REPORT
// ==========================================

function setupReportControls() {
    const monthSelect = document.getElementById("reportMonth");
    const yearInput = document.getElementById("reportYear");

    const today = new Date();

    monthSelect.innerHTML = "";

    for (let month = 1; month <= 12; month++) {
        const option = document.createElement("option");

        option.value = month;
        option.textContent = new Date(2000, month - 1, 1)
            .toLocaleString("en-IN", { month: "long" });

        monthSelect.appendChild(option);
    }

    monthSelect.value = String(today.getMonth() + 1);
    yearInput.value = today.getFullYear();
}


function generateMonthlyReport() {
    const month = Number(document.getElementById("reportMonth").value);
    const year = Number(document.getElementById("reportYear").value);

    if (!month || !year || year < 2000 || year > 2100) {
        document.getElementById("monthlyReportResult").innerHTML =
            '<p class="empty-message">Please select a valid month and year.</p>';
        return;
    }

    const entries = allExpenses.filter(expense => {
        const date = new Date(expense.expense_date + "T00:00:00");

        return date.getMonth() + 1 === month &&
            date.getFullYear() === year;
    });

    const total = entries.reduce(
        (sum, expense) => sum + Number(expense.amount),
        0
    );

    const average = entries.length ? total / entries.length : 0;

    const byCategory = {};

    entries.forEach(expense => {
        byCategory[expense.category] =
            (byCategory[expense.category] || 0) +
            Number(expense.amount);
    });

    const categoryRows = Object.entries(byCategory)
        .sort((a, b) => b[1] - a[1])
        .map(([category, amount]) => `
            <div class="report-category-row">
                <span>${escapeHtml(category)}</span>
                <strong>${formatCurrency(amount)}</strong>
            </div>
        `)
        .join("");

    const target = document.getElementById("monthlyReportResult");

    target.innerHTML = `
        <div class="report-summary-grid">
            <div class="report-summary-card">
                <span>Total spent</span>
                <strong>${formatCurrency(total)}</strong>
            </div>

            <div class="report-summary-card">
                <span>Transactions</span>
                <strong>${entries.length}</strong>
            </div>

            <div class="report-summary-card">
                <span>Average expense</span>
                <strong>${formatCurrency(average)}</strong>
            </div>
        </div>

        <h3>Category breakdown</h3>

        <div class="report-category-list">
            ${categoryRows || '<p class="empty-message">No expenses recorded for this month.</p>'}
        </div>
    `;
}

document.getElementById("generateReportButton")
    .addEventListener("click", generateMonthlyReport);


// ==========================================
// CSV EXPORT
// ==========================================

function exportFilteredCsv() {
    const search = document.getElementById("searchExpense")
        .value.trim().toLowerCase();

    const category = document.getElementById("filterCategory").value;
    const date = document.getElementById("filterDate").value;

    const rows = allExpenses.filter(expense => {
        const title = String(expense.title || "").toLowerCase();
        const description = String(expense.description || "").toLowerCase();

        return (
            (title.includes(search) || description.includes(search)) &&
            (!category || expense.category === category) &&
            (!date || expense.expense_date === date)
        );
    });

    if (!rows.length) {
        showToast("There are no expenses to export.", "error");
        return;
    }

    function csvCell(value) {
        let text = String(value ?? "");

        // Reduce spreadsheet formula injection risk.
        if (/^[=+\-@\t\r]/.test(text)) {
            text = "'" + text;
        }

        return `"${text.replace(/"/g, '""')}"`;
    }

    const headings = [
        "Title",
        "Amount (INR)",
        "Category",
        "Date",
        "Description"
    ];

    const csvRows = [
        headings,
        ...rows.map(expense => [
            expense.title,
            expense.amount,
            expense.category,
            expense.expense_date,
            expense.description || ""
        ])
    ];

    const csv = csvRows
        .map(row => row.map(csvCell).join(","))
        .join("\r\n");

    const blob = new Blob(
        ["\uFEFF" + csv],
        { type: "text/csv;charset=utf-8;" }
    );

    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");

    link.href = url;
    link.download = "expenseflow-expenses.csv";

    document.body.appendChild(link);
    link.click();
    link.remove();

    URL.revokeObjectURL(url);
}

document.getElementById("exportCsvButton")
    .addEventListener("click", exportFilteredCsv);


// ==========================================
// SIDEBAR NAVIGATION
// ==========================================

const sidebarLinks = Array.from(document.querySelectorAll(".nav-link[href^=\"#\"]"));
const breadcrumbCurrent = document.querySelector(".breadcrumb strong");
const navSectionNames = {
    overview: "Overview",
    transactions: "Transactions",
    "add-expense": "Add expense",
    "monthly-report": "Monthly Report",
    budgets: "Budgets",
    income: "Income"
};

function setActiveNavigation(sectionId, updateHash = false) {
    const name = navSectionNames[sectionId];
    if (!name) return;
    sidebarLinks.forEach(link => {
        const isActive = link.getAttribute("href") === `#${sectionId}`;
        link.classList.toggle("active", isActive);
        if (isActive) link.setAttribute("aria-current", "location");
        else link.removeAttribute("aria-current");
    });
    if (breadcrumbCurrent) breadcrumbCurrent.textContent = name;
    if (updateHash && window.location.hash !== `#${sectionId}`) {
        history.replaceState(null, "", `#${sectionId}`);
    }
}

sidebarLinks.forEach(link => {
    link.addEventListener("click", event => {
        const sectionId = link.getAttribute("href").slice(1);
        const target = document.getElementById(sectionId);
        if (!target) return;
        event.preventDefault();
        setActiveNavigation(sectionId, true);
        target.scrollIntoView({ behavior: "smooth", block: "start" });
    });
});

// More menu: toggle on click, close after navigation, outside click, or Escape.
const moreMenuButton = document.getElementById("moreMenuButton");
const moreMenu = document.getElementById("moreMenu");
const moreNavItem = document.getElementById("moreNavItem");

function closeMoreMenu() {
    if (!moreMenuButton || !moreMenu) return;
    moreMenu.hidden = true;
    moreMenuButton.setAttribute("aria-expanded", "false");
}

if (moreMenuButton && moreMenu && moreNavItem) {
    moreMenuButton.addEventListener("click", () => {
        const willOpen = moreMenu.hidden;
        moreMenu.hidden = !willOpen;
        moreMenuButton.setAttribute("aria-expanded", String(willOpen));
    });

    moreMenu.querySelectorAll(".more-menu-link").forEach(link => {
        link.addEventListener("click", closeMoreMenu);
    });

    document.addEventListener("click", event => {
        if (!moreNavItem.contains(event.target)) closeMoreMenu();
    });

    document.addEventListener("keydown", event => {
        if (event.key === "Escape") closeMoreMenu();
    });
}

// Scroll Spy: keep the sidebar and breadcrumb synchronized with natural scrolling.
let scrollSpyTicking = false;
function updateNavigationFromScroll() {
    if (scrollSpyTicking) return;
    scrollSpyTicking = true;
    window.requestAnimationFrame(() => {
        const marker = (document.querySelector(".topbar")?.getBoundingClientRect().bottom || 0) + 28;
        let currentId = "overview";
        ["transactions", "add-expense", "monthly-report", "budgets", "income"].forEach(id => {
            const section = document.getElementById(id);
            if (section && section.getBoundingClientRect().top <= marker) currentId = id;
        });
        const pageBottom = window.innerHeight + window.scrollY >= document.documentElement.scrollHeight - 4;
        if (pageBottom) currentId = "income";
        setActiveNavigation(currentId, false);
        scrollSpyTicking = false;
    });
}

window.addEventListener("scroll", updateNavigationFromScroll, { passive: true });
window.addEventListener("resize", updateNavigationFromScroll);
window.addEventListener("hashchange", () => {
    const id = window.location.hash.slice(1);
    if (navSectionNames[id]) setActiveNavigation(id, false);
});
setActiveNavigation(navSectionNames[window.location.hash.slice(1)] ? window.location.hash.slice(1) : "overview", false);
updateNavigationFromScroll();



// Account tools: password reset, profile settings and account deletion.
const forgotPasswordButton = document.getElementById("forgotPasswordButton");
if (forgotPasswordButton) {
    forgotPasswordButton.addEventListener("click", async () => {
        const email = await showInputDialog({
            title: "Reset your password",
            description: "Enter your registered email address. If the account exists, we'll send password reset instructions.",
            label: "Email address",
            type: "email",
            autocomplete: "email",
            placeholder: "you@example.com",
            submitText: "Send reset link"
        });
        if (!email) return;
        try {
            const response = await fetch("/forgot-password", {
                method: "POST", headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ email: email.trim() })
            });
            const result = await readResponse(response);
            showMessage(loginMessage, result.message || result.error || "Request completed.", response.ok);
        } catch (error) { showMessage(loginMessage, "Unable to request password reset."); }
    });
}

const profileButton = document.getElementById("profileButton");
const profileDropdown = document.getElementById("profileDropdown");
const profileMenuWrap = document.getElementById("profileMenuWrap");
const accountModalBackdrop = document.getElementById("accountModalBackdrop");
const editProfileForm = document.getElementById("editProfileForm");
const changePasswordForm = document.getElementById("changePasswordForm");
let cachedProfile = null;
let profileDetailsLoaded = false;
let profileRequest = null;

function applyProfileDetails(profile) {
    cachedProfile = profile;
    profileDetailsLoaded = true;

    document.getElementById("dropdownName").textContent = profile.name || "Account";
    document.getElementById("dropdownEmail").textContent = profile.email || "Email unavailable";
    document.getElementById("profileNameInput").value = profile.name || "";
    document.getElementById("profileEmailInput").value = profile.email || "";
    document.getElementById("profileCurrencyInput").value = profile.currency || "INR";
    document.getElementById("profileDateFormatInput").value = profile.date_format || "DD-MM-YYYY";
}

async function loadProfileDetails(force = false) {
    if (!force && profileDetailsLoaded && cachedProfile) {
        applyProfileDetails(cachedProfile);
        return cachedProfile;
    }

    if (profileRequest) return profileRequest;

    profileRequest = (async () => {
        const response = await fetch("/profile", { credentials: "same-origin" });
        const profile = await readResponse(response);

        if (!response.ok) {
            throw new Error(profile.error || "Unable to load profile.");
        }

        applyProfileDetails(profile);
        return profile;
    })();

    try {
        return await profileRequest;
    } finally {
        profileRequest = null;
    }
}

function closeProfileDropdown() {
    if (!profileDropdown || !profileButton) return;
    profileDropdown.hidden = true;
    profileButton.setAttribute("aria-expanded", "false");
}

if (profileButton) {
    profileButton.addEventListener("click", () => {
        const opening = profileDropdown.hidden;

        closeProfileDropdown();

        if (!opening) return;

        // Show the dropdown immediately.
        profileDropdown.hidden = false;
        profileButton.setAttribute("aria-expanded", "true");

        // Load profile details in the background.
        if (!profileDetailsLoaded) {
            document.getElementById("dropdownEmail").textContent =
                "Loading account details...";

            loadProfileDetails().catch(error => {
                console.error("Profile load error:", error);

                if (!profileDropdown.hidden) {
                    document.getElementById("dropdownEmail").textContent =
                        "Unable to load account details.";
                }
            });
        }
    });
}

document.addEventListener("click", event => {
    if (profileMenuWrap && !profileMenuWrap.contains(event.target)) closeProfileDropdown();
});
document.addEventListener("keydown", event => {
    if (event.key === "Escape") {
        closeProfileDropdown();
        if (accountModalBackdrop) accountModalBackdrop.hidden = true;
    }
});

function openAccountModal(mode) {
    closeProfileDropdown();
    editProfileForm.hidden = mode !== "profile";
    changePasswordForm.hidden = mode !== "password";
    document.getElementById("accountModalTitle").textContent = mode === "profile" ? "Edit profile" : "Change password";
    document.getElementById("profileFormMessage").textContent = "";
    document.getElementById("passwordFormMessage").textContent = "";
    accountModalBackdrop.hidden = false;
    if (mode === "profile") loadProfileDetails().catch(error => {
        document.getElementById("profileFormMessage").textContent = error.message;
    });

}

document.getElementById("editProfileButton").addEventListener("click", () => openAccountModal("profile"));
document.getElementById("changePasswordButton").addEventListener("click", () => openAccountModal("password"));
document.getElementById("closeAccountModal").addEventListener("click", () => { accountModalBackdrop.hidden = true; });
accountModalBackdrop.addEventListener("click", event => { if (event.target === accountModalBackdrop) accountModalBackdrop.hidden = true; });

editProfileForm.addEventListener("submit", async event => {
    event.preventDefault();
    const message = document.getElementById("profileFormMessage");
    const payload = {
        name: document.getElementById("profileNameInput").value.trim(),
        currency: document.getElementById("profileCurrencyInput").value.trim().toUpperCase(),
        date_format: document.getElementById("profileDateFormatInput").value
    };
    try {
        const response = await fetch("/profile", { method: "PUT", headers: { "Content-Type": "application/json" }, credentials: "same-origin", body: JSON.stringify(payload) });
        const result = await readResponse(response);
        if (!response.ok) throw new Error(result.error || "Unable to save profile.");
        document.getElementById("sidebarUserName").textContent = payload.name;
        document.getElementById("topbarUserName").textContent = payload.name;
        document.getElementById("dropdownName").textContent = payload.name;
        message.textContent = "Profile updated successfully.";
        message.className = "account-form-message success";
        await loadProfileDetails(true);
        if (typeof refreshLocalizedUI === "function") refreshLocalizedUI();
    } catch (error) {
        message.textContent = error.message;
        message.className = "account-form-message error";
    }
});

changePasswordForm.addEventListener("submit", async event => {
    event.preventDefault();
    const message = document.getElementById("passwordFormMessage");
    const current_password = document.getElementById("currentPasswordInput").value;
    const new_password = document.getElementById("newPasswordInput").value;
    const confirm = document.getElementById("confirmNewPasswordInput").value;
    if (new_password !== confirm) { message.textContent = "New passwords do not match."; message.className = "account-form-message error"; return; }
    try {
        const response = await fetch("/change-password", { method: "POST", headers: { "Content-Type": "application/json" }, credentials: "same-origin", body: JSON.stringify({ current_password, new_password }) });
        const result = await readResponse(response);
        if (!response.ok) throw new Error(result.error || "Unable to change password.");
        message.textContent = result.message || "Password changed. Please log in again.";
        message.className = "account-form-message success";
        changePasswordForm.reset();
        setTimeout(() => document.getElementById("logoutButton").click(), 900);
    } catch (error) {
        message.textContent = error.message;
        message.className = "account-form-message error";
    }
});

// Theme preference is saved locally in the browser.
const themeToggle = document.getElementById("themeToggle");
function applyTheme(theme) {
    document.documentElement.dataset.theme = theme;
    if (themeToggle) {
        themeToggle.innerHTML = theme === "dark" ? '<i data-lucide="sun"></i>' : '<i data-lucide="moon"></i>';
        themeToggle.setAttribute("aria-label", theme === "dark" ? "Switch to light theme" : "Switch to dark theme");
        refreshIcons();
    }
}
applyTheme(localStorage.getItem("expenseflow-theme") || "light");
if (themeToggle) themeToggle.addEventListener("click", () => {
    const next = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
    localStorage.setItem("expenseflow-theme", next);
    applyTheme(next);
    renderCharts(allExpenses);
});

// Consume one-time password reset links supplied in the URL query string.
const resetToken = new URLSearchParams(window.location.search).get("reset_token");
if (resetToken) {
    (async () => {
        const newPassword = await showInputDialog({
            title: "Choose a new password",
            description: "Enter a new password with at least 8 characters.",
            label: "New password",
            type: "password",
            autocomplete: "new-password",
            placeholder: "At least 8 characters",
            minLength: 8,
            submitText: "Update password"
        });
        if (newPassword) {
            try {
                const response = await fetch("/reset-password", {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({ token: resetToken, password: newPassword })
                });
                const result = await readResponse(response);
                showToast(result.message || result.error || "Password reset request completed.", response.ok ? "success" : "error");
            } catch (error) {
                showToast("Unable to reset password.", "error");
            } finally {
                history.replaceState({}, document.title, window.location.pathname);
            }
        }
    })();
}

// ==========================================
// START APPLICATION
// ==========================================

setupReportControls();
setDefaultExpenseDate();
updateCurrencySymbols();
refreshIcons();
checkSession();

// Income tracking
const incomeForm = document.getElementById("incomeForm");
const incomeList = document.getElementById("incomeList");
const incomeDateInput = document.getElementById("incomeDate");
if (incomeDateInput && !incomeDateInput.value) incomeDateInput.value = new Date().toISOString().slice(0, 10);
const incomeSummaryMonth = document.getElementById("incomeSummaryMonth");
const monthlyIncomeTotal = document.getElementById("monthlyIncomeTotal");
const monthlyExpenseTotal = document.getElementById("monthlyExpenseTotal");
const monthlyNetBalance = document.getElementById("monthlyNetBalance");
const incomeSummaryMessage = document.getElementById("incomeSummaryMessage");

function getLocalMonthValue() {
    const now = new Date();
    return `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, "0")}`;
}

if (incomeSummaryMonth && !incomeSummaryMonth.value) {
    incomeSummaryMonth.value = getLocalMonthValue();
}

async function loadMonthlyIncomeSummary() {
    if (!incomeSummaryMonth || !monthlyIncomeTotal || !monthlyExpenseTotal || !monthlyNetBalance) return;

    const month = incomeSummaryMonth.value;
    if (!month) return;

    try {
        if (incomeSummaryMessage) incomeSummaryMessage.textContent = "";

        const response = await fetch(`/income/monthly-summary?month=${encodeURIComponent(month)}`);
        const data = await response.json();

        if (!response.ok) {
            throw new Error(data.error || "Unable to load monthly summary.");
        }

        monthlyIncomeTotal.textContent = formatCurrency(data.total_income);
        monthlyExpenseTotal.textContent = formatCurrency(data.total_expenditure);
        monthlyNetBalance.textContent = formatCurrency(data.net_balance);

        monthlyNetBalance.classList.toggle("negative", Number(data.net_balance) < 0);
    } catch (error) {
        if (incomeSummaryMessage) {
            incomeSummaryMessage.textContent = error.message;
        }
    }
}

if (incomeSummaryMonth) {
    incomeSummaryMonth.addEventListener("change", loadMonthlyIncomeSummary);
}
async function loadIncome() {
    if (!incomeList) return;
    try {
        const response = await fetch("/income");
        if (!response.ok) throw new Error("Unable to load income records.");
        const data = await response.json();
        await loadMonthlyIncomeSummary();
        if (!data.income || !data.income.length) {
            incomeList.innerHTML = '<p class="empty-message">No income records yet. Add your first income above.</p>';
            return;
        }
        incomeList.innerHTML = data.income.map(item => `
            <article class="income-entry" data-income-id="${Number(item.id)}">
                <div class="income-entry-details"><strong>${escapeIncomeText(item.title)}</strong><span>${escapeIncomeText(item.category)} · ${escapeIncomeText(item.income_date)}${item.source ? ' · ' + escapeIncomeText(item.source) : ''}</span></div>
                <strong class="income-entry-amount">+${Number(item.amount).toFixed(2)}</strong>
                <button type="button" class="secondary-button income-delete" data-id="${Number(item.id)}">Delete</button>
            </article>`).join("");
    } catch (error) {
        incomeList.innerHTML = `<p class="empty-message">${escapeIncomeText(error.message)}</p>`;
    }
}

function escapeIncomeText(value) {
    return String(value ?? "").replace(/[&<>"']/g, char => ({"&":"&amp;", "<":"&lt;", ">":"&gt;", '"':"&quot;", "'":"&#39;"}[char]));
}

if (incomeForm) {
    incomeForm.addEventListener("submit", async event => {
        event.preventDefault();
        const payload = {
            title: document.getElementById("incomeTitle").value.trim(),
            amount: document.getElementById("incomeAmount").value,
            category: document.getElementById("incomeCategory").value,
            source: document.getElementById("incomeSource").value.trim(),
            income_date: document.getElementById("incomeDate").value
        };
        try {
            const response = await fetch("/income", {method:"POST", headers:{"Content-Type":"application/json"}, body:JSON.stringify(payload)});
            const result = await response.json();
            if (!response.ok) throw new Error(result.error || "Unable to save income.");
            incomeForm.reset();
            incomeDateInput.value = new Date().toISOString().slice(0,10);
            if (window.showToast) showToast("Income added successfully.", "success");
            await loadIncome();
        } catch (error) {
            if (window.showToast) showToast(error.message, "error");
        }
    });
}

if (incomeList) {
    incomeList.addEventListener("click", async event => {
        const button = event.target.closest(".income-delete");
        if (!button) return;
        const incomeEntry = button.closest(".income-entry");
        const incomeTitle = incomeEntry?.querySelector(".income-entry-details strong")?.textContent?.trim() || "this income record";
        const incomeAmount = incomeEntry?.querySelector(".income-entry-amount")?.textContent?.trim() || "";
        const confirmed = await window.showConfirmDialog({
            title: "Delete income record?",
            description: `Are you sure you want to delete “${incomeTitle}”${incomeAmount ? ` (${incomeAmount})` : ""}? This action cannot be undone.`,
            confirmText: "Delete income",
            danger: true
        });
        if (!confirmed) return;
        try {
            const response = await fetch(`/income/${Number(button.dataset.id)}`, {method:"DELETE"});
            const result = await response.json();
            if (!response.ok) throw new Error(result.error || "Unable to delete income.");
            await loadIncome();
            if (window.showToast) showToast("Income deleted.", "success");
        } catch (error) { if (window.showToast) showToast(error.message, "error"); }
    });
}


