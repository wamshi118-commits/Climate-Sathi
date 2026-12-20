/* ============================================================================
   ClimaNest — Main Frontend JavaScript
   Handles:
     1. Mobile navigation toggle
     2. Carbon Footprint Calculator form validation, API call, Chart.js doughnut,
        benchmark comparison bars, and top-5 ranked action plan
     3. Local Climate Risk city search, risk cards, interactive checklists,
        7-day forecast strip & Chart.js temperature chart
     4. Community leaderboard & Chart.js comparison bar chart
   ============================================================================ */

// Keep chart instances so we can cleanly replace them on re-submit
let breakdownChartInstance = null;
let forecastChartInstance = null;
let communityChartInstance = null;

// Simple helper to safely escape user text before placing inside HTML
function escapeHtml(value) {
  return String(value ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

function formatNumber(num, decimals = 0) {
  return Number(num).toLocaleString("en-US", {
    minimumFractionDigits: decimals,
    maximumFractionDigits: decimals,
  });
}

function showElement(el) {
  if (el) el.classList.remove("hidden");
}

function hideElement(el) {
  if (el) el.classList.add("hidden");
}

// ============================================================================
// Run page-specific setup once the DOM is ready
// ============================================================================
document.addEventListener("DOMContentLoaded", () => {
  initMobileNav();

  const page = document.body.dataset.page;
  if (page === "calculator") initCalculatorPage();
  if (page === "risk") initRiskPage();
  if (page === "community") initCommunityPage();
});

// ============================================================================
// 1. Mobile Navigation Menu
// ============================================================================
function initMobileNav() {
  const toggle = document.getElementById("navToggle");
  const links = document.getElementById("navLinks");
  if (!toggle || !links) return;

  toggle.addEventListener("click", () => {
    const isOpen = links.classList.toggle("open");
    toggle.setAttribute("aria-expanded", String(isOpen));
  });
}

// ============================================================================
// 2. Carbon Footprint Calculator Page
// ============================================================================
function initCalculatorPage() {
  const form = document.getElementById("calculatorForm");
  const errorBox = document.getElementById("calcError");
  const submitBtn = document.getElementById("calcSubmitBtn");
  const resultsSection = document.getElementById("resultsSection");

  if (!form) return;

  form.addEventListener("reset", () => {
    hideElement(errorBox);
  });

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    hideElement(errorBox);

    // Collect values from the form
    const payload = {
      nickname: document.getElementById("nickname").value.trim(),
      city: document.getElementById("city").value.trim(),
      commute_km: document.getElementById("commuteKm").value.trim(),
      commute_mode: document.getElementById("commuteMode").value,
      electricity_kwh: document.getElementById("electricityKwh").value.trim(),
      diet_type: document.getElementById("dietType").value,
      monthly_flights: document.getElementById("monthlyFlights").value.trim(),
      cooking_fuel: document.getElementById("cookingFuel").value,
      save_to_community: document.getElementById("saveToCommunity").checked,
    };

    // Friendly frontend validation before sending to Flask
    const clientError = validateCalculatorFields(payload);
    if (clientError) {
      errorBox.textContent = clientError;
      showElement(errorBox);
      errorBox.scrollIntoView({ behavior: "smooth", block: "center" });
      return;
    }

    submitBtn.disabled = true;
    submitBtn.textContent = "Calculating...";

    try {
      const response = await fetch("/api/calculate", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });

      const data = await response.json();
      if (!response.ok) {
        throw new Error(data.error || "Could not calculate footprint. Please check your inputs.");
      }

      renderCalculatorResults(data);
      showElement(resultsSection);
      resultsSection.scrollIntoView({ behavior: "smooth", block: "start" });
    } catch (err) {
      errorBox.textContent = err.message || "Something went wrong reaching the server. Please try again.";
      showElement(errorBox);
    } finally {
      submitBtn.disabled = false;
      submitBtn.textContent = "Calculate My Footprint";
    }
  });
}

