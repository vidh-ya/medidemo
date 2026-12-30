/**
 * MediGuide – Admin Login & Dashboard Controller
 * Uses session authentication + X-CSRF-Token header on every mutation.
 */

(() => {
  "use strict";

  const getCsrf = () => document.querySelector('meta[name="csrf-token"]')?.getAttribute("content") || "";
  const formatINR = (n) => "₹" + (Number(n) || 0).toLocaleString("en-IN");
  const escapeHTML = (s) =>
    String(s ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");

  const getApptBadge = (status) => {
    const k = String(status || "").toLowerCase();
    return `mg-appt-${k}`;
  };

  async function api(url, options = {}) {
    const method = (options.method || "GET").toUpperCase();
    const headers = {
      Accept: "application/json",
      ...(options.body ? { "Content-Type": "application/json" } : {}),
      ...(method !== "GET" ? { "X-CSRF-Token": getCsrf() } : {}),
      ...(options.headers || {}),
    };
    const res = await fetch(url, { ...options, headers });
    const data = await res.json().catch(() => ({}));
    if (res.status === 401 && !url.includes("/api/admin/login")) {
      window.location.href = "/admin/login";
      throw new Error("Session expired. Please sign in again.");
    }
    if (!res.ok) throw new Error(data.message || `Request failed (${res.status})`);
    return data;
  }

  // -----------------------------------------------------------------------
  // ADMIN LOGIN PAGE
  // -----------------------------------------------------------------------
  function initLoginPage() {
    const form = document.getElementById("adminLoginForm");
    if (!form) return;

    const alertEl = document.getElementById("adminLoginAlert");
    const btn = document.getElementById("adminLoginBtn");
    const pwInput = document.getElementById("loginPassword");
    const toggleBtn = document.getElementById("toggleLoginPassword");

    if (toggleBtn && pwInput) {
      toggleBtn.addEventListener("click", () => {
        const isPw = pwInput.type === "password";
        pwInput.type = isPw ? "text" : "password";
        toggleBtn.innerHTML = `<i class="bi ${isPw ? "bi-eye-slash" : "bi-eye"}"></i>`;
      });
    }

    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      alertEl.className = "d-none";
      btn.disabled = true;
      btn.innerHTML = `<span class="spinner-border spinner-border-sm me-2"></span>Signing in...`;

      try {
        const res = await api("/api/admin/login", {
          method: "POST",
          body: JSON.stringify({
            username: form.username.value.trim(),
            password: form.password.value,
          }),
        });
        window.location.href = res.redirect || "/admin";
      } catch (err) {
        alertEl.className = "alert alert-danger border-0 small py-2 mb-3";
        alertEl.innerHTML = `<i class="bi bi-exclamation-triangle-fill me-1"></i>${escapeHTML(err.message)}`;
        btn.disabled = false;
        btn.innerHTML = `<i class="bi bi-box-arrow-in-right me-2"></i>Sign In Securely`;
      }
    });
  }

  // -----------------------------------------------------------------------
  // ADMIN DASHBOARD PAGE
  // -----------------------------------------------------------------------
  function initDashboardPage() {
    if (document.body.getAttribute("data-admin-page") !== "dashboard") return;

    const toastEl = document.getElementById("adminToastAlert");
    const pageTitle = document.getElementById("adminPageTitle");
    const sidebar = document.getElementById("adminSidebar");
    const backdrop = document.getElementById("sidebarBackdrop");
    const refreshBtn = document.getElementById("adminRefreshBtn");

    let departments = [];
    let doctors = [];
    let fees = [];
    let appointments = [];
    let apptStatusFilter = "all";
    let currentSection = "overview";
    let toastTimer;

    function notify(type, message) {
      clearTimeout(toastTimer);
      toastEl.className = `alert alert-${type} alert-dismissible fade show border-0 shadow-sm mb-0`;
      toastEl.innerHTML = `${escapeHTML(message)}<button type="button" class="btn-close" data-bs-dismiss="alert"></button>`;
      toastTimer = setTimeout(() => {
        toastEl.className = "d-none";
      }, 4500);
    }

    // Mobile sidebar controls
    const closeSidebar = () => {
      sidebar.classList.remove("open");
      backdrop.classList.remove("show");
    };
    document.getElementById("sidebarToggleBtn")?.addEventListener("click", () => {
      sidebar.classList.add("open");
      backdrop.classList.add("show");
    });
    document.getElementById("sidebarCloseBtn")?.addEventListener("click", closeSidebar);
    backdrop?.addEventListener("click", closeSidebar);

    // Logout
    document.getElementById("adminLogoutBtn").addEventListener("click", async () => {
      try {
        const res = await api("/api/admin/logout", { method: "POST" });
        window.location.href = res.redirect || "/admin/login";
      } catch (err) {
        notify("danger", err.message);
      }
    });

    // Section switcher
    const titles = {
      overview: "Dashboard Overview",
      appointments: "Appointment Management",
      doctors: "Doctor Management",
      departments: "Department Management",
      fees: "Fee Schedule Management",
    };

    function switchSection(section) {
      currentSection = section;
      document.querySelectorAll(".mg-admin-section").forEach((el) => {
        el.classList.toggle("d-none", el.id !== `section-${section}`);
      });
      document.querySelectorAll(".mg-sidebar-nav .js-admin-section-btn").forEach((btn) => {
        btn.classList.toggle("active", btn.getAttribute("data-section") === section);
      });
      pageTitle.textContent = titles[section] || "Admin Dashboard";
      closeSidebar();
    }

    document.addEventListener("click", (e) => {
      const btn = e.target.closest(".js-admin-section-btn");
      if (btn) switchSection(btn.getAttribute("data-section"));
    });

    // --- Load Overview ---
    async function loadOverview() {
      const data = await api("/api/admin/overview");
      const s = data.stats;
      document.getElementById("kpiTotalAppts").textContent = s.total_appointments;
      document.getElementById("kpiPendingAppts").textContent = s.pending_appointments;
      document.getElementById("kpiApprovedAppts").textContent = s.approved_appointments;
      document.getElementById("kpiTotalDoctors").textContent = s.total_doctors;
      document.getElementById("kpiTotalDepts").textContent = s.total_departments;
      document.getElementById("kpiRegisteredBookings").textContent = s.total_registered_bookings;
      document.getElementById("sidePendingBadge").textContent = s.pending_appointments;

      const recentBody = document.getElementById("overviewRecentBody");
      if (!data.recent_appointments.length) {
        recentBody.innerHTML = `<tr><td colspan="5" class="text-center py-4 text-muted">No appointments booked yet. Share <code>/appointments</code> to test bookings.</td></tr>`;
      } else {
        recentBody.innerHTML = data.recent_appointments
          .map(
            (a) => `
            <tr>
              <td class="ps-4 fw-bold text-primary">${escapeHTML(a.appointment_code)}</td>
              <td><div class="fw-semibold">${escapeHTML(a.patient_name)}</div><div class="text-muted" style="font-size:0.75rem;">${escapeHTML(a.mobile_number)}</div></td>
              <td><div class="fw-semibold">${escapeHTML(a.department_name)}</div><div class="text-muted" style="font-size:0.75rem;">${escapeHTML(a.doctor_name)}</div></td>
              <td>${escapeHTML(a.appointment_date)}<br><span class="text-muted">${escapeHTML(a.time_slot)}</span></td>
              <td class="pe-4 text-end"><span class="badge rounded-pill ${getApptBadge(a.status)}">${escapeHTML(a.status)}</span></td>
            </tr>`
          )
          .join("");
      }

      // Status breakdown bars
      const total = Math.max(1, s.total_appointments);
      const bars = [
        ["Pending", s.pending_appointments, "bg-warning"],
        ["Approved", s.approved_appointments, "bg-success"],
        ["Completed", s.completed_appointments, "bg-primary"],
        ["Rejected", s.rejected_appointments, "bg-danger"],
        ["Cancelled", s.cancelled_appointments, "bg-secondary"],
      ];
      document.getElementById("overviewStatusBars").innerHTML = bars
        .map(([label, val, cls]) => {
          const pct = Math.round((val / total) * 100);
          return `
            <div>
              <div class="d-flex justify-content-between small fw-semibold mb-1">
                <span>${label}</span>
                <span>${val} (${s.total_appointments ? pct : 0}%)</span>
              </div>
              <div class="progress" style="height:8px;">
                <div class="progress-bar ${cls}" style="width:${s.total_appointments ? pct : 0}%"></div>
              </div>
            </div>`;
        })
        .join("");
    }

    // --- Load Appointments ---
    async function loadAppointments() {
      const q = document.getElementById("adminApptSearch").value.trim();
      const dt = document.getElementById("adminApptDate").value;
      const dept = document.getElementById("adminApptDept").value;
      const params = new URLSearchParams();
      if (q) params.set("q", q);
      if (dt) params.set("date", dt);
      if (dept && dept !== "all") params.set("department", dept);
      if (apptStatusFilter !== "all") params.set("status", apptStatusFilter);

      const data = await api(`/api/admin/appointments?${params.toString()}`);
      appointments = data.appointments;
      document.getElementById("adminApptCount").textContent = `${data.count} appointment${data.count === 1 ? "" : "s"}`;

      const body = document.getElementById("adminAppointmentsBody");
      if (!appointments.length) {
        body.innerHTML = `<tr><td colspan="6" class="text-center py-4 text-muted">No matching appointments found.</td></tr>`;
        return;
      }

      body.innerHTML = appointments
        .map(
          (a) => `
          <tr>
            <td class="ps-4 fw-bold text-primary text-nowrap">${escapeHTML(a.appointment_code)}</td>
            <td>
              <div class="fw-semibold">${escapeHTML(a.patient_name)}</div>
              <div class="text-muted" style="font-size:0.74rem;">${escapeHTML(a.mobile_number)} · ${escapeHTML(a.email)}</div>
              <div class="text-muted text-truncate" style="font-size:0.72rem; max-width:200px;" title="${escapeHTML(a.reason)}">${escapeHTML(a.reason)}</div>
            </td>
            <td>
              <div class="fw-semibold">${escapeHTML(a.department_name)}</div>
              <div class="text-muted" style="font-size:0.74rem;">${escapeHTML(a.doctor_name)}</div>
            </td>
            <td class="text-nowrap">
              <div class="fw-semibold">${escapeHTML(a.appointment_date)}</div>
              <div class="text-muted">${escapeHTML(a.time_slot)}</div>
            </td>
            <td>
              <span class="badge rounded-pill ${getApptBadge(a.status)}">${escapeHTML(a.status)}</span>
              ${a.admin_notes ? `<div class="text-muted mt-1" style="font-size:0.7rem; max-width:140px;" title="${escapeHTML(a.admin_notes)}"><i class="bi bi-chat-left-text"></i> Note added</div>` : ""}
            </td>
            <td class="text-end pe-4 text-nowrap">
              <div class="btn-group btn-group-sm" role="group">
                <button type="button" class="btn btn-outline-success js-appt-act" data-id="${a.id}" data-status="Approved" title="Approve"><i class="bi bi-check-lg"></i></button>
                <button type="button" class="btn btn-outline-danger js-appt-act" data-id="${a.id}" data-status="Rejected" title="Reject"><i class="bi bi-x-lg"></i></button>
                <button type="button" class="btn btn-outline-primary js-appt-act" data-id="${a.id}" data-status="Completed" title="Mark Completed"><i class="bi bi-check2-all"></i></button>
                <button type="button" class="btn btn-outline-secondary js-appt-act" data-id="${a.id}" data-status="Cancelled" title="Cancel"><i class="bi bi-slash-circle"></i></button>
                <button type="button" class="btn btn-outline-dark js-appt-note" data-id="${a.id}" title="Edit Status / Remarks"><i class="bi bi-pencil"></i></button>
              </div>
            </td>
          </tr>`
        )
        .join("");
    }

    // --- Load Departments ---
    async function loadDepartments() {
      const data = await api("/api/departments");
      departments = data.departments;
      document.getElementById("adminDeptCount").textContent = `${departments.length} departments in SQLite`;

      // Populate department dropdowns across dashboard
      const apptDeptSel = document.getElementById("adminApptDept");
      const currentApptDept = apptDeptSel.value;
      apptDeptSel.innerHTML =
        `<option value="all">All Departments</option>` +
        departments.map((d) => `<option value="${escapeHTML(d.name)}">${escapeHTML(d.name)}</option>`).join("");
      apptDeptSel.value = currentApptDept || "all";

      const docDeptSel = document.getElementById("docDeptId");
      docDeptSel.innerHTML = departments.map((d) => `<option value="${d.id}">${escapeHTML(d.name)}</option>`).join("");

      const body = document.getElementById("adminDepartmentsBody");
      body.innerHTML = departments
        .map(
          (d) => `
          <tr>
            <td class="ps-4">
              <div class="fw-bold"><i class="bi ${escapeHTML(d.icon)} text-primary me-1"></i>${escapeHTML(d.name)}</div>
              <div class="text-muted" style="font-size:0.74rem;">${escapeHTML(d.phone_ext)} · ${escapeHTML(d.wing)}</div>
            </td>
            <td><span class="mg-badge-floor">${escapeHTML(d.floor_label)}</span> <span class="mg-badge-room">Room ${escapeHTML(d.room_number)}</span></td>
            <td><div>${escapeHTML(d.opd_timings)}</div><div class="text-muted" style="font-size:0.74rem;">${escapeHTML(d.available_days)}</div></td>
            <td>${escapeHTML(d.primary_doctor)}</td>
            <td class="fw-bold" style="color:var(--mg-teal-dark);">${formatINR(d.consultation_fee)}</td>
            <td class="text-end pe-4 text-nowrap">
              <button type="button" class="btn btn-outline-primary btn-sm js-dept-edit" data-id="${d.id}" title="Edit"><i class="bi bi-pencil"></i></button>
              <button type="button" class="btn btn-outline-danger btn-sm js-dept-del" data-id="${d.id}" data-name="${escapeHTML(d.name)}" title="Delete"><i class="bi bi-trash"></i></button>
            </td>
          </tr>`
        )
        .join("");
    }

    // --- Load Doctors ---
    async function loadDoctors() {
      const q = document.getElementById("adminDoctorSearch").value.trim();
      const data = await api(`/api/doctors${q ? `?q=${encodeURIComponent(q)}` : ""}`);
      doctors = data.doctors;

      const body = document.getElementById("adminDoctorsBody");
      if (!doctors.length) {
        body.innerHTML = `<tr><td colspan="6" class="text-center py-4 text-muted">No doctors found.</td></tr>`;
        return;
      }

      const statusOpts = ["Available Today", "Afternoon OPD", "Limited Slots", "On Call"];
      body.innerHTML = doctors
        .map(
          (doc) => `
          <tr>
            <td class="ps-4">
              <div class="fw-bold">${escapeHTML(doc.name)}</div>
              <div class="text-muted" style="font-size:0.74rem;">${escapeHTML(doc.specialization)} · ${escapeHTML(doc.qualification)}</div>
            </td>
            <td><div class="fw-semibold">${escapeHTML(doc.department_name)}</div><div class="text-muted" style="font-size:0.74rem;">${escapeHTML(doc.floor_label)} · Room ${escapeHTML(doc.room_number)}</div></td>
            <td><div>${escapeHTML(doc.available_days)}</div><div class="text-muted" style="font-size:0.74rem;">${escapeHTML(doc.opd_timings)}</div></td>
            <td class="fw-bold" style="color:var(--mg-teal-dark);">${formatINR(doc.consultation_fee)}</td>
            <td>
              <select class="form-select form-select-sm shadow-none js-doc-quick-status" data-id="${doc.id}" style="min-width:140px;">
                ${statusOpts.map((st) => `<option value="${st}" ${doc.availability_status === st ? "selected" : ""}>${st}</option>`).join("")}
              </select>
            </td>
            <td class="text-end pe-4 text-nowrap">
              <button type="button" class="btn btn-outline-primary btn-sm js-doc-edit" data-id="${doc.id}" title="Edit"><i class="bi bi-pencil"></i></button>
              <button type="button" class="btn btn-outline-danger btn-sm js-doc-del" data-id="${doc.id}" data-name="${escapeHTML(doc.name)}" title="Delete"><i class="bi bi-trash"></i></button>
            </td>
          </tr>`
        )
        .join("");
    }

    // --- Load Fees ---
    async function loadFees() {
      const data = await api("/api/fees");
      fees = data.fees;
      document.getElementById("adminFeeCount").textContent = `${fees.length} demo fee services`;

      const body = document.getElementById("adminFeesBody");
      body.innerHTML = fees
        .map(
          (f) => `
          <tr>
            <td class="ps-4">
              <div class="fw-bold">${escapeHTML(f.name)} ${f.is_featured ? '<span class="badge bg-info-subtle text-primary ms-1">Featured</span>' : ""}</div>
              <div class="text-muted" style="font-size:0.74rem;">${escapeHTML(f.description)}</div>
            </td>
            <td><span class="badge bg-light text-dark border">${escapeHTML(f.category)}</span></td>
            <td>${escapeHTML(f.floor_label)} · ${escapeHTML(f.department_name)}</td>
            <td class="fw-bold" style="color:var(--mg-teal-dark);">${formatINR(f.price)} <span class="text-muted fw-normal">${escapeHTML(f.unit)}</span></td>
            <td class="text-end pe-4 text-nowrap">
              <button type="button" class="btn btn-outline-primary btn-sm js-fee-edit" data-id="${f.id}" title="Edit"><i class="bi bi-pencil"></i></button>
              <button type="button" class="btn btn-outline-danger btn-sm js-fee-del" data-id="${f.id}" data-name="${escapeHTML(f.name)}" title="Delete"><i class="bi bi-trash"></i></button>
            </td>
          </tr>`
        )
        .join("");
    }

    async function refreshAll() {
      try {
        await loadDepartments();
        await Promise.all([loadOverview(), loadAppointments(), loadDoctors(), loadFees()]);
      } catch (err) {
        notify("danger", err.message);
      }
    }

    refreshBtn.addEventListener("click", async () => {
      await refreshAll();
      notify("info", "Dashboard refreshed from SQLite.");
    });

    // --- Appointment Filters & Actions ---
    document.getElementById("adminApptSearch").addEventListener("input", () => loadAppointments().catch((e) => notify("danger", e.message)));
    document.getElementById("adminApptDate").addEventListener("change", () => loadAppointments().catch((e) => notify("danger", e.message)));
    document.getElementById("adminApptDept").addEventListener("change", () => loadAppointments().catch((e) => notify("danger", e.message)));
    document.getElementById("adminApptClearFilters").addEventListener("click", () => {
      document.getElementById("adminApptSearch").value = "";
      document.getElementById("adminApptDate").value = "";
      document.getElementById("adminApptDept").value = "all";
      apptStatusFilter = "all";
      document.querySelectorAll(".js-admin-status-filter").forEach((b) => b.classList.toggle("active", b.getAttribute("data-status") === "all"));
      loadAppointments().catch((e) => notify("danger", e.message));
    });
    document.querySelectorAll(".js-admin-status-filter").forEach((btn) => {
      btn.addEventListener("click", () => {
        apptStatusFilter = btn.getAttribute("data-status");
        document.querySelectorAll(".js-admin-status-filter").forEach((b) => b.classList.remove("active"));
        btn.classList.add("active");
        loadAppointments().catch((e) => notify("danger", e.message));
      });
    });

    const noteModal = bootstrap.Modal.getOrCreateInstance(document.getElementById("apptNoteModal"));
    document.getElementById("apptNoteForm").addEventListener("submit", async (e) => {
      e.preventDefault();
      const id = document.getElementById("noteApptId").value;
      const status = document.getElementById("noteApptStatus").value;
      const admin_notes = document.getElementById("noteApptText").value.trim();
      try {
        const res = await api(`/api/admin/appointments/${id}/status`, {
          method: "PATCH",
          body: JSON.stringify({ status, admin_notes }),
        });
        noteModal.hide();
        notify("success", res.message);
        await Promise.all([loadOverview(), loadAppointments()]);
      } catch (err) {
        notify("danger", err.message);
      }
    });

    // --- Doctor Modal & CRUD ---
    const doctorModal = bootstrap.Modal.getOrCreateInstance(document.getElementById("doctorModal"));
    const doctorForm = document.getElementById("doctorForm");
    document.getElementById("adminDoctorSearch").addEventListener("input", () => loadDoctors().catch((e) => notify("danger", e.message)));
    document.getElementById("btnAddDoctor").addEventListener("click", () => {
      doctorForm.reset();
      document.getElementById("docId").value = "";
      document.getElementById("doctorModalTitle").textContent = "Add New Doctor";
      doctorModal.show();
    });
    doctorForm.addEventListener("submit", async (e) => {
      e.preventDefault();
      const id = document.getElementById("docId").value;
      const payload = {
        name: document.getElementById("docName").value.trim(),
        qualification: document.getElementById("docQual").value.trim(),
        specialization: document.getElementById("docSpec").value.trim(),
        department_id: Number(document.getElementById("docDeptId").value),
        floor_number: Number(document.getElementById("docFloor").value),
        room_number: document.getElementById("docRoom").value.trim(),
        consultation_fee: Number(document.getElementById("docFee").value),
        available_days: document.getElementById("docDays").value.trim(),
        opd_timings: document.getElementById("docTimings").value.trim(),
        availability_status: document.getElementById("docStatus").value,
        experience_years: Number(document.getElementById("docExp").value),
        languages: document.getElementById("docLangs").value.trim(),
      };
      try {
        const res = await api(id ? `/api/admin/doctors/${id}` : "/api/admin/doctors", {
          method: id ? "PUT" : "POST",
          body: JSON.stringify(payload),
        });
        doctorModal.hide();
        notify("success", res.message);
        await Promise.all([loadDoctors(), loadOverview()]);
      } catch (err) {
        notify("danger", err.message);
      }
    });

    // --- Department Modal & CRUD ---
    const deptModal = bootstrap.Modal.getOrCreateInstance(document.getElementById("departmentModal"));
    const deptForm = document.getElementById("departmentForm");
    document.getElementById("btnAddDepartment").addEventListener("click", () => {
      deptForm.reset();
      document.getElementById("deptEditId").value = "";
      document.getElementById("deptFormModalTitle").textContent = "Add New Department";
      deptModal.show();
    });
    deptForm.addEventListener("submit", async (e) => {
      e.preventDefault();
      const id = document.getElementById("deptEditId").value;
      const payload = {
        name: document.getElementById("deptName").value.trim(),
        floor_number: Number(document.getElementById("deptFloor").value),
        room_number: document.getElementById("deptRoom").value.trim(),
        wing: document.getElementById("deptWing").value.trim(),
        consultation_fee: Number(document.getElementById("deptFee").value),
        phone_ext: document.getElementById("deptExt").value.trim(),
        opd_timings: document.getElementById("deptTimings").value.trim(),
        available_days: document.getElementById("deptDays").value.trim(),
        primary_doctor: document.getElementById("deptPrimaryDoc").value.trim(),
        icon: document.getElementById("deptIcon").value.trim(),
        services: document.getElementById("deptServices").value.trim(),
        description: document.getElementById("deptDesc").value.trim(),
      };
      try {
        const res = await api(id ? `/api/admin/departments/${id}` : "/api/admin/departments", {
          method: id ? "PUT" : "POST",
          body: JSON.stringify(payload),
        });
        deptModal.hide();
        notify("success", res.message);
        await Promise.all([loadDepartments(), loadDoctors(), loadOverview()]);
      } catch (err) {
        notify("danger", err.message);
      }
    });

    // --- Fee Modal & CRUD ---
    const feeModal = bootstrap.Modal.getOrCreateInstance(document.getElementById("feeModal"));
    const feeForm = document.getElementById("feeForm");
    document.getElementById("btnAddFee").addEventListener("click", () => {
      feeForm.reset();
      document.getElementById("feeEditId").value = "";
      document.getElementById("feeModalTitle").textContent = "Add New Service Fee";
      feeModal.show();
    });
    feeForm.addEventListener("submit", async (e) => {
      e.preventDefault();
      const id = document.getElementById("feeEditId").value;
      const payload = {
        name: document.getElementById("feeName").value.trim(),
        category: document.getElementById("feeCategory").value,
        price: Number(document.getElementById("feePrice").value),
        unit: document.getElementById("feeUnit").value.trim(),
        floor_number: Number(document.getElementById("feeFloor").value),
        department_name: document.getElementById("feeDeptName").value.trim(),
        description: document.getElementById("feeDesc").value.trim(),
        prep_note: document.getElementById("feePrep").value.trim(),
        is_featured: document.getElementById("feeFeatured").checked,
      };
      try {
        const res = await api(id ? `/api/admin/fees/${id}` : "/api/admin/fees", {
          method: id ? "PUT" : "POST",
          body: JSON.stringify(payload),
        });
        feeModal.hide();
        notify("success", res.message);
        await loadFees();
      } catch (err) {
        notify("danger", err.message);
      }
    });

    // --- Delegated Table Click / Change Actions ---
    document.addEventListener("click", async (e) => {
      const apptAct = e.target.closest(".js-appt-act");
      if (apptAct) {
        const id = apptAct.getAttribute("data-id");
        const status = apptAct.getAttribute("data-status");
        try {
          const res = await api(`/api/admin/appointments/${id}/status`, {
            method: "PATCH",
            body: JSON.stringify({ status }),
          });
          notify("success", res.message);
          await Promise.all([loadOverview(), loadAppointments()]);
        } catch (err) {
          notify("danger", err.message);
        }
        return;
      }

      const apptNote = e.target.closest(".js-appt-note");
      if (apptNote) {
        const a = appointments.find((x) => String(x.id) === apptNote.getAttribute("data-id"));
        if (!a) return;
        document.getElementById("noteApptId").value = a.id;
        document.getElementById("noteApptStatus").value = a.status;
        document.getElementById("noteApptText").value = a.admin_notes || "";
        document.getElementById("noteApptMeta").innerHTML = `<strong>${escapeHTML(a.appointment_code)}</strong> · ${escapeHTML(a.patient_name)}<br>${escapeHTML(a.department_name)} · ${escapeHTML(a.doctor_name)} (${escapeHTML(a.appointment_date)} at ${escapeHTML(a.time_slot)})`;
        noteModal.show();
        return;
      }

      const docEdit = e.target.closest(".js-doc-edit");
      if (docEdit) {
        const d = doctors.find((x) => String(x.id) === docEdit.getAttribute("data-id"));
        if (!d) return;
        document.getElementById("docId").value = d.id;
        document.getElementById("docName").value = d.name;
        document.getElementById("docQual").value = d.qualification;
        document.getElementById("docSpec").value = d.specialization;
        document.getElementById("docDeptId").value = d.department_id;
        document.getElementById("docFloor").value = d.floor_number;
        document.getElementById("docRoom").value = d.room_number;
        document.getElementById("docFee").value = d.consultation_fee;
        document.getElementById("docDays").value = d.available_days;
        document.getElementById("docTimings").value = d.opd_timings;
        document.getElementById("docStatus").value = d.availability_status;
        document.getElementById("docExp").value = d.experience_years;
        document.getElementById("docLangs").value = d.languages;
        document.getElementById("doctorModalTitle").textContent = `Edit ${d.name}`;
        doctorModal.show();
        return;
      }

      const docDel = e.target.closest(".js-doc-del");
      if (docDel) {
        const id = docDel.getAttribute("data-id");
        const name = docDel.getAttribute("data-name");
        if (!confirm(`Delete doctor "${name}"?`)) return;
        try {
          const res = await api(`/api/admin/doctors/${id}`, { method: "DELETE" });
          notify("success", res.message);
          await Promise.all([loadDoctors(), loadOverview()]);
        } catch (err) {
          notify("danger", err.message);
        }
        return;
      }

      const deptEdit = e.target.closest(".js-dept-edit");
      if (deptEdit) {
        const d = departments.find((x) => String(x.id) === deptEdit.getAttribute("data-id"));
        if (!d) return;
        document.getElementById("deptEditId").value = d.id;
        document.getElementById("deptName").value = d.name;
        document.getElementById("deptFloor").value = d.floor_number;
        document.getElementById("deptRoom").value = d.room_number;
        document.getElementById("deptWing").value = d.wing;
        document.getElementById("deptFee").value = d.consultation_fee;
        document.getElementById("deptExt").value = d.phone_ext;
        document.getElementById("deptTimings").value = d.opd_timings;
        document.getElementById("deptDays").value = d.available_days;
        document.getElementById("deptPrimaryDoc").value = d.primary_doctor;
        document.getElementById("deptIcon").value = d.icon;
        document.getElementById("deptServices").value = (d.services || []).join(", ");
        document.getElementById("deptDesc").value = d.description;
        document.getElementById("deptFormModalTitle").textContent = `Edit ${d.name}`;
        deptModal.show();
        return;
      }

      const deptDel = e.target.closest(".js-dept-del");
      if (deptDel) {
        const id = deptDel.getAttribute("data-id");
        const name = deptDel.getAttribute("data-name");
        if (!confirm(`Delete department "${name}"?`)) return;
        try {
          const res = await api(`/api/admin/departments/${id}`, { method: "DELETE" });
          notify("success", res.message);
          await Promise.all([loadDepartments(), loadOverview()]);
        } catch (err) {
          notify("danger", err.message);
        }
        return;
      }

      const feeEdit = e.target.closest(".js-fee-edit");
      if (feeEdit) {
        const f = fees.find((x) => String(x.id) === feeEdit.getAttribute("data-id"));
        if (!f) return;
        document.getElementById("feeEditId").value = f.id;
        document.getElementById("feeName").value = f.name;
        document.getElementById("feeCategory").value = f.category;
        document.getElementById("feePrice").value = f.price;
        document.getElementById("feeUnit").value = f.unit;
        document.getElementById("feeFloor").value = f.floor_number;
        document.getElementById("feeDeptName").value = f.department_name;
        document.getElementById("feeDesc").value = f.description;
        document.getElementById("feePrep").value = f.prep_note;
        document.getElementById("feeFeatured").checked = Boolean(f.is_featured);
        document.getElementById("feeModalTitle").textContent = `Edit ${f.name}`;
        feeModal.show();
        return;
      }

      const feeDel = e.target.closest(".js-fee-del");
      if (feeDel) {
        const id = feeDel.getAttribute("data-id");
        const name = feeDel.getAttribute("data-name");
        if (!confirm(`Delete fee service "${name}"?`)) return;
        try {
          const res = await api(`/api/admin/fees/${id}`, { method: "DELETE" });
          notify("success", res.message);
          await loadFees();
        } catch (err) {
          notify("danger", err.message);
        }
      }
    });

    // Quick doctor availability change
    document.addEventListener("change", async (e) => {
      const sel = e.target.closest(".js-doc-quick-status");
      if (!sel) return;
      const id = sel.getAttribute("data-id");
      const availability_status = sel.value;
      try {
        const res = await api(`/api/admin/doctors/${id}/availability`, {
          method: "PATCH",
          body: JSON.stringify({ availability_status }),
        });
        notify("success", res.message);
      } catch (err) {
        notify("danger", err.message);
        loadDoctors();
      }
    });

    refreshAll();
  }

  document.addEventListener("DOMContentLoaded", () => {
    initLoginPage();
    initDashboardPage();
  });
})();
