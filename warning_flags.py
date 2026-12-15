
import re

FLAG_RULES = [
    {
        "code": "pediatric_caution",
        "label_ar": " ممكن يكون له قيود أو ممنوع على الأطفال",
        "patterns": [
            r"\bchild(ren)?\b", r"\bpediatric\b", r"\binfant(s)?\b",
            r"\bneonate(s)?\b", r"not recommended in children",
            r"contraindicated in children", r"under \d+ years? of age",
            r"below \d+ years?",
        ],
    },
    {
        "code": "elderly_caution",
        "label_ar": " يحتاج حذر خاص مع كبار السن",
        "patterns": [r"\belderly\b", r"\bgeriatric\b", r"older adult"],
    },
    {
        "code": "pregnancy_lactation_caution",
        "label_ar": " قيود أثناء الحمل أو الرضاعة",
        "patterns": [
            r"\bpregnan\w*\b", r"\blactation\b", r"\bbreastfeed\w*\b",
            r"\bfetal\b", r"\bfetus\b",
        ],
    },
    {
        "code": "cardiac_caution",
        "label_ar": " يحتاج حذر مع مرضى القلب",
        "patterns": [
            r"\bcardiac\b", r"\bcardiovascular\b", r"heart (failure|disease|block)",
            r"\barrhythmia\b", r"\bQT\b", r"\bpalpitation",
        ],
    },
    {
        "code": "renal_caution",
        "label_ar": " يحتاج تعديل جرعة أو حذر مع مرضى الكلى",
        "patterns": [
            r"\brenal\b", r"\bkidney\b", r"\bdialysis\b",
            r"\bcreatinine clearance\b", r"\beGFR\b",
        ],
    },
    {
        "code": "hepatic_caution",
        "label_ar": " يحتاج تعديل جرعة أو حذر مع مرضى الكبد",
        "patterns": [r"\bhepatic\b", r"\bliver\b"],
    },
    {
        "code": "requires_monitoring",
        "label_ar": " يحتاج متابعة أو تحاليل دورية",
        "patterns": [
            r"\bmonitor\w*\b", r"blood glucose", r"blood pressure",
            r"complete blood count", r"\bCBC\b", r"liver function test",
            r"renal function test", r"\belectrolyte", r"\bECG\b",
        ],
    },
    {
        "code": "diabetes_related",
        "label_ar": " له تأثير على مرضى السكر / مستوى الجلوكوز",
        "patterns": [
            r"\bdiabet\w*\b", r"\bhyperglycemia\b", r"\bhypoglycemia\b",
            r"\bglucose\b",
        ],
    },
]

FIELDS_TO_SCAN = [
    "contraindications",
    "warnings_precautions",
    "monitoring_parameters",
    "dosage_adjustment",
]


def extract_warning_flags(formulary_details):
    """بتاخد نتيجة get_formulary_details() وترجّع قائمة أعلام تحذير واضحة"""
    if not formulary_details:
        return []

    combined_text = " ".join(
        str(formulary_details.get(field, "") or "")
        for field in FIELDS_TO_SCAN
    )

    found_flags = []
    for rule in FLAG_RULES:
        for pattern in rule["patterns"]:
            match = re.search(pattern, combined_text, flags=re.IGNORECASE)
            if match:
                start = max(0, match.start() - 60)
                end = min(len(combined_text), match.end() + 60)
                snippet = combined_text[start:end].strip()
                found_flags.append({
                    "code": rule["code"],
                    "label_ar": rule["label_ar"],
                    "evidence": f"...{snippet}...",
                })
                break

    return found_flags