function validateCalculatorFields(p) {
  const numCheck = (val, label, min, max) => {
    if (val === "") return `Please enter your ${label}.`;
    const n = Number(val);
    if (Number.isNaN(n)) return `${label} must be a valid number.`;
    if (n < min || n > max) return `${label} must be between ${min} and ${max}.`;
    return null;
  };

  let err = numCheck(p.commute_km, "daily commute distance (km)", 0, 500);
  if (err) return err;
  if (!p.commute_mode) return "Please choose your primary commute mode.";

  err = numCheck(p.electricity_kwh, "monthly electricity use (kWh)", 0, 10000);
  if (err) return err;
  if (!p.diet_type) return "Please choose your diet type.";

  err = numCheck(p.monthly_flights, "monthly flights or long trips", 0, 30);
  if (err) return err;
  if (!p.cooking_fuel) return "Please choose your primary cooking fuel.";

  return null;
}

function renderCalculatorResults(data) {
  // Saved confirmation banner
  const savedBanner = document.getElementById("savedBanner");
  if (data.saved_to_community) {
    savedBanner.innerHTML = `✅ Saved to the Community Leaderboard as <strong>${escapeHtml(data.nickname)}</strong>! <a href="/community" style="text-decoration: underline; margin-left: 0.4rem;">View leaderboard →</a>`;
    showElement(savedBanner);
  } else {
    hideElement(savedBanner);
  }

  // Total CO2 + Rating Badge
  document.getElementById("totalCo2Value").textContent = `${formatNumber(data.total_co2_kg, 0)} kg`;

  const badge = document.getElementById("ratingBadge");
  badge.textContent = data.benchmark.rating;
  badge.className = `status-badge badge-${data.benchmark.rating_color}`;

  document.getElementById("ratingSummary").textContent = data.benchmark.rating_summary;

  document.getElementById("treeEquivalentLine").innerHTML =
    `🌳 Offsetting this yearly estimate equals about <strong>${formatNumber(data.trees_equivalent.to_offset_footprint, 0)} mature trees</strong> absorbing CO₂ for a year.`;

  // Benchmark bars (scaled relative to max of user, avg, and target)
  const maxBar = Math.max(
    data.total_co2_kg,
    data.benchmark.average_person_kg,
    data.benchmark.sustainable_target_kg,
    100
  ) * 1.08;

  document.getElementById("barYouLabel").textContent = `${formatNumber(data.total_co2_kg, 0)} kg/yr`;
  document.getElementById("barAvgLabel").textContent = `${formatNumber(data.benchmark.average_person_kg, 0)} kg/yr`;
  document.getElementById("barTargetLabel").textContent = `${formatNumber(data.benchmark.sustainable_target_kg, 0)} kg/yr`;

  document.getElementById("barYouFill").style.width = `${Math.min(100, (data.total_co2_kg / maxBar) * 100)}%`;
  document.getElementById("barAvgFill").style.width = `${Math.min(100, (data.benchmark.average_person_kg / maxBar) * 100)}%`;
  document.getElementById("barTargetFill").style.width = `${Math.min(100, (data.benchmark.sustainable_target_kg / maxBar) * 100)}%`;

  const diffPct = Math.abs(data.benchmark.percent_vs_average);
  const diffPill = document.getElementById("benchmarkDiffPill");
  diffPill.textContent = data.benchmark.difference_kg <= 0
    ? `${diffPct}% below global average`
    : `${diffPct}% above global average`;

  // Doughnut Chart (Chart.js)
  renderBreakdownChart(data.breakdown);

  // Action Plan Summary
  document.getElementById("totalSavingsCo2").textContent = `−${formatNumber(data.total_potential_savings_kg, 0)} kg CO₂/yr`;
  document.getElementById("totalSavingsMoney").textContent = `~$${formatNumber(data.total_money_savings_usd, 0)} est. saved/yr`;

  document.getElementById("actionTreeLine").innerHTML =
    `🌲 Completing all 5 actions equals <strong>${formatNumber(data.trees_equivalent.saved_by_action_plan, 1)} trees planted</strong> every year (approx. estimate).`;

  // Render Top 5 Ranked Actions
  const listEl = document.getElementById("actionPlanList");
  listEl.innerHTML = data.action_plan.map((action) => `
    <div class="action-item">
      <div class="action-rank">#${action.rank}</div>
      <div class="action-body">
        <h4>${escapeHtml(action.title)}</h4>
        <p>${escapeHtml(action.description)}</p>
        <div class="action-meta">
          <span class="tag">${escapeHtml(action.category)}</span>
          <span class="tag">Effort: ${escapeHtml(action.difficulty)}</span>
        </div>
      </div>
      <div class="action-impact">
        <span class="action-co2">−${formatNumber(action.co2_saved_kg, 0)} kg CO₂/yr</span>
        <span class="action-money">~$${formatNumber(action.money_saved_usd, 0)} saved/yr</span>
      </div>
    </div>
  `).join("");
}

