const API_BASE = "http://127.0.0.1:5000";

const articlesBtn = document.getElementById("articlesBtn");
const articlesModal = document.getElementById("articlesModal");
const articlesCloseBtn = document.getElementById("articlesCloseBtn");
const enableArticleReminderBtn = document.getElementById("enableArticleReminderBtn");
const dailyArticleBox = document.getElementById("dailyArticleBox");
const allArticlesList = document.getElementById("allArticlesList");

const tabPhotoBtn = document.getElementById("tabPhotoBtn");
const tabSearchBtn = document.getElementById("tabSearchBtn");
const photoSection = document.getElementById("photoSection");
const searchSection = document.getElementById("searchSection");

const menuToggleBtn = document.getElementById("menuToggleBtn");
const navMenu = document.getElementById("navMenu");
const navMenuOverlay = document.getElementById("navMenuOverlay");
const pharmacyMenuBtn = document.getElementById("pharmacyMenuBtn");
const pharmacyModal = document.getElementById("pharmacyModal");
const aboutBtn = document.getElementById("aboutBtn");
const aboutModal = document.getElementById("aboutModal");
const aboutCloseBtn = document.getElementById("aboutCloseBtn");

const uploadBox = document.getElementById("uploadBox");
const imageInput = document.getElementById("imageInput");
const imagePreviewGrid = document.getElementById("imagePreviewGrid");
const scanBtn = document.getElementById("scanBtn");

const searchInput = document.getElementById("searchInput");
const searchBtn = document.getElementById("searchBtn");

const tabChatBtn = document.getElementById("tabChatBtn");
const chatSection = document.getElementById("chatSection");
const chatHistoryArea = document.getElementById("chatHistoryArea");
const chatInput = document.getElementById("chatInput");
const chatSendBtn = document.getElementById("chatSendBtn");

// سيرفر الشات الطبي منفصل تمامًا عن باك إند التعرف على الأدوية
// (medbot/scripts/04_chat_api.py)
const CHAT_API_BASE = "http://127.0.0.1:5050";


const loadingIndicator = document.getElementById("loadingIndicator");
const loadingText = document.getElementById("loadingText");
const resultArea = document.getElementById("resultArea");

const healthProfileBtn = document.getElementById("healthProfileBtn");
const healthProfileModal = document.getElementById("healthProfileModal");
const profileSaveBtn = document.getElementById("profileSaveBtn");
const profileCancelBtn = document.getElementById("profileCancelBtn");
const profileOtherText = document.getElementById("profileOtherText");

const profileAge = document.getElementById("profileAge");
const profileWeight = document.getElementById("profileWeight");
const profileGenderMale = document.getElementById("profileGenderMale");
const profileGenderFemale = document.getElementById("profileGenderFemale");
const profileReproductiveSection = document.getElementById("profileReproductiveSection");
const profPossiblePregnancy = document.getElementById("profPossiblePregnancy");
const profPregnantNow = document.getElementById("profPregnantNow");
const profBreastfeeding = document.getElementById("profBreastfeeding");
const profileSurgeriesText = document.getElementById("profileSurgeriesText");
const allergyDrugsList = document.getElementById("allergyDrugsList");
const addAllergyDrugBtn = document.getElementById("addAllergyDrugBtn");
const profileOtherAllergiesText = document.getElementById("profileOtherAllergiesText");
const pastReactionsList = document.getElementById("pastReactionsList");
const addPastReactionBtn = document.getElementById("addPastReactionBtn");
const profileCurrentMedsText = document.getElementById("profileCurrentMedsText");
const profileSupplementsText = document.getElementById("profileSupplementsText");
const profileSmoking = document.getElementById("profileSmoking");
const profileAlcohol = document.getElementById("profileAlcohol");

const myMedsBtn = document.getElementById("myMedsBtn");
const myMedsModal = document.getElementById("myMedsModal");
const myMedsCloseBtn = document.getElementById("myMedsCloseBtn");
const todayReminderBanner = document.getElementById("todayReminderBanner");

let selectedFiles = [];

/* ============================================================
   التابات: الصورة / الاسم
   ============================================================ */
const TABS = [
    { btn: tabPhotoBtn, section: photoSection },
    { btn: tabSearchBtn, section: searchSection },
    { btn: tabChatBtn, section: chatSection },
];

function activateTab(activeBtn) {
    TABS.forEach(({ btn, section }) => {
        const isActive = btn === activeBtn;
        btn.classList.toggle("active", isActive);
        section.classList.toggle("active", isActive);
    });
}

tabPhotoBtn.addEventListener("click", () => activateTab(tabPhotoBtn));
tabSearchBtn.addEventListener("click", () => activateTab(tabSearchBtn));

tabChatBtn.addEventListener("click", () => activateTab(tabChatBtn));


/* ============================================================
   قائمة الصفحة (☰): ملفي الصحي / أدويتي / مقالات تهمك / صيدليات
   التوصيل — التلاتة التانيين والصيدليات بقوا مودال بيتفتح من هنا
   ============================================================ */
let _pharmacyInitialized = false;

function openNavMenu() {
    navMenu.classList.remove("hidden");
    navMenuOverlay.classList.remove("hidden");
}
function closeNavMenu() {
    navMenu.classList.add("hidden");
    navMenuOverlay.classList.add("hidden");
}
menuToggleBtn.addEventListener("click", openNavMenu);
navMenuOverlay.addEventListener("click", closeNavMenu);

function closeAllModals() {
    document.querySelectorAll(".modal-overlay").forEach((overlay) => {
        overlay.classList.add("hidden");
    });
}

pharmacyMenuBtn.addEventListener("click", () => {
    closeNavMenu();
    closeAllModals();
    pharmacyModal.classList.remove("hidden");
    if (!_pharmacyInitialized) {
        _pharmacyInitialized = true;
        initPharmacyTab();
    }
});

aboutBtn.addEventListener("click", () => {
    closeNavMenu();
    closeAllModals();
    aboutModal.classList.remove("hidden");
});
aboutCloseBtn.addEventListener("click", () => aboutModal.classList.add("hidden"));


document.querySelectorAll(".modal-x-close").forEach((btn) => {
    btn.addEventListener("click", () => {
        document.getElementById(btn.dataset.modal).classList.add("hidden");
    });
});
document.querySelectorAll(".modal-overlay").forEach((overlay) => {
    overlay.addEventListener("click", (e) => {
        if (e.target === overlay) overlay.classList.add("hidden");
    });
});

/* ============================================================
   الملف الصحي: متخزّن محليًا (localStorage) على جهاز المستخدم بس —
   بنستخدمه عشان ننبّه لو في دواء متعارض مع حالته
   ============================================================ */
const HEALTH_PROFILE_KEY = "smartPharmaHealthProfile";
const CONDITION_KEYS = new Set([
    "diabetes", "hypertension", "heart", "kidney", "liver",
    "asthma", "epilepsy", "peptic_ulcer", "thyroid",
]);
const ALLERGY_CLASS_KEYS = new Set(["penicillin", "aspirin_nsaid", "sulfa"]);

function emptyHealthProfile() {
    return {
        age: null, weight: null, gender: null,
        reproductive: { possible_pregnancy: false, pregnant_now: false, breastfeeding: false },
        conditions: [], allergies: [],
        allergy_drugs: [], past_reactions: [],
        other_allergies_text: "", surgeries_text: "",
        current_meds: [], supplements_text: "",
        smoking: false, alcohol: false,
        other_text: "",
    };
}

