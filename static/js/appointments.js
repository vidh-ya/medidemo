/**
 * MediGuide – Patient Appointment Booking & Status Checker
 * Connects to /api/departments, /api/doctors, /api/appointments/*
 */

(() => {
  "use strict";

  const formatINR = (amount) => "₹" + (Number(amount) || 0).toLocaleString("en-IN");

  const escapeHTML = (str) =>
    String(str ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");

  const getStatusBadgeClass = (status) => {
    const s = String(status || "").toLowerCase();
    if (s === "approved") return "mg-appt-approved";
    if (s === "rejected") return "mg-appt-rejected";
    if (s === "completed") return "mg-appt-completed";
    if (s === "cancelled") return "mg-appt-cancelled";
    return "mg-appt-pending";
  };

  async function fetchJSON(url, options = {}) {
    const res = await fetch(url, {
      headers: { Accept: "application/json", ...(options.headers || {}) },
      ...options,
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok) throw new Error(data.message || `Request failed (${res.status})`);
    return data;
  }

  function showAlert(el, type, html) {
    if (!el) return;
    el.className = `alert alert-${type} border-0 shadow-sm mb-0`;
    el.innerHTML = html;
  }

  function hideAlert(el) {
    if (!el) return;
    el.className = "d-none";
    el.innerHTML = "";
  }

  function getTodayLocalISO() {
    const d = new Date();
    const y = d.getFullYear();
    const m = String(d.getMonth() + 1).padStart(2, "0");
    const day = String(d.getDate()).padStart(2, "0");
    return `${y}-${m}-${day}`;
  }

  async function initAppointmentsPage() {
    const deptSelect = document.getElementById("apptDepartment");
    const docSelect = document.getElementById("apptDoctor");
    const dateInput = document.getElementById("apptDate");
    const slotInput = document.getElementById("apptTimeSlot");
    const slotGrid = document.getElementById("timeSlotGrid");
    const slotBadge = document.getElementById("selectedSlotBadge");
    const summaryEl = document.getElementById("liveBookingSummary");
    const form = document.getElementById("appointmentForm");
    const formAlert = document.getElementById("bookingFormAlert");
    const submitBtn = document.getElementById("bookingSubmitBtn");
    const resetBtn = document.getElementById("bookingResetBtn");
    const confirmCard = document.getElementById("bookingConfirmationCard");
    const formSection = document.getElementById("bookingFormSection");

    const statusForm = document.getElementById("statusLookupForm");
    const statusInput = document.getElementById("statusCodeInput");
    const statusAlert = document.getElementById("statusLookupAlert");
    const statusResult = document.getElementById("statusResultCard");

    let departments = [];
    let doctors = [];

    const urlParams = new URLSearchParams(window.location.search);
    const presetDeptId = urlParams.get("department_id");
    const presetDocId = urlParams.get("doctor_id");
    const presetCode = urlParams.get("code");

    // Set date min & max
    const todayISO = getTodayLocalISO();
    const maxDate = new Date();
    maxDate.setDate(maxDate.getDate() + 90);
    const maxISO = `${maxDate.getFullYear()}-${String(maxDate.getMonth() + 1).padStart(2, "0")}-${String(maxDate.getDate()).padStart(2, "0")}`;
    dateInput.min = todayISO;
    dateInput.max = maxISO;
    dateInput.value = todayISO;

    // Auto-switch to Status tab if hash is #status or ?code= is present
    if (window.location.hash === "#status" || presetCode) {
      const statusTabBtn = document.getElementById("tab-status-btn");
      if (statusTabBtn) bootstrap.Tab.getOrCreateInstance(statusTabBtn).show();
    }

    function updateSummary() {
      const dept = departments.find((d) => String(d.id) === String(deptSelect.value));
      const doc = doctors.find((d) => String(d.id) === String(docSelect.value));
      const slot = slotInput.value;
      const dt = dateInput.value;

      if (!dept) {
        summaryEl.innerHTML = `<p class="mb-0">Select a department and doctor to preview room location, OPD hours, and sample consultation fee.</p>`;
        return;
      }

      summaryEl.innerHTML = `
        <div class="d-grid gap-2">
          <div class="d-flex justify-content-between"><span class="text-muted">Department</span><strong class="text-dark">${escapeHTML(dept.name)}</strong></div>
          <div class="d-flex justify-content-between"><span class="text-muted">Location</span><strong class="text-dark">${escapeHTML(dept.floor_label)} · Room ${escapeHTML(dept.room_number)}</strong></div>
          ${
            doc
              ? `
              <div class="d-flex justify-content-between"><span class="text-muted">Doctor</span><strong class="text-dark text-end">${escapeHTML(doc.name)}</strong></div>
              <div class="d-flex justify-content-between"><span class="text-muted">Availability</span><strong class="text-dark">${escapeHTML(doc.availability_status)}</strong></div>
              <div class="d-flex justify-content-between"><span class="text-muted">OPD Hours</span><strong class="text-dark text-end">${escapeHTML(doc.opd_timings)}</strong></div>
              <div class="d-flex justify-content-between align-items-center pt-2 border-top mt-1">
                <span class="text-muted">Demo Consult Fee</span>
                <span class="mg-badge-fee">${formatINR(doc.consultation_fee)}</span>
              </div>`
              : `<div class="text-muted fst-italic">Select a doctor to view fee &amp; slots.</div>`
          }
          ${dt ? `<div class="d-flex justify-content-between"><span class="text-muted">Date</span><strong class="text-dark">${escapeHTML(dt)}</strong></div>` : ""}
          ${slot ? `<div class="d-flex justify-content-between"><span class="text-muted">Time Slot</span><strong class="text-primary">${escapeHTML(slot)}</strong></div>` : ""}
        </div>`;
    }

    function clearSelectedSlot() {
      slotInput.value = "";
      slotBadge.className = "p-2 px-3 rounded-3 border bg-light small text-muted";
      slotBadge.textContent = "No time slot selected yet";
    }

    async function loadSlots() {
      clearSelectedSlot();
      const docId = docSelect.value;
      const dt = dateInput.value;
      if (!docId || !dt) {
        slotGrid.innerHTML = `<span class="small text-muted">Pick a department, doctor, and date above to load available time slots.</span>`;
        updateSummary();
        return;
      }
      slotGrid.innerHTML = `<div class="small text-muted"><span class="spinner-border spinner-border-sm me-2 text-primary"></span>Checking available slots...</div>`;
      try {
        const data = await fetchJSON(`/api/appointments/slots?doctor_id=${encodeURIComponent(docId)}&date=${encodeURIComponent(dt)}`);
        slotGrid.innerHTML = data.slots
          .map(
            (s) => `
            <button
              type="button"
              class="mg-slot-btn js-pick-slot"
              data-slot="${escapeHTML(s.time_slot)}"
              ${s.available ? "" : 'disabled title="Already booked"'}
            >${escapeHTML(s.time_slot)}${s.available ? "" : '<div style="font-size:0.65rem;font-weight:600;">Booked</div>'}</button>`
          )
          .join("");

        slotGrid.querySelectorAll(".js-pick-slot:not(:disabled)").forEach((btn) => {
          btn.addEventListener("click", () => {
            slotGrid.querySelectorAll(".js-pick-slot").forEach((b) => b.classList.remove("selected"));
            btn.classList.add("selected");
            const picked = btn.getAttribute("data-slot");
            slotInput.value = picked;
            slotBadge.className = "p-2 px-3 rounded-3 border small fw-bold";
            slotBadge.style.background = "var(--mg-primary-soft)";
            slotBadge.style.color = "var(--mg-primary-dark)";
            slotBadge.innerHTML = `<i class="bi bi-clock-fill me-1"></i>${escapeHTML(picked)} selected`;
            updateSummary();
          });
        });
      } catch (err) {
        slotGrid.innerHTML = `<span class="small text-danger">${escapeHTML(err.message)}</span>`;
      }
      updateSummary();
    }

    function populateDoctors(deptId, selectDocId = null) {
      const filtered = doctors.filter((d) => String(d.department_id) === String(deptId));
      if (!deptId || !filtered.length) {
        docSelect.innerHTML = `<option value="">${deptId ? "No doctors listed for this department" : "Select department first"}</option>`;
        docSelect.disabled = true;
        clearSelectedSlot();
        slotGrid.innerHTML = `<span class="small text-muted">Pick a department, doctor, and date above to load available time slots.</span>`;
        updateSummary();
        return;
      }
      docSelect.disabled = false;
      docSelect.innerHTML =
        `<option value="">-- Choose a doctor --</option>` +
        filtered
          .map(
            (d) => `<option value="${d.id}">${escapeHTML(d.name)} — ${escapeHTML(d.availability_status)} (${formatINR(d.consultation_fee)})</option>`
          )
          .join("");

      if (selectDocId && filtered.some((d) => String(d.id) === String(selectDocId))) {
        docSelect.value = selectDocId;
      }
      loadSlots();
    }

    // Load departments & doctors in parallel
    try {
      const [deptRes, docRes] = await Promise.all([fetchJSON("/api/departments"), fetchJSON("/api/doctors")]);
      departments = deptRes.departments || [];
      doctors = docRes.doctors || [];

      deptSelect.innerHTML =
        `<option value="">-- Choose a department --</option>` +
        departments
          .map((d) => `<option value="${d.id}">${escapeHTML(d.name)} (${escapeHTML(d.floor_label)} · Room ${escapeHTML(d.room_number)})</option>`)
          .join("");

      // Handle deep link ?doctor_id=... or ?department_id=...
      if (presetDocId) {
        const docMatch = doctors.find((d) => String(d.id) === String(presetDocId));
        if (docMatch) {
          deptSelect.value = docMatch.department_id;
          populateDoctors(docMatch.department_id, docMatch.id);
        }
      } else if (presetDeptId && departments.some((d) => String(d.id) === String(presetDeptId))) {
        deptSelect.value = presetDeptId;
        populateDoctors(presetDeptId);
      }
    } catch (err) {
      showAlert(formAlert, "danger", `<i class="bi bi-exclamation-triangle-fill me-2"></i>${escapeHTML(err.message)}`);
    }

    deptSelect.addEventListener("change", () => populateDoctors(deptSelect.value));
    docSelect.addEventListener("change", loadSlots);
    dateInput.addEventListener("change", loadSlots);

    if (resetBtn) {
      resetBtn.addEventListener("click", () => {
        setTimeout(() => {
          dateInput.value = todayISO;
          populateDoctors("");
          hideAlert(formAlert);
        }, 0);
      });
    }

    // Submit appointment booking
    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      hideAlert(formAlert);

      if (!slotInput.value) {
        showAlert(formAlert, "warning", `<i class="bi bi-clock me-2"></i>Please choose an available time slot before submitting.`);
        return;
      }

      const payload = {
        department_id: Number(deptSelect.value),
        doctor_id: Number(docSelect.value),
        appointment_date: dateInput.value,
        time_slot: slotInput.value,
        patient_name: form.patient_name.value.trim(),
        mobile_number: form.mobile_number.value.trim(),
        email: form.email.value.trim(),
        reason: form.reason.value.trim(),
      };

      submitBtn.disabled = true;
      submitBtn.innerHTML = `<span class="spinner-border spinner-border-sm me-2"></span>Submitting...`;

      try {
        const res = await fetchJSON("/api/appointments", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(payload),
        });
        const a = res.appointment;

        confirmCard.classList.remove("d-none");
        formSection.classList.add("d-none");
        confirmCard.innerHTML = `
          <div class="text-center mb-4">
            <div class="mg-icon-box mg-icon-teal mx-auto mb-3" style="width:64px; height:64px; font-size:2rem;">
              <i class="bi bi-check-circle-fill"></i>
            </div>
            <span class="badge rounded-pill mg-appt-pending px-3 py-2 mb-2">Status: ${escapeHTML(a.status)}</span>
            <h3 class="fw-800 mb-1">Appointment Request Confirmed!</h3>
            <p class="text-muted mb-0">Save your unique Appointment ID below to check status updates anytime.</p>
          </div>

          <div class="p-3 p-md-4 rounded-4 bg-light border text-center mb-4">
            <div class="small text-muted fw-semibold text-uppercase" style="letter-spacing:0.06em;">Unique Appointment ID</div>
            <div class="display-6 fw-800 text-primary my-1" id="confirmedCode">${escapeHTML(a.appointment_code)}</div>
            <button type="button" class="btn btn-mg-outline btn-sm mt-2" id="copyApptCodeBtn">
              <i class="bi bi-clipboard me-1"></i>Copy Appointment ID
            </button>
          </div>

          <div class="row g-3 mb-4 small">
            <div class="col-md-6"><div class="p-3 rounded-3 border bg-white"><strong>Patient:</strong> ${escapeHTML(a.patient_name)}<br><strong>Mobile:</strong> ${escapeHTML(a.mobile_number)}<br><strong>Email:</strong> ${escapeHTML(a.email)}</div></div>
            <div class="col-md-6"><div class="p-3 rounded-3 border bg-white"><strong>Department:</strong> ${escapeHTML(a.department_name)}<br><strong>Doctor:</strong> ${escapeHTML(a.doctor_name)}<br><strong>Location:</strong> ${escapeHTML(a.floor_label)} · Room ${escapeHTML(a.room_number)}</div></div>
            <div class="col-md-6"><div class="p-3 rounded-3 border bg-white"><strong>Date:</strong> ${escapeHTML(a.appointment_date)}<br><strong>Time Slot:</strong> ${escapeHTML(a.time_slot)}</div></div>
            <div class="col-md-6"><div class="p-3 rounded-3 border bg-white"><strong>Demo Consult Fee:</strong> ${formatINR(a.consultation_fee)}<br><strong>Reason:</strong> ${escapeHTML(a.reason)}</div></div>
          </div>

          <div class="d-flex flex-wrap justify-content-center gap-2 no-print">
            <button type="button" class="btn btn-mg-teal" id="goCheckStatusBtn">
              <i class="bi bi-search me-1"></i>Check Appointment Status
            </button>
            <button type="button" class="btn btn-mg-outline" onclick="window.print()">
              <i class="bi bi-printer me-1"></i>Print Slip
            </button>
            <button type="button" class="btn btn-mg-primary" id="bookAnotherBtn">
              <i class="bi bi-calendar-plus me-1"></i>Book Another
            </button>
          </div>`;

        document.getElementById("copyApptCodeBtn").addEventListener("click", (ev) => {
          navigator.clipboard?.writeText(a.appointment_code).catch(() => {});
          ev.currentTarget.innerHTML = `<i class="bi bi-check2 me-1"></i>Copied!`;
        });
        document.getElementById("goCheckStatusBtn").addEventListener("click", () => {
          statusInput.value = a.appointment_code;
          bootstrap.Tab.getOrCreateInstance(document.getElementById("tab-status-btn")).show();
          lookupStatus(a.appointment_code);
        });
        document.getElementById("bookAnotherBtn").addEventListener("click", () => {
          confirmCard.classList.add("d-none");
          formSection.classList.remove("d-none");
          form.reset();
          dateInput.value = todayISO;
          populateDoctors("");
        });
        window.scrollTo({ top: 0, behavior: "smooth" });
      } catch (err) {
        showAlert(formAlert, "danger", `<i class="bi bi-exclamation-triangle-fill me-2"></i>${escapeHTML(err.message)}`);
        if (err.message.toLowerCase().includes("already booked")) {
          loadSlots();
        }
      } finally {
        submitBtn.disabled = false;
        submitBtn.innerHTML = `<i class="bi bi-check2-circle me-2"></i>Submit Appointment Request`;
      }
    });

    // Status lookup logic
    async function lookupStatus(codeInput) {
      const code = String(codeInput || "").trim().toUpperCase();
      hideAlert(statusAlert);
      statusResult.classList.add("d-none");
      statusResult.innerHTML = "";

      if (!code) {
        showAlert(statusAlert, "warning", "Please enter your Appointment ID.");
        return;
      }

      try {
        const res = await fetchJSON(`/api/appointments/status/${encodeURIComponent(code)}`);
        const a = res.appointment;
        const canCancel = a.status === "Pending" || a.status === "Approved";

        statusResult.classList.remove("d-none");
        statusResult.innerHTML = `
          <div class="mg-card p-4 p-lg-4">
            <div class="d-flex flex-wrap align-items-start justify-content-between gap-3 pb-3 mb-3 border-bottom">
              <div>
                <div class="small text-muted fw-semibold">Appointment ID</div>
                <h4 class="fw-800 text-primary mb-0">${escapeHTML(a.appointment_code)}</h4>
              </div>
              <span class="badge rounded-pill ${getStatusBadgeClass(a.status)} fs-6 px-3 py-2">${escapeHTML(a.status)}</span>
            </div>

            <div class="row g-3 small mb-3">
              <div class="col-md-6">
                <div class="text-muted">Patient</div>
                <div class="fw-bold">${escapeHTML(a.patient_name)}</div>
              </div>
              <div class="col-md-6">
                <div class="text-muted">Department &amp; Doctor</div>
                <div class="fw-bold">${escapeHTML(a.department_name)} · ${escapeHTML(a.doctor_name)}</div>
              </div>
              <div class="col-md-4">
                <div class="text-muted">Date</div>
                <div class="fw-bold">${escapeHTML(a.appointment_date)}</div>
              </div>
              <div class="col-md-4">
                <div class="text-muted">Time Slot</div>
                <div class="fw-bold">${escapeHTML(a.time_slot)}</div>
              </div>
              <div class="col-md-4">
                <div class="text-muted">Room Location</div>
                <div class="fw-bold">${escapeHTML(a.floor_label)} · Room ${escapeHTML(a.room_number)}</div>
              </div>
              <div class="col-md-8">
                <div class="text-muted">Reason for Visit</div>
                <div class="fw-semibold">${escapeHTML(a.reason)}</div>
              </div>
              <div class="col-md-4">
                <div class="text-muted">Demo Fee</div>
                <div class="fw-bold" style="color:var(--mg-teal-dark);">${formatINR(a.consultation_fee)}</div>
              </div>
            </div>

            ${
              a.admin_notes
                ? `<div class="p-3 rounded-3 bg-light border small mb-3"><strong><i class="bi bi-chat-left-text text-primary me-1"></i>Hospital Remarks:</strong> ${escapeHTML(a.admin_notes)}</div>`
                : ""
            }

            ${
              canCancel
                ? `
                <div class="border-top pt-3">
                  <div class="small fw-bold mb-2">Need to cancel this appointment?</div>
                  <div class="d-flex flex-column flex-sm-row gap-2">
                    <input type="text" id="cancelVerifyInput" class="form-control form-control-sm shadow-none" placeholder="Verify with your booked email or mobile number">
                    <button type="button" id="cancelAppointmentBtn" class="btn btn-outline-danger btn-sm text-nowrap">
                      <i class="bi bi-x-circle me-1"></i>Cancel Booking
                    </button>
                  </div>
                  <div id="cancelResultAlert" class="d-none mt-2"></div>
                </div>`
                : ""
            }
          </div>`;

        const cancelBtn = document.getElementById("cancelAppointmentBtn");
        if (cancelBtn) {
          cancelBtn.addEventListener("click", async () => {
            const contact = document.getElementById("cancelVerifyInput").value.trim();
            const cancelAlert = document.getElementById("cancelResultAlert");
            if (!contact) {
              showAlert(cancelAlert, "warning", "Enter the email or mobile used during booking to confirm cancellation.");
              return;
            }
            if (!confirm(`Cancel appointment ${a.appointment_code}?`)) return;
            cancelBtn.disabled = true;
            try {
              const cancelRes = await fetchJSON(`/api/appointments/${encodeURIComponent(a.appointment_code)}/cancel`, {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ contact }),
              });
              showAlert(statusAlert, "success", `<i class="bi bi-check-circle-fill me-2"></i>${escapeHTML(cancelRes.message)}`);
              lookupStatus(a.appointment_code);
            } catch (err) {
              showAlert(cancelAlert, "danger", escapeHTML(err.message));
              cancelBtn.disabled = false;
            }
          });
        }
      } catch (err) {
        showAlert(statusAlert, "danger", `<i class="bi bi-exclamation-triangle-fill me-2"></i>${escapeHTML(err.message)}`);
      }
    }

    statusForm.addEventListener("submit", (e) => {
      e.preventDefault();
      lookupStatus(statusInput.value);
    });

    if (presetCode) {
      statusInput.value = presetCode;
      lookupStatus(presetCode);
    }
  }

  document.addEventListener("DOMContentLoaded", initAppointmentsPage);
})();
