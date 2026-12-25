(() => {
  const skipLink = document.createElement("a");
  skipLink.className = "skip-link";
  skipLink.href = "#main-content";
  skipLink.textContent = "本文へスキップ";
  if (!document.querySelector("main")) {
    const main = document.createElement("main");
    main.id = "main-content";
    [...document.body.childNodes].forEach(node => main.append(node));
    document.body.append(skipLink, main);
  } else if (!document.querySelector("main").id) {
    document.querySelector("main").id = "main-content";
    document.body.prepend(skipLink);
  } else {
    document.body.prepend(skipLink);
  }

  const menuBar = document.createElement("div");
  menuBar.className = "report-menu-bar";
  menuBar.innerHTML = `
    <button class="report-menu-toggle" type="button" aria-haspopup="dialog"
      aria-controls="report-menu-dialog" aria-expanded="false">
      <span aria-hidden="true">☰</span> レポートメニュー
    </button>
  `;
  const menuButton = menuBar.querySelector("button");
  const menuDialog = document.createElement("dialog");
  menuDialog.className = "report-menu-dialog";
  menuDialog.id = "report-menu-dialog";
  menuDialog.setAttribute("aria-labelledby", "report-menu-title");
  menuDialog.innerHTML = `
    <div class="report-menu-header">
      <h2 id="report-menu-title">レポートメニュー</h2>
      <button class="report-menu-close" type="button" aria-label="メニューを閉じる">閉じる</button>
    </div>
    <section class="report-location-filters" aria-labelledby="report-location-title">
      <h3 id="report-location-title">地域 → 価格帯 → 店舗</h3>
      <p id="report-location-current" role="status">店舗の絞り込みなし</p>
      <div id="report-location-tree"></div>
      <button type="button" id="report-location-reset">店舗の絞り込みを解除</button>
      <p>地域はプロフィールURL、料金は保存済みの60分換算額を使用します。</p>
    </section>
    <nav aria-label="レポート">
      <section class="report-menu-group">
        <h3>出勤カレンダー</h3>
        <a href="weekly_schedule_okinilove.html">オキニラブ・7日間出勤カレンダー</a>
        <a href="weekly_schedule_tokai_ns.html">東海風俗・NS専門・7日間出勤カレンダー</a>
        <a href="calendar_report.html">カレンダー形式レポート</a>
      </section>
      <section class="report-menu-group">
        <h3>サイト別レポート</h3>
        <a href="tokai_final_report.html">東海風俗レポート</a>
        <a href="kanto_final_report.html">関東風俗レポート</a>
        <a href="ns_senmon_report.html">NS専門レポート</a>
        <a href="okinilove_remove_unknown.html">オキニラブレポート</a>
      </section>
      <section class="report-menu-group">
        <h3>分析</h3>
        <a href="reservation_difficulty.html">予約困難な人物</a>
      </section>
      <a class="report-menu-home" href="index.html">レポート一覧・ホーム</a>
    </nav>
  `;
  const closeMenuButton = menuDialog.querySelector(".report-menu-close");
  menuButton.addEventListener("click", () => {
    menuButton.setAttribute("aria-expanded", "true");
    menuDialog.showModal();
  });
  closeMenuButton.addEventListener("click", () => menuDialog.close());
  menuDialog.addEventListener("click", event => {
    const bounds = menuDialog.getBoundingClientRect();
    if (
      event.target === menuDialog &&
      (event.clientX < bounds.left || event.clientX > bounds.right ||
        event.clientY < bounds.top || event.clientY > bounds.bottom)
    ) {
      menuDialog.close();
    }
  });
  menuDialog.addEventListener("close", () => {
    menuButton.setAttribute("aria-expanded", "false");
    menuButton.focus();
  });
  menuDialog.querySelectorAll("a").forEach(link => {
    link.addEventListener("click", () => menuDialog.close());
  });
  document.body.insertBefore(menuBar, document.querySelector("main"));
  document.body.append(menuDialog);

  const prefectures = {
    hokkaido: "北海道", aomori: "青森県", iwate: "岩手県", miyagi: "宮城県", akita: "秋田県",
    yamagata: "山形県", fukushima: "福島県", ibaraki: "茨城県", tochigi: "栃木県",
    gunma: "群馬県", saitama: "埼玉県", chiba: "千葉県", tokyo: "東京都", kanagawa: "神奈川県",
    niigata: "新潟県", toyama: "富山県", ishikawa: "石川県", fukui: "福井県", yamanashi: "山梨県",
    nagano: "長野県", gifu: "岐阜県", shizuoka: "静岡県", aichi: "愛知県", mie: "三重県",
    shiga: "滋賀県", kyoto: "京都府", osaka: "大阪府", hyogo: "兵庫県", nara: "奈良県",
    wakayama: "和歌山県", tottori: "鳥取県", shimane: "島根県", okayama: "岡山県",
    hiroshima: "広島県", yamaguchi: "山口県", tokushima: "徳島県", kagawa: "香川県",
    ehime: "愛媛県", kochi: "高知県", fukuoka: "福岡県", saga: "佐賀県", nagasaki: "長崎県",
    kumamoto: "熊本県", oita: "大分県", miyazaki: "宮崎県", kagoshima: "鹿児島県", okinawa: "沖縄県",
  };
  const tree = menuDialog.querySelector("#report-location-tree");
  const currentLocation = menuDialog.querySelector("#report-location-current");
  const resetLocation = menuDialog.querySelector("#report-location-reset");
  const priceBands = [
    {key: "max10000", ceiling: 10000, label: "1万円以下"},
    {key: "max12000", ceiling: 12000, label: "1.2万円以下"},
    {key: "max15000", ceiling: 15000, label: "1.5万円以下"},
    {key: "max20000", ceiling: 20000, label: "2万円以下"},
    {key: "max25000", ceiling: 25000, label: "2.5万円以下"},
    {key: "max30000", ceiling: 30000, label: "3万円以下"},
    {key: "over30000", ceiling: Infinity, label: "3万円超"},
  ];
  const priceLabels = {
    ...Object.fromEntries(priceBands.map(({key, label}) => [key, label])),
    unknown: "料金不明",
  };
  let selectedLocation = null;

  function profileRegion(value) {
    try {
      const url = new URL(value);
      if (!/^(?:www\.)?cityheaven\.net$/i.test(url.hostname) || !/\/girlid-\d+/i.test(url.pathname)) {
        return "unknown";
      }
      const region = url.pathname.split("/")[1].toLowerCase();
      return prefectures[region] ? region : "unknown";
    } catch {
      return "unknown";
    }
  }
  window.reportProfileRegion = profileRegion;

  function profileShopKey(value) {
    try {
      const url = new URL(value);
      if (!/^(?:www\.)?cityheaven\.net$/i.test(url.hostname)) return "";
      const match = url.pathname.match(/^\/([a-z]+\/a\d+\/a\d+\/[^/]+)\/girlid-\d+(?:\/|$)/i);
      return match ? match[1].toLowerCase() : "";
    } catch {
      return "";
    }
  }
  window.reportProfileShopKey = profileShopKey;

  function locationRecord(row, article) {
    if (row.locationData) return row.locationData;
    const memberShop = row.matches(".member")
      ? row.querySelector(".member-name")?.lastChild?.textContent.match(/（(.*)）/)?.[1] : "";
    const shopValue = article?.dataset.shop || row.dataset.shop || row.dataset.shops?.split("|")[0] || memberShop || "";
    const headingShop = row.querySelector(":scope > h2 .shop")?.textContent.slice(1, -1) || "";
    let shops = (shopValue ? [shopValue] : headingShop.split(" / "))
      .map(shop => shop.trim()).filter(Boolean);
    if (!shops.length && row.matches(".report-entry")) {
      shops = [...row.querySelectorAll(".article-entry[data-shop]")].map(item => item.dataset.shop).filter(Boolean);
    }
    const link = row.querySelector(":scope > summary .person-identity a, :scope > h2 > a, .profile-link[href], .shop-cell > a, .member-name a");
    const raw = row.dataset.shopPrice;
    const amount = raw ? Number(raw) : NaN;
    return {
      shops, region: profileRegion(link?.href), shopKey: profileShopKey(link?.href),
      price: row.dataset.shopPriceStatus === "ok" && Number.isFinite(amount) && amount > 0 ? amount : null,
    };
  }

  function priceBandsFor(amount) {
    if (amount == null) return ["unknown"];
    const matches = priceBands.filter(({key, ceiling}) =>
      key === "over30000" ? amount > 30000 : amount <= ceiling).map(({key}) => key);
    return matches;
  }

  function locationMatches(record) {
    if (!selectedLocation) return true;
    if (selectedLocation.shop === null) {
      return record.shops.length === 0 && selectedLocation.region === record.region &&
        priceBandsFor(record.price).includes(selectedLocation.price);
    }
    if (!record.shops.includes(selectedLocation.shop)) return false;
    if (record.shopKey && selectedLocation.keys.has(record.shopKey)) return true;
    if (record.shopKey && selectedLocation.keys.size) return false;
    return selectedLocation.unambiguous &&
      (record.region === "unknown" || selectedLocation.region === "unknown" || record.region === selectedLocation.region);
  }

  const weeklyIndex = document.getElementById("weeklyIndex");
  let locationRecords;
  if (weeklyIndex) {
    locationRecords = JSON.parse(weeklyIndex.textContent).people.map(person => ({
      shops: person.shops || [],
      region: profileRegion(person.profileUrl),
      shopKey: profileShopKey(person.profileUrl),
      price: person.priceStatus === "ok" && Number(person.price) > 0 ? Number(person.price) : null,
    }));
  } else {
    const people = [...document.querySelectorAll("#people > .person")];
    const articles = people.length ? [] : [...document.querySelectorAll(".report-entry .article-entry")];
    const rows = people.length ? people : articles.length ? articles : [...document.querySelectorAll(
      "tbody tr[data-report], #reviews tbody tr.person-row, .calendar-grid .member"
    )];
    locationRecords = rows.map(row => articles.length
      ? locationRecord(row.closest(".report-entry"), row) : locationRecord(row));
  }

  function updateSelectedLocation() {
    currentLocation.textContent = selectedLocation
      ? `選択中: ${prefectures[selectedLocation.region] || "地域不明"} → ${priceLabels[selectedLocation.price]} → ${selectedLocation.shop ?? "店舗不明"}`
      : "店舗の絞り込みなし";
    tree.querySelectorAll("button[data-region]").forEach(button => {
      button.setAttribute("aria-pressed", String(
        selectedLocation !== null &&
        selectedLocation.region === button.dataset.region &&
        selectedLocation.price === button.dataset.price &&
        selectedLocation.shop === (button.dataset.unknown === "true" ? null : button.dataset.shop)
      ));
    });
  }

  function buildLocationTree() {
    const groups = new Map();
    locationRecords.forEach(record => {
      if (!groups.has(record.region)) groups.set(record.region, new Map());
      const prices = groups.get(record.region);
      const bands = priceBandsFor(record.price);
      (record.shops.length ? record.shops : [null]).forEach(shop => bands.forEach(band => {
        if (!prices.has(band)) prices.set(band, new Set());
        prices.get(band).add(shop);
      }));
    });
    const regions = [...groups.keys()].sort((a, b) =>
      a === "unknown" ? 1 : b === "unknown" ? -1 : prefectures[a].localeCompare(prefectures[b], "ja"));
    regions.forEach(region => {
      const regionDetails = document.createElement("details");
      const regionSummary = document.createElement("summary");
      regionSummary.textContent = prefectures[region] || "地域不明";
      regionDetails.append(regionSummary);
      [...priceBands.map(({key}) => key), "unknown"].forEach(price => {
        const shops = groups.get(region).get(price);
        if (!shops) return;
        const priceDetails = document.createElement("details");
        const priceSummary = document.createElement("summary");
        priceSummary.textContent = priceLabels[price];
        priceDetails.append(priceSummary);
        [...shops].sort((a, b) => a === null ? 1 : b === null ? -1 : a.localeCompare(b, "ja")).forEach(shop => {
          const button = document.createElement("button");
          button.type = "button";
          button.dataset.region = region;
          button.dataset.price = price;
          if (shop === null) button.dataset.unknown = "true";
          else button.dataset.shop = shop;
          button.textContent = shop ?? "店舗不明";
          button.setAttribute("aria-pressed", "false");
          button.addEventListener("click", () => {
            const sameName = locationRecords.filter(record => record.shops.includes(shop));
            const candidates = sameName.filter(record =>
              record.region === region && priceBandsFor(record.price).includes(price));
            const keys = new Set(candidates.map(record => record.shopKey).filter(Boolean));
            const allKeys = new Set(sameName.map(record => record.shopKey).filter(Boolean));
            const knownRegions = new Set(sameName.map(record => record.region).filter(value => value !== "unknown"));
            selectedLocation = { region, price, shop, keys, unambiguous: allKeys.size <= 1 && knownRegions.size <= 1 };
            applyLocationFilters();
            menuDialog.close();
          });
          priceDetails.append(button);
        });
        regionDetails.append(priceDetails);
      });
      tree.append(regionDetails);
    });
  }

  window.reportLocationMatches = (row, article) => locationMatches(locationRecord(row, article));
  const originalPriceMatches = window.shopPriceMatches;
  if (originalPriceMatches) {
    window.shopPriceMatches = row => originalPriceMatches(row) && window.reportLocationMatches(row);
  } else if (!document.querySelector(".calendar-grid .member") && locationRecords.length) {
    tree.hidden = true;
    resetLocation.disabled = true;
    menuDialog.querySelector(".report-location-filters p").textContent =
      "絞り込みを読み込めませんでした。ページを再読み込みしてください。";
  }
  const originalResetPrices = window.resetShopPrices;
  if (originalResetPrices) {
    window.resetShopPrices = () => {
      originalResetPrices();
      selectedLocation = null;
      updateSelectedLocation();
    };
  }
  function applyLocationFilters() {
    updateSelectedLocation();
    document.querySelectorAll(".calendar-grid .member").forEach(member => {
      member.hidden = !window.reportLocationMatches(member);
    });
    if (typeof window.applyCombinedFilter === "function") window.applyCombinedFilter();
    else if (typeof window.applyFilters === "function") window.applyFilters();
    else if (typeof window.filterPeople === "function") window.filterPeople();
    else document.dispatchEvent(new Event("shop-prices-change"));
  }
  resetLocation.addEventListener("click", () => {
    selectedLocation = null;
    applyLocationFilters();
  });
  if (!locationRecords.length) {
    menuDialog.querySelector(".report-location-filters").hidden = true;
  } else {
    buildLocationTree();
  }

  document.querySelectorAll('input[type="search"]').forEach(search => {
    search.addEventListener("keydown", event => {
      if (event.key !== "Escape" || !search.value) return;
      event.preventDefault();
      search.value = "";
      search.dispatchEvent(new Event("input", { bubbles: true }));
    });
  });

  const interactiveSelector =
    "a[href], button, input, select, textarea, [contenteditable]:not([contenteditable='false'])";

  const shopSearches = new Map();

  function filterShopOptions(select, search, status) {
    const query = search.value.trim().toLocaleLowerCase();
    const options = shopSearches.get(select).options;
    const selectedValue = select.value;
    let visible = 0;
    const filtered = options.filter(option => {
      if (!option.value) return true;
      const matches = option.textContent.toLocaleLowerCase().includes(query);
      if (matches) visible += 1;
      return matches || option.value === selectedValue;
    });
    select.replaceChildren(...filtered);
    select.value = selectedValue;
    status.textContent = `${visible} / ${options.filter(option => option.value).length} 店舗`;
  }

  function prepareShopFilters() {
    document.querySelectorAll("select[data-shop-filter]").forEach(select => {
      if (shopSearches.has(select)) return;
      const picker = document.createElement("div");
      picker.className = "shop-picker";
      const search = document.createElement("input");
      search.type = "search";
      search.className = "shop-filter-search";
      search.placeholder = "店舗名で検索";
      search.setAttribute("aria-label", `${select.getAttribute("aria-label") || "店舗"}の選択肢を検索`);
      const status = document.createElement("span");
      status.className = "shop-filter-status";
      status.setAttribute("aria-live", "polite");
      select.before(picker);
      picker.append(search, select, status);
      shopSearches.set(select, { search, options: [...select.options] });
      search.addEventListener("input", () => filterShopOptions(select, search, status));
      search.addEventListener("keydown", event => {
        if (event.key === "Enter") {
          event.preventDefault();
          select.focus();
        }
      });
      select.addEventListener("change", () => {
        if (select.value) return;
        search.value = "";
        filterShopOptions(select, search, status);
      });
      filterShopOptions(select, search, status);
    });
  }

  window.resetShopSearches = () => {
    shopSearches.forEach(({ search }, select) => {
      search.value = "";
      const status = select.parentElement.querySelector(".shop-filter-status");
      if (status) filterShopOptions(select, search, status);
    });
  };

  function findScrollContainer(element) {
    for (let parent = element.parentElement; parent; parent = parent.parentElement) {
      if (
        /^(auto|scroll|overlay)$/.test(getComputedStyle(parent).overflowY) &&
        parent.scrollHeight > parent.clientHeight
      ) {
        return parent;
      }
    }
    return document.scrollingElement;
  }

  function stickyTop(scrollContainer) {
    let bottom = scrollContainer === document.scrollingElement
      ? 0
      : scrollContainer.getBoundingClientRect().top;
    const candidates = scrollContainer === document.scrollingElement
      ? document.querySelectorAll(".sticky-toolbar")
      : scrollContainer.querySelectorAll("thead th");

    candidates.forEach(element => {
      const style = getComputedStyle(element);
      const rect = element.getBoundingClientRect();
      const containerTop = scrollContainer === document.scrollingElement
        ? 0
        : scrollContainer.getBoundingClientRect().top;
      if (
        (style.position === "sticky" || style.position === "fixed") &&
        rect.top <= containerTop + 1 &&
        rect.bottom > containerTop
      ) {
        bottom = Math.max(bottom, rect.bottom);
      }
    });
    return bottom;
  }

  function alignToTop(element) {
    const scrollContainer = findScrollContainer(element);
    const top = element.getBoundingClientRect().top;
    const offset = top - stickyTop(scrollContainer);
    if (Math.abs(offset) < 1) return;

    if (scrollContainer === document.scrollingElement) {
      window.scrollBy(0, offset);
    } else {
      scrollContainer.scrollTop += offset;
    }
  }

  function nextFrame() {
    return new Promise(resolve => requestAnimationFrame(resolve));
  }

  function detailsPeers(details) {
    if (details.matches(".report-entry")) {
      return [...details.parentElement.querySelectorAll(":scope > details.report-entry")];
    }
    const list = details.closest(".report-list");
    if (list && details.matches(".review-body")) {
      return [...list.querySelectorAll("details.review-body")];
    }
    return [...details.parentElement.querySelectorAll(":scope > details")];
  }

  function closePersonRowsExcept(openRow) {
    const tableBody = openRow.closest("tbody");
    syncPersonRows(tableBody, openRow);
  }

  function syncPersonRows(tableBody, openRow = null) {
    if (!tableBody) return;

    tableBody.querySelectorAll("tr.person-row").forEach(row => {
      const detailRow = row.nextElementSibling;
      if (!detailRow?.classList.contains("detail-row")) return;
      const open = row === openRow;
      row.classList.toggle("open", open);
      row.setAttribute("aria-expanded", String(open));
      detailRow.hidden = !open;
    });
  }

  function syncReviewButtons(tableBody) {
    if (!tableBody) return;
    tableBody.querySelectorAll('button[onclick^="toggleReviewRow("]').forEach(button => {
      const match = button.getAttribute("onclick").match(/^toggleReviewRow\(['"]([^'"]+)['"]\)$/);
      const row = match && document.getElementById(match[1]);
      if (!row) return;
      button.setAttribute("aria-controls", row.id);
      button.setAttribute("aria-expanded", String(getComputedStyle(row).display !== "none"));
    });
  }

  function closeReviewRowsExcept(openReviewRow) {
    const tableBody = openReviewRow.closest("tbody");
    if (!tableBody) return;
    tableBody.querySelectorAll("tr.review-row").forEach(row => {
      if (row === openReviewRow) return;
      row.style.display = "none";
    });
  }

  function preparePersonRows() {
    document.querySelectorAll("tr.person-row").forEach((row, index) => {
      const detailRow = row.nextElementSibling;
      if (!detailRow?.classList.contains("detail-row")) return;
      if (!detailRow.id) detailRow.id = `person-detail-${index + 1}`;
      row.tabIndex = 0;
      row.setAttribute("aria-controls", detailRow.id);
      row.setAttribute("aria-expanded", String(row.classList.contains("open")));
    });
    document.querySelectorAll('button[onclick^="toggleReviewRow("]').forEach(button => {
      const match = button.getAttribute("onclick").match(/^toggleReviewRow\(['"]([^'"]+)['"]\)$/);
      if (match) button.setAttribute("aria-controls", match[1]);
    });
  }

  // スマホでは、折りたたみ式ツールバーを持たないページの料金・絞り込みを1つの <details> にまとめ、
  // 初期状態では閉じて本文を先に見せる。
  function collapseMobileFilters() {
    if (!matchMedia("(max-width: 760px)").matches) return;
    if (document.getElementById("filterToggle")) return;
    const selector = "#shopPriceFilters, section.filters, .filter-group, label[for=personSearch], #personSearch, label.age-filter";
    const dateControls = document.querySelector('.filter-group input[name="dateMode"]')?.closest(".filter-group");
    const targets = [...document.querySelectorAll(selector)].filter(node => node !== dateControls);
    const weekly = document.querySelector("#toolbar #weeklySearch")?.closest("#toolbar");
    if (weekly) targets.push(weekly);
    if (!targets.length) return;
    const details = document.createElement("details");
    details.className = "mobile-filters";
    const summary = document.createElement("summary");
    summary.textContent = "絞り込み・料金";
    details.append(summary);
    targets[0].before(details);
    const weeklyPrimary = weekly?.querySelector(".weekly-primary") ?? weekly?.querySelector(".weekly-search");
    if (weeklyPrimary) details.before(weeklyPrimary);
    targets.forEach(node => details.append(node));
  }

  collapseMobileFilters();
  prepareShopFilters();
  preparePersonRows();

  document.addEventListener("keydown", event => {
    if (event.key !== "Enter" && event.key !== " ") return;
    if (!(event.target instanceof Element)) return;
    if (event.target.closest('[data-details-scroll="native"] summary')) return;
    const row = event.target.closest("tr.person-row");
    if (!row || event.target.closest(interactiveSelector)) return;
    event.preventDefault();
    row.click();
  });

  document.addEventListener("click", event => {
    if (!(event.target instanceof Element)) return;

    const summary = event.target.closest("summary");
    const details = summary?.parentElement;
    if (summary?.closest(".report-location-filters")) return;
    if (summary && details?.closest('[data-details-scroll="native"]')) return;
    if (summary && details?.tagName === "DETAILS" && !event.target.closest(interactiveSelector)) {
      const wasOpen = details.open;
      if (wasOpen) return;
      const peers = detailsPeers(details);
      requestAnimationFrame(async () => {
        if (!details.isConnected || !details.open) return;
        peers.forEach(peer => {
          if (peer !== details) peer.open = false;
        });
        await nextFrame();
        if (details.open) alignToTop(summary);
      });
      return;
    }

    const personRow = event.target.closest("tr.person-row");
    if (personRow && !event.target.closest(interactiveSelector)) {
      const wasOpen = personRow.classList.contains("open");
      if (wasOpen) {
        requestAnimationFrame(() => syncPersonRows(personRow.closest("tbody")));
        return;
      }
      requestAnimationFrame(async () => {
        if (!personRow.isConnected || !personRow.classList.contains("open")) return;
        closePersonRowsExcept(personRow);
        await nextFrame();
        if (personRow.classList.contains("open")) alignToTop(personRow);
      });
      return;
    }

    const reviewButton = event.target.closest('button[onclick^="toggleReviewRow("]');
    if (!reviewButton) return;
    const match = reviewButton.getAttribute("onclick").match(/^toggleReviewRow\(['"]([^'"]+)['"]\)$/);
    const reviewRow = match && document.getElementById(match[1]);
    if (!reviewRow) return;

    const wasVisible = getComputedStyle(reviewRow).display !== "none";
    if (wasVisible) {
      requestAnimationFrame(() => syncReviewButtons(reviewButton.closest("tbody")));
      return;
    }
    const headingRow = reviewButton.closest("tr");
    requestAnimationFrame(async () => {
      if (!reviewRow.isConnected || getComputedStyle(reviewRow).display === "none") return;
      closeReviewRowsExcept(reviewRow);
      syncReviewButtons(reviewButton.closest("tbody"));
      await nextFrame();
      if (getComputedStyle(reviewRow).display !== "none" && headingRow?.isConnected) {
        alignToTop(headingRow);
      }
    });
  }, true);

  // #search=店舗 名前[&fallback=名前] で開くと、検索欄に入力して絞り込む（通知リンク用）。
  function applySearchFromHash() {
    const params = new URLSearchParams(location.hash.replace(/^#/, ""));
    const query = params.get("search");
    const input = document.querySelector("#reportSearch, #search");
    if (!query || !input) return;
    const visibleCount = () => document.querySelectorAll("[data-search]:not([hidden])").length;
    const run = value => {
      input.value = value.toLocaleLowerCase();
      input.dispatchEvent(new Event("input", { bubbles: true }));
    };
    run(query);
    const fallback = params.get("fallback");
    if (fallback && visibleCount() === 0) run(fallback);
    const entries = document.querySelectorAll("details.report-entry[data-search]:not([hidden])");
    if (entries.length === 1) entries[0].open = true;
    (entries[0] || document.querySelector("[data-search]:not([hidden])"))?.scrollIntoView({ block: "start" });
  }

  window.addEventListener("load", applySearchFromHash);
})();