function getHealthProfile() {
    try {
        const raw = localStorage.getItem(HEALTH_PROFILE_KEY);
        if (!raw) return emptyHealthProfile();
        return { ...emptyHealthProfile(), ...JSON.parse(raw) };
    } catch (e) {
        return emptyHealthProfile();
    }
}

function saveHealthProfile(profile) {
    try {
        localStorage.setItem(HEALTH_PROFILE_KEY, JSON.stringify(profile));
    } catch (e) {
        // تخزين محلي مش متاح (وضع تصفح خاص مثلًا) — نتجاهل بهدوء
    }
}

function hasAnyProfileData(profile) {
    const repro = profile.reproductive || {};
    return (profile.conditions && profile.conditions.length > 0) ||
        (profile.allergies && profile.allergies.length > 0) ||
        (profile.allergy_drugs && profile.allergy_drugs.length > 0) ||
        (profile.past_reactions && profile.past_reactions.length > 0) ||
        (profile.current_meds && profile.current_meds.length > 0) ||
        (profile.age !== null && profile.age !== undefined && profile.age !== "") ||
        !!profile.smoking || !!profile.alcohol ||
        repro.possible_pregnancy || repro.pregnant_now || repro.breastfeeding ||
        (profile.other_allergies_text && profile.other_allergies_text.trim().length > 0) ||
        (profile.supplements_text && profile.supplements_text.trim().length > 0) ||
        (profile.other_text && profile.other_text.trim().length > 0);
}

function createDrugReactionRow(container, name, reaction) {
    const row = document.createElement("div");
    row.className = "dynamic-row";
    row.innerHTML = `
        <input type="text" class="dr-name" placeholder="اسم الدواء" value="${escapeAndFormat(name || "")}">
        <input type="text" class="dr-reaction" placeholder="رد الفعل / العرض" value="${escapeAndFormat(reaction || "")}">
        <button type="button" class="remove-row-btn" title="شيل">×</button>
    `;
    row.querySelector(".remove-row-btn").addEventListener("click", () => row.remove());
    container.appendChild(row);
}

function readDrugReactionRows(container) {
    return Array.from(container.querySelectorAll(".dynamic-row")).map((row) => ({
        name: row.querySelector(".dr-name").value.trim(),
        reaction: row.querySelector(".dr-reaction").value.trim(),
    })).filter((item) => item.name);
}

addAllergyDrugBtn.addEventListener("click", () => createDrugReactionRow(allergyDrugsList, "", ""));
addPastReactionBtn.addEventListener("click", () => createDrugReactionRow(pastReactionsList, "", ""));

function updateReproductiveVisibility() {
    profileReproductiveSection.classList.toggle("hidden", !profileGenderFemale.checked);
}
profileGenderMale.addEventListener("change", updateReproductiveVisibility);
profileGenderFemale.addEventListener("change", updateReproductiveVisibility);

function textToList(text) {
    return (text || "").split(/[\n,،]+/).map((t) => t.trim()).filter(Boolean);
}

function openHealthProfileModal() {
    const profile = getHealthProfile();
    const selected = new Set([...(profile.conditions || []), ...(profile.allergies || [])]);
    healthProfileModal.querySelectorAll("input.profile-cb").forEach((cb) => {
        cb.checked = selected.has(cb.value);
    });

    profileAge.value = profile.age ?? "";
    profileWeight.value = profile.weight ?? "";
    profileGenderMale.checked = profile.gender === "male";
    profileGenderFemale.checked = profile.gender === "female";

    const repro = profile.reproductive || {};
    profPossiblePregnancy.checked = !!repro.possible_pregnancy;
    profPregnantNow.checked = !!repro.pregnant_now;
    profBreastfeeding.checked = !!repro.breastfeeding;
    updateReproductiveVisibility();

    profileSurgeriesText.value = profile.surgeries_text || "";
    profileOtherAllergiesText.value = profile.other_allergies_text || "";
    profileCurrentMedsText.value = (profile.current_meds || []).join("\n");
    profileSupplementsText.value = profile.supplements_text || "";
    profileSmoking.checked = !!profile.smoking;
    profileAlcohol.checked = !!profile.alcohol;
    profileOtherText.value = profile.other_text || "";

    allergyDrugsList.innerHTML = "";
    (profile.allergy_drugs || []).forEach((item) => createDrugReactionRow(allergyDrugsList, item.name, item.reaction));
    pastReactionsList.innerHTML = "";
    (profile.past_reactions || []).forEach((item) => createDrugReactionRow(pastReactionsList, item.name, item.reaction));

    healthProfileModal.classList.remove("hidden");
}

healthProfileBtn.addEventListener("click", () => {
    closeNavMenu();
    closeAllModals();
    openHealthProfileModal();
});
profileCancelBtn.addEventListener("click", () => healthProfileModal.classList.add("hidden"));

profileSaveBtn.addEventListener("click", () => {
    const conditions = [];
    const allergies = [];
    healthProfileModal.querySelectorAll("input.profile-cb:checked").forEach((cb) => {
        if (CONDITION_KEYS.has(cb.value)) conditions.push(cb.value);
        else if (ALLERGY_CLASS_KEYS.has(cb.value)) allergies.push(cb.value);
    });

    const gender = profileGenderFemale.checked ? "female" : (profileGenderMale.checked ? "male" : null);

    saveHealthProfile({
        age: profileAge.value ? Number(profileAge.value) : null,
        weight: profileWeight.value ? Number(profileWeight.value) : null,
        gender,
        reproductive: gender === "female" ? {
            possible_pregnancy: profPossiblePregnancy.checked,
            pregnant_now: profPregnantNow.checked,
            breastfeeding: profBreastfeeding.checked,
        } : { possible_pregnancy: false, pregnant_now: false, breastfeeding: false },
        conditions,
        allergies,
        allergy_drugs: readDrugReactionRows(allergyDrugsList),
        past_reactions: readDrugReactionRows(pastReactionsList),
        other_allergies_text: profileOtherAllergiesText.value,
        surgeries_text: profileSurgeriesText.value,
        current_meds: textToList(profileCurrentMedsText.value),
        supplements_text: profileSupplementsText.value,
        smoking: profileSmoking.checked,
        alcohol: profileAlcohol.checked,
        other_text: profileOtherText.value,
    });
    healthProfileModal.classList.add("hidden");
});

async function checkAndRenderContraindications(bubble, slug) {
    const profile = getHealthProfile();
    if (!hasAnyProfileData(profile)) return;

    try {
        const resp = await fetch(`${API_BASE}/check_contraindications`, {
            method: "POST",
            headers: { "Content-Type": "application/json; charset=utf-8" },
            body: JSON.stringify({ slug, profile }),
        });
        const data = await resp.json();
        if (data.status === "ok" && data.flagged && data.reasons && data.reasons.length > 0) {
            const html = `
                <div class="result-section danger profile-conflict">
                    <h3> تعارض مع ملفك الصحي</h3>
                    ${data.reasons.map((r) => `<p>${escapeAndFormat(r.label_ar)}</p>`).join("")}
                    <p style="font-size:0.85rem;color:#888;margin-top:6px;">ده فحص  مبدئي، مش بديل عن استشارة الطبيب أو الصيدلي.</p>
                </div>
            `;
            addInstantBlock(bubble, html);
        }
    } catch (error) {
        //  فشل الفحص 
    }
}

/* ============================================================
   "أدويتي": قايمة متخزّنة محليًا + بانر "جرعتك النهاردة" لما تفتح
   التطبيق — من غير أي إشعارات حقيقية (push notifications)
   ============================================================ */
