const PAGE_SIZE = 50;
const WIDEST = 50; // percent, where the bar reaches the edge
const SAME_PRICE = 5; // percent, same as in Telegram messages

const form = document.querySelector("#filters");
const list = document.querySelector("#listings");
const status = document.querySelector("#status");
const more = document.querySelector("#more");
const template = document.querySelector("#listing");

const number = new Intl.NumberFormat("sr-Latn-RS", { maximumFractionDigits: 1 });
const day = new Intl.DateTimeFormat("sr-Latn-RS", { day: "numeric", month: "numeric", year: "numeric" });

let request = new AbortController();

async function getJson(url, signal) {
  const response = await fetch(url, { signal });
  if (!response.ok) throw new Error(`HTTP ${response.status}`);
  return response.json();
}

function currentFilters() {
  return new URLSearchParams([...new FormData(form)].filter(([, value]) => value !== ""));
}

function showStatus(text, isError = false) {
  status.textContent = text;
  status.classList.toggle("error", isError);
}

function countOf(total) {
  const singular = total % 10 === 1 && total % 100 !== 11;
  return `${number.format(total)} ${singular ? "oglas" : "oglasa"}`;
}

async function load({ append = false } = {}) {
  request.abort(); // a slow older answer must not replace a newer one
  if (!form.checkValidity()) {
    showStatus("Cena i površina moraju biti celi brojevi.", true);
    return;
  }
  request = new AbortController();
  const { signal } = request;
  const filters = currentFilters();
  history.replaceState(null, "", `?${filters}`);
  more.disabled = true;

  try {
    const offset = append ? list.children.length : 0;
    const page = await getJson(`api/listings?${filters}&limit=${PAGE_SIZE}&offset=${offset}`, signal);
    const rows = page.items.map(renderListing);
    if (append) list.append(...rows);
    else list.replaceChildren(...rows);
    more.hidden = page.items.length === 0 || list.children.length >= page.total;
    showStatus(page.total ? countOf(page.total) : "Nema takvih oglasa. Povećaj cenu ili izaberi drugu opštinu.");
  } catch (error) {
    if (error.name === "AbortError") return;
    showStatus("Oglasi nisu učitani. Proveri da li program radi, pa osveži stranu.", true);
  } finally {
    if (!signal.aborted) more.disabled = false;
  }
}

function renderListing(listing) {
  const row = template.content.firstElementChild.cloneNode(true);
  // titles come from other sites, so they are only ever set as text
  const set = (name, text) => (row.querySelector(`.${name}`).textContent = text);

  set("price", listing.price === null ? "Bez cene" : `${number.format(listing.price)} €`);
  set("title", listing.title);
  set("location", listing.location);
  set("area", listing.area === null ? "" : `${number.format(listing.area)} m²`);
  set("per-m2", listing.price_per_m2 === null ? "" : `${number.format(listing.price_per_m2)} €/m²`);
  set("features", listing.details);
  renderDeal(row, listing.deal, set);

  const link = row.querySelector(".link");
  if (/^https?:\/\//.test(listing.url)) link.href = listing.url;
  link.textContent = `Otvori oglas na sajtu ${listing.source}`;

  row.addEventListener("toggle", () => {
    if (row.open) loadHistory(row, listing.id);
  });
  return row;
}

function renderDeal(row, deal, set) {
  const cell = row.querySelector(".deal");
  if (!deal) {
    cell.classList.add("unrated");
    set("verdict", "bez ocene");
    set("compared", "Nema dovoljno sličnih stanova za poređenje ili je cena neobično niska.");
    return;
  }
  const { difference, municipality, compared } = deal;
  const size = Math.min(Math.abs(difference), WIDEST);
  cell.style.setProperty("--width", `${size}%`);
  cell.style.setProperty("--from", `${difference < 0 ? 50 - size : 50}%`);
  cell.classList.add(difference < 0 ? "cheaper" : "pricier");

  if (difference <= -SAME_PRICE) set("verdict", `${-difference}% jeftinije`);
  else if (difference >= SAME_PRICE) set("verdict", `${difference}% skuplje`);
  else {
    cell.classList.remove("cheaper", "pricier");
    set("verdict", "kao slični");
  }
  set("compared", `Poređeno po m² sa stanovima slične veličine u opštini ${municipality} (oglasa: ${compared}).`);
}

async function loadHistory(row, id) {
  const box = row.querySelector(".history");
  if (box.childElementCount) return;
  try {
    const { price_history: prices } = await getJson(`api/listings/${encodeURIComponent(id)}`);
    const items = prices.map(({ price, seen_at }) => {
      const item = document.createElement("li");
      const time = document.createElement("time");
      time.dateTime = seen_at;
      time.textContent = day.format(new Date(seen_at));
      item.append(time, `${number.format(price)} €`);
      return item;
    });
    const heading = document.createElement("p");
    heading.textContent = prices.length > 1 ? "Kako se cena menjala:" : "Cena se nije menjala otkad pratimo oglas:";
    const listOfPrices = document.createElement("ol");
    listOfPrices.append(...items);
    box.replaceChildren(...(items.length ? [heading, listOfPrices] : []));
  } catch {
    box.textContent = "Istorija cene nije učitana. Zatvori oglas i otvori ga ponovo.";
  }
}

async function loadMunicipalities() {
  const select = form.elements.municipality;
  for (const { name, listings } of await getJson("api/municipalities")) {
    select.add(new Option(`${name} (${listings})`, name));
  }
}

let typing;
form.addEventListener("input", () => {
  clearTimeout(typing);
  typing = setTimeout(load, 300);
});
form.addEventListener("submit", (event) => event.preventDefault());
more.addEventListener("click", () => load({ append: true }));

await loadMunicipalities().catch(() => {}); // the list still works without them
for (const [name, value] of new URLSearchParams(location.search)) {
  const field = form.elements.namedItem(name);
  if (field) field.value = value;
}
if (!form.elements.sort.value) form.elements.sort.value = "newest";
load();