function renderBreakdownChart(breakdown) {
  const canvas = document.getElementById("breakdownChart");
  if (!canvas || typeof Chart === "undefined") return;

  if (breakdownChartInstance) {
    breakdownChartInstance.destroy();
  }

  const labels = Object.keys(breakdown);
  const values = Object.values(breakdown);

  breakdownChartInstance = new Chart(canvas, {
    type: "doughnut",
    data: {
      labels,
      datasets: [{
        data: values,
        backgroundColor: ["#0f766e", "#10b981", "#34d399", "#0ea5e9", "#f59e0b"],
        borderColor: "#ffffff",
        borderWidth: 3,
        hoverOffset: 8,
      }],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      cutout: "62%",
      plugins: {
        legend: {
          position: "bottom",
          labels: {
            padding: 14,
            usePointStyle: true,
            font: { family: "Plus Jakarta Sans", weight: "600", size: 12 },
          },
        },
        tooltip: {
          callbacks: {
            label: (ctx) => ` ${ctx.label}: ${formatNumber(ctx.parsed, 1)} kg CO₂/yr`,
          },
        },
      },
    },
  });
}

// ============================================================================
// 3. Local Climate Risk Page
// ============================================================================
function initRiskPage() {
  const form = document.getElementById("riskForm");
  const cityInput = document.getElementById("riskCityInput");
  const chips = document.querySelectorAll(".chip-btn");

  if (!form || !cityInput) return;

  form.addEventListener("submit", (event) => {
    event.preventDefault();
    fetchCityRisk(cityInput.value.trim());
  });

  chips.forEach((chip) => {
    chip.addEventListener("click", () => {
      const city = chip.dataset.city;
      cityInput.value = city;
      fetchCityRisk(city);
    });
  });
}

async function fetchCityRisk(city) {
  const errorBox = document.getElementById("riskError");
  const noticeBox = document.getElementById("riskNotice");
  const loadingBox = document.getElementById("riskLoading");
  const resultsEl = document.getElementById("riskResults");
  const submitBtn = document.getElementById("riskSubmitBtn");

  hideElement(errorBox);
  hideElement(noticeBox);

  if (!city) {
    errorBox.textContent = "Please type a city name before checking climate risks.";
    showElement(errorBox);
    return;
  }

  hideElement(resultsEl);
  showElement(loadingBox);
  submitBtn.disabled = true;

  try {
    const response = await fetch(`/api/risk?city=${encodeURIComponent(city)}`);
    const data = await response.json();

    if (!response.ok) {
      throw new Error(data.error || "Unable to fetch climate risk data for that city.");
    }

    if (data.is_sample_data && data.notice) {
      noticeBox.textContent = `ℹ️ ${data.notice}`;
      showElement(noticeBox);
    }

    renderRiskResults(data);
    showElement(resultsEl);
    resultsEl.scrollIntoView({ behavior: "smooth", block: "start" });
  } catch (err) {
    errorBox.textContent = err.message || "Could not load climate risk data. Please try again.";
    showElement(errorBox);
  } finally {
    hideElement(loadingBox);
    submitBtn.disabled = false;
  }
}