const MY_MEDS_KEY = "smartPharmaMyMeds";

function getMyMeds() {
    try {
        const raw = localStorage.getItem(MY_MEDS_KEY);
        return raw ? JSON.parse(raw) : [];
    } catch (e) {
        return [];
    }
}

function saveMyMeds(list) {
    try {
        localStorage.setItem(MY_MEDS_KEY, JSON.stringify(list));
    } catch (e) {
        // تجاهل بهدوء
    }
}

function addToMyMeds(slug, nameAr, nameEn, doseText) {
    const list = getMyMeds();
    list.push({ slug, name: nameEn, nameAr, dose_text: doseText, added_at: new Date().toISOString() });
    saveMyMeds(list);
    renderTodayReminderBanner();
}

function removeFromMyMeds(index) {
    const list = getMyMeds();
    list.splice(index, 1);
    saveMyMeds(list);
    renderTodayReminderBanner();
    renderMyMedsModalList();
}

function renderTodayReminderBanner() {
    const list = getMyMeds();
    if (list.length === 0) {
        todayReminderBanner.classList.add("hidden");
        todayReminderBanner.innerHTML = "";
        return;
    }
    todayReminderBanner.innerHTML = `
        <div class="reminder-banner">
            <strong> جرعتك النهاردة:</strong>
            ${list.map((m) => `<span class="reminder-pill">${escapeAndFormat(m.nameAr || m.name)}${m.dose_text ? " — " + escapeAndFormat(m.dose_text) : ""}</span>`).join("")}
        </div>
    `;
    todayReminderBanner.classList.remove("hidden");
}

function renderMyMedsModalList() {
    const list = getMyMeds();
    const container = document.getElementById("myMedsList");
    if (list.length === 0) {
        container.innerHTML = `<p style="color:#888;">لسه مضفتش أي دواء لقائمتك. من كارت أي دواء اضغط "ضيف لأدويتي".</p>`;
        return;
    }
    container.innerHTML = list.map((m, i) => `
        <div class="suggestion-item my-med-item">
            <div>
                <strong>${escapeAndFormat(m.nameAr || m.name)}</strong>
                ${m.dose_text ? `<div class="suggestion-sub">${escapeAndFormat(m.dose_text)}</div>` : ""}
            </div>
            <button type="button" class="my-med-remove" data-i="${i}">حذف</button>
        </div>
    `).join("");
    container.querySelectorAll(".my-med-remove").forEach((btn) => {
        btn.addEventListener("click", () => removeFromMyMeds(parseInt(btn.dataset.i, 10)));
    });
}

myMedsBtn.addEventListener("click", () => {
    closeNavMenu();
    closeAllModals();
    renderMyMedsModalList();
    myMedsModal.classList.remove("hidden");
});
myMedsCloseBtn.addEventListener("click", () => myMedsModal.classList.add("hidden"));

function wireTrackButton(block, slug, nameEn, nameAr) {
    const btn = block.querySelector(".track-toggle-btn");
    const form = block.querySelector(".track-form");
    const input = block.querySelector(".track-dose-input");
    const saveBtn = block.querySelector(".track-save-btn");

    btn.addEventListener("click", () => form.classList.toggle("hidden"));
    saveBtn.addEventListener("click", () => {
        addToMyMeds(slug, nameAr, nameEn, input.value.trim());
        btn.textContent = " اتضاف لأدويتي";
        btn.disabled = true;
        form.classList.add("hidden");
    });
}

renderTodayReminderBanner();

/* ============================================================
   رفع الصورة (أو أكتر من صورة مع بعض) والبحث بالاسم
   ============================================================ */
uploadBox.addEventListener("click", () => imageInput.click());

imageInput.addEventListener("change", () => {
    selectedFiles = Array.from(imageInput.files || []);
    scanBtn.disabled = selectedFiles.length === 0;
    renderPreviewGrid();
});

function renderPreviewGrid() {
    imagePreviewGrid.innerHTML = "";

    if (selectedFiles.length === 0) {
        imagePreviewGrid.classList.add("hidden");
        return;
    }

    imagePreviewGrid.classList.remove("hidden");

    selectedFiles.forEach((file, i) => {
        const thumb = document.createElement("div");
        thumb.className = "preview-thumb";

        const img = document.createElement("img");
        thumb.appendChild(img);

        const reader = new FileReader();
        reader.onload = (e) => { img.src = e.target.result; };
        reader.readAsDataURL(file);

        const removeBtn = document.createElement("button");
        removeBtn.type = "button";
        removeBtn.className = "preview-remove";
        removeBtn.textContent = "×";
        removeBtn.title = "شيل الصورة دي";
        removeBtn.addEventListener("click", (e) => {
            e.stopPropagation();
            selectedFiles.splice(i, 1);
            imageInput.value = "";
            renderPreviewGrid();
        });
        thumb.appendChild(removeBtn);

        imagePreviewGrid.appendChild(thumb);
    });
}

async function runImageSearch() {
    clearResultArea();

    if (selectedFiles.length === 1) {
        showLoading();
        const formData = new FormData();
        formData.append("image", selectedFiles[0]);
        try {
            const response = await fetch(`${API_BASE}/recognize`, { method: "POST", body: formData });
            const data = await response.json();
            hideLoading();
            await renderResult(data, "photo", () => runImageSearch());
        } catch (error) {
            hideLoading();
            renderError("مقدرناش نوصل للسيرفر. تأكد إن الباك إند شغال.");
        }
        return;
    }

    const recognized = [];
    const failedNames = [];

    for (let i = 0; i < selectedFiles.length; i++) {
        const file = selectedFiles[i];
        showLoading(`بنفحص صورة ${i + 1} من ${selectedFiles.length}...`);

        const formData = new FormData();
        formData.append("image", file);

        try {
            const response = await fetch(`${API_BASE}/recognize`, { method: "POST", body: formData });
            const data = await response.json();
            hideLoading();

            if (data.status === "success") {
                const turn = await renderDrugTurn(data.drug, data.formulary, data.flags, data.note, data.alternatives, data.pllr, data.kidney_warning);
                if (turn) recognized.push(turn);
            } else if (data.status === "suggestions" && data.suggestions && data.suggestions.length > 0) {
                const top = data.suggestions[0];
                addStandaloneNote(`مش متأكد 100% من صورة "${file.name}"، فاخدين أقرب احتمال ليها:`);
                const turn = await renderDrugTurn(top.row, top.formulary, top.flags, top.note, top.alternatives, top.pllr, top.kidney_warning);
                if (turn) recognized.push(turn);
            } else if (data.status === "barcode_unmatched") {
                renderBarcodeUnmatchedTurn(data);
            } else {
                failedNames.push(file.name);
            }
        } catch (error) {
            hideLoading();
            renderError("مقدرناش نوصل للسيرفر. تأكد إن الباك إند شغال.");
            return;
        }
    }

    hideLoading();

    if (recognized.length === 0) {
        renderErrorTurn("معرفتش أتعرف على أي دواء من الصور اللي رفعتها.", "photo");
        return;
    }

    if (failedNames.length > 0) {
        addStandaloneNote(` معرفتش أتعرف على ${failedNames.length} صورة من اللي رفعتها (${failedNames.join("، ")}).`);
    }

    if (recognized.length > 1) {
        await renderInteractionSummary(recognized);
    }
}

