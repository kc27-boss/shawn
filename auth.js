(function () {
    if (window.location.protocol === "file:") {
        if (/\/auth\.html$/i.test(window.location.pathname)) {
            window.location.replace("file:///c:/Users/MUGANDA/Desktop/lisa%20phamarcy.ug/index.html");
        }
        return;
    }

    var status = document.getElementById("authStatus");
    var loginForm = document.getElementById("loginForm");
    var registerForm = document.getElementById("registerForm");
    var nextPath = new URLSearchParams(window.location.search).get("next") || "/";
    var csrfToken = "";
    var serverUnavailableMessage = "Account service unavailable. Start the site with `python app.py`, then open http://127.0.0.1:5000.";

    function explainRequestError(error) {
        if (error instanceof TypeError || error instanceof SyntaxError) {
            return serverUnavailableMessage;
        }
        return error.message;
    }

    function showStatus(message, isError) {
        if (!status) {
            return;
        }
        status.textContent = message;
        status.className = "auth-status mt-3 mb-0" + (isError ? " is-error" : " is-success");
    }

    function addAuthNavigation(user) {
        var navLinks = document.querySelector(".site-nav .nav-links");
        if (!navLinks) {
            return;
        }

        var accountLink = document.getElementById("accountLink");
        if (!accountLink) {
            accountLink = document.createElement("a");
            accountLink.id = "accountLink";
            navLinks.appendChild(accountLink);
        }

        if (user) {
            accountLink.href = "#";
            accountLink.className = "account-greeting";
            accountLink.textContent = "Hi, " + user.name;
            accountLink.onclick = function (event) {
                event.preventDefault();
            };

            var logoutButton = document.getElementById("accountLogout");
            if (!logoutButton) {
                logoutButton = document.createElement("button");
                logoutButton.id = "accountLogout";
                logoutButton.type = "button";
                logoutButton.className = "account-logout";
                logoutButton.textContent = "Sign out";
                navLinks.appendChild(logoutButton);
            }
            logoutButton.addEventListener("click", function () {
                fetch("/api/auth/logout", {
                    method: "POST",
                    headers: { "X-CSRF-Token": csrfToken }
                }).then(function (response) {
                    if (!response.ok) {
                        throw new Error("Unable to sign out. Refresh the page and try again.");
                    }
                    window.location.reload();
                }).catch(function (error) {
                    showStatus(error.message, true);
                });
            });
            return;
        }

        accountLink.href = "./auth.html?next=" + encodeURIComponent(window.location.pathname + window.location.search);
        accountLink.className = "account-link";
        accountLink.textContent = "Sign in";
        accountLink.onclick = null;
        var existingLogout = document.getElementById("accountLogout");
        if (existingLogout) {
            existingLogout.remove();
        }
    }

    function loadAccount() {
        fetch("/api/auth/csrf")
            .then(function (response) {
                if (!response.ok) {
                    throw new Error("Unable to start a secure session. Please refresh the page.");
                }
                return response.json();
            })
            .then(function (data) {
                csrfToken = data.csrfToken;
                return fetch("/api/auth/me");
            })
            .then(function (response) {
                if (response.status === 401) {
                    addAuthNavigation(null);
                    return null;
                }
                if (!response.ok) {
                    throw new Error("Unable to check your account. Please refresh the page.");
                }
                return response.json();
            })
            .then(function (data) {
                if (data && data.user) {
                    if (loginForm && window.location.pathname === "/auth.html") {
                        window.location.replace(nextPath);
                        return;
                    }
                    addAuthNavigation(data.user);
                    fillCustomerDetails(data.user);
                }
            })
            .catch(function (error) {
                showStatus(explainRequestError(error), true);
            });
    }

    function fillCustomerDetails(user) {
        var email = document.getElementById("email");
        var firstName = document.getElementById("firstName");
        var lastName = document.getElementById("lastName");
        if (email && !email.value) {
            email.value = user.email;
        }
        if (firstName && !firstName.value) {
            var nameParts = user.name.trim().split(/\s+/);
            firstName.value = nameParts.shift() || "";
            if (lastName) {
                lastName.value = nameParts.join(" ");
            }
        }
    }

    function setFormMode(mode) {
        var showLogin = mode === "login";
        loginForm.hidden = !showLogin;
        registerForm.hidden = showLogin;
        document.getElementById("showLogin").classList.toggle("active", showLogin);
        document.getElementById("showRegister").classList.toggle("active", !showLogin);
        document.getElementById("showLogin").setAttribute("aria-pressed", showLogin ? "true" : "false");
        document.getElementById("showRegister").setAttribute("aria-pressed", showLogin ? "false" : "true");
        status.textContent = "";
        status.className = "auth-status mt-3 mb-0";
    }

    function submitForm(form, endpoint, getPayload) {
        form.addEventListener("submit", function (event) {
            event.preventDefault();
            if (!form.reportValidity()) {
                return;
            }
            if (!csrfToken) {
                showStatus(serverUnavailableMessage, true);
                return;
            }

            var submitButton = form.querySelector('button[type="submit"]');
            submitButton.disabled = true;
            showStatus("Please wait...", false);

            fetch(endpoint, {
                method: "POST",
                headers: {
                    "Content-Type": "application/json",
                    "X-CSRF-Token": csrfToken
                },
                body: JSON.stringify(getPayload())
            })
                .then(function (response) {
                    return response.json().then(function (data) {
                        if (!response.ok) {
                            throw new Error(data.error || "Unable to complete your request.");
                        }
                        return data;
                    });
                })
                .then(function (data) {
                    window.location.assign(data.redirect || nextPath);
                })
                .catch(function (error) {
                    showStatus(explainRequestError(error), true);
                    submitButton.disabled = false;
                });
        });
    }

    if (loginForm && registerForm) {
        document.getElementById("showLogin").addEventListener("click", function () {
            setFormMode("login");
        });
        document.getElementById("showRegister").addEventListener("click", function () {
            setFormMode("register");
        });
        submitForm(loginForm, "/api/auth/login", function () {
            return {
                email: document.getElementById("loginEmail").value,
                password: document.getElementById("loginPassword").value,
                next: nextPath
            };
        });
        submitForm(registerForm, "/api/auth/register", function () {
            return {
                name: document.getElementById("registerName").value,
                email: document.getElementById("registerEmail").value,
                password: document.getElementById("registerPassword").value,
                next: nextPath
            };
        });
    }

    loadAccount();
}());
