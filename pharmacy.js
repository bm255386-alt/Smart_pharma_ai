const PHARM_API_BASE = "http://127.0.0.1:5000";

const EGYPT_GOVERNORATES = [
    { name: "القاهرة", keywords: ["القاهرة", "مدينة نصر", "مصر الجديدة", "التجمع الخامس", "القاهرة الجديدة", "القاهرة الكبرى", "حلوان", "المعادي", "هليوبوليس"] },
    { name: "الجيزة", keywords: ["الجيزة", "6 أكتوبر", "اكتوبر", "الشيخ زايد", "الدقي"] },
    { name: "القليوبية", keywords: ["القليوبية", "العبور", "بنها", "شبرا الخيمة"] },
    { name: "الإسكندرية", keywords: ["الإسكندرية", "الساحل الشمالي"] },
    { name: "البحيرة", keywords: ["البحيرة", "دمنهور"] },
    { name: "كفر الشيخ", keywords: ["كفر الشيخ"] },
    { name: "الدقهلية", keywords: ["الدقهلية", "المنصورة", "طلخا"] },
    { name: "الغربية", keywords: ["الغربية", "طنطا", "المحلة الكبرى", "كفر الزيات"] },
    { name: "المنوفية", keywords: ["المنوفية", "شبين الكوم"] },
    { name: "الشرقية", keywords: ["الشرقية", "الزقازيق"] },
    { name: "دمياط", keywords: ["دمياط"] },
    { name: "بورسعيد", keywords: ["بورسعيد"] },
    { name: "الإسماعيلية", keywords: ["الإسماعيلية"] },
    { name: "السويس", keywords: ["السويس"] },
    { name: "شمال سيناء", keywords: ["شمال سيناء", "العريش"] },
    { name: "جنوب سيناء", keywords: ["جنوب سيناء", "شرم الشيخ", "دهب"] },
    { name: "بني سويف", keywords: ["بني سويف"] },
    { name: "الفيوم", keywords: ["الفيوم"] },
    { name: "المنيا", keywords: ["المنيا"] },
    { name: "أسيوط", keywords: ["أسيوط"] },
    { name: "سوهاج", keywords: ["سوهاج"] },
    { name: "قنا", keywords: ["قنا"] },
    { name: "الأقصر", keywords: ["الأقصر"] },
    { name: "أسوان", keywords: ["أسوان"] },
    { name: "الوادي الجديد", keywords: ["الوادي الجديد"] },
    { name: "مطروح", keywords: ["مطروح", "الساحل الشمالي"] },
    { name: "البحر الأحمر", keywords: ["البحر الأحمر", "الغردقة"] },
];

let PHARM_DELIVERY_DATA = null;

function pharmacyBuildGovernorateOptions() {
    const sel = document.getElementById("pharmacyGov");
    if (!sel || sel.options.length > 0) return;
    sel.innerHTML = `<option value="">-- اختر محافظتك --</option>`;
    EGYPT_GOVERNORATES.forEach((g) => {
        const opt = document.createElement("option");
        opt.value = g.name;
        opt.textContent = g.name;
        sel.appendChild(opt);
    });
}

function initPharmacyTab() {
    pharmacyBuildGovernorateOptions();
    // خريطة "أقرب الصيدليات ليك" (Leaflet + OpenStreetMap tiles) اتشالت
    // بناءً على طلب المستخدم - OpenStreetMap كان بيرجع 403 (access
    // blocked) عنده من كذا أسبوع. باقي زرار "أقرب صيدلية على خرائط
    // جوجل" (pharmacyOpenGoogle) شغال عادي زي ما هو، مش محتاج أي
    // اعتماد على OSM خالص.
    // pharmacyInitNearbyMap();

    if (PHARM_DELIVERY_DATA) return;

    fetch(`${PHARM_API_BASE}/static/delivery.json`)
        .then((r) => r.json())
        .then((list) => {
            PHARM_DELIVERY_DATA = list;
            document.getElementById("pharmacyStatus").textContent =
                "اختر محافظتك من القائمة عشان تشوف الصيدليات اللي بتوصل لمنطقتك.";
        })
        .catch(() => {
            document.getElementById("pharmacyStatus").textContent =
                "تعذر تحميل بيانات صيدليات التوصيل..";
        });
}