async function runTextSearch() {
    const text = searchInput.value.trim();
    if (!text) return;

    clearResultArea();
    addUserTurnBubble(` ${text}`);
    showLoading();

    try {
        const response = await fetch(`${API_BASE}/search`, {
            method: "POST",
            headers: { "Content-Type": "application/json; charset=utf-8" },
            body: JSON.stringify({ text: text }),
        });
        const data = await response.json();
        hideLoading();
        await renderResult(data, "text", () => runTextSearch());
    } catch (error) {
        hideLoading();
        renderError("مقدرناش نوصل للسيرفر. تأكد إن الباك إند شغال.");
    }
}

scanBtn.addEventListener("click", async () => {
    if (selectedFiles.length === 0) return;
    await runImageSearch();
});

searchBtn.addEventListener("click", async () => {
    await runTextSearch();
});

searchInput.addEventListener("keydown", (e) => {
    if (e.key === "Enter") searchBtn.click();
});

/* ============================================================
   الشات الطبي (تاب 🩺 الشات الطبي") — بيكلم API منفصل تمامًا
   (medbot/scripts/04_chat_api.py على بورت 5050)، مش مرتبط بالباك
   إند الرئيسي بتاع التعرف على الأدوية خالص
   ============================================================ */
let _chatTypeToken = { cancelled: false };

function newChatTypeToken() {
    _chatTypeToken.cancelled = true;
    const token = { cancelled: false };
    _chatTypeToken = token;
    return token;
}

function scrollChatIntoView() {
    chatHistoryArea.scrollTop = chatHistoryArea.scrollHeight;
}

function chatAddUserBubble(text) {
    const div = document.createElement("div");
    div.className = "user-bubble fade-in";
    div.textContent = text;
    chatHistoryArea.appendChild(div);
    scrollChatIntoView();
    return div;
}

function chatNewTurn() {
    const bubble = document.createElement("div");
    bubble.className = "assistant-bubble fade-in";

    const dots = document.createElement("div");
    dots.className = "typing-dots";
    dots.innerHTML = "<span></span><span></span><span></span>";
    bubble.appendChild(dots);
    bubble._typingDots = dots;

    chatHistoryArea.appendChild(bubble);
    scrollChatIntoView();
    return bubble;
}

function chatClearTypingDots(bubble) {
    if (bubble._typingDots) {
        bubble._typingDots.remove();
        bubble._typingDots = null;
    }
}

async function chatTypeReply(bubble, text, token) {
    chatClearTypingDots(bubble);
    const p = document.createElement("p");
    p.className = "fade-in";
    bubble.appendChild(p);
    scrollChatIntoView();
    await typeInto(p, text, token);
    scrollChatIntoView();
}

function chatShowError(bubble, message) {
    chatClearTypingDots(bubble);
    const div = document.createElement("div");
    div.className = "error-box fade-in";
    div.textContent = message;
    bubble.appendChild(div);
    scrollChatIntoView();
}

async function sendChatMessage() {
    const text = chatInput.value.trim();
    if (!text) return;

    chatInput.value = "";
    chatSendBtn.disabled = true;
    chatAddUserBubble(text);

    const bubble = chatNewTurn();
    const token = newChatTypeToken();

    try {
        const resp = await fetch(`${CHAT_API_BASE}/api/chat`, {
            method: "POST",
            headers: { "Content-Type": "application/json; charset=utf-8" },
            body: JSON.stringify({ message: text }),
        });
        const data = await resp.json();
        const reply = (data && (data.reply || data.message)) || "معرفتش أرد على السؤال ده دلوقتي.";
        await chatTypeReply(bubble, reply, token);
    } catch (error) {
        chatShowError(bubble, "مقدرناش نوصل لسيرفر الشات الطبي. تأكد إنه شغال على البورت 5050.");
    } finally {
        chatSendBtn.disabled = false;
    }
}

chatSendBtn.addEventListener("click", sendChatMessage);
chatInput.addEventListener("keydown", (e) => {
    if (e.key === "Enter") sendChatMessage();
});

/* ============================================================
   تحميل / تحميل منتهي
   ============================================================ */
const loadingTimer = document.getElementById("loadingTimer");
let _loadingStartedAt = null;
let _loadingTimerInterval = null;

function showLoading(text) {
    loadingText.textContent = text || "";
    loadingIndicator.classList.remove("hidden");

    _loadingStartedAt = Date.now();
    clearInterval(_loadingTimerInterval);
    loadingTimer.textContent = "processing | 0s";
    _loadingTimerInterval = setInterval(() => {
        const secs = ((Date.now() - _loadingStartedAt) / 1000).toFixed(1);
        loadingTimer.textContent = `processing | ${secs}s`;
    }, 200);
}

function hideLoading() {
    loadingIndicator.classList.add("hidden");
    clearInterval(_loadingTimerInterval);
    _loadingTimerInterval = null;
}

/* ============================================================
   محرك "الكتابة زي المحادثة" — بيكشف النص حرف حرف بدل ما يظهر مرة واحدة
   ============================================================ */
let _typeToken = { cancelled: false };

function newTypeToken() {
    _typeToken.cancelled = true;
    const token = { cancelled: false };
    _typeToken = token;
    return token;
}

function wait(ms) {
    return new Promise((resolve) => setTimeout(resolve, ms));
}

function typeInto(el, text, token) {
    return new Promise((resolve) => {
        const full = text || "";
        if (!full) { resolve(); return; }

        const charsPerTick = Math.max(1, Math.ceil(full.length / 160));
        let i = 0;
        el.classList.add("typing-cursor");

        const timer = setInterval(() => {
            if (token.cancelled) {
                clearInterval(timer);
                resolve();
                return;
            }
            i += charsPerTick;
            el.textContent = full.slice(0, i);
            if (i >= full.length) {
                clearInterval(timer);
                el.classList.remove("typing-cursor");
                resolve();
            }
        }, 16);
    });
}

/* ============================================================
   بناء "رسالة" (bubble) في منطقة النتيجة
   ============================================================ */
function clearResultArea() {
    _typeToken.cancelled = true;
    resultArea.innerHTML = "";
    resultArea.classList.add("hidden");
}

function scrollResultIntoView() {
    resultArea.scrollIntoView({ behavior: "smooth", block: "end" });
}

function addUserTurnBubble(text) {
    resultArea.classList.remove("hidden");
    const div = document.createElement("div");
    div.className = "user-bubble fade-in";
    div.textContent = text;
    resultArea.appendChild(div);
    scrollResultIntoView();
    return div;
}

function newConversationTurn() {
    resultArea.classList.remove("hidden");
    const bubble = document.createElement("div");
    bubble.className = "assistant-bubble fade-in";

    const dots = document.createElement("div");
    dots.className = "typing-dots";
    dots.innerHTML = "<span></span><span></span><span></span>";
    bubble.appendChild(dots);
    bubble._typingDots = dots;

    resultArea.appendChild(bubble);
    scrollResultIntoView();
    return bubble;
}

function _clearTypingDots(bubble) {
    if (bubble._typingDots) {
        bubble._typingDots.remove();
        bubble._typingDots = null;
    }
}

function addInstantBlock(bubble, html) {
    _clearTypingDots(bubble);
    const div = document.createElement("div");
    div.className = "fade-in";
    div.innerHTML = html;
    bubble.appendChild(div);
    scrollResultIntoView();
    return div;
}

