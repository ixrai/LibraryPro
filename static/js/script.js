/**
 * script.js
 * ---------
 * Client-side interactivity for the Library Management System:
 * - Responsive mobile sidebar toggle
 * - Auto-dismissible flash messages
 * - Automatic 14-day return due date calculation on Issue Book page
 * - Password visibility toggle on Login page
 * - Live overdue fine calculation when choosing a return date
 */

document.addEventListener("DOMContentLoaded", function () {
    // 1. Mobile Sidebar Toggle
    const sidebar = document.getElementById("lmsSidebar");
    const backdrop = document.getElementById("sidebarBackdrop");
    const toggleBtn = document.getElementById("sidebarToggleBtn");

    function closeSidebar() {
        if (sidebar) sidebar.classList.remove("show");
        if (backdrop) backdrop.classList.remove("show");
    }

    if (toggleBtn && sidebar && backdrop) {
        toggleBtn.addEventListener("click", function () {
            sidebar.classList.toggle("show");
            backdrop.classList.toggle("show");
        });

        backdrop.addEventListener("click", closeSidebar);
    }

    // 2. Password Visibility Toggle (Login page)
    const togglePasswordBtn = document.getElementById("togglePasswordBtn");
    const passwordInput = document.getElementById("passwordInput");

    if (togglePasswordBtn && passwordInput) {
        togglePasswordBtn.addEventListener("click", function () {
            const isHidden = passwordInput.type === "password";
            passwordInput.type = isHidden ? "text" : "password";
            const icon = togglePasswordBtn.querySelector("i");
            if (icon) {
                icon.classList.toggle("fa-eye", !isHidden);
                icon.classList.toggle("fa-eye-slash", isHidden);
            }
        });
    }

    // 3. Automatic 14-Day Due Date Calculation (Issue Book page)
    const issueDateInput = document.getElementById("issueDateInput");
    const dueDatePreview = document.getElementById("dueDatePreview");

    function updateDueDatePreview() {
        if (!issueDateInput || !dueDatePreview || !issueDateInput.value) return;

        const parts = issueDateInput.value.split("-");
        if (parts.length !== 3) return;

        const year = parseInt(parts[0], 10);
        const month = parseInt(parts[1], 10) - 1;
        const day = parseInt(parts[2], 10);

        const issueDate = new Date(year, month, day);
        const loanDays = parseInt(issueDateInput.dataset.loanDays || "14", 10);
        issueDate.setDate(issueDate.getDate() + loanDays);

        const yyyy = issueDate.getFullYear();
        const mm = String(issueDate.getMonth() + 1).padStart(2, "0");
        const dd = String(issueDate.getDate()).padStart(2, "0");

        dueDatePreview.value = `${yyyy}-${mm}-${dd}`;
    }

    if (issueDateInput && dueDatePreview) {
        issueDateInput.addEventListener("change", updateDueDatePreview);
        updateDueDatePreview();
    }

    // 4. Live Overdue Fine Preview inside Return Book Modal
    const returnModal = document.getElementById("returnConfirmModal");
    if (returnModal) {
        const returnForm = document.getElementById("returnModalForm");
        const modalBookTitle = document.getElementById("modalBookTitle");
        const modalStudentName = document.getElementById("modalStudentName");
        const modalDueDate = document.getElementById("modalDueDate");
        const modalReturnDate = document.getElementById("modalReturnDate");
        const modalOverdueSummary = document.getElementById("modalOverdueSummary");

        function updateReturnFinePreview() {
            const dueStr = modalReturnDate.dataset.dueDate;
            const retStr = modalReturnDate.value;
            if (!dueStr || !retStr) return;

            const dueDate = new Date(dueStr + "T00:00:00");
            const retDate = new Date(retStr + "T00:00:00");
            const diffDays = Math.floor((retDate - dueDate) / (1000 * 60 * 60 * 24));
            const overdueDays = Math.max(0, diffDays);
            const fine = overdueDays * 5;

            if (overdueDays > 0) {
                modalOverdueSummary.className = "alert alert-warning mb-0";
                modalOverdueSummary.innerHTML =
                    `<i class="fas fa-exclamation-triangle me-2"></i>` +
                    `Overdue by <strong>${overdueDays} day(s)</strong>. Fine payable: <strong>₹${fine}</strong> (₹5/day).`;
            } else {
                modalOverdueSummary.className = "alert alert-success mb-0";
                modalOverdueSummary.innerHTML =
                    `<i class="fas fa-check-circle me-2"></i>` +
                    `Returned on time. <strong>No fine (₹0)</strong>.`;
            }
        }

        document.querySelectorAll(".open-return-modal").forEach(function (btn) {
            btn.addEventListener("click", function () {
                const actionUrl = btn.dataset.actionUrl;
                const bookTitle = btn.dataset.bookTitle;
                const studentName = btn.dataset.studentName;
                const dueDate = btn.dataset.dueDate;
                const issueDate = btn.dataset.issueDate;

                returnForm.action = actionUrl;
                modalBookTitle.textContent = bookTitle;
                modalStudentName.textContent = studentName;
                modalDueDate.textContent = dueDate;
                modalReturnDate.dataset.dueDate = dueDate;
                modalReturnDate.min = issueDate;

                updateReturnFinePreview();
            });
        });

        if (modalReturnDate) {
            modalReturnDate.addEventListener("change", updateReturnFinePreview);
        }
    }

    // 5. Auto-hide non-error alerts after 5 seconds
    setTimeout(function () {
        document.querySelectorAll(".alert-dismissible.auto-hide").forEach(function (alertEl) {
            if (window.bootstrap && bootstrap.Alert) {
                const alertInstance = bootstrap.Alert.getOrCreateInstance(alertEl);
                alertInstance.close();
            }
        });
    }, 5000);
});
