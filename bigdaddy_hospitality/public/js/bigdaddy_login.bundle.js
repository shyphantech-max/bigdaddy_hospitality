// Big Daddy wording on the sign-in card (Frappe's template text is generic).
(function () {
	const apply = () => {
		if (document.body.dataset.path !== "login") return;
		const h = document.querySelector(".login-content .page-card-head-text h4");
		const sub = document.querySelector(".login-content .page-card-subtitle");
		const email = document.getElementById("login_email");
		const label = document.querySelector('label[for="login_email"]');
		if (h) h.textContent = "Sign in to Big Daddy ERP";
		if (sub) sub.textContent = "Use your Big Daddy staff email and password.";
		if (email) email.placeholder = "name@bigdaddy.in";
		if (label) label.textContent = "Work email";
		const btn = document.querySelector('.login-content .es-button[data-variant="solid"]');
		if (btn && btn.textContent.trim() === "Continue") btn.textContent = "Sign in";
	};
	if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", apply);
	else apply();
})();