function addTurnActions(bubble, retryFn) {
    const bar = document.createElement("div");
    bar.className = "turn-actions fade-in";
    bar.innerHTML = `
        <button type="button" class="turn-action-btn copy-action-btn" title="نسخ الرد"></button>
        ${retryFn ? `<button type="button" class="turn-action-btn refresh-action-btn" title="إعادة المحاولة"></button>` : ""}
        <button type="button" class="turn-action-btn undo-action-btn" title="حذف الرد">↩</button>
    `;

    const copyBtn = bar.querySelector(".copy-action-btn");
    copyBtn.addEventListener("click", () => {
        const text = bubble.innerText || "";
        if (navigator.clipboard && navigator.clipboard.writeText) {
            navigator.clipboard.writeText(text).catch(() => {});
        }
        copyBtn.textContent = "✅";
        setTimeout(() => { copyBtn.textContent = ""; }, 1200);
    });

    const refreshBtn = bar.querySelector(".refresh-action-btn");
    if (refreshBtn) {
        refreshBtn.addEventListener("click", () => {
            bubble.remove();
            bar.remove();
            retryFn();
        });
    }

    bar.querySelector(".undo-action-btn").addEventListener("click", () => {
        bubble.remove();
        bar.remove();
    });

    bubble.insertAdjacentElement("afterend", bar);
    return bar;
}

function buildSourcesLineHtml(alternatives) {
    const sources = [" (formulary)"];
    if (alternatives && alternatives.some((a) => a.source === "eda_official")) {
        sources.push("الهيئة المصرية للدواء (EDA)");
    }
    return `<p class="sources-line"> مصادر: ${sources.join("، ")}</p>`;
}

async function addTypedSection(bubble, token, title, text, cls) {
    _clearTypingDots(bubble);
    const wrap = document.createElement("div");
    wrap.className = "result-section fade-in" + (cls ? " " + cls : "");

    const h = document.createElement("h3");
    h.textContent = title;
    const p = document.createElement("p");

    wrap.appendChild(h);
    wrap.appendChild(p);
    bubble.appendChild(wrap);
    scrollResultIntoView();

    await typeInto(p, text, token);
    scrollResultIntoView();
    if (!token.cancelled) await wait(90);
}

function escapeAndFormat(text) {
    if (!text) return "";
    const div = document.createElement("div");
    div.textContent = text;
    return div.innerHTML.replace(/\n/g, "<br>");
}

/* ============================================================
   عرض النتيجة الرئيسية (دواء واحد)
   ============================================================ */
async function renderResult(data, method, retryFn) {
    if (data.status === "success") {
        await renderDrugTurn(data.drug, data.formulary, data.flags, data.note, data.alternatives, data.pllr, data.kidney_warning, retryFn);
    } else if (data.status === "barcode_unmatched") {
        renderBarcodeUnmatchedTurn(data);
    } else if (data.status === "suggestions") {
        renderSuggestionsTurn(data.suggestions);
    } else if (data.status === "failed") {
        renderErrorTurn(data.message, method);
    } else {
        renderErrorTurn(data.message || "حصل خطأ غير متوقع", method);
    }
}

function renderBarcodeUnmatchedTurn(data) {
    const bubble = newConversationTurn();
    addInstantBlock(bubble, `
        <div class="error-box">
            
        </div>
        <div class="result-section fade-in" style="margin-top:10px;">
            <h3>الرقم اللي اتقرا</h3>
            <p style="direction:ltr; text-align:left; font-family:monospace;">${escapeAndFormat(data.code || "")}</p>
            <a href="${data.eda_search_url || ''}" target="_blank" rel="noopener" class="primary-btn" style="display:inline-block;text-decoration:none;margin-top:8px;">
                
            </a>
            <p style="color:#888;font-size:13px;margin-top:8px;">
                
            </p>
        </div>
    `);
}

function renderError(message) {
    renderErrorTurn(message, null);
}

function renderErrorTurn(message, method) {
    const bubble = newConversationTurn();
    addInstantBlock(bubble, `<div class="error-box">${escapeAndFormat(message)}</div>${buildFailedTips(method)}`);
}

function buildFailedTips(method) {
    if (method === "photo") {
        return `
            <div class="result-section fade-in" style="margin-top:10px;">
                <h3>جرّب كده</h3>
                <ul style="margin:0;padding-inline-start:20px;line-height:1.9;">
                    <li>صوّر أقرب للعلبة أو الشريط عشان الاسم يبقى واضح وكبير في الصورة.</li>
                    <li>تأكد إن الإضاءة كويسة ومفيش ضل أو انعكاس ضوء على الاسم.</li>
                    <li>امسك الكاميرا ثابتة عشان الصورة متبقاش مهزوزة (Blurry).</li>
                    <li>لو العلبة مكسورة أو الاسم متمسوح، جرّب تدور بالاسم يدويًا من نفس بلوك الكتابة.</li>
                </ul>
            </div>
        `;
    }
    return `
        <div class="result-section fade-in" style="margin-top:10px;">
            <h3>جرّب كده</h3>
            <ul style="margin:0;padding-inline-start:20px;line-height:1.9;">
                <li>اتأكد من تهجئة الاسم (الاسم التجاري أو المادة الفعالة).</li>
                <li>جرّب تكتب جزء من الاسم بس بدل الاسم كامل.</li>
            </ul>
        </div>
    `;
}

function addStandaloneNote(text) {
    const bubble = newConversationTurn();
    addInstantBlock(bubble, `<p style="color:#b45309;">${escapeAndFormat(text)}</p>`);
}

/* ============================================================
   كارت الدواء الكامل — بيتعرض كـ"رسالة" بتتكتب لوحدها
   ============================================================ */
function buildHeaderHtml(drug, formulary) {
    const nameEn = drug[0] || "";
    const nameAr = drug[1] || "";
    const active = drug[2] || "";

    const imageHtml = formulary && formulary.image_local
        ? `<img src="${API_BASE}/${formulary.image_local}" alt="${escapeAndFormat(nameAr || nameEn)}" class="result-drug-img">`
        : "";

    const priceHtml = formulary && formulary.price
        ? `<div class="result-section"><h3>السعر</h3><p>${escapeAndFormat(String(formulary.price))} ج.م</p></div>`
        : "";

    return `
        ${imageHtml}
        <div class="result-drug-name">${escapeAndFormat(nameAr || nameEn)}</div>
        <div class="result-active">${escapeAndFormat(nameEn)} — المادة الفعالة: ${escapeAndFormat(active)}</div>
        ${priceHtml}
    `;
}

function buildFlagsNoteHtml(flags, note) {
    let html = "";
    (flags || []).forEach((flag) => {
        html += `<div class="warning-flag">${escapeAndFormat(flag.label_ar)}</div>`;
    });
    if (note) {
        html += `<div class="note-box">${escapeAndFormat(note)}</div>`;
    }
    return html;
}

/* صندوق تحذير تلف الكلى من الاستخدام المتكرر/طويل المدى لمسكنات
   NSAIDs أو بعض المضادات الحيوية — جاي من recognize.py (kidney_warning) */
function buildKidneyWarningHtml(kidneyWarning) {
    if (!kidneyWarning || !kidneyWarning.message) return "";
    return `
        <div class="result-section danger kidney-warning">
            <h3> تحذير على صحة الكلى</h3>
            <p>${escapeAndFormat(kidneyWarning.message)}</p>
        </div>
    `;
}

