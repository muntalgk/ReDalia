"use strict";

// Italian lives in the page; everything else is here.
const TEXT = {
  en: {
    intro: "Italian movies and series on Stremio, through your TorBox, Real-Debrid or AllDebrid account, or P2P without a subscription.",
    powered: "Releases come from",
    to_dark: "Switch to dark colours",
    to_light: "Switch to light colours",
    update: "ReDalia {version} is out.",
    update_news: "What's new",
    update_help: "How to update the instance",
    account: "How to watch",
    p2p_note: "Stremio downloads the video straight from other people and shares it with them meanwhile: whoever uses the same torrent sees your IP address.",
    key: "API key",
    find_key: "Where to find the key",
    cache_note: "This service does not say in advance what is cached. Results with ⚡ are already in your account, the others are checked when you open them.",
    ad_note: "The first time, AllDebrid sends you an email to allow access from this instance: confirm it, then create the addon.",
    password: "Password of this instance",
    text: "Text of the results",
    name: "Name",
    description: "Description",
    template_help: "Tap a variable to insert it. What you write between [[ and ]] disappears when the variables inside it are empty.",
    results: "Which results",
    resolutions: "Resolutions",
    sort: "Sort by",
    by_quality: "Quality",
    by_size: "Size",
    max_results: "Results at most",
    max_size: "Maximum size (GB)",
    no_limit: "No limit",
    uncached: "When a release is not cached, download it to my account",
    create: "Create my addon",
    install: "Install in Stremio",
    copy: "Copy the link",
    link_help: "The link contains your key in encrypted form. Anyone who has it can use your account through this addon: do not share it.",
    privacy: "This instance does not store your key: it stays encrypted in the link of your addon.",
    preview: "How it looks in Stremio",
    stats: ", an index of {torrents} torrents for {titles} titles",
    copied: "Link copied",
    copy_failed: "The browser did not allow copying. Copy the address of the Install button instead.",
    keep_key: "Leave empty to keep the current key",
    classic: "Classic", compact: "Compact", full: "Full", plain: "Plain", custom: "Custom",
    other: "Other",
    missing_key: "Enter your API key.",
    no_resolution: "Choose at least one resolution.",
    invalid_key: "The service did not accept this key. Check that it is complete and that your subscription is active.",
    new_device: "AllDebrid sent you an email to allow access from this instance. Confirm it, then press the button again.",
    limit: "The service is limiting requests for your account. Try again in a few minutes.",
    "wrong password": "The password of this instance is wrong.",
    "too many requests": "Too many attempts. Wait a minute and try again.",
    invalid: "Some values are not valid. Check numbers and variables in the text.",
    unavailable: "The service is not answering. Try again in a moment.",
    old_link: "This link was made with a different instance key. Create a new one.",
  },
  it: {
    stats: ", un indice di {torrents} torrent per {titles} titoli",
    to_dark: "Passa ai colori scuri",
    to_light: "Passa ai colori chiari",
    update: "È uscita ReDalia {version}.",
    copied: "Link copiato",
    copy_failed: "Il browser non ha permesso la copia. Copia l'indirizzo del pulsante Installa.",
    no_limit: "Nessun limite",
    keep_key: "Lascia vuoto per tenere la chiave attuale",
    classic: "Classico", compact: "Compatto", full: "Completo", plain: "Essenziale", custom: "Personalizzato",
    other: "Altre",
    missing_key: "Inserisci la tua chiave API.",
    no_resolution: "Scegli almeno una risoluzione.",
    invalid_key: "Il servizio non ha accettato la chiave. Controlla che sia completa e che l'abbonamento sia attivo.",
    new_device: "AllDebrid ti ha mandato un'email per autorizzare l'accesso da questa istanza. Conferma, poi premi di nuovo il pulsante.",
    limit: "Il servizio sta limitando le richieste del tuo account. Riprova tra qualche minuto.",
    "wrong password": "La password di questa istanza è sbagliata.",
    "too many requests": "Troppi tentativi. Aspetta un minuto e riprova.",
    invalid: "Alcuni valori non sono validi. Controlla i numeri e le variabili nel testo.",
    unavailable: "Il servizio non risponde. Riprova tra poco.",
    old_link: "Questo link è stato creato con un'altra chiave dell'istanza. Creane uno nuovo.",
  },
};
const REPOSITORY = "https://github.com/muntalgk/ReDalia";
const UPDATE_GUIDES = { it: "README.it.md#aggiornare", en: "README.md#updating" };
const KEY_PAGES = {
  torbox: "https://torbox.app/settings",
  realdebrid: "https://real-debrid.com/apitoken",
  alldebrid: "https://alldebrid.com/apikeys/",
};

