const state = {
  merchantId: "",
  connectionId: null,
  provider: null,
  providerName: "",
  authorizationUrl: null,
};

const params = new URLSearchParams(window.location.search);

function isXero() {
  return state.provider === "xero";
}

function showError(msg) {
  const el = document.getElementById("error");
  el.textContent = msg;
  el.classList.remove("hidden");
}

function clearError() {
  document.getElementById("error").classList.add("hidden");
}

function setStep(step) {
  document.querySelectorAll(".step").forEach((s) => {
    const orgStep = document.getElementById("step-organisation");
    if (s.dataset.step === "organisation" && !isXero()) {
      s.style.display = "none";
      return;
    }
    if (s.dataset.step === "organisation") {
      s.style.display = "";
    }
    s.classList.toggle("active", s.dataset.step === step);
  });
  document.querySelectorAll(".panel").forEach((p) => p.classList.remove("active"));
  document.getElementById(`panel-${step}`)?.classList.add("active");
}

async function api(path, options = {}) {
  const res = await fetch(path, {
    headers: { "Content-Type": "application/json", ...options.headers },
    ...options,
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    const detail = typeof data.detail === "string" ? data.detail : JSON.stringify(data.detail || data);
    throw new Error(detail || res.statusText);
  }
  return data;
}

async function loadProviders() {
  const { providers } = await api("/api/journey/providers");
  const grid = document.getElementById("provider-grid");
  grid.innerHTML = "";
  providers.forEach((p) => {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "provider-card";
    btn.innerHTML = `<h3>${p.displayName}</h3><p>${p.description}</p>`;
    btn.addEventListener("click", () => selectProvider(p));
    grid.appendChild(btn);
  });
}

function updateProviderUi() {
  document.getElementById("xero-oauth-info").classList.toggle("hidden", !isXero());
  document.getElementById("xero-config-hint").classList.toggle("hidden", !isXero());
  document.getElementById("btn-oauth-demo").classList.toggle("hidden", isXero());
}

function setProviderLoading(loading) {
  document.querySelectorAll(".provider-card").forEach((btn) => {
    btn.disabled = loading;
    btn.style.opacity = loading ? "0.6" : "1";
    btn.style.pointerEvents = loading ? "none" : "";
  });
}

async function selectProvider(provider) {
  clearError();
  setProviderLoading(true);
  try {
    state.provider = provider.id;
    state.providerName = provider.displayName;
    document.getElementById("oauth-provider-name").textContent = provider.displayName;
    document.getElementById("config-provider-name").textContent = provider.displayName;
    updateProviderUi();

    const result = await api(
      `/api/journey/merchants/${encodeURIComponent(state.merchantId)}/start`,
      {
        method: "POST",
        body: JSON.stringify({ merchantId: state.merchantId, provider: provider.id }),
      }
    );

    state.connectionId = result.connection.connectionId;
    state.authorizationUrl = result.authorizationUrl || null;

    if (result.connection.status === "active") {
      setStep("complete");
      return;
    }

    setStep("oauth");

    const setupWarn = document.getElementById("oauth-setup-warning");
    if (result.oauthSetupRequired && result.message) {
      setupWarn.textContent = result.message;
      setupWarn.classList.remove("hidden");
      document.getElementById("btn-oauth-start").disabled = true;
    } else {
      setupWarn.classList.add("hidden");
      setupWarn.textContent = "";
      document.getElementById("btn-oauth-start").disabled = !state.authorizationUrl;
    }
  } catch (e) {
    showError(e.message || "Could not start connection. Is the API server running?");
  } finally {
    setProviderLoading(false);
  }
}

async function loadXeroOrganisations() {
  const { organisations } = await api(
    `/api/journey/xero/connections/${state.connectionId}/organisations`
  );
  const select = document.getElementById("xero-organisation");
  select.innerHTML = "";
  organisations.forEach((org) => {
    const opt = document.createElement("option");
    opt.value = org.tenantId;
    opt.textContent = org.tenantName || org.tenantId;
    opt.dataset.name = org.tenantName || "";
    select.appendChild(opt);
  });
}

async function loadBankAccounts() {
  const { bankAccounts } = await api(
    `/api/journey/connections/${state.connectionId}/bank-accounts`
  );
  const select = document.getElementById("bank-account");
  select.innerHTML = "";
  bankAccounts.forEach((a) => {
    const opt = document.createElement("option");
    opt.value = a.id;
    opt.textContent = a.code ? `${a.name} (${a.code})` : a.name;
    select.appendChild(opt);
  });
}

async function loadNominalAccounts() {
  if (!isXero()) {
    return;
  }
  const { accounts } = await api(
    `/api/journey/xero/connections/${state.connectionId}/nominal-accounts`
  );
  const salesList = document.getElementById("sales-codes");
  const feesList = document.getElementById("fees-codes");
  salesList.innerHTML = "";
  feesList.innerHTML = "";
  accounts.forEach((a) => {
    const label = `${a.code} — ${a.name}`;
    for (const list of [salesList, feesList]) {
      const opt = document.createElement("option");
      opt.value = a.code;
      opt.label = label;
      list.appendChild(opt);
    }
  });
}

async function prepareConfigureStep() {
  const providers = (await api("/api/journey/providers")).providers;
  const p = providers.find((x) => x.id === state.provider);
  state.providerName = p?.displayName || state.provider;
  document.getElementById("config-provider-name").textContent = state.providerName;
  updateProviderUi();
  await loadBankAccounts();
  if (isXero()) {
    await loadNominalAccounts();
  }
  setStep("configure");
}

document.getElementById("btn-merchant-continue").addEventListener("click", async () => {
  clearError();
  const merchantId = document.getElementById("merchant-id").value.trim();
  if (!merchantId) {
    showError("Please enter your merchant ID");
    return;
  }
  const btn = document.getElementById("btn-merchant-continue");
  btn.disabled = true;
  try {
    state.merchantId = merchantId;
    await loadProviders();
    setStep("provider");
  } catch (e) {
    showError(e.message || "Could not load providers. Is the API server running on port 3000?");
  } finally {
    btn.disabled = false;
  }
});

document.getElementById("btn-provider-back").addEventListener("click", () => setStep("merchant"));
document.getElementById("btn-oauth-back").addEventListener("click", () => setStep("provider"));

document.getElementById("btn-oauth-start").addEventListener("click", () => {
  if (state.authorizationUrl) {
    window.location.href = state.authorizationUrl;
  } else {
    showError("No authorization URL available");
  }
});

document.getElementById("btn-oauth-demo").addEventListener("click", async () => {
  if (isXero()) return;
  clearError();
  try {
    const { demoCallbackUrl } = await api(
      `/api/journey/connections/${state.connectionId}/demo-oauth`,
      { method: "POST" }
    );
    window.location.href = demoCallbackUrl;
  } catch (e) {
    showError(e.message);
  }
});

document.getElementById("btn-organisation-continue").addEventListener("click", async () => {
  clearError();
  const select = document.getElementById("xero-organisation");
  const tenantId = select.value;
  const tenantName = select.selectedOptions[0]?.dataset.name || select.selectedOptions[0]?.textContent;
  if (!tenantId) {
    showError("Select an organisation");
    return;
  }
  try {
    await api(`/api/journey/xero/connections/${state.connectionId}/organisations`, {
      method: "POST",
      body: JSON.stringify({ tenantId, tenantName }),
    });
    await prepareConfigureStep();
  } catch (e) {
    showError(e.message);
  }
});

document.getElementById("btn-config-save").addEventListener("click", async () => {
  clearError();
  const bankAccountId = document.getElementById("bank-account").value;
  const salesAccountCode = document.getElementById("sales-account").value.trim();
  const feesAccountCode = document.getElementById("fees-account").value.trim();

  if (!bankAccountId || !salesAccountCode) {
    showError("Bank account and sales account are required");
    return;
  }
  try {
    await api(`/api/journey/connections/${state.connectionId}/configure`, {
      method: "POST",
      body: JSON.stringify({
        configuration: {
          bankAccountId,
          salesAccountCode,
          feesAccountCode: feesAccountCode || null,
        },
      }),
    });
    setStep("complete");
  } catch (e) {
    showError(e.message);
  }
});

document.getElementById("btn-sync-now").addEventListener("click", async () => {
  clearError();
  const resultEl = document.getElementById("sync-result");
  resultEl.classList.add("hidden");
  try {
    const { summaries } = await api(
      `/api/sync/merchants/${encodeURIComponent(state.merchantId)}/transactions?connection_id=${state.connectionId}`,
      { method: "POST" }
    );
    const s = summaries[0];
    resultEl.innerHTML = `
      <strong>Sync complete</strong><br>
      Pulled ${s.pulled} transactions (last 24h) · Pushed ${s.pushed} · Failed ${s.failed}
    `;
    resultEl.classList.remove("hidden");
  } catch (e) {
    showError(e.message);
  }
});

async function initFromUrl() {
  const connectionId = params.get("connectionId");
  const step = params.get("step");

  if (connectionId) {
    state.connectionId = connectionId;
    const { connection } = await api(`/api/journey/connections/${connectionId}`);
    state.merchantId = connection.merchantId;
    state.provider = connection.provider;
    document.getElementById("merchant-id").value = state.merchantId;
    updateProviderUi();

    if (step === "organisation") {
      await loadXeroOrganisations();
      setStep("organisation");
    } else if (step === "configure" && connection.status === "pending_config") {
      await prepareConfigureStep();
    } else if (connection.status === "active") {
      setStep("complete");
    }
  }

  const merchantFromUrl = params.get("merchantId");
  if (merchantFromUrl && !state.merchantId) {
    document.getElementById("merchant-id").value = merchantFromUrl;
  }
}

initFromUrl().catch((e) => showError(e.message));