function getFormularySections(formulary) {
    const sections = [];
    if (!formulary) return sections;

    if (formulary.uses_summary) {
        sections.push({ title: "دواعي الاستعمال", text: formulary.uses_summary });
    }

    const isWeightBased = formulary.dosing_category === "weight_based" &&
        (formulary.dose_per_kg_mg || formulary.max_single_dose_mg);

    if (isWeightBased) {
        sections.push({ widget: true, formulary });
    } else if (formulary.dosage_ar) {
        sections.push({ title: "الجرعة", text: formulary.dosage_ar });
    } else if (formulary.dosage_regimen) {
        sections.push({ title: "الجرعة", text: formulary.dosage_regimen });
    }

    if (!isWeightBased) {
        const freqNum = parseFloat(formulary.frequency_per_day);
        let freqText = formulary.frequency_ar || "";
        if (!freqText && !isNaN(freqNum) && freqNum > 0) {
            const freqWords = { 1: "مرة واحدة يوميًا", 2: "مرتين يوميًا", 3: "3 مرات يوميًا", 4: "4 مرات يوميًا" };
            freqText = freqWords[freqNum] || `${freqNum} مرات يوميًا`;
        }
        if (freqText) {
            sections.push({ title: "عدد مرات الاستخدام", text: freqText });
        }

        const minAgeYears = parseFloat(formulary.min_age_years);
        if (!isNaN(minAgeYears) && minAgeYears > 0) {
            const ageText = minAgeYears < 1
                ? `من عمر ${Math.round(minAgeYears * 12)} شهر فأكتر`
                : `من عمر ${minAgeYears} سنة فأكتر`;
            sections.push({ title: "الفئة العمرية المناسبة", text: ageText });
        }
    }

    if (formulary.storage_ar || formulary.storage) {
        sections.push({ title: "طريقة التخزين", text: formulary.storage_ar || formulary.storage });
    }
    if (formulary.renal_hepatic_ar) {
        sections.push({ title: "تعديل الجرعة لمرضى الكبد والكلى", text: formulary.renal_hepatic_ar });
    }
    if (formulary.common_side_effects_ar) {
        sections.push({ title: "الأعراض الجانبية الشائعة", text: formulary.common_side_effects_ar });
    }
    if (formulary.serious_side_effects_ar) {
        sections.push({
            title: " أعراض جانبية خطيرة — لازم تستشير طبيب فورًا لو حسيت بيها",
            text: formulary.serious_side_effects_ar,
            cls: "danger",
        });
    }
    if (formulary.drug_class_ar || formulary.category) {
        const text = `${formulary.drug_class_ar || ""}${formulary.category ? " — " + formulary.category : ""}`.trim();
        sections.push({ title: "تصنيف الدواء", text });
    }
    if (formulary.route_ar) {
        sections.push({ title: "طريقة الإعطاء", text: formulary.route_ar });
    }
    if (formulary.warnings_summary) {
        sections.push({ title: "تحذيرات واحتياطات", text: formulary.warnings_summary });
    }
    if (formulary.contraindications_ar) {
        sections.push({ title: " موانع الاستعمال", text: formulary.contraindications_ar, cls: "danger" });
    }
    if (formulary.food_interactions_ar) {
        sections.push({ title: " أطعمة أو مشروبات ممنوعة", text: formulary.food_interactions_ar, cls: "food" });
    }
    if (formulary.manufacturer_ar || formulary.manufacturer || formulary.company) {
        sections.push({
            title: "الشركة المصنّعة",
            text: formulary.manufacturer_ar || formulary.manufacturer || formulary.company,
        });
    }
    if (formulary.units) {
        sections.push({ title: "عدد الوحدات في العبوة", text: String(formulary.units) });
    }
    if (formulary.scientific_name_ar || formulary.scientific_name) {
        sections.push({ title: "الاسم العلمي", text: formulary.scientific_name_ar || formulary.scientific_name });
    }

    return sections;
}

function buildDoseCalculator(formulary) {
    const perKg = formulary.dose_per_kg_mg || 0;
    const maxDose = formulary.max_single_dose_mg || null;
    const minAge = formulary.min_age_years || 0;
    const freq = formulary.frequency_per_day || "";

    const calcId = "calc_" + Math.random().toString(36).slice(2, 9);

    return `
        <div class="result-section" id="${calcId}_box">
            <h3>حاسبة الجرعة حسب الوزن</h3>
            <p style="font-size:0.85rem;color:#888;margin-bottom:8px;">
                الجرعة = ${perKg} مجم × الوزن بالكيلو${maxDose ? ` (بحد أقصى ${maxDose} مجم للجرعة الواحدة)` : ""}${freq ? ` — ${escapeAndFormat(String(freq))}` : ""}
                ${minAge ? `<br> غير مناسبة لمن هم أقل من ${minAge} سنة.` : ""}
            </p>
            <input type="number" id="${calcId}_weight" placeholder="وزن المريض بالكيلوجرام" min="0" step="0.1"
                   style="width:100%;padding:10px;border-radius:8px;border:1px solid #ccc;margin-bottom:8px;">
            <button type="button" onclick="calculateDose('${calcId}', ${perKg}, ${maxDose || "null"})"
                    style="width:100%;padding:10px;border-radius:8px;border:none;background:#4f46e5;color:#fff;cursor:pointer;">
                احسب الجرعة
            </button>
            <p id="${calcId}_result" style="margin-top:10px;font-weight:bold;"></p>
            <p style="font-size:0.8rem;color:#888;margin-top:6px;">
                ده حساب تقريبي للاسترشاد بس، ولازم الجرعة الفعلية تتأكد مع الطبيب أو الصيدلي.
            </p>
        </div>
    `;
}

function calculateDose(calcId, perKg, maxDose) {
    const weightInput = document.getElementById(`${calcId}_weight`);
    const resultBox = document.getElementById(`${calcId}_result`);
    const weight = parseFloat(weightInput.value);

    if (!weight || weight <= 0) {
        resultBox.textContent = "اكتب وزن صحيح الأول";
        return;
    }

    let dose = perKg * weight;
    let note = "";
    if (maxDose && dose > maxDose) {
        dose = maxDose;
        note = " (تم تثبيتها عند أقصى جرعة مسموحة)";
    }

    resultBox.textContent = `الجرعة التقريبية: ${dose.toFixed(1)} مجم للجرعة الواحدة${note}`;
}

/* ============================================================
   قسم PLLR (فئات الحمل والرضاعة الرسمية من الـFDA)
   ============================================================ */
function buildPllrHtml(pllr) {
    const preg = pllr.pregnancy || {};
    const lact = pllr.lactation || {};
    const repro = pllr.reproductive_potential || {};
    return `
        <div class="result-section">
            <button type="button" class="pllr-toggle-btn"> معلومات الحمل والرضاعة (PLLR)</button>
            <div class="pllr-box hidden">
                <div class="pllr-item ${preg.has_warning ? "pllr-warn" : ""}">
                    <strong>الحمل:</strong> ${escapeAndFormat(preg.text || "")}
                </div>
                <div class="pllr-item ${lact.has_warning ? "pllr-warn" : ""}">
                    <strong>الرضاعة الطبيعية:</strong> ${escapeAndFormat(lact.text || "")}
                </div>
                <div class="pllr-item pllr-nodata">
                    <strong>احتمالية الإنجاب (نساء ورجال):</strong> ${escapeAndFormat(repro.text || "")}
                </div>
            </div>
        </div>
    `;
}

function wirePllrButton(block) {
    const btn = block.querySelector(".pllr-toggle-btn");
    const box = block.querySelector(".pllr-box");
    btn.addEventListener("click", () => {
        box.classList.toggle("hidden");
    });
}