function pharmacyMatchesGovernorate(entry, govKeywords) {
    if (entry.coverage === "all" || entry.coverage === "all_claimed") return true;
    const note = (entry.note || "").toString();
    if (entry.coverage === "limited") {
        return govKeywords.some((k) => note.includes(k));
    }
    return true; // coverage === "unknown": منعرفش نطاقها، نعرضها بتحذير بدل ما نخفيها
}

function pharmacyShowForGovernorate() {
    const sel = document.getElementById("pharmacyGov");
    const govName = sel.value;
    const list = document.getElementById("pharmacyList");
    const statusEl = document.getElementById("pharmacyStatus");
    list.innerHTML = "";

    if (!govName) {
        statusEl.textContent = "اختر محافظتك من القائمة الأول.";
        return;
    }
    if (!PHARM_DELIVERY_DATA) {
        statusEl.textContent = "البيانات لسه بتتحمل، حاول تاني بعد لحظة.";
        return;
    }

    const govInfo = EGYPT_GOVERNORATES.find((g) => g.name === govName);
    const govKeywords = govInfo ? govInfo.keywords : [govName];

    const matched = PHARM_DELIVERY_DATA.filter(
        (x) => (x.phone || x.website) && pharmacyMatchesGovernorate(x, govKeywords)
    );

    if (!matched.length) {
        statusEl.textContent = `مفيش بيانات صيدليات توصيل متاحة لمحافظة ${govName} دلوقتي.`;
        return;
    }

    // الصيدليات اللي "sponsored": true في delivery.json بتتعرض الأول
    // دايمًا (إعلانات مدفوعة)، وبعدين باقي الصيدليات بنفس الترتيب الأصلي.
    matched.sort((a, b) => (b.sponsored ? 1 : 0) - (a.sponsored ? 1 : 0));

    statusEl.textContent = `${matched.length} صيدلية بتوصل بتوصل لمحافظة ${govName}:`;

    matched.forEach((x) => {
        const card = document.createElement("div");
        card.className = "card" + (x.sponsored ? " sponsored-card" : "");

        if (x.sponsored) {
            const badge = document.createElement("span");
            badge.className = "sponsored-badge";
            badge.textContent = "⭐ صيدلية مميزة";
            card.appendChild(badge);
        }

        const h = document.createElement("h3");
        h.textContent = x.name;
        card.appendChild(h);

        const meta = document.createElement("div");
        meta.className = "meta";
        meta.textContent = x.note || "";
        card.appendChild(meta);

        if (x.coverage === "unknown") {
            const w = document.createElement("span");
            w.className = "warn";
            w.textContent = " اتصل واسأل ";
            card.appendChild(w);
        } else if (!x.verified) {
            const w = document.createElement("span");
            w.className = "warn";
            w.textContent = " ";
            card.appendChild(w);
        }

        const row = document.createElement("div");
        row.className = "row";

        if (x.phone) {
            const a = document.createElement("a");
            a.className = "btn call";
            a.href = "tel:" + x.phone.replace(/\s/g, "");
            a.textContent = " اتصل";
            row.appendChild(a);
        }
        if (x.website) {
            const a = document.createElement("a");
            a.className = "btn lnk";
            a.target = "_blank";
            a.rel = "noopener";
            a.href = /^https?:\/\//.test(x.website) ? x.website : "https://" + x.website;
            a.textContent = " الموقع";
            row.appendChild(a);
        }
        card.appendChild(row);

        list.appendChild(card);
    });
}

function pharmacyOpenGoogle() {
    const go = (pos) =>
        window.open(
            "https://www.google.com/maps/search/" + encodeURIComponent("صيدلية") +
            "/@" + pos[0] + "," + pos[1] + ",15z",
            "_blank"
        );
    if (!navigator.geolocation) {
        window.open("https://www.google.com/maps/search/" + encodeURIComponent("صيدلية"), "_blank");
        return;
    }
    navigator.geolocation.getCurrentPosition(
        (p) => go([p.coords.latitude, p.coords.longitude]),
        () => window.open("https://www.google.com/maps/search/" + encodeURIComponent("صيدلية"), "_blank")
    );
}