const $ = (id) => document.getElementById(id);
const form = $("form");
const field = form.elements;
const token = location.pathname.match(/^\/([^/]+)\/configure$/)?.[1] ?? "";

let language = navigator.language.startsWith("it") ? "it" : "en";
let options;
let savedService = ""; // the service whose key is already inside the token
let lastTemplate = field.description_template;

for (const node of document.querySelectorAll("[data-t]")) TEXT.it[node.dataset.t] = node.textContent;

const t = (key) => TEXT[language][key] ?? key;

function translate() {
  document.documentElement.lang = language;
  $("language").textContent = language === "it" ? "English" : "Italiano";
  $("language").lang = language === "it" ? "en" : "it";
  for (const node of document.querySelectorAll("[data-t]")) node.textContent = t(node.dataset.t);
  field.max_size_gb.placeholder = t("no_limit");
  labelTheme();
  const { torrents, titles } = options.dalia;
  const number = (n) => n.toLocaleString(language, { useGrouping: "always" });
  $("stats").textContent = torrents
    ? t("stats").replace("{torrents}", number(torrents)).replace("{titles}", number(titles))
    : "";
  $("update").hidden = !options.update;
  $("update-text").textContent = t("update").replace("{version}", options.update);
  $("update-news").href = `${REPOSITORY}/releases/tag/v${options.update}`;
  $("update-help").href = `${REPOSITORY}/blob/main/${UPDATE_GUIDES[language]}`;
  showService();
}

function labelTheme() {
  const label = t(document.documentElement.dataset.theme === "dark" ? "to_light" : "to_dark");
  $("theme").title = label;
  $("theme").setAttribute("aria-label", label);
}

function showService() {
  const service = field.service.value;
  const debrid = service !== "p2p";
  for (const id of ["key-field", "key-help", "uncached-field", "link-help"])
    $(id).hidden = !debrid;
  $("p2p-note").hidden = debrid;
  $("privacy").hidden = !debrid || !$("done").hidden;
  if (debrid) $("key-link").href = KEY_PAGES[service];
  $("cache-note").hidden = !["realdebrid", "alldebrid"].includes(service);
  $("ad-note").hidden = service !== "alldebrid";
  field.api_key.placeholder = savedService === service ? t("keep_key") : "";
}

function choice(type, name, value, label) {
  const node = document.createElement("label");
  const input = Object.assign(document.createElement("input"), { type, name, value });
  const span = document.createElement("span");
  if (TEXT.it[label]) span.dataset.t = label;
  span.textContent = label;
  node.append(input, span);
  return node;
}

function build() {
  document.title = $("addon").textContent = options.addon;
  $("password-field").hidden = !options.password_required;
  field.max_results.max = options.max_results;
  field.max_results.value = Math.min(10, options.max_results);
  $("presets").append(
    ...[...Object.keys(options.presets), "custom"].map((p) => choice("radio", "preset", p, p)),
  );
  field.preset.value = "classic";
  $("resolutions").append(
    ...options.resolutions.map((r) => choice("checkbox", "resolutions", r, r)),
  );
  for (const box of field.resolutions) box.checked = true;
  $("variables").append(
    ...options.variables.map((name) =>
      Object.assign(document.createElement("button"), { type: "button", textContent: `{${name}}` }),
    ),
  );
}

function fill(config) {
  field.service.value = savedService = config.service;
  field.preset.value = config.preset;
  field.name_template.value = config.name_template;
  field.description_template.value = config.description_template;
  if (config.resolutions.length)
    for (const box of field.resolutions) box.checked = config.resolutions.includes(box.value);
  field.sort.value = config.sort;
  field.max_results.value = config.max_results;
  field.max_size_gb.value = config.max_size_gb || "";
  field.uncached.checked = config.uncached;
}

const templates = () => {
  const custom = field.preset.value === "custom";
  return {
    preset: field.preset.value,
    name_template: custom ? field.name_template.value : "",
    description_template: custom ? field.description_template.value : "",
  };
};