async function renderDrugTurn(drug, formulary, flags, note, alternatives, pllr, kidneyWarning, retryFn) {
    const token = newTypeToken();
    const bubble = newConversationTurn();

    addInstantBlock(bubble, buildHeaderHtml(drug, formulary));

    const flagsNoteHtml = buildFlagsNoteHtml(flags, note);
    if (flagsNoteHtml) addInstantBlock(bubble, flagsNoteHtml);

    const kidneyHtml = buildKidneyWarningHtml(kidneyWarning);
    if (kidneyHtml) addInstantBlock(bubble, kidneyHtml);

    await wait(120);

    const sections = getFormularySections(formulary);
    for (const sec of sections) {
        if (token.cancelled) return null;
        if (sec.widget) {
            addInstantBlock(bubble, buildDoseCalculator(sec.formulary));
            await wait(120);
        } else {
            await addTypedSection(bubble, token, sec.title, sec.text, sec.cls);
        }
    }

    const slug = (drug && drug[4]) || "";
    const name = (drug && (drug[1] || drug[0])) || "";

    if (pllr) {
        const pllrBlock = addInstantBlock(bubble, buildPllrHtml(pllr));
        wirePllrButton(pllrBlock);
    }

    if (alternatives && alternatives.length > 0) {
        const altBlock = addInstantBlock(bubble, `
            <div class="result-section">
                <button type="button" class="alt-toggle-btn"> بديل للدواء</button>
                <div class="alt-list hidden"></div>
            </div>
        `);
        wireAlternativesButton(altBlock, alternatives, slug);
    }

    if (slug) {
        const fullInfoBlock = addInstantBlock(bubble, `
            <div class="result-section">
                <button type="button" class="full-info-toggle-btn"> معلومات كاملة</button>
                <div class="full-info-body hidden"></div>
            </div>
        `);
        wireFullInfoButton(fullInfoBlock, slug);
    }

    if (slug) {
        const trackBlock = addInstantBlock(bubble, `
            <div class="result-section">
                <button type="button" class="track-toggle-btn"> ضيف لأدويتي + ذكّرني</button>
                <div class="track-form hidden">
                    <input type="text" class="track-dose-input" placeholder="مواعيد الجرعة (مثلاً: 8 صباحًا و2 الضهر)">
                    <button type="button" class="track-save-btn">حفظ</button>
                </div>
            </div>
        `);
        wireTrackButton(trackBlock, slug, name, (drug && drug[1]) || name);

        await checkAndRenderContraindications(bubble, slug);
    }

    addTurnActions(bubble, retryFn);

    return { slug, name };
}

/* ============================================================
   زرار "بديل للدواء"
   ============================================================ */
function wireAlternativesButton(block, alternatives, currentSlug) {
    const btn = block.querySelector(".alt-toggle-btn");
    const list = block.querySelector(".alt-list");
    const items = alternatives.filter((a) => (a.slug || "") !== currentSlug && (a.name || a.arabic));
    const top3 = items.slice(0, 3);

    btn.addEventListener("click", () => {
        if (!list.classList.contains("hidden")) {
            list.classList.add("hidden");
            return;
        }
        if (list.children.length === 0) {
            if (top3.length === 0) {
                list.innerHTML = `<p style="color:#888;padding:8px 0;">مفيش بدائل تانية متسجلة لنفس المادة الفعالة حاليًا.</p>`;
            } else {
                list.innerHTML = top3.map((alt) => {
                    const nameAr = alt.arabic || alt.name || "";
                    const nameEn = alt.name || "";
                    const mfr = alt.manufacturer || "";
                    const isOfficial = alt.source === "eda_official";
                    const imgSrc = alt.image ? (alt.image.startsWith("/") ? API_BASE + alt.image : alt.image) : null;
                    return `
                        <div class="suggestion-item alt-item">
                            ${imgSrc ? `<img src="${imgSrc}" class="alt-thumb" alt="" onerror="this.remove()">` : ""}
                            <div class="alt-item-text">
                                ${isOfficial ? `<span class="official-badge"> بديل رسمي من هيئة الدواء المصرية</span>` : ""}
                                <strong>${escapeAndFormat(nameAr || nameEn)}</strong>
                                ${nameAr && nameEn ? `<div class="suggestion-sub">${escapeAndFormat(nameEn)}</div>` : ""}
                                ${mfr ? `<div class="suggestion-sub">الشركة: ${escapeAndFormat(mfr)}</div>` : ""}
                            </div>
                        </div>
                    `;
                }).join("");
                Array.from(list.querySelectorAll(".alt-item")).forEach((el, i) => {
                    el.addEventListener("click", () => {
                        const alt = top3[i];
                        loadAlternativeByName(alt.arabic || alt.name);
                    });
                });
            }
        }
        list.classList.remove("hidden");
    });
}

async function loadAlternativeByName(name) {
    clearResultArea();
    showLoading();
    try {
        const resp = await fetch(`${API_BASE}/search`, {
            method: "POST",
            headers: { "Content-Type": "application/json; charset=utf-8" },
            body: JSON.stringify({ text: name }),
        });
        const data = await resp.json();
        hideLoading();
        await renderResult(data, "text");
    } catch (error) {
        hideLoading();
        renderError("مقدرناش نوصل للسيرفر. تأكد إن الباك إند شغال.");
    }
}

/* ============================================================
   زرار " معلومات كاملة"
   ============================================================ */
function wireFullInfoButton(block, slug) {
    const btn = block.querySelector(".full-info-toggle-btn");
    const body = block.querySelector(".full-info-body");
    let loaded = false;

    btn.addEventListener("click", async () => {
        if (!body.classList.contains("hidden")) {
            body.classList.add("hidden");
            return;
        }
        if (!loaded) {
            body.innerHTML = `<p style="color:#888;padding:8px 0;">جاري التحميل...</p>`;
            body.classList.remove("hidden");
            try {
                const resp = await fetch(`${API_BASE}/drug_full_info/${encodeURIComponent(slug)}`);
                const data = await resp.json();
                if (data.status === "ok" && data.info) {
                    const info = data.info;
                    let html = "";
                    for (const [title, text] of Object.entries(info.sections)) {
                        html += `
                            <div class="full-info-section">
                                <h4>${escapeAndFormat(title)}</h4>
                                <p>${escapeAndFormat(text)}</p>
                            </div>
                        `;
                    }
                    html += `<p class="full-info-source">المصدر: مقالة طبية (${escapeAndFormat(info.source || "")})</p>`;
                    body.innerHTML = html;
                } else {
                    body.innerHTML = `<p style="color:#888;padding:8px 0;">مفيش معلومات تفصيلية إضافية متسجلة للدواء ده حاليًا.</p>`;
                }
                loaded = true;
            } catch (error) {
                body.innerHTML = `<p style="color:#c0392b;padding:8px 0;">مقدرناش نجيب المعلومات دلوقتي.</p>`;
            }
            return;
        }
        body.classList.remove("hidden");
    });
}

/* ============================================================
   لما OCR مش متأكد 100% — قائمة اختيارات
   ============================================================ */
function renderSuggestionsTurn(suggestions) {
    if (!suggestions || suggestions.length === 0) {
        renderErrorTurn("مفيش نتائج قريبة من اللي بحثت عنه", "text");
        return;
    }

    const bubble = newConversationTurn();
    let html = `<p style="margin-bottom: 10px; color: #666;">مش متأكد 100%، قصدك واحد من دول؟</p>`;

    suggestions.forEach((item) => {
        const nameEn = item.row[0] || "";
        const nameAr = item.row[1] || "";
        html += `
            <div class="suggestion-item sugg-item">
                <strong>${escapeAndFormat(nameAr || nameEn)}</strong>
                <div class="suggestion-sub">${escapeAndFormat(nameEn)} — تطابق ${item.score.toFixed(0)}%</div>
            </div>
        `;
    });

    const block = addInstantBlock(bubble, html);
    Array.from(block.querySelectorAll(".sugg-item")).forEach((el, i) => {
        el.addEventListener("click", () => {
            const item = suggestions[i];
            clearResultArea();
            renderDrugTurn(item.row, item.formulary, item.flags, item.note, item.alternatives, item.pllr, item.kidney_warning);
        });
    });
}