/* ============================================================
   الخريطة الحقيقية لأقرب الصيدليات (مدمجة جوه تاب الصيدليات)
   ============================================================ */

let _pharmNearbyBuilt = false;
let _pharmLeafletLoading = null;
let _pharmMap = null;
let _pharmLayer = null;
let _pharmUserPos = null;
let _pharmRadiusKm = 3;
let _pharmAllPharmacies = [];

function _pharmLoadLeaflet() {
    if (_pharmLeafletLoading) return _pharmLeafletLoading;

    _pharmLeafletLoading = new Promise((resolve, reject) => {
        if (window.L) {
            resolve();
            return;
        }
        const link = document.createElement("link");
        link.rel = "stylesheet";
        link.href = "https://unpkg.com/leaflet@1.9.4/dist/leaflet.css";
        document.head.appendChild(link);

        const script = document.createElement("script");
        script.src = "https://unpkg.com/leaflet@1.9.4/dist/leaflet.js";
        script.onload = () => resolve();
        script.onerror = () => reject(new Error("فشل تحميل مكتبة الخريطة"));
        document.head.appendChild(script);
    });

    return _pharmLeafletLoading;
}

function _pharmDist(a, b, c, d) {
    const R = 6371, r = Math.PI / 180;
    const dLat = (c - a) * r, dLon = (d - b) * r;
    const x = Math.sin(dLat / 2) ** 2 + Math.cos(a * r) * Math.cos(c * r) * Math.sin(dLon / 2) ** 2;
    return 2 * R * Math.asin(Math.sqrt(x));
}

function pharmacyInitNearbyMap() {
    if (_pharmNearbyBuilt) return;
    const section = document.getElementById("pharmacySection");
    if (!section) return;
    _pharmNearbyBuilt = true;

    const box = document.createElement("div");
    box.id = "pharmNearbyBox";
    box.className = "result-section";
    box.innerHTML = `
        <h3>أقرب الصيدليات ليك</h3>
        <div id="pharmNearMap" style="height:260px;width:100%;border-radius:12px;overflow:hidden;margin-bottom:10px;background:#eee;"></div>
        <div style="display:flex;gap:8px;flex-wrap:wrap;margin-bottom:8px;">
            <button type="button" onclick="pharmacyLocate()"
                    style="flex:1;min-width:140px;padding:10px;border-radius:8px;border:none;background:#2b7a78;color:#fff;cursor:pointer;">
                استخدم موقعي
            </button>
            <button type="button" onclick="pharmacyExpandSearch()"
                    style="flex:1;min-width:140px;padding:10px;border-radius:8px;border:none;background:#6b7280;color:#fff;cursor:pointer;">
                وسّع البحث
            </button>
        </div>
        <p id="pharmNearStatus" style="color:#666;font-size:0.9rem;margin-bottom:8px;">بيتحمّل بيانات الصيدليات...</p>
        <div id="pharmNearList"></div>
    `;
    section.insertBefore(box, section.firstChild);

    _pharmLoadLeaflet()
        .then(() => {
            _pharmMap = L.map("pharmNearMap").setView([30.05, 31.24], 11);
            L.tileLayer("https://{s}.basemaps.cartocdn.com/light_all/{z}/{x}/{y}{r}.png", {
                maxZoom: 19,
                subdomains: "abcd",
                attribution: '© OpenStreetMap contributors © <a href="https://carto.com/attributions">CARTO</a>',
            }).addTo(_pharmMap);
            _pharmLayer = L.layerGroup().addTo(_pharmMap);

            return fetch(`${PHARM_API_BASE}/static/pharmacies/pharmacies.geojson`);
        })
        .then((r) => r.json())
        .then((d) => {
            _pharmAllPharmacies = d.features.map((f) => ({
                name: f.properties.name,
                phones: f.properties.phones || [],
                address: f.properties.address,
                city: f.properties.city,
                lon: f.geometry.coordinates[0],
                lat: f.geometry.coordinates[1],
            }));
            document.getElementById("pharmNearStatus").textContent =
                `تم تحميل ${_pharmAllPharmacies.length} صيدلية. اضغط "استخدم موقعي".`;
        })
        .catch(() => {
            document.getElementById("pharmNearStatus").textContent =
                "تعذر تحميل بيانات الصيدليات أو الخريطة. تأكد إن الباك إند شغال.";
        });
}

