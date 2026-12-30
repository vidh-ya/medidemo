/**
 * MediGuide – Smart Hospital Information & Navigation System
 * Dynamic Frontend Logic connected to Flask REST APIs + SQLite
 */

const MediGuide = (() => {
  "use strict";

  const formatINR = (amount) => {
    const num = Number(amount) || 0;
    return "₹" + num.toLocaleString("en-IN");
  };

  const escapeHTML = (str) => {
    return String(str ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  };

  const debounce = (fn, delay = 220) => {
    let timer;
    return (...args) => {
      clearTimeout(timer);
      timer = setTimeout(() => fn(...args), delay);
    };
  };

  async function fetchJSON(url, options = {}) {
    const res = await fetch(url, {
      headers: { Accept: "application/json", ...(options.headers || {}) },
      ...options,
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok) {
      throw new Error(data.message || `Request failed (${res.status})`);
    }
    return data;
  }

  function showError(container, message) {
    if (!container) return;
    container.innerHTML = `
      <div class="mg-empty-state">
        <div class="mg-icon-box mg-icon-red mx-auto mb-3"><i class="bi bi-exclamation-triangle"></i></div>
        <h5 class="fw-bold mb-1">Unable to Load Data</h5>
        <p class="text-muted mb-0">${escapeHTML(message)}</p>
      </div>`;
  }

  function getStatusClass(status) {
    const s = String(status || "").toLowerCase();
    if (s.includes("available")) return "mg-status-available";
    if (s.includes("afternoon")) return "mg-status-afternoon";
    if (s.includes("limited")) return "mg-status-limited";
    return "mg-status-oncall";
  }

  function getFloorLabel(floorNum) {
    return Number(floorNum) === 0 ? "Ground Floor" : `Floor ${floorNum}`;
  }

  function renderDeptCard(dept) {
    return `
      <div class="col-md-6 col-xl-4">
        <div class="mg-card mg-card-hover h-100 p-4 d-flex flex-column">
          <div class="d-flex align-items-start justify-content-between gap-3 mb-3">
            <div class="mg-icon-box mg-icon-blue">
              <i class="bi ${escapeHTML(dept.icon)}"></i>
            </div>
            <div class="d-flex flex-wrap gap-1 justify-content-end">
              <span class="mg-badge-floor">${escapeHTML(dept.floor_label)}</span>
              <span class="mg-badge-room">Room ${escapeHTML(dept.room_number)}</span>
            </div>
          </div>

          <h5 class="fw-bold mb-1">${escapeHTML(dept.name)}</h5>
          <p class="text-muted small mb-3 flex-grow-1">${escapeHTML(dept.description)}</p>

          <div class="border-top pt-3 mb-3 small">
            <div class="d-flex align-items-center gap-2 mb-2">
              <i class="bi bi-person-badge text-primary"></i>
              <span><strong>Doctor:</strong> ${escapeHTML(dept.primary_doctor)}</span>
            </div>
            <div class="d-flex align-items-center gap-2 mb-2">
              <i class="bi bi-clock text-teal" style="color: var(--mg-teal-dark);"></i>
              <span>${escapeHTML(dept.opd_timings)} (${escapeHTML(dept.available_days)})</span>
            </div>
            <div class="d-flex align-items-center justify-content-between mt-2">
              <span class="text-muted">Sample Consult Fee</span>
              <span class="mg-badge-fee">${formatINR(dept.consultation_fee)} <small class="fw-normal">(demo)</small></span>
            </div>
          </div>

          <div class="d-flex gap-2 mt-auto">
            <button type="button" class="btn btn-mg-primary btn-sm flex-grow-1 js-view-dept" data-dept-id="${dept.id}">
              <i class="bi bi-info-circle me-1"></i> View Details
            </button>
            <a href="/floors?floor=${dept.floor_number}&highlight=${encodeURIComponent(dept.name)}" class="btn btn-mg-outline btn-sm" title="Find on Floor Map">
              <i class="bi bi-map"></i>
            </a>
          </div>
        </div>
      </div>`;
  }

  // Shared Department Details Modal
  async function openDepartmentModal(deptId) {
    const modalEl = document.getElementById("deptDetailModal");
    if (!modalEl) return;

    const titleEl = document.getElementById("deptModalTitle");
    const bodyEl = document.getElementById("deptModalBody");
    const floorLink = document.getElementById("deptModalFloorLink");
    const bookLink = document.getElementById("deptModalBookLink");

    titleEl.textContent = "Loading Department...";
    bodyEl.innerHTML = `<div class="text-center py-4"><div class="spinner-border text-primary" role="status"></div></div>`;
    const modal = bootstrap.Modal.getOrCreateInstance(modalEl);
    modal.show();

    try {
      const data = await fetchJSON(`/api/departments/${deptId}`);
      const dept = data.department;
      titleEl.innerHTML = `<i class="bi ${escapeHTML(dept.icon)} text-primary me-2"></i>${escapeHTML(dept.name)}`;
      if (floorLink) {
        floorLink.href = `/floors?floor=${dept.floor_number}&highlight=${encodeURIComponent(dept.name)}`;
      }
      if (bookLink) {
        bookLink.href = `/appointments?department_id=${dept.id}`;
      }

      const servicesHTML = (dept.services || [])
        .map((s) => `<span class="badge rounded-pill text-bg-light border text-dark fw-semibold px-3 py-2">${escapeHTML(s)}</span>`)
        .join("");

      const doctorsHTML = (dept.doctors || [])
        .map(
          (doc) => `
          <div class="d-flex align-items-center justify-content-between gap-3 p-3 rounded-3 border bg-light mb-2">
            <div class="d-flex align-items-center gap-3">
              <div class="mg-avatar" style="background:${escapeHTML(doc.avatar_color)}; width:44px; height:44px; font-size:0.95rem;">
                ${escapeHTML(doc.initials)}
              </div>
              <div>
                <div class="fw-bold">${escapeHTML(doc.name)}</div>
                <div class="small text-muted">${escapeHTML(doc.specialization)} · ${escapeHTML(doc.available_days)}</div>
                <div class="small text-muted">${escapeHTML(doc.opd_timings)} · Room ${escapeHTML(doc.room_number)}</div>
              </div>
            </div>
            <div class="text-end">
              <span class="badge rounded-pill ${getStatusClass(doc.availability_status)} mb-1">${escapeHTML(doc.availability_status)}</span>
              <div class="fw-bold small" style="color: var(--mg-teal-dark);">${formatINR(doc.consultation_fee)} (demo)</div>
            </div>
          </div>`
        )
        .join("");

      bodyEl.innerHTML = `
        <p class="text-muted mb-3">${escapeHTML(dept.description)}</p>
        <div class="row g-3 mb-4">
          <div class="col-sm-6 col-md-3">
            <div class="p-3 rounded-3 bg-light border h-100">
              <div class="small text-muted">Location</div>
              <div class="fw-bold">${escapeHTML(dept.floor_label)}</div>
              <div class="small">${escapeHTML(dept.wing)}</div>
            </div>
          </div>
          <div class="col-sm-6 col-md-3">
            <div class="p-3 rounded-3 bg-light border h-100">
              <div class="small text-muted">Room No.</div>
              <div class="fw-bold">Room ${escapeHTML(dept.room_number)}</div>
              <div class="small">${escapeHTML(dept.phone_ext)}</div>
            </div>
          </div>
          <div class="col-sm-6 col-md-3">
            <div class="p-3 rounded-3 bg-light border h-100">
              <div class="small text-muted">OPD Timings</div>
              <div class="fw-bold small">${escapeHTML(dept.opd_timings)}</div>
              <div class="small">${escapeHTML(dept.available_days)}</div>
            </div>
          </div>
          <div class="col-sm-6 col-md-3">
            <div class="p-3 rounded-3 border h-100" style="background: var(--mg-teal-soft); border-color: #99F6E4 !important;">
              <div class="small text-muted">Sample Fee</div>
              <div class="fw-bold fs-5" style="color: var(--mg-teal-dark);">${formatINR(dept.consultation_fee)}</div>
              <div class="small text-muted">Demo estimate</div>
            </div>
          </div>
        </div>

        <h6 class="fw-bold mb-2">Services Offered</h6>
        <div class="d-flex flex-wrap gap-2 mb-4">${servicesHTML}</div>

        <h6 class="fw-bold mb-2">Available Doctors (${(dept.doctors || []).length})</h6>
        ${doctorsHTML || `<p class="text-muted small">Doctor roster updating soon.</p>`}
        <div class="mg-demo-notice mt-3 mb-0">
          <i class="bi bi-info-circle-fill me-1"></i>
          All doctors, fees, and timings are fictional demonstration data for a college mini project.
        </div>`;
    } catch (err) {
      showError(bodyEl, err.message);
    }
  }

  // Global delegated click for View Department Details buttons
  function initGlobalEvents() {
    const navbar = document.querySelector(".mg-navbar");
    if (navbar) {
      window.addEventListener("scroll", () => {
        navbar.classList.toggle("scrolled", window.scrollY > 12);
      });
    }

    document.addEventListener("click", (e) => {
      const btn = e.target.closest(".js-view-dept");
      if (btn) {
        const id = btn.getAttribute("data-dept-id");
        if (id) openDepartmentModal(id);
      }
    });
  }

  // -----------------------------------------------------------------------
  // HOME PAGE
  // -----------------------------------------------------------------------
  async function initHomePage() {
    const searchInput = document.getElementById("heroSearchInput");
    const searchForm = document.getElementById("heroSearchForm");
    const dropdown = document.getElementById("heroSearchResults");
    const featuredGrid = document.getElementById("homeFeaturedDepartments");
    const statsEls = {
      depts: document.getElementById("statDepartments"),
      doctors: document.getElementById("statDoctors"),
      floors: document.getElementById("statFloors"),
    };

    // Load live stats from SQLite via /api/health
    try {
      const health = await fetchJSON("/api/health");
      if (statsEls.depts) statsEls.depts.textContent = health.counts.departments;
      if (statsEls.doctors) statsEls.doctors.textContent = health.counts.doctors;
      if (statsEls.floors) statsEls.floors.textContent = health.counts.floors;
    } catch (err) {
      console.warn("Could not load health stats:", err);
    }

    // Load featured departments preview
    if (featuredGrid) {
      try {
        const data = await fetchJSON("/api/departments");
        const featured = data.departments.slice(0, 6);
        featuredGrid.innerHTML = featured.map(renderDeptCard).join("");
      } catch (err) {
        showError(featuredGrid, err.message);
      }
    }

    // Hero live search calling /api/departments/search
    if (searchInput && dropdown) {
      const runSearch = debounce(async (query) => {
        const q = query.trim();
        if (!q) {
          dropdown.classList.remove("show");
          dropdown.innerHTML = "";
          return;
        }
        try {
          const data = await fetchJSON(`/api/departments/search?q=${encodeURIComponent(q)}`);
          if (!data.departments.length) {
            dropdown.innerHTML = `
              <div class="p-3 text-center text-muted small">
                <i class="bi bi-search me-1"></i> No department matched "<strong>${escapeHTML(q)}</strong>".
              </div>`;
          } else {
            dropdown.innerHTML = data.departments
              .map(
                (d) => `
                <a href="/departments?q=${encodeURIComponent(d.name)}" class="mg-search-result-item">
                  <div class="d-flex align-items-center gap-3">
                    <div class="mg-icon-box mg-icon-blue" style="width:40px; height:40px; font-size:1.1rem;">
                      <i class="bi ${escapeHTML(d.icon)}"></i>
                    </div>
                    <div>
                      <div class="fw-bold">${escapeHTML(d.name)}</div>
                      <div class="small text-muted">${escapeHTML(d.floor_name)} · Room ${escapeHTML(d.room_number)} · ${escapeHTML(d.primary_doctor)}</div>
                    </div>
                  </div>
                  <span class="mg-badge-fee">${formatINR(d.consultation_fee)}</span>
                </a>`
              )
              .join("");
          }
          dropdown.classList.add("show");
        } catch (err) {
          dropdown.innerHTML = `<div class="p-3 text-danger small">${escapeHTML(err.message)}</div>`;
          dropdown.classList.add("show");
        }
      }, 200);

      searchInput.addEventListener("input", (e) => runSearch(e.target.value));
      searchInput.addEventListener("focus", () => {
        if (searchInput.value.trim()) dropdown.classList.add("show");
      });

      document.addEventListener("click", (e) => {
        if (!e.target.closest(".mg-hero-search-wrap")) {
          dropdown.classList.remove("show");
        }
      });

      document.querySelectorAll(".js-hero-chip").forEach((chip) => {
        chip.addEventListener("click", () => {
          const term = chip.getAttribute("data-query");
          searchInput.value = term;
          searchInput.focus();
          runSearch(term);
        });
      });
    }

    if (searchForm && searchInput) {
      searchForm.addEventListener("submit", (e) => {
        e.preventDefault();
        const q = searchInput.value.trim();
        window.location.href = q ? `/departments?q=${encodeURIComponent(q)}` : "/departments";
      });
    }
  }

  // -----------------------------------------------------------------------
  // DEPARTMENTS PAGE
  // -----------------------------------------------------------------------
  function initDepartmentsPage() {
    const grid = document.getElementById("departmentsGrid");
    const searchInput = document.getElementById("deptSearchInput");
    const countEl = document.getElementById("deptResultCount");
    const clearBtn = document.getElementById("deptClearSearch");
    const floorBtns = document.querySelectorAll(".js-dept-floor-btn");

    const params = new URLSearchParams(window.location.search);
    let activeFloor = params.get("floor") || "all";
    let searchTerm = params.get("q") || "";

    if (searchInput) searchInput.value = searchTerm;
    floorBtns.forEach((btn) => {
      btn.classList.toggle("active", btn.getAttribute("data-floor") === activeFloor);
    });

    async function loadDepartments() {
      grid.innerHTML = `<div class="col-12 text-center py-5"><div class="spinner-border text-primary" role="status"></div></div>`;
      const queryParams = new URLSearchParams();
      if (searchTerm.trim()) queryParams.set("q", searchTerm.trim());
      if (activeFloor !== "all") queryParams.set("floor", activeFloor);

      const endpoint = searchTerm.trim()
        ? `/api/departments/search?${queryParams.toString()}`
        : `/api/departments?${queryParams.toString()}`;

      try {
        const data = await fetchJSON(endpoint);
        if (countEl) {
          countEl.textContent = `Showing ${data.count} department${data.count === 1 ? "" : "s"}`;
        }
        if (!data.departments.length) {
          grid.innerHTML = `
            <div class="col-12">
              <div class="mg-empty-state">
                <div class="mg-icon-box mg-icon-blue mx-auto mb-3"><i class="bi bi-search"></i></div>
                <h5 class="fw-bold">No matching departments found</h5>
                <p class="text-muted mb-3">Try searching by department name, room number (e.g. 204), doctor name, or clear your floor filter.</p>
                <button type="button" class="btn btn-mg-outline btn-sm" id="deptResetFiltersBtn">Reset Filters</button>
              </div>
            </div>`;
          const resetBtn = document.getElementById("deptResetFiltersBtn");
          if (resetBtn) {
            resetBtn.addEventListener("click", () => {
              searchTerm = "";
              activeFloor = "all";
              if (searchInput) searchInput.value = "";
              floorBtns.forEach((b) => b.classList.toggle("active", b.getAttribute("data-floor") === "all"));
              loadDepartments();
            });
          }
          return;
        }
        grid.innerHTML = data.departments.map(renderDeptCard).join("");
      } catch (err) {
        showError(grid, err.message);
      }
    }

    const debouncedLoad = debounce(loadDepartments, 220);

    if (searchInput) {
      searchInput.addEventListener("input", (e) => {
        searchTerm = e.target.value;
        debouncedLoad();
      });
    }

    if (clearBtn) {
      clearBtn.addEventListener("click", () => {
        searchTerm = "";
        if (searchInput) {
          searchInput.value = "";
          searchInput.focus();
        }
        loadDepartments();
      });
    }

    floorBtns.forEach((btn) => {
      btn.addEventListener("click", () => {
        activeFloor = btn.getAttribute("data-floor");
        floorBtns.forEach((b) => b.classList.remove("active"));
        btn.classList.add("active");
        loadDepartments();
      });
    });

    loadDepartments();
  }

  // -----------------------------------------------------------------------
  // FLOORS PAGE (Interactive Visual Floor Directory)
  // -----------------------------------------------------------------------
  async function initFloorsPage() {
    const stackEl = document.getElementById("floorSelectorStack");
    const detailEl = document.getElementById("floorDetailPanel");
    const quickSearchInput = document.getElementById("floorQuickSearch");
    const quickSearchHint = document.getElementById("floorQuickSearchHint");

    const params = new URLSearchParams(window.location.search);
    let selectedFloor = params.has("floor") ? Number(params.get("floor")) : 0;
    let highlightName = (params.get("highlight") || "").trim().toLowerCase();
    let allFloors = [];

    function renderStack() {
      // Display Fourth Floor at top down to Ground Floor like an elevator directory
      const sorted = [...allFloors].sort((a, b) => b.floor_number - a.floor_number);
      stackEl.innerHTML = sorted
        .map((floor) => {
          const isActive = floor.floor_number === selectedFloor;
          const zoneNames = (floor.zones || []).map((z) => z.name).join(" · ");
          return `
            <button type="button" class="mg-floor-selector-btn ${isActive ? "active" : ""}" data-floor="${floor.floor_number}">
              <div class="mg-floor-code">${escapeHTML(floor.floor_code)}</div>
              <div class="min-w-0 flex-grow-1">
                <div class="fw-bold d-flex align-items-center justify-content-between gap-2">
                  <span>${escapeHTML(floor.name)}</span>
                  <span class="small opacity-75">${(floor.zones || []).length} areas</span>
                </div>
                <div class="mg-floor-meta text-truncate">${escapeHTML(zoneNames)}</div>
              </div>
            </button>`;
        })
        .join("");

      stackEl.querySelectorAll(".mg-floor-selector-btn").forEach((btn) => {
        btn.addEventListener("click", () => {
          selectedFloor = Number(btn.getAttribute("data-floor"));
          highlightName = "";
          renderStack();
          renderFloorDetail();
        });
      });
    }

    function renderFloorDetail() {
      const floor = allFloors.find((f) => f.floor_number === selectedFloor) || allFloors[0];
      if (!floor) return;

      const deptByName = {};
      (floor.departments || []).forEach((d) => {
        deptByName[d.name.toLowerCase()] = d;
      });

      const zonesHTML = (floor.zones || [])
        .map((zone) => {
          const matchedDept = deptByName[zone.name.toLowerCase()];
          const isHighlighted = highlightName && zone.name.toLowerCase().includes(highlightName);
          const extraClass =
            zone.type === "emergency"
              ? "zone-emergency"
              : zone.type === "diagnostic"
              ? "zone-diagnostic"
              : "";
          const iconClass =
            zone.type === "emergency"
              ? "mg-icon-red"
              : zone.type === "diagnostic"
              ? "mg-icon-teal"
              : "mg-icon-blue";

          return `
            <div class="col-md-6">
              <div class="mg-blueprint-zone ${extraClass} ${isHighlighted ? "zone-highlight" : ""}">
                <div class="d-flex align-items-start justify-content-between gap-2 mb-2">
                  <div class="mg-icon-box ${iconClass}" style="width:42px; height:42px; font-size:1.15rem;">
                    <i class="bi ${escapeHTML(zone.icon)}"></i>
                  </div>
                  <div class="d-flex gap-1">
                    <span class="mg-badge-room">Room ${escapeHTML(zone.room)}</span>
                  </div>
                </div>
                <h6 class="fw-bold mb-1">${escapeHTML(zone.name)}</h6>
                <div class="small fw-semibold mb-1" style="color: var(--mg-teal-dark);">${escapeHTML(zone.wing)}</div>
                <p class="small text-muted mb-2">${escapeHTML(zone.note)}</p>
                ${
                  matchedDept
                    ? `
                    <div class="pt-2 border-top d-flex align-items-center justify-content-between gap-2 small">
                      <span class="text-truncate"><i class="bi bi-person-badge text-primary me-1"></i>${escapeHTML(matchedDept.primary_doctor)}</span>
                      <button type="button" class="btn btn-link btn-sm p-0 fw-bold text-decoration-none js-view-dept" data-dept-id="${matchedDept.id}">Details →</button>
                    </div>`
                    : ""
                }
              </div>
            </div>`;
        })
        .join("");

      const facilitiesHTML = (floor.facilities || [])
        .map(
          (f) => `
          <div class="col-md-6">
            <div class="p-3 rounded-3 border bg-white h-100 d-flex gap-3 align-items-start">
              <div class="mg-icon-box ${f.is_24x7 ? "mg-icon-teal" : "mg-icon-blue"}" style="width:38px; height:38px; font-size:1rem;">
                <i class="bi ${escapeHTML(f.icon)}"></i>
              </div>
              <div>
                <div class="fw-bold small">${escapeHTML(f.name)} ${f.is_24x7 ? '<span class="badge bg-success-subtle text-success ms-1">24×7</span>' : ""}</div>
                <div class="small text-muted">${escapeHTML(f.timings)} · ${escapeHTML(f.contact_ext)}</div>
              </div>
            </div>
          </div>`
        )
        .join("");

      detailEl.innerHTML = `
        <div class="mg-card p-4 p-lg-4">
          <div class="d-flex flex-wrap align-items-start justify-content-between gap-3 pb-3 mb-4 border-bottom">
            <div class="d-flex align-items-center gap-3">
              <div class="mg-floor-code" style="width:58px; height:58px; font-size:1.5rem; background:${escapeHTML(floor.color_accent)}; color:#FFFFFF;">
                ${escapeHTML(floor.floor_code)}
              </div>
              <div>
                <span class="mg-section-eyebrow d-block mb-0">${escapeHTML(floor.subtitle)}</span>
                <h2 class="fw-800 mb-0">${escapeHTML(floor.name)}</h2>
              </div>
            </div>
            <span class="badge rounded-pill text-bg-light border text-dark px-3 py-2">
              <i class="bi bi-universal-access-circle text-primary me-1"></i> Wheelchair Accessible
            </span>
          </div>

          <p class="text-muted mb-4">${escapeHTML(floor.description)}</p>

          <div class="row g-3 mb-4">
            <div class="col-md-6">
              <div class="p-3 rounded-3 bg-light border small h-100">
                <div class="text-muted fw-semibold mb-1"><i class="bi bi-signpost-2 text-primary me-1"></i> Key Landmark</div>
                <div class="fw-bold">${escapeHTML(floor.key_landmark)}</div>
              </div>
            </div>
            <div class="col-md-6">
              <div class="p-3 rounded-3 bg-light border small h-100">
                <div class="text-muted fw-semibold mb-1"><i class="bi bi-arrow-down-up text-primary me-1"></i> Lift & Stair Access</div>
                <div class="fw-bold">${escapeHTML(floor.elevator_info)}</div>
              </div>
            </div>
          </div>

          <h5 class="fw-bold mb-3"><i class="bi bi-grid-1x2-fill text-primary me-2"></i>Floor Map & Zones</h5>
          <div class="row g-3 mb-4">${zonesHTML}</div>

          ${
            facilitiesHTML
              ? `
              <h6 class="fw-bold mb-3"><i class="bi bi-building-check text-teal me-2" style="color:var(--mg-teal);"></i>Additional Floor Services</h6>
              <div class="row g-3">${facilitiesHTML}</div>`
              : ""
          }
        </div>`;
    }

    try {
      const data = await fetchJSON("/api/floors");
      allFloors = data.floors;
      if (!allFloors.some((f) => f.floor_number === selectedFloor)) {
        selectedFloor = 0;
      }
      renderStack();
      renderFloorDetail();
    } catch (err) {
      showError(detailEl, err.message);
    }

    // Quick jump search across all floors
    if (quickSearchInput) {
      quickSearchInput.addEventListener("input", (e) => {
        const q = e.target.value.trim().toLowerCase();
        if (!q) {
          highlightName = "";
          if (quickSearchHint) quickSearchHint.textContent = "Search any department, room, MRI, Pharmacy, Emergency, etc.";
          renderFloorDetail();
          return;
        }
        const matchFloor = allFloors.find((f) =>
          (f.zones || []).some((z) => z.name.toLowerCase().includes(q) || z.room.toLowerCase().includes(q))
        );
        if (matchFloor) {
          selectedFloor = matchFloor.floor_number;
          highlightName = q;
          const matchZone = matchFloor.zones.find((z) => z.name.toLowerCase().includes(q) || z.room.toLowerCase().includes(q));
          if (quickSearchHint) {
            quickSearchHint.innerHTML = `Found <strong>${escapeHTML(matchZone.name)}</strong> on <strong>${escapeHTML(matchFloor.name)}</strong> (Room ${escapeHTML(matchZone.room)}).`;
          }
          renderStack();
          renderFloorDetail();
        } else {
          if (quickSearchHint) {
            quickSearchHint.innerHTML = `<span class="text-danger">No floor area matched "${escapeHTML(e.target.value)}".</span>`;
          }
        }
      });
    }
  }

  // -----------------------------------------------------------------------
  // DOCTORS PAGE
  // -----------------------------------------------------------------------
  async function initDoctorsPage() {
    const grid = document.getElementById("doctorsGrid");
    const searchInput = document.getElementById("doctorSearchInput");
    const deptSelect = document.getElementById("doctorDeptFilter");
    const countEl = document.getElementById("doctorResultCount");
    const statusBtns = document.querySelectorAll(".js-doc-status-btn");

    let searchTerm = "";
    let selectedDept = "all";
    let selectedStatus = "all";

    // Populate department filter dropdown from API
    try {
      const deptData = await fetchJSON("/api/departments");
      deptData.departments.forEach((d) => {
        const opt = document.createElement("option");
        opt.value = d.name;
        opt.textContent = d.name;
        deptSelect.appendChild(opt);
      });
    } catch (err) {
      console.warn("Could not populate departments dropdown:", err);
    }

    async function loadDoctors() {
      grid.innerHTML = `<div class="col-12 text-center py-5"><div class="spinner-border text-primary" role="status"></div></div>`;
      const params = new URLSearchParams();
      if (searchTerm.trim()) params.set("q", searchTerm.trim());
      if (selectedDept !== "all") params.set("department", selectedDept);
      if (selectedStatus !== "all") params.set("status", selectedStatus);

      try {
        const data = await fetchJSON(`/api/doctors?${params.toString()}`);
        if (countEl) {
          countEl.textContent = `Showing ${data.count} fictional demo doctor${data.count === 1 ? "" : "s"}`;
        }
        if (!data.doctors.length) {
          grid.innerHTML = `
            <div class="col-12">
              <div class="mg-empty-state">
                <div class="mg-icon-box mg-icon-blue mx-auto mb-3"><i class="bi bi-person-x"></i></div>
                <h5 class="fw-bold">No doctors match your filters</h5>
                <p class="text-muted mb-0">Try changing the department or availability status filter.</p>
              </div>
            </div>`;
          return;
        }
        grid.innerHTML = data.doctors
          .map(
            (doc) => `
            <div class="col-md-6 col-xl-4">
              <div class="mg-card mg-card-hover h-100 p-4 d-flex flex-column">
                <div class="d-flex align-items-start gap-3 mb-3">
                  <div class="mg-avatar" style="background:${escapeHTML(doc.avatar_color)};">${escapeHTML(doc.initials)}</div>
                  <div class="min-w-0 flex-grow-1">
                    <span class="badge rounded-pill ${getStatusClass(doc.availability_status)} mb-1">${escapeHTML(doc.availability_status)}</span>
                    <h5 class="fw-bold mb-0">${escapeHTML(doc.name)}</h5>
                    <div class="small text-muted">${escapeHTML(doc.qualification)}</div>
                  </div>
                </div>

                <div class="mb-3">
                  <div class="fw-semibold text-primary">${escapeHTML(doc.specialization)}</div>
                  <div class="small text-muted">${escapeHTML(doc.department_name)} · ${doc.experience_years} yrs demo exp.</div>
                </div>

                <div class="border-top pt-3 small flex-grow-1">
                  <div class="d-flex align-items-center gap-2 mb-2">
                    <i class="bi bi-calendar-week text-primary"></i>
                    <span>${escapeHTML(doc.available_days)}</span>
                  </div>
                  <div class="d-flex align-items-center gap-2 mb-2">
                    <i class="bi bi-clock text-primary"></i>
                    <span>${escapeHTML(doc.opd_timings)}</span>
                  </div>
                  <div class="d-flex align-items-center gap-2 mb-2">
                    <i class="bi bi-geo-alt text-primary"></i>
                    <span>${escapeHTML(doc.floor_label)} · Room ${escapeHTML(doc.room_number)}</span>
                  </div>
                  <div class="d-flex align-items-center gap-2">
                    <i class="bi bi-translate text-muted"></i>
                    <span class="text-muted">${escapeHTML(doc.languages)}</span>
                  </div>
                </div>

                <div class="d-flex align-items-center justify-content-between pt-3 mt-3 border-top gap-2">
                  <div>
                    <div class="small text-muted">Sample Fee</div>
                    <div class="fw-800 fs-5" style="color: var(--mg-teal-dark);">${formatINR(doc.consultation_fee)}</div>
                  </div>
                  <div class="d-flex gap-1">
                    <a href="/appointments?doctor_id=${doc.id}" class="btn btn-mg-primary btn-sm">
                      <i class="bi bi-calendar-plus me-1"></i>Book
                    </a>
                    <a href="/floors?floor=${doc.floor_number}&highlight=${encodeURIComponent(doc.department_name)}" class="btn btn-mg-outline btn-sm" title="Locate Room">
                      <i class="bi bi-map"></i>
                    </a>
                  </div>
                </div>
              </div>
            </div>`
          )
          .join("");
      } catch (err) {
        showError(grid, err.message);
      }
    }

    const debouncedLoad = debounce(loadDoctors, 220);

    if (searchInput) {
      searchInput.addEventListener("input", (e) => {
        searchTerm = e.target.value;
        debouncedLoad();
      });
    }
    if (deptSelect) {
      deptSelect.addEventListener("change", (e) => {
        selectedDept = e.target.value;
        loadDoctors();
      });
    }
    statusBtns.forEach((btn) => {
      btn.addEventListener("click", () => {
        selectedStatus = btn.getAttribute("data-status");
        statusBtns.forEach((b) => b.classList.remove("active"));
        btn.classList.add("active");
        loadDoctors();
      });
    });

    loadDoctors();
  }

  // -----------------------------------------------------------------------
  // BUDGET & FEES PAGE
  // -----------------------------------------------------------------------
  async function initBudgetPage() {
    const feeTableBody = document.getElementById("feesTableBody");
    const catBtns = document.querySelectorAll(".js-fee-cat-btn");
    const calcItemsEl = document.getElementById("calcBreakdownItems");
    const subtotalEl = document.getElementById("calcSubtotal");
    const bufferLabelEl = document.getElementById("calcBufferLabel");
    const bufferAmountEl = document.getElementById("calcBufferAmount");
    const totalEl = document.getElementById("calcGrandTotal");
    const itemCountEl = document.getElementById("calcItemCount");
    const clearCalcBtn = document.getElementById("calcClearBtn");
    const printBtn = document.getElementById("calcPrintBtn");
    const bufferSelect = document.getElementById("calcBufferSelect");

    let allFees = [];
    let activeCategory = "all";
    const cart = new Map(); // feeId -> quantity

    function renderFeesTable() {
      const filtered =
        activeCategory === "all"
          ? allFees
          : allFees.filter((f) => f.category === activeCategory);

      if (!filtered.length) {
        feeTableBody.innerHTML = `<tr><td colspan="4" class="text-center text-muted py-4">No fee items in this category.</td></tr>`;
        return;
      }

      feeTableBody.innerHTML = filtered
        .map((fee) => {
          const qty = cart.get(fee.id) || 0;
          return `
            <tr>
              <td>
                <div class="fw-bold">${escapeHTML(fee.name)}</div>
                <div class="small text-muted">${escapeHTML(fee.description)}</div>
                <div class="small mt-1">
                  <span class="badge bg-light text-dark border me-1">${escapeHTML(fee.category)}</span>
                  <span class="text-muted"><i class="bi bi-geo-alt"></i> ${escapeHTML(fee.floor_label)} · ${escapeHTML(fee.department_name)}</span>
                </div>
              </td>
              <td class="text-nowrap">
                <div class="fw-800" style="color: var(--mg-teal-dark);">${formatINR(fee.price)}</div>
                <div class="small text-muted">${escapeHTML(fee.unit)}</div>
              </td>
              <td class="small text-muted d-none d-md-table-cell">${escapeHTML(fee.prep_note)}</td>
              <td class="text-end text-nowrap">
                ${
                  qty === 0
                    ? `<button type="button" class="btn btn-mg-outline btn-sm js-calc-add" data-fee-id="${fee.id}">
                        <i class="bi bi-plus-lg me-1"></i>Add
                       </button>`
                    : `<div class="mg-qty-control">
                        <button type="button" class="js-calc-dec" data-fee-id="${fee.id}" aria-label="Decrease">−</button>
                        <span>${qty}</span>
                        <button type="button" class="js-calc-inc" data-fee-id="${fee.id}" aria-label="Increase">+</button>
                       </div>`
                }
              </td>
            </tr>`;
        })
        .join("");
    }

    function renderCalculator() {
      let subtotal = 0;
      let totalQty = 0;
      const lines = [];

      cart.forEach((qty, feeId) => {
        const fee = allFees.find((f) => f.id === feeId);
        if (!fee || qty <= 0) return;
        const lineTotal = fee.price * qty;
        subtotal += lineTotal;
        totalQty += qty;
        lines.push(`
          <div class="d-flex align-items-start justify-content-between gap-2 py-2 border-bottom">
            <div class="small">
              <div class="fw-semibold">${escapeHTML(fee.name)}</div>
              <div class="text-muted">${formatINR(fee.price)} × ${qty}</div>
            </div>
            <div class="d-flex align-items-center gap-2">
              <span class="fw-bold small">${formatINR(lineTotal)}</span>
              <button type="button" class="btn btn-sm btn-link text-danger p-0 js-calc-remove" data-fee-id="${fee.id}" title="Remove item">
                <i class="bi bi-x-circle"></i>
              </button>
            </div>
          </div>`);
      });

      const bufferPct = Number(bufferSelect ? bufferSelect.value : 0) || 0;
      const bufferAmt = Math.round(subtotal * (bufferPct / 100));
      const grandTotal = subtotal + bufferAmt;

      if (calcItemsEl) {
        calcItemsEl.innerHTML = lines.length
          ? lines.join("")
          : `<div class="text-center text-muted small py-4">
              <i class="bi bi-calculator fs-3 d-block mb-2 opacity-50"></i>
              Select services from the price list or click a quick preset above to build your demo estimate.
             </div>`;
      }
      if (itemCountEl) itemCountEl.textContent = `${totalQty} item${totalQty === 1 ? "" : "s"}`;
      if (subtotalEl) subtotalEl.textContent = formatINR(subtotal);
      if (bufferLabelEl) bufferLabelEl.textContent = `Misc. Buffer (${bufferPct}%)`;
      if (bufferAmountEl) bufferAmountEl.textContent = formatINR(bufferAmt);
      if (totalEl) totalEl.textContent = formatINR(grandTotal);
    }

    function updateQty(feeId, delta) {
      const current = cart.get(feeId) || 0;
      const next = Math.max(0, Math.min(20, current + delta));
      if (next === 0) cart.delete(feeId);
      else cart.set(feeId, next);
      renderFeesTable();
      renderCalculator();
    }

    // Load fees from API
    try {
      const data = await fetchJSON("/api/fees");
      allFees = data.fees;
      // Default helpful starting sample so users immediately see the calculator working
      const defaultItem = allFees.find((f) => f.name.toLowerCase().includes("general consultation"));
      if (defaultItem) cart.set(defaultItem.id, 1);
      renderFeesTable();
      renderCalculator();
    } catch (err) {
      feeTableBody.innerHTML = `<tr><td colspan="4" class="text-danger text-center py-4">${escapeHTML(err.message)}</td></tr>`;
    }

    // Category filter tabs
    catBtns.forEach((btn) => {
      btn.addEventListener("click", () => {
        activeCategory = btn.getAttribute("data-category");
        catBtns.forEach((b) => b.classList.remove("active"));
        btn.classList.add("active");
        renderFeesTable();
      });
    });

    // Delegated button actions
    document.addEventListener("click", (e) => {
      const add = e.target.closest(".js-calc-add");
      const inc = e.target.closest(".js-calc-inc");
      const dec = e.target.closest(".js-calc-dec");
      const rem = e.target.closest(".js-calc-remove");

      if (add) updateQty(Number(add.getAttribute("data-fee-id")), 1);
      if (inc) updateQty(Number(inc.getAttribute("data-fee-id")), 1);
      if (dec) updateQty(Number(dec.getAttribute("data-fee-id")), -1);
      if (rem) {
        cart.delete(Number(rem.getAttribute("data-fee-id")));
        renderFeesTable();
        renderCalculator();
      }
    });

    // Quick preset bundles
    document.querySelectorAll(".js-calc-preset").forEach((btn) => {
      btn.addEventListener("click", () => {
        const keywords = (btn.getAttribute("data-items") || "").split(",").map((s) => s.trim().toLowerCase());
        cart.clear();
        keywords.forEach((kw) => {
          const match = allFees.find((f) => f.name.toLowerCase().includes(kw));
          if (match) cart.set(match.id, 1);
        });
        renderFeesTable();
        renderCalculator();
      });
    });

    if (bufferSelect) bufferSelect.addEventListener("change", renderCalculator);
    if (clearCalcBtn) {
      clearCalcBtn.addEventListener("click", () => {
        cart.clear();
        renderFeesTable();
        renderCalculator();
      });
    }
    if (printBtn) {
      printBtn.addEventListener("click", () => window.print());
    }
  }

  // -----------------------------------------------------------------------
  // FACILITIES PAGE
  // -----------------------------------------------------------------------
  function initFacilitiesPage() {
    const grid = document.getElementById("facilitiesGrid");
    const searchInput = document.getElementById("facilitySearchInput");
    const catBtns = document.querySelectorAll(".js-fac-cat-btn");

    let activeCategory = "all";
    let searchTerm = "";

    async function loadFacilities() {
      grid.innerHTML = `<div class="col-12 text-center py-5"><div class="spinner-border text-primary" role="status"></div></div>`;
      const params = new URLSearchParams();
      if (activeCategory !== "all") params.set("category", activeCategory);
      if (searchTerm.trim()) params.set("q", searchTerm.trim());

      try {
        const data = await fetchJSON(`/api/facilities?${params.toString()}`);
        if (!data.facilities.length) {
          grid.innerHTML = `
            <div class="col-12">
              <div class="mg-empty-state">
                <h5 class="fw-bold">No facilities found</h5>
                <p class="text-muted mb-0">Try a different search term or reset the category filter.</p>
              </div>
            </div>`;
          return;
        }
        grid.innerHTML = data.facilities
          .map(
            (fac) => `
            <div class="col-md-6 col-xl-4">
              <div class="mg-card mg-card-hover h-100 p-4 d-flex flex-column">
                <div class="d-flex align-items-start justify-content-between gap-2 mb-3">
                  <div class="mg-icon-box ${fac.name.includes("Emergency") || fac.name.includes("Ambulance") ? "mg-icon-red" : fac.is_24x7 ? "mg-icon-teal" : "mg-icon-blue"}">
                    <i class="bi ${escapeHTML(fac.icon)}"></i>
                  </div>
                  <div class="d-flex flex-wrap gap-1 justify-content-end">
                    ${fac.is_24x7 ? `<span class="badge bg-success-subtle text-success border border-success-subtle">24 × 7</span>` : ""}
                    <span class="mg-badge-floor">${escapeHTML(fac.floor_label)}</span>
                  </div>
                </div>

                <div class="small fw-semibold mb-1" style="color: var(--mg-teal-dark);">${escapeHTML(fac.category)}</div>
                <h5 class="fw-bold mb-2">${escapeHTML(fac.name)}</h5>
                <p class="text-muted small mb-3 flex-grow-1">${escapeHTML(fac.description)}</p>

                <ul class="list-unstyled small mb-3">
                  ${(fac.highlights || [])
                    .map((h) => `<li class="mb-1"><i class="bi bi-check-circle-fill me-2" style="color:var(--mg-teal);"></i>${escapeHTML(h)}</li>`)
                    .join("")}
                </ul>

                <div class="border-top pt-3 small">
                  <div class="mb-1"><i class="bi bi-geo-alt text-primary me-1"></i> ${escapeHTML(fac.location_detail)}</div>
                  <div class="d-flex align-items-center justify-content-between text-muted">
                    <span><i class="bi bi-clock me-1"></i> ${escapeHTML(fac.timings)}</span>
                    <span class="fw-semibold text-dark">${escapeHTML(fac.contact_ext)}</span>
                  </div>
                </div>
                ${
                  fac.floor_number !== null
                    ? `<a href="/floors?floor=${fac.floor_number}" class="btn btn-mg-outline btn-sm mt-3 w-100">
                        <i class="bi bi-map me-1"></i> View on ${escapeHTML(getFloorLabel(fac.floor_number))}
                       </a>`
                    : ""
                }
              </div>
            </div>`
          )
          .join("");
      } catch (err) {
        showError(grid, err.message);
      }
    }

    const debouncedLoad = debounce(loadFacilities, 220);

    if (searchInput) {
      searchInput.addEventListener("input", (e) => {
        searchTerm = e.target.value;
        debouncedLoad();
      });
    }

    catBtns.forEach((btn) => {
      btn.addEventListener("click", () => {
        activeCategory = btn.getAttribute("data-category");
        catBtns.forEach((b) => b.classList.remove("active"));
        btn.classList.add("active");
        loadFacilities();
      });
    });

    loadFacilities();
  }

  // -----------------------------------------------------------------------
  // CONTACT PAGE
  // -----------------------------------------------------------------------
  function initContactPage() {
    const form = document.getElementById("contactDemoForm");
    const alertBox = document.getElementById("contactFormAlert");
    const submitBtn = document.getElementById("contactSubmitBtn");

    if (!form) return;

    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      if (alertBox) alertBox.className = "d-none";

      const payload = {
        full_name: form.full_name.value.trim(),
        email: form.email.value.trim(),
        phone: form.phone.value.trim(),
        topic: form.topic.value,
        message: form.message.value.trim(),
      };

      submitBtn.disabled = true;
      submitBtn.innerHTML = `<span class="spinner-border spinner-border-sm me-2"></span>Sending...`;

      try {
        const res = await fetchJSON("/api/contact", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(payload),
        });
        alertBox.className = "alert alert-success border-0 shadow-sm mt-3 mb-0";
        alertBox.innerHTML = `
          <i class="bi bi-check-circle-fill me-2"></i>
          <strong>Saved!</strong> ${escapeHTML(res.message)}
          <div class="small mt-1">Demo Reference ID: <strong>${escapeHTML(res.reference_id)}</strong></div>`;
        form.reset();
      } catch (err) {
        alertBox.className = "alert alert-danger border-0 shadow-sm mt-3 mb-0";
        alertBox.innerHTML = `<i class="bi bi-exclamation-triangle-fill me-2"></i>${escapeHTML(err.message)}`;
      } finally {
        submitBtn.disabled = false;
        submitBtn.innerHTML = `<i class="bi bi-send me-2"></i>Send Demo Inquiry`;
      }
    });
  }

  // -----------------------------------------------------------------------
  // Boot
  // -----------------------------------------------------------------------
  function init() {
    initGlobalEvents();
    const page = document.body.getAttribute("data-page");
    if (page === "home") initHomePage();
    if (page === "departments") initDepartmentsPage();
    if (page === "floors") initFloorsPage();
    if (page === "doctors") initDoctorsPage();
    if (page === "budget") initBudgetPage();
    if (page === "facilities") initFacilitiesPage();
    if (page === "contact") initContactPage();
  }

  return { init };
})();

document.addEventListener("DOMContentLoaded", MediGuide.init);