/* ============================================================
   فحص التفاعل بين كذا دواء اتعرفوا من كذا صورة مرفوعة مع بعض
   ============================================================ */
async function renderInteractionSummary(recognized) {
    const bubble = newConversationTurn();
    addInstantBlock(bubble, `<h3 style="color:#4338ca;margin-bottom:8px;"> فحص التفاعل بين الأدوية اللي رفعتها (${recognized.length})</h3>`);

    const pairs = [];
    for (let i = 0; i < recognized.length; i++) {
        for (let j = i + 1; j < recognized.length; j++) {
            if (recognized[i].slug && recognized[j].slug) {
                pairs.push([recognized[i], recognized[j]]);
            }
        }
    }

    if (pairs.length === 0) {
        addInstantBlock(bubble, `<p style="color:#888;">مش متاح نفحص التفاعل لأي زوج منهم (بيانات ناقصة).</p>`);
        return;
    }

    for (const [a, b] of pairs) {
        try {
            const resp = await fetch(`${API_BASE}/check_interaction`, {
                method: "POST",
                headers: { "Content-Type": "application/json; charset=utf-8" },
                body: JSON.stringify({ slug_a: a.slug, slug_b: b.slug }),
            });
            const data = await resp.json();

            if (data.status === "error") {
                addInstantBlock(bubble, `<p style="color:#b00;">${escapeAndFormat(a.name)} و${escapeAndFormat(b.name)}: ${escapeAndFormat(data.message)}</p>`);
            } else if (data.warning) {
                addInstantBlock(bubble, `<div class="result-section danger"><p>${data.warning}</p></div>`);
            } else {
                addInstantBlock(bubble, `<p style="color:#2b7a4a;"> مفيش تفاعل خطير معروف بين ${escapeAndFormat(a.name)} و${escapeAndFormat(b.name)}.</p>`);
            }
        } catch (error) {
            addInstantBlock(bubble, `<p style="color:#b00;">مقدرناش نفحص التفاعل بين ${escapeAndFormat(a.name)} و${escapeAndFormat(b.name)}.</p>`);
        }
        await wait(120);
    }

    addInstantBlock(bubble, `<p class="disclaimer-text">ده فحص مبدئي ، مش بديل عن استشارة طبيب أو صيدلي قبل أخذ أي أدوية مع بعض.</p>`);
}

/* ============================================================
   " مقالات تهمك" + تذكير يومي (كل 12 ساعة)
   ============================================================ */
const ARTICLE_REMINDER_KEY = "smartPharmaArticleReminderEnabled";
const LAST_SHOWN_ARTICLE_KEY = "smartPharmaLastShownArticleId";
const ARTICLE_CHECK_INTERVAL_MS = 12 * 60 * 60 * 1000;
let _articleCheckInterval = null;

async function fetchDailyArticle() {
    try {
        const resp = await fetch(`${API_BASE}/api/daily_article`);
        const data = await resp.json();
        return data.status === "ok" ? data.article : null;
    } catch (error) {
        return null;
    }
}

function renderDailyArticleBox(article) {
    if (!article) {
        dailyArticleBox.innerHTML = `<p style="color:#888;">معرفناش نجيب مقالة اليوم دلوقتي.</p>`;
        return;
    }
    dailyArticleBox.innerHTML = `
        <div class="suggestion-item">
            <strong>${escapeAndFormat(article.title)}</strong>
            <a href="${API_BASE}${article.url}" target="_blank" rel="noopener" class="suggestion-sub" style="display:block;margin-top:4px;">اقرأ المقال كامل ←</a>
        </div>
    `;
}

async function renderAllArticlesList() {
    allArticlesList.innerHTML = `<p style="color:#888;">جاري التحميل...</p>`;
    try {
        const resp = await fetch(`${API_BASE}/api/articles?per_page=50`);
        const data = await resp.json();
        if (data.status !== "ok" || !data.articles || data.articles.length === 0) {
            allArticlesList.innerHTML = `<p style="color:#888;">مفيش مقالات متسجلة حاليًا.</p>`;
            return;
        }
        allArticlesList.innerHTML = data.articles.map((a) => `
            <a href="${API_BASE}${a.url}" target="_blank" rel="noopener" class="suggestion-item" style="display:block;text-decoration:none;color:inherit;">
                ${escapeAndFormat(a.title)}
            </a>
        `).join("");
    } catch (error) {
        allArticlesList.innerHTML = `<p style="color:#888;">معرفناش نجيب قائمة المقالات دلوقتي.</p>`;
    }
}

async function checkDailyArticleForNotification() {
    if (localStorage.getItem(ARTICLE_REMINDER_KEY) !== "1") return;
    if (!("Notification" in window) || Notification.permission !== "granted") return;

    const article = await fetchDailyArticle();
    if (!article) return;

    const lastShown = localStorage.getItem(LAST_SHOWN_ARTICLE_KEY);
    if (String(article.id) === String(lastShown)) return;

    localStorage.setItem(LAST_SHOWN_ARTICLE_KEY, article.id);
    try {
        const notification = new Notification(" مقال طبي جديد اليوم!", {
            body: article.title,
        });
        notification.onclick = () => {
            window.open(`${API_BASE}${article.url}`, "_blank");
            notification.close();
        };
    } catch (error) {
        // بعض المتصفحات بترفض new Notification() من تاب في الخلفية
    }
}

function startArticleReminderInterval() {
    if (_articleCheckInterval) clearInterval(_articleCheckInterval);
    checkDailyArticleForNotification();
    _articleCheckInterval = setInterval(checkDailyArticleForNotification, ARTICLE_CHECK_INTERVAL_MS);
}

function updateReminderBtnLabel() {
    const enabled = localStorage.getItem(ARTICLE_REMINDER_KEY) === "1";
    enableArticleReminderBtn.textContent = enabled ? " التذكير مفعّل (كل 12 ساعة)" : " فعّل التذكير كل 12 ساعة";
}

enableArticleReminderBtn.addEventListener("click", async () => {
    if (!("Notification" in window)) {
        alert("المتصفح ده مش بيدعم الإشعارات.");
        return;
    }
    const permission = await Notification.requestPermission();
    if (permission !== "granted") {
        alert("لازم توافق على إذن الإشعارات الأول عشان التذكير يشتغل.");
        return;
    }
    localStorage.setItem(ARTICLE_REMINDER_KEY, "1");
    updateReminderBtnLabel();
    startArticleReminderInterval();
});

articlesBtn.addEventListener("click", async () => {
    closeNavMenu();
    closeAllModals();
    articlesModal.classList.remove("hidden");
    updateReminderBtnLabel();
    dailyArticleBox.textContent = "جاري التحميل...";
    const article = await fetchDailyArticle();
    renderDailyArticleBox(article);
    renderAllArticlesList();
});
articlesCloseBtn.addEventListener("click", () => articlesModal.classList.add("hidden"));

if (localStorage.getItem(ARTICLE_REMINDER_KEY) === "1" && "Notification" in window && Notification.permission === "granted") {
    startArticleReminderInterval();
}

if ("serviceWorker" in navigator) {
    navigator.serviceWorker.register(`${API_BASE}/sw.js`).catch(() => {});
}