function renderRiskResults(data) {
  // Location & Current Weather
  document.getElementById("riskLocationName").textContent = data.city;
  document.getElementById("riskLocationSub").textContent = data.country || "";
  document.getElementById("currentIcon").textContent = data.current.icon;
  document.getElementById("currentTemp").textContent = `${data.current.temperature_c}°C`;
  document.getElementById("currentCondition").textContent = data.current.condition;
  document.getElementById("currentHumidity").textContent = `${data.current.humidity_pct}%`;
  document.getElementById("currentWind").textContent = `${data.current.wind_kmh} km/h`;
  document.getElementById("currentPrecip").textContent = `${data.current.precipitation_mm} mm`;

  // Air Quality
  const aqi = data.air_quality.us_aqi;
  document.getElementById("aqiValue").textContent = aqi;
  document.getElementById("pm25Value").textContent = `${data.air_quality.pm2_5} µg/m³`;
  document.getElementById("pm10Value").textContent = `${data.air_quality.pm10} µg/m³`;

  const aqiBadge = document.getElementById("aqiBadge");
  if (aqi >= 151) {
    aqiBadge.textContent = "Unhealthy";
    aqiBadge.className = "status-badge badge-high";
  } else if (aqi >= 51) {
    aqiBadge.textContent = "Moderate";
    aqiBadge.className = "status-badge badge-medium";
  } else {
    aqiBadge.textContent = "Good";
    aqiBadge.className = "status-badge badge-low";
  }

  // Risk Cards (Heat, Rain/Flood, Air Pollution)
  const riskGrid = document.getElementById("riskCardsGrid");
  riskGrid.innerHTML = data.risks.map((risk) => {
    const levelClass = risk.level.toLowerCase();
    return `
      <article class="card risk-card risk-${levelClass}">
        <div class="risk-card-head">
          <div class="risk-title-wrap">
            <span class="risk-emoji" aria-hidden="true">${risk.icon}</span>
            <h3>${escapeHtml(risk.name)}</h3>
          </div>
          <span class="status-badge badge-${levelClass}">${escapeHtml(risk.level)} Risk</span>
        </div>
        <div class="risk-metric">${escapeHtml(risk.metric)}</div>
        <p class="muted-text" style="margin: 0;">${escapeHtml(risk.summary)}</p>
      </article>
    `;
  }).join("");

  // Preparedness Checklists (ONLY for Medium or High risks)
  const actionableRisks = data.risks.filter((r) => (r.level === "Medium" || r.level === "High") && r.checklist.length > 0);
  const checklistSection = document.getElementById("checklistsSection");
  const checklistContainer = document.getElementById("checklistsContainer");

  if (actionableRisks.length > 0) {
    checklistContainer.innerHTML = actionableRisks.map((risk) => {
      const levelClass = risk.level.toLowerCase();
      const itemsHtml = risk.checklist.map((item) => `
        <li>
          <label>
            <input type="checkbox" />
            <span>${escapeHtml(item)}</span>
          </label>
        </li>
      `).join("");
      return `
        <div class="checklist-group">
          <h4>
            <span>${risk.icon} ${escapeHtml(risk.name)}</span>
            <span class="status-badge badge-${levelClass}">${escapeHtml(risk.level)}</span>
          </h4>
          <ul class="checklist-items">${itemsHtml}</ul>
        </div>
      `;
    }).join("");
    showElement(checklistSection);
  } else {
    hideElement(checklistSection);
  }

  // 7-Day Forecast Strip
  const strip = document.getElementById("forecastStrip");
  strip.innerHTML = data.forecast.map((d) => `
    <div class="forecast-day">
      <strong>${escapeHtml(d.day)}</strong>
      <span class="f-icon" title="${escapeHtml(d.condition)}">${d.icon}</span>
      <div class="f-temps">${Math.round(d.temp_max)}° <span class="f-min">${Math.round(d.temp_min)}°</span></div>
      <span class="f-rain">💧 ${d.precipitation_mm.toFixed(1)} mm</span>
    </div>
  `).join("");

  // 7-Day Temperature Trend Chart
  renderForecastChart(data.forecast);
}

function renderForecastChart(forecast) {
  const canvas = document.getElementById("forecastChart");
  if (!canvas || typeof Chart === "undefined") return;

  if (forecastChartInstance) {
    forecastChartInstance.destroy();
  }

  forecastChartInstance = new Chart(canvas, {
    type: "line",
    data: {
      labels: forecast.map((d) => d.day),
      datasets: [
        {
          label: "High (°C)",
          data: forecast.map((d) => d.temp_max),
          borderColor: "#0f766e",
          backgroundColor: "rgba(15, 118, 110, 0.12)",
          tension: 0.35,
          fill: true,
          borderWidth: 3,
          pointRadius: 4,
        },
        {
          label: "Low (°C)",
          data: forecast.map((d) => d.temp_min),
          borderColor: "#38bdf8",
          backgroundColor: "transparent",
          tension: 0.35,
          borderDash: [5, 4],
          borderWidth: 2.5,
          pointRadius: 3.5,
        },
      ],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      plugins: {
        legend: {
          position: "top",
          labels: { usePointStyle: true, font: { family: "Plus Jakarta Sans", weight: "600" } },
        },
      },
      scales: {
        y: {
          ticks: { callback: (val) => `${val}°C` },
          grid: { color: "rgba(15, 76, 69, 0.08)" },
        },
        x: {
          grid: { display: false },
        },
      },
    },
  });
}