function pharmacyLocate() {
    const statusEl = document.getElementById("pharmNearStatus");
    if (!navigator.geolocation) {
        statusEl.textContent = "المتصفح ده مش بيدعم تحديد الموقع. اضغط على الخريطة في مكانك بدل كده.";
        _pharmManualPick();
        return;
    }
    statusEl.textContent = "جاري تحديد موقعك...";
    navigator.geolocation.getCurrentPosition(
        (p) => {
            _pharmUserPos = [p.coords.latitude, p.coords.longitude];
            _pharmRadiusKm = 3;
            pharmacyShowNearby();
        },
        () => {
            statusEl.textContent = "مقدرناش نحدد موقعك. اضغط على الخريطة في مكانك.";
            _pharmManualPick();
        },
        { enableHighAccuracy: true, timeout: 10000 }
    );
}

function _pharmManualPick() {
    if (!_pharmMap) return;
    _pharmMap.once("click", (e) => {
        _pharmUserPos = [e.latlng.lat, e.latlng.lng];
        _pharmRadiusKm = 3;
        pharmacyShowNearby();
    });
}

function pharmacyExpandSearch() {
    if (!_pharmUserPos) {
        document.getElementById("pharmNearStatus").textContent = "حدد موقعك الأول.";
        return;
    }
    _pharmRadiusKm = _pharmRadiusKm < 5 ? 5 : _pharmRadiusKm * 2;
    pharmacyShowNearby();
}

function pharmacyShowNearby() {
    if (!_pharmMap || !_pharmUserPos) return;

    _pharmLayer.clearLayers();
    L.circleMarker(_pharmUserPos, { radius: 9, color: "#e11d48", fillOpacity: 1 })
        .addTo(_pharmLayer)
        .bindPopup("موقعك");

    const all = _pharmAllPharmacies
        .map((p) => ({ ...p, km: _pharmDist(_pharmUserPos[0], _pharmUserPos[1], p.lat, p.lon) }))
        .sort((a, b) => a.km - b.km);

    const steps = [_pharmRadiusKm, 10, 25, 50].filter((v, i, a) => v >= _pharmRadiusKm && a.indexOf(v) === i);
    let near = [];
    for (const r of steps) {
        near = all.filter((p) => p.km <= r).slice(0, 10);
        _pharmRadiusKm = r;
        if (near.length >= 5) break;
    }

    const list = document.getElementById("pharmNearList");
    list.innerHTML = "";
    const statusEl = document.getElementById("pharmNearStatus");

    if (!near.length) {
        statusEl.textContent = `مفيش صيدليات مسجلة في نطاق ${_pharmRadiusKm} كم. اضغط "وسّع البحث" أو اتصل بصيدلية تعرفها.`;
        _pharmMap.setView(_pharmUserPos, 12);
        return;
    }

    statusEl.textContent = `أقرب ${near.length} صيدلية (في نطاق ${_pharmRadiusKm} كم)`;

    const pts = [_pharmUserPos];
    near.forEach((p) => {
        pts.push([p.lat, p.lon]);
        L.marker([p.lat, p.lon]).addTo(_pharmLayer).bindPopup(p.name);

        const card = document.createElement("div");
        card.className = "card";

        const h = document.createElement("h3");
        h.textContent = p.name;
        const m = document.createElement("div");
        m.className = "meta";
        m.textContent = p.km.toFixed(1) + " كم" + (p.address ? " • " + p.address : p.city ? " • " + p.city : "");
        const row = document.createElement("div");
        row.className = "row";

        if (p.phones.length) {
            const a = document.createElement("a");
            a.className = "btn call";
            a.href = "tel:" + p.phones[0];
            a.textContent = " اتصل";
            row.appendChild(a);
        }
        const d = document.createElement("a");
        d.className = "btn dir";
        d.target = "_blank";
        d.rel = "noopener";
        d.href = "https://www.google.com/maps/dir/?api=1&destination=" + p.lat + "," + p.lon + "&travelmode=driving";
        d.textContent = " وصّلني";
        row.appendChild(d);

        card.append(h, m, row);
        list.appendChild(card);
    });

    _pharmMap.fitBounds(pts, { padding: [30, 30] });
}