async function api(path, body) {
  const response = await fetch(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(Array.isArray(data.detail) || response.status === 422 ? "invalid" : data.detail);
  return data;
}

let previewTimer;
let previewNumber = 0;
function preview(delay = 0) {
  clearTimeout(previewTimer);
  previewTimer = setTimeout(async () => {
    const number = ++previewNumber;
    try {
      const cards = await api("/api/preview", { service: field.service.value, ...templates() });
      if (number !== previewNumber) return;
      $("preview").replaceChildren(
        ...cards.map(({ name, description }) => {
          const node = document.createElement("div");
          node.className = "result";
          const title = document.createElement("strong");
          title.textContent = name;
          const text = document.createElement("div");
          text.textContent = description;
          node.append(title, text);
          return node;
        }),
      );
    } catch {
      // an unfinished variable while typing: keep the last good preview
    }
  }, delay);
}

let previousPreset = "classic";
function presetChanged() {
  const preset = field.preset.value;
  if (preset === "custom" && !field.name_template.value)
    [field.name_template.value, field.description_template.value] = options.presets[previousPreset];
  if (preset !== "custom") previousPreset = preset;
  $("editor").hidden = preset !== "custom";
}

// The link takes the place of the button that made it, until a choice changes.
function showDone(done) {
  $("done").hidden = !done;
  $("create").hidden = done;
  $("privacy").hidden = done || field.service.value === "p2p";
}

function showError(key) {
  $("error").textContent = key ? (TEXT[language][key] ?? t("unavailable")) : "";
}

form.addEventListener("input", (event) => {
  showDone(false); // the link no longer matches the choices
  showError("");
  if (event.target.name === "service") showService();
  if (event.target.name === "preset") presetChanged();
  preview(event.target.tagName === "TEXTAREA" ? 250 : 0);
});

form.addEventListener("focusin", (event) => {
  if (event.target.tagName === "TEXTAREA") lastTemplate = event.target;
});

$("variables").addEventListener("click", (event) => {
  if (event.target.tagName !== "BUTTON") return;
  const { selectionStart, selectionEnd } = lastTemplate;
  lastTemplate.setRangeText(event.target.textContent, selectionStart, selectionEnd, "end");
  lastTemplate.focus();
  lastTemplate.dispatchEvent(new Event("input", { bubbles: true }));
});

$("theme").addEventListener("click", () => {
  toggleTheme();
  labelTheme();
});

$("language").addEventListener("click", () => {
  language = language === "it" ? "en" : "it";
  showDone(false); // the link holds the language of the messages
  showError("");
  translate();
});

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  showError("");
  const service = field.service.value;
  const debrid = service !== "p2p";
  if (debrid && !field.api_key.value.trim() && savedService !== service) {
    showError("missing_key");
    field.api_key.focus();
    return;
  }
  const chosen = [...field.resolutions].filter((box) => box.checked).map((box) => box.value);
  if (!chosen.length) {
    showError("no_resolution");
    return;
  }
  const submit = form.querySelector("[type=submit]");
  submit.disabled = true;
  try {
    const { manifest_url } = await api("/api/config", {
      previous: token,
      password: field.password.value,
      config: {
        service,
        api_key: debrid ? field.api_key.value.trim() : "",
        language,
        ...templates(),
        resolutions: chosen.length === field.resolutions.length ? [] : chosen,
        sort: field.sort.value,
        max_results: Number(field.max_results.value) || 10,
        max_size_gb: Number(field.max_size_gb.value) || 0,
        uncached: debrid && field.uncached.checked,
      },
    });
    $("install").href = manifest_url.replace(/^https?:/, "stremio:");
    $("copy").dataset.url = manifest_url;
    $("copy").textContent = t("copy");
    showDone(true);
    $("done").focus();
  } catch (error) {
    showError(error.message);
  } finally {
    submit.disabled = false;
  }
});

$("copy").addEventListener("click", async () => {
  try {
    await navigator.clipboard.writeText($("copy").dataset.url);
    $("copy").textContent = t("copied");
  } catch {
    showError("copy_failed");
  }
});

(async () => {
  try {
    const response = await fetch("/api/options");
    if (!response.ok) throw new Error(response.status);
    options = await response.json();
  } catch {
    $("create").disabled = true; // half a page: it has to be loaded again
    showError("unavailable");
    return;
  }
  build();
  let problem = "";
  if (token) {
    const response = await fetch(`/${token}/config`).catch(() => null);
    if (response?.ok) {
      const config = await response.json();
      fill(config);
      language = config.language;
    } else problem = response?.status === 404 ? "old_link" : "unavailable";
  }
  translate();
  presetChanged();
  preview();
  showError(problem);
})();