// ============================================================================
// 4. Community / Progress Page
// ============================================================================
async function initCommunityPage() {
  const errorBox = document.getElementById("communityError");
  const tbody = document.getElementById("leaderboardBody");

  try {
    const response = await fetch("/api/community");
    const data = await response.json();
    if (!response.ok) {
      throw new Error(data.error || "Could not load community progress.");
    }

    const stats = data.stats;
    document.getElementById("statTotalSaved").textContent = `${formatNumber(stats.total_co2_saved_kg, 0)} kg`;
    document.getElementById("statTreesSaved").textContent = `≈ ${formatNumber(stats.total_trees_equiv, 1)} trees planted/yr`;
    document.getElementById("statParticipants").textContent = formatNumber(stats.total_participants, 0);
    document.getElementById("statAvgFootprint").textContent = `${formatNumber(stats.average_footprint_kg, 0)} kg`;
    document.getElementById("statLowestFootprint").textContent = `${formatNumber(stats.lowest_footprint_kg, 0)} kg`;

    if (!data.leaderboard.length) {
      tbody.innerHTML = `<tr><td colspan="6" class="table-empty">No entries yet. Be the first to calculate your footprint!</td></tr>`;
      return;
    }

    tbody.innerHTML = data.leaderboard.map((row, idx) => {
      const rank = idx + 1;
      const rankClass = rank <= 3 ? `rank-${rank}` : "";
      const medal = rank === 1 ? "🥇 " : rank === 2 ? "🥈 " : rank === 3 ? "🥉 " : "";
      return `
        <tr>
          <td><span class="rank-pill ${rankClass}">${medal}#${rank}</span></td>
          <td><strong>${escapeHtml(row.nickname)}</strong></td>
          <td>${escapeHtml(row.city)}</td>
          <td><strong>${formatNumber(row.total_co2_kg, 0)} kg</strong>/yr</td>
          <td class="text-low">−${formatNumber(row.potential_savings_kg, 0)} kg/yr</td>
          <td class="muted-small">${escapeHtml(row.created_at)}</td>
        </tr>
      `;
    }).join("");

    renderCommunityChart(data.leaderboard.slice(0, 8));
  } catch (err) {
    errorBox.textContent = err.message || "Failed to load community leaderboard.";
    showElement(errorBox);
    tbody.innerHTML = `<tr><td colspan="6" class="table-empty">Unable to load leaderboard right now.</td></tr>`;
  }
}

function renderCommunityChart(entries) {
  const canvas = document.getElementById("communityChart");
  if (!canvas || typeof Chart === "undefined" || !entries.length) return;

  if (communityChartInstance) {
    communityChartInstance.destroy();
  }

  const labels = entries.map((e) => e.nickname);
  labels.push("Global Avg");

  const values = entries.map((e) => e.total_co2_kg);
  values.push(4800);

  const colors = entries.map(() => "#10b981");
  colors.push("#94a3b8");

  communityChartInstance = new Chart(canvas, {
    type: "bar",
    data: {
      labels,
      datasets: [{
        label: "Yearly CO₂ (kg/yr estimate)",
        data: values,
        backgroundColor: colors,
        borderRadius: 10,
        maxBarThickness: 54,
      }],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      plugins: {
        legend: { display: false },
        tooltip: {
          callbacks: {
            label: (ctx) => ` ${formatNumber(ctx.parsed.y, 0)} kg CO₂/yr`,
          },
        },
      },
      scales: {
        y: {
          beginAtZero: true,
          ticks: { callback: (val) => `${formatNumber(val, 0)} kg` },
          grid: { color: "rgba(15, 76, 69, 0.08)" },
        },
        x: {
          grid: { display: false },
        },
      },
    },
  });
}
