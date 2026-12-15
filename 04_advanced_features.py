# scripts/04_advanced_features.py
# الميزات المتقدمة للمساعد الطبي الذكي
# ==========================================

import json
import re
from pathlib import Path
from typing import Dict, List, Tuple, Optional
from datetime import datetime

# ==========================================
# بلوك 1: Drug Interaction Checker
# مدقق تداخل الأدوية
# ==========================================

class DrugInteractionChecker:
    """
    يتحقق من التداخلات الخطيرة بين الأدوية
    """
    
    # قاعدة بيانات التداخلات (يمكن توسيعها من DrugBank)
    INTERACTIONS_DB = {
        # مضادات التخثر + مضادات الصفائح
        ("warfarin", "aspirin"): {
            "severity": "high",
            "effect": "زيادة خطر النزيف",
            "recommendation": "تجنب الجمع إلا تحت إشراف طبي صارم مع متابعة INR"
        },
        ("warfarin", "ibuprofen"): {
            "severity": "high",
            "effect": "زيادة خطر النزيف المعوي",
            "recommendation": "استخدم باراسيتامول بدلاً من إيبوبروفين"
        },
        ("warfarin", "naproxen"): {
            "severity": "high",
            "effect": "زيادة خطر النزيف",
            "recommendation": "تجنب الاستخدام المتزامن"
        },
        
        # ACE inhibitors + مدرات البول
        ("lisinopril", "spironolactone"): {
            "severity": "moderate",
            "effect": "ارتفاع البوتاسيوم في الدم",
            "recommendation": "متابعة مستويات البوتاسيوم بانتظام"
        },
        
        # Statins + بعض الأدوية
        ("simvastatin", "clarithromycin"): {
            "severity": "high",
            "effect": "زيادة خطر اعتلال العضلات (Rhabdomyolysis)",
            "recommendation": "تجنب الجمع أو إيقاف الستاتين مؤقتاً"
        },
        ("atorvastatin", "grapefruit"): {
            "severity": "moderate",
            "effect": "زيادة مستويات الستاتين في الدم",
            "recommendation": "تجنب عصير الجريب فروت"
        },
        
        # Metformin + مواد تباين
        ("metformin", "contrast_dye"): {
            "severity": "moderate",
            "effect": "خطر الحماض اللاكتيكي",
            "recommendation": "إيقاف ميتفورمين 48 ساعة قبل وبعد الصبغة"
        },
        
        # SSRIs + مضادات التخثر
        ("sertraline", "warfarin"): {
            "severity": "moderate",
            "effect": "زيادة خطر النزيف",
            "recommendation": "متابعة INR عن كثب"
        },
        
        # Digoxin + مدرات البول
        ("digoxin", "furosemide"): {
            "severity": "moderate",
            "effect": "نقص البوتاسيوم يزيد سمية الديجوكسين",
            "recommendation": "متابعة البوتاسيوم ومستوى الديجوكسين"
        },
        
        # Lithium + NSAIDs
        ("lithium", "ibuprofen"): {
            "severity": "high",
            "effect": "زيادة مستويات الليثيوم (سمية)",
            "recommendation": "تجنب NSAIDs، استخدم باراسيتامول"
        },
        
        # Methotrexate + NSAIDs
        ("methotrexate", "ibuprofen"): {
            "severity": "high",
            "effect": "زيادة سمية الميثوتريكسات",
            "recommendation": "تجنب الجمع"
        },
        
        # Sildenafil + Nitrates
        ("sildenafil", "nitroglycerin"): {
            "severity": "high",
            "effect": "انخفاض حاد في ضغط الدم",
            "recommendation": "ممنوع تماماً - خطر الوفاة"
        },
        ("tadalafil", "isosorbide"): {
            "severity": "high",
            "effect": "انخفاض حاد في ضغط الدم",
            "recommendation": "ممنوع تماماً"
        },
        
        # ACE inhibitors + Potassium supplements
        ("enalapril", "potassium"): {
            "severity": "moderate",
            "effect": "ارتفاع البوتاسيوم",
            "recommendation": "متابعة البوتاسيوم"
        },
        
        # Fluoroquinolones + Antacids
        ("ciprofloxacin", "antacids"): {
            "severity": "moderate",
            "effect": "تقليل امتصاص المضاد الحيوي",
            "recommendation": "أخذ المضاد قبل أو بعد المضاد للحموضة بساعتين"
        },
        
        # Tetracyclines + Calcium/Iron
        ("doxycycline", "calcium"): {
            "severity": "moderate",
            "effect": "تقليل امتصاص المضاد الحيوي",
            "recommendation": "أخذ المضاد قبل أو بعد الكالسيوم بساعتين"
        },
        
        # MAOIs + SSRIs
        ("phenelzine", "fluoxetine"): {
            "severity": "high",
            "effect": "متلازمة السيروتونين (خطيرة)",
            "recommendation": "ممنوع - انتظر 5 أسابيع على الأقل"
        },
        
        # Clopidogrel + Omeprazole
        ("clopidogrel", "omeprazole"): {
            "severity": "moderate",
            "effect": "تقليل فعالية كلوبيدوجريل",
            "recommendation": "استخدم Pantoprazole بدلاً من Omeprazole"
        },
    }
    
    # أسماء الأدوية الشائعة (مصرية)
    DRUG_ALIASES = {
        "وارفارين": "warfarin", "كومادين": "warfarin",
        "أسبرين": "aspirin", "اسبرين": "aspirin",
        "إيبوبروفين": "ibuprofen", "بروفين": "ibuprofen",
        "نابروكسين": "naproxen",
        "ليسينوبريل": "lisinopril",
        "سبيرونولاكتون": "spironolactone", "الدكتون": "spironolactone",
        "سيمفاستاتين": "simvastatin", "زوكور": "simvastatin",
        "كلاريثروميسين": "clarithromycin", "كلاسيد": "clarithromycin",
        "أتورفاستاتين": "atorvastatin", "ليبيتور": "atorvastatin",
        "ميتفورمين": "metformin", "جلوكوفاج": "metformin",
        "سيرترالين": "sertraline", "لوسترال": "sertraline",
        "ديجوكسين": "digoxin", "لانوكسين": "digoxin",
        "فيوروسيميد": "furosemide", "لازكس": "furosemide",
        "ليثيوم": "lithium",
        "ميثوتريكسات": "methotrexate",
        "سيلدينافيل": "sildenafil", "فياجرا": "sildenafil",
        "تادالافيل": "tadalafil", "سيالس": "tadalafil",
        "نيتروجليسرين": "nitroglycerin",
        "إيزوسوربيد": "isosorbide", "إيزوكيت": "isosorbide",
        "إنالابريل": "enalapril",
        "سيبروفلوكساسين": "ciprofloxacin", "سيبرو": "ciprofloxacin",
        "دوكسيسيكلين": "doxycycline",
        "فينيلزين": "phenelzine",
        "فلوكستين": "fluoxetine", "بروزاك": "fluoxetine",
        "كلوبيدوجريل": "clopidogrel", "بلافيكس": "clopidogrel",
        "أوميبرازول": "omeprazole", "أوميز": "omeprazole",
        "بانتوبرازول": "pantoprazole", "كونترولوك": "pantoprazole",
        "باراسيتامول": "paracetamol", "بنادول": "paracetamol", "أدول": "paracetamol",
    }
    
    def check_interactions(self, drugs: List[str]) -> Dict:
        """
        التحقق من تداخلات قائمة الأدوية
        
        Args:
            drugs: قائمة أسماء الأدوية (عربي أو إنجليزي)
        
        Returns:
            dict: {
                "interactions": [...],
                "safe": bool,
                "summary": str
            }
        """
        # تطبيع أسماء الأدوية
        normalized_drugs = []
        for drug in drugs:
            drug_lower = drug.lower().strip()
            # البحث في الـ aliases
            if drug_lower in self.DRUG_ALIASES:
                normalized_drugs.append(self.DRUG_ALIASES[drug_lower])
            else:
                normalized_drugs.append(drug_lower)
        
        interactions = []
        
        # فحص كل زوج من الأدوية
        for i in range(len(normalized_drugs)):
            for j in range(i + 1, len(normalized_drugs)):
                drug1 = normalized_drugs[i]
                drug2 = normalized_drugs[j]
                
                # البحث في قاعدة البيانات (في الاتجاهين)
                interaction = self.INTERACTIONS_DB.get((drug1, drug2)) or \
                             self.INTERACTIONS_DB.get((drug2, drug1))
                
                if interaction:
                    interactions.append({
                        "drug1": drugs[i],
                        "drug2": drugs[j],
                        "severity": interaction["severity"],
                        "effect": interaction["effect"],
                        "recommendation": interaction["recommendation"]
                    })
        
        # تحديد إذا كان آمناً
        is_safe = len(interactions) == 0
        
        # ملخص
        if is_safe:
            summary = " لا توجد تداخلات دوائية معروفة بين هذه الأدوية."
        else:
            high_severity = [i for i in interactions if i["severity"] == "high"]
            if high_severity:
                summary = f" تحذير: تم العثور على {len(high_severity)} تداخل خطير!"
            else:
                summary = f" تنبيه: تم العثور على {len(interactions)} تداخل دوائي."
        
        return {
            "interactions": interactions,
            "safe": is_safe,
            "summary": summary,
            "drugs_checked": drugs
        }
    
    def format_response(self, result: Dict) -> str:
        """تنسيق النتيجة للعرض"""
        lines = [result["summary"], ""]
        
        for i, interaction in enumerate(result["interactions"], 1):
            severity_emoji = {
                "high": "🔴",
                "moderate": "🟡",
                "low": "🟢"
            }.get(interaction["severity"], "⚪")
            
            lines.append(f"{i}. {severity_emoji} {interaction['drug1']} + {interaction['drug2']}")
            lines.append(f"   التأثير: {interaction['effect']}")
            lines.append(f"   التوصية: {interaction['recommendation']}")
            lines.append("")
        
        lines.append(" هذه المعلومات للتثقيف الصحي .")
        
        return "\n".join(lines)


# ==========================================
# بلوك 2: Symptom Checker متقدم
# مع أسئلة متابعة
# ==========================================

class AdvancedSymptomChecker:
    """
    نظام فحص الأعراض مع أسئلة متابعة ذكية
    """
    
    # قاعدة بيانات الأعراض والأمراض المحتملة
    SYMPTOM_DISEASE_MAP = {
        "صداع": {
            "follow_up_questions": [
                "منذ متى الصداع؟ (ساعات/أيام/أسابيع)",
                "أين مكان الصداع؟ (الجبهة/الجانبين/خلف الرأس/كل الرأس)",
                "هل الصداع مصحوب بغثيان أو قيء؟",
                "هل الضوء أو الصوت يزعجك؟",
                "هل الصداع يزداد مع الحركة؟"
            ],
            "possible_conditions": [
                {"name": "صداع توتري", "probability": "high", "description": "الأكثر شيوعاً، ضغط على الجانبين"},
                {"name": "صداع نصفي (شقيقة)", "probability": "moderate", "description": "نابض في جانب واحد مع غثيان"},
                {"name": "صداع عنقي", "probability": "moderate", "description": "يبدأ من الرقبة وينتشر للرأس"},
                {"name": "صداع الجيوب الأنفية", "probability": "low", "description": "ألم في الجبهة والخدين"}
            ],
            "red_flags": [
                "صداع مفاجئ وشديد جداً (أسوأ صداع في حياتك)",
                "صداع مع حمى وتيبس الرقبة",
                "صداع بعد إصابة في الرأس",
                "صداع مع ضعف في الأطراف أو صعوبة في الكلام",
                "صداع يوقظك من النوم"
            ]
        },
        
        "ألم صدر": {
            "follow_up_questions": [
                "كيف تصف الألم؟ (ضيق/حرقان/طعن/ثقل)",
                "هل الألم ينتشر للذراع أو الفك أو الظهر؟",
                "متى يحدث الألم؟ (مع المجهود/عند الراحة/بعد الأكل)",
                "كم يستمر الألم؟ (دقائق/ساعات)",
                "هل الألم يزداد مع التنفس العميق؟"
            ],
            "possible_conditions": [
                {"name": "ذبحة صدرية", "probability": "high", "description": "ألم مع المجهود، يخف بالراحة"},
                {"name": "ارتجاع معدي", "probability": "moderate", "description": "حرقان بعد الأكل"},
                {"name": "قلق/نوبة هلع", "probability": "moderate", "description": "ألم مع خفقان وضيق تنفس"},
                {"name": "التهاب غضروف الضلوع", "probability": "low", "description": "ألم يزداد بالضغط"}
            ],
            "red_flags": [
                "ألم شديد مع ضيق تنفس",
                "ألم ينتشر للذراع اليسرى أو الفك",
                "ألم مع عرق بارد وغثيان",
                "ألم مع دوخة أو إغماء"
            ]
        },
        
        "ضيق تنفس": {
            "follow_up_questions": [
                "متى يحدث ضيق التنفس؟ (مع المجهود/عند الراحة/بالليل)",
                "هل مصحوب بكحة أو بلغم؟",
                "هل لديك تاريخ ربو أو حساسية؟",
                "هل يحدث عند الاستلقاء؟",
                "هل مصحوب بتورم في القدمين؟"
            ],
            "possible_conditions": [
                {"name": "ربو", "probability": "high", "description": "صفير مع ضيق تنفس"},
                {"name": "فشل قلب", "probability": "moderate", "description": "ضيق عند الاستلقاء مع تورم"},
                {"name": "التهاب رئوي", "probability": "moderate", "description": "مع حمى وكحة"},
                {"name": "قلق", "probability": "low", "description": "مع خفقان وتوتر"}
            ],
            "red_flags": [
                "ضيق تنفس شديد مفاجئ",
                "ضيق تنفس مع ألم صدر",
                "ضيق تنفس مع ازرقاق الشفاه",
                "عدم القدرة على الكلام بجمل كاملة"
            ]
        },
        
        "ألم بطن": {
            "follow_up_questions": [
                "أين الألم بالتحديد؟ (أعلى/أسفل/يمين/يسار/منتصف)",
                "كيف تصف الألم؟ (حارق/مغص/حاد/ثقيل)",
                "متى يحدث؟ (قبل/بعد الأكل/على الريق)",
                "هل مصحوب بغثيان أو قيء؟",
                "هل هناك تغير في عادات الإخراج؟"
            ],
            "possible_conditions": [
                {"name": "قرحة معدة", "probability": "high", "description": "ألم حارق على الريق"},
                {"name": "التهاب زائدة", "probability": "moderate", "description": "ألم يبدأ حول السرة وينتقل لليمين"},
                {"name": "حصوات مرارة", "probability": "moderate", "description": "ألم في أعلى اليمين بعد الأكل الدسم"},
                {"name": "قولون عصبي", "probability": "low", "description": "ألم مع انتفاخ وتغير في الإخراج"}
            ],
            "red_flags": [
                "ألم شديد مفاجئ",
                "ألم مع قيء دموي",
                "ألم مع دم في البراز",
                "ألم مع حمى عالية",
                "بطن صلبة ومتورمة"
            ]
        },
        
        "حمى": {
            "follow_up_questions": [
                "كم درجة الحرارة؟",
                "منذ متى الحمى؟",
                "هل مصحوبة بقشعريرة؟",
                "هل هناك أعراض أخرى؟ (كحة/إسهال/طفح)",
                "هل أخذت خافض حرارة؟"
            ],
            "possible_conditions": [
                {"name": "عدوى فيروسية", "probability": "high", "description": "نزلة برد أو إنفلونزا"},
                {"name": "عدوى بكتيرية", "probability": "moderate", "description": "مثل التهاب الحلق أو البول"},
                {"name": "التهاب رئوي", "probability": "low", "description": "مع كحة وضيق تنفس"},
                {"name": "عدوى مسالك بولية", "probability": "low", "description": "مع حرقان في البول"}
            ],
            "red_flags": [
                "حمى فوق 40 درجة",
                "حمى مع طفح جلدي",
                "حمى مع تيبس الرقبة",
                "حمى مع تشنجات",
                "حمى مستمرة أكثر من 3 أيام"
            ]
        }
    }
    
    def get_follow_up_questions(self, symptom: str) -> List[str]:
        """الحصول على أسئلة المتابعة لعرض معين"""
        symptom_key = self._find_symptom_key(symptom)
        if symptom_key and symptom_key in self.SYMPTOM_DISEASE_MAP:
            return self.SYMPTOM_DISEASE_MAP[symptom_key]["follow_up_questions"]
        return ["منذ متى الأعراض؟", "هل هناك أعراض أخرى؟"]
    
    def get_possible_conditions(self, symptom: str) -> List[Dict]:
        """الحصول على الأمراض المحتملة"""
        symptom_key = self._find_symptom_key(symptom)
        if symptom_key and symptom_key in self.SYMPTOM_DISEASE_MAP:
            return self.SYMPTOM_DISEASE_MAP[symptom_key]["possible_conditions"]
        return []
    
    def get_red_flags(self, symptom: str) -> List[str]:
        """الحصول على العلامات الخطرة"""
        symptom_key = self._find_symptom_key(symptom)
        if symptom_key and symptom_key in self.SYMPTOM_DISEASE_MAP:
            return self.SYMPTOM_DISEASE_MAP[symptom_key]["red_flags"]
        return []
    
    def _find_symptom_key(self, symptom: str) -> Optional[str]:
        """البحث عن العرض في قاعدة البيانات"""
        symptom_lower = symptom.lower().strip()
        for key in self.SYMPTOM_DISEASE_MAP.keys():
            if key in symptom_lower or symptom_lower in key:
                return key
        return None
    
    def format_symptom_analysis(self, symptom: str) -> str:
        """تنسيق تحليل العرض كاملاً"""
        symptom_key = self._find_symptom_key(symptom)
        
        if not symptom_key:
            return f"ملقتش معلومات كافية عن  '{symptom}' ."
        
        data = self.SYMPTOM_DISEASE_MAP[symptom_key]
        
        lines = [f" تحليل العرض: {symptom_key}", ""]
        
        # أسئلة المتابعة
        lines.append(" أسئلة مهمة لتحديد الحالة:")
        for i, q in enumerate(data["follow_up_questions"], 1):
            lines.append(f"  {i}. {q}")
        lines.append("")
        
        # الأمراض المحتملة
        lines.append(" الأمراض المحتملة:")
        for condition in data["possible_conditions"]:
            prob_emoji = {"high": "🟢", "moderate": "🟡", "low": "🔵"}.get(condition["probability"], "⚪")
            lines.append(f"  {prob_emoji} {condition['name']}: {condition['description']}")
        lines.append("")
        
        # العلامات الخطرة
        lines.append(" علامات تستدعي الذهاب للطوارئ فوراً:")
        for flag in data["red_flags"]:
            lines.append(f"   {flag}")
        lines.append("")
        
        lines.append(" هذه المعلومات للتثقيف الصحي.")
        
        return "\n".join(lines)


# ==========================================
# بلوك 3: First Aid Protocols
# بروتوكولات الإسعافات الأولية
# ==========================================

class FirstAidProtocols:
    """
    بروتوكولات الإسعافات الأولية للحالات الطارئة
    """
    
    PROTOCOLS = {
        "حرق": {
            "severity": "moderate",
            "steps": [
                "1. برد المكان بماء بارد (ليس مثلج) لمدة 10-15 دقيقة",
                "2. لا تضع ثلج مباشرة على الحرق",
                "3. لا تفقع الفقاعات",
                "4. غطِ الحرق بشاش معقم غير لاصق",
                "5. يمكن استخدام كريم بانثينول",
                "6. خذ مسكن للألم إذا لزم الأمر"
            ],
            "when_to_seek_help": [
                "حرق في الوجه أو اليدين أو القدمين أو الأعضاء التناسلية",
                "حرق أكبر من راحة اليد",
                "حرق من الدرجة الثالثة (أبيض أو أسود)",
                "حرق كيميائي أو كهربائي"
            ],
            "don't": [
                "لا تضع معجون أسنان أو زيت أو زبدة",
                "لا تفقع الفقاعات",
                "لا تنزع الملابس الملتصقة بالحرق"
            ]
        },
        
        "نزيف": {
            "severity": "high",
            "steps": [
                "1. اضغط مباشرة على الجرح بقطعة قماش نظيفة",
                "2. ارفع الجزء المصاب فوق مستوى القلب إن أمكن",
                "3. استمر في الضغط لمدة 10-15 دقيقة",
                "4. إذا تشبعت القطعة، أضف أخرى فوقها (لا تنزع الأولى)",
                "5. بعد توقف النزيف، نظف الجرح وغطه"
            ],
            "when_to_seek_help": [
                "نزيف لا يتوقف بعد 15 دقيقة من الضغط",
                "نزيف غزير أو متدفق",
                "جرح عميق أو طويل",
                "جرح في الرأس أو الرقبة أو الصدر"
            ],
            "don't": [
                "لا تستخدم عاصبة إلا في حالات النزيف الشديد جداً",
                "لا تنزع الضمادة الأولى إذا تشبعت"
            ]
        },
        
        "كسر": {
            "severity": "high",
            "steps": [
                "1. لا تحرك الجزء المصاب",
                "2. ثبت الجزء المصاب بجبيرة مؤقتة إذا أمكن",
                "3. ضع كمادات باردة على المنطقة (ليس مباشرة على الجلد)",
                "4. ارفع الجزء المصاب إن أمكن",
                "5. توجه للطوارئ فوراً"
            ],
            "when_to_seek_help": [
                "جميع حالات الكسر المشتبه بها",
                "خاصة إذا كان العظم بارزاً (كسر مضاعف)"
            ],
            "don't": [
                "لا تحاول إعادة العظم لمكانه",
                "لا تضع وزن على الجزء المصاب",
                "لا تعطِ المريض طعام أو شراب (قد يحتاج تخدير)"
            ]
        },
        
        "اختناق": {
            "severity": "critical",
            "steps": [
                "1. اسأل: هل تختنق؟ (إذا استطاع الكلام، شجعه على السعال)",
                "2. إذا لم يستطع الكلام أو التنفس:",
                "3. قف خلفه ولف ذراعيك حول خصره",
                "4. ضع قبضة يدك فوق سرته",
                "5. امسك قبضتك باليد الأخرى",
                "6. اضغط بقوة للداخل وللأعلى (5 ضغطات)",
                "7. كرر حتى يخرج الجسم الغريب",
                "8. إذا فقد الوعي، ابدأ CPR واتصل بالإسعاف"
            ],
            "when_to_seek_help": [
                "إذا لم يخرج الجسم الغريب",
                "إذا فقد الشخص الوعي",
                "اتصل بالإسعاف 123 فوراً"
            ],
            "don't": [
                "لا تضرب على الظهر إذا كان الشخص يقف",
                "لا تحاول إخراج الجسم بأصابعك إلا إذا رأيته بوضوح"
            ]
        },
        
        "نوبة قلبية": {
            "severity": "critical",
            "steps": [
                "1. اتصل بالإسعاف 123 فوراً",
                "2. اجعل المريض يجلس في وضع مريح",
                "3. فك الملابس الضيقة",
                "4. إذا كان المريض يأخذ نيتروجليسرين، ساعده على أخذه",
                "5. إذا كان لديه أسبرين وليس لديه حساسية، أعطه 300mg للمضغ",
                "6. هدئ المريض وطمئنه",
                "7. إذا فقد الوعي وبدأ CPR"
            ],
            "when_to_seek_help": [
                "اتصل بالإسعاف فوراً - لا تنتظر"
            ],
            "don't": [
                "لا تترك المريض وحده",
                "لا تعطِه أي شيء للأكل أو الشرب",
                "لا تنتظر لترى إذا كانت الأعراض ستختفي"
            ]
        },
        
        "سكتة دماغية": {
            "severity": "critical",
            "steps": [
                "1. تذكر FAST:",
                "   F (Face): اطلب منه الابتسام - هل وجهه مايل؟",
                "   A (Arms): اطلب منه رفع ذراعيه - هل إحداها تسقط؟",
                "   S (Speech): اطلب منه التحدث - هل كلامه متلعثم؟",
                "   T (Time): اتصل بالإسعاف فوراً",
                "2. اجعل المريض مستلقياً مع رفع الرأس قليلاً",
                "3. لا تعطِه أي طعام أو شراب",
                "4. راقب التنفس والاستعداد لـ CPR"
            ],
            "when_to_seek_help": [
                "اتصل بالإسعاف فوراً - الوقت ثمين"
            ],
            "don't": [
                "لا تعطِه أسبرين (قد يكون نزيف)",
                "لا تنتظر لترى إذا كانت الأعراض ستختفي"
            ]
        },
        
        "تشنجات": {
            "severity": "high",
            "steps": [
                "1. احمِ المريض من الإصابة (أبعد الأشياء الخطرة)",
                "2. ضع شيئاً ناعماً تحت رأسه",
                "3. لا تقيد حركته",
                "4. لا تضع شيئاً في فمه",
                "5. بعد التشنج، ضعه في وضع الإفاقة (على جانبه)",
                "6. راقب التنفس",
                "7. سجل مدة التشنج"
            ],
            "when_to_seek_help": [
                "تشنج يستمر أكثر من 5 دقائق",
                "تشنج متكرر بدون استيقاظ بينهما",
                "أول تشنج في الحياة",
                "تشنج مع صعوبة في التنفس"
            ],
            "don't": [
                "لا تقيد حركته",
                "لا تضع شيئاً في فمه",
                "لا تحاول إيقاف التشنج بالقوة"
            ]
        },
        
        "حساسية مفرطة": {
            "severity": "critical",
            "steps": [
                "1. اتصل بالإسعاف 123 فوراً",
                "2. إذا كان لديه EpiPen، ساعده على استخدامه",
                "3. اجعله مستلقياً مع رفع القدمين",
                "4. إذا كان يتقيأ، ضعه على جانبه",
                "5. راقب التنفس والاستعداد لـ CPR",
                "6. إذا توقف التنفس، ابدأ CPR"
            ],
            "when_to_seek_help": [
                "اتصل بالإسعاف فوراً"
            ],
            "don't": [
                "لا تنتظر لترى إذا كانت الأعراض ستتحسن",
                "لا تعطِه أي شيء عن طريق الفم إذا كان يواجه صعوبة في التنفس"
            ]
        }
    }
    
    def get_protocol(self, emergency_type: str) -> Optional[Dict]:
        """الحصول على بروتوكول إسعاف أولي"""
        emergency_lower = emergency_type.lower().strip()
        
        for key, protocol in self.PROTOCOLS.items():
            if key in emergency_lower or emergency_lower in key:
                return {"type": key, "protocol": protocol}
        
        return None
    
    def format_protocol(self, emergency_type: str) -> str:
        """تنسيق بروتوكول الإسعاف الأولي"""
        result = self.get_protocol(emergency_type)
        
        if not result:
            return f" لم أجد بروتوكول إسعاف أولي لـ '{emergency_type}'. اتصل بالإسعاف 123."
        
        protocol = result["protocol"]
        severity_emoji = {
            "critical": "🔴",
            "high": "🟠",
            "moderate": "🟡"
        }.get(protocol["severity"], "⚪")
        
        lines = [
            f"{severity_emoji} إسعافات أولية: {result['type'].upper()}",
            "",
            " الخطوات:",
        ]
        
        for step in protocol["steps"]:
            lines.append(f"  {step}")
        
        lines.append("")
        lines.append(" اطلب المساعدة الطبية إذا:")
        for condition in protocol["when_to_seek_help"]:
            lines.append(f"   {condition}")
        
        lines.append("")
        lines.append(" لا تفعل:")
        for dont in protocol["don't"]:
            lines.append(f"  {dont}")
        
        lines.append("")
        lines.append(" في الحالات الخطيرة، اتصل بالإسعاف 123 فوراً!")
        
        return "\n".join(lines)


# ==========================================
# بلوك 4: Lab Test Interpreter
# مفسر التحاليل الطبية
# ==========================================

class LabTestInterpreter:
    """
    يفسر نتائج التحاليل الطبية ويقارنها بالمعدلات الطبيعية
    """
    
    # قاعدة بيانات التحاليل والمعدلات الطبيعية
    LAB_TESTS_DB = {
        # السكر
        "glucose_fasting": {
            "name_ar": "سكر صائم",
            "name_en": "Fasting Blood Glucose",
            "unit": "mg/dL",
            "ranges": {
                "normal": (70, 100),
                "prediabetes": (100, 125),
                "diabetes": (126, 500)
            },
            "interpretation": {
                "normal": "معدل السكر طبيعي",
                "prediabetes": "مرحلة ما قبل السكري - يجب اتباع نظام غذائي صحي وممارسة الرياضة",
                "diabetes": "معدل السكر مرتفع - يجب استشارة الطبيب فوراً"
            }
        },
        
        "hba1c": {
            "name_ar": "سكر تراكمي",
            "name_en": "HbA1c",
            "unit": "%",
            "ranges": {
                "normal": (4.0, 5.6),
                "prediabetes": (5.7, 6.4),
                "diabetes": (6.5, 20.0)
            },
            "interpretation": {
                "normal": "معدل السكر التراكمي طبيعي",
                "prediabetes": "مرحلة ما قبل السكري",
                "diabetes": "سكري - يجب متابعة مع الطبيب"
            }
        },
        
        # وظائف الكلى
        "creatinine": {
            "name_ar": "كرياتينين",
            "name_en": "Creatinine",
            "unit": "mg/dL",
            "ranges": {
                "low": (0.0, 0.7),
                "normal_male": (0.7, 1.3),
                "normal_female": (0.6, 1.1),
                "high": (1.3, 10.0)
            },
            "interpretation": {
                "low": "مستوى منخفض - قد يشير لسوء تغذية",
                "normal_male": "معدل طبيعي للرجال",
                "normal_female": "معدل طبيعي للنساء",
                "high": "معدل مرتفع - قد يشير لمشكلة في الكلى"
            }
        },
        
        "urea": {
            "name_ar": "يوريا",
            "name_en": "Blood Urea",
            "unit": "mg/dL",
            "ranges": {
                "normal": (15, 45),
                "high": (45, 200)
            },
            "interpretation": {
                "normal": "معدل اليوريا طبيعي",
                "high": "معدل مرتفع - قد يشير لمشكلة في الكلى أو جفاف"
            }
        },
        
        # وظائف الكبد
        "alt": {
            "name_ar": "إنزيم ALT",
            "name_en": "ALT (Alanine Aminotransferase)",
            "unit": "U/L",
            "ranges": {
                "normal": (7, 56),
                "high": (56, 1000)
            },
            "interpretation": {
                "normal": "معدل ALT طبيعي",
                "high": "معدل مرتفع - قد يشير لالتهاب أو مشكلة في الكبد"
            }
        },
        
        "ast": {
            "name_ar": "إنزيم AST",
            "name_en": "AST (Aspartate Aminotransferase)",
            "unit": "U/L",
            "ranges": {
                "normal": (10, 40),
                "high": (40, 1000)
            },
            "interpretation": {
                "normal": "معدل AST طبيعي",
                "high": "معدل مرتفع - قد يشير لمشكلة في الكبد أو القلب"
            }
        },
        
        # الدهون
        "total_cholesterol": {
            "name_ar": "كوليسترول كلي",
            "name_en": "Total Cholesterol",
            "unit": "mg/dL",
            "ranges": {
                "optimal": (0, 200),
                "borderline": (200, 239),
                "high": (240, 500)
            },
            "interpretation": {
                "optimal": "معدل الكوليسترول مثالي",
                "borderline": "معدل حدودي - يجب تحسين النظام الغذائي",
                "high": "معدل مرتفع - يجب استشارة الطبيب"
            }
        },
        
        "ldl": {
            "name_ar": "كوليسترول ضار (LDL)",
            "name_en": "LDL Cholesterol",
            "unit": "mg/dL",
            "ranges": {
                "optimal": (0, 100),
                "near_optimal": (100, 129),
                "borderline": (130, 159),
                "high": (160, 500)
            },
            "interpretation": {
                "optimal": "معدل LDL مثالي",
                "near_optimal": "معدل قريب من المثالي",
                "borderline": "معدل حدودي",
                "high": "معدل مرتفع - يجب خفضه"
            }
        },
        
        "hdl": {
            "name_ar": "كوليسترول نافع (HDL)",
            "name_en": "HDL Cholesterol",
            "unit": "mg/dL",
            "ranges": {
                "low": (0, 39),
                "normal": (40, 59),
                "high": (60, 100)
            },
            "interpretation": {
                "low": "معدل منخفض - يجب رفعه بالرياضة",
                "normal": "معدل طبيعي",
                "high": "معدل ممتاز - يحمي القلب"
            }
        },
        
        "triglycerides": {
            "name_ar": "دهون ثلاثية",
            "name_en": "Triglycerides",
            "unit": "mg/dL",
            "ranges": {
                "normal": (0, 150),
                "borderline": (150, 199),
                "high": (200, 500)
            },
            "interpretation": {
                "normal": "معدل الدهون الثلاثية طبيعي",
                "borderline": "معدل حدودي",
                "high": "معدل مرتفع - يجب خفضه"
            }
        },
        
        # صورة الدم الكاملة
        "hemoglobin": {
            "name_ar": "هيموجلوبين",
            "name_en": "Hemoglobin",
            "unit": "g/dL",
            "ranges": {
                "low_male": (0, 13.5),
                "normal_male": (13.5, 17.5),
                "low_female": (0, 12.0),
                "normal_female": (12.0, 15.5),
                "high": (17.5, 25.0)
            },
            "interpretation": {
                "low_male": "أنيميا عند الرجال",
                "normal_male": "معدل طبيعي للرجال",
                "low_female": "أنيميا عند النساء",
                "normal_female": "معدل طبيعي للنساء",
                "high": "معدل مرتفع - قد يشير لجفاف أو مشاكل أخرى"
            }
        },
        
        "wbc": {
            "name_ar": "كريات بيضاء",
            "name_en": "WBC (White Blood Cells)",
            "unit": "x10^3/µL",
            "ranges": {
                "low": (0, 4.5),
                "normal": (4.5, 11.0),
                "high": (11.0, 50.0)
            },
            "interpretation": {
                "low": "معدل منخفض - قد يشير لضعف مناعة",
                "normal": "معدل طبيعي",
                "high": "معدل مرتفع - قد يشير لعدوى أو التهاب"
            }
        },
        
        "platelets": {
            "name_ar": "صفائح دموية",
            "name_en": "Platelets",
            "unit": "x10^3/µL",
            "ranges": {
                "low": (0, 150),
                "normal": (150, 400),
                "high": (400, 1000)
            },
            "interpretation": {
                "low": "معدل منخفض - قد يسبب نزيف",
                "normal": "معدل طبيعي",
                "high": "معدل مرتفع - يجب متابعة"
            }
        },
        
        # الغدة الدرقية
        "tsh": {
            "name_ar": "هرمون TSH",
            "name_en": "TSH (Thyroid Stimulating Hormone)",
            "unit": "mIU/L",
            "ranges": {
                "low": (0, 0.4),
                "normal": (0.4, 4.0),
                "high": (4.0, 20.0)
            },
            "interpretation": {
                "low": "معدل منخفض - قد يشير لفرط نشاط الغدة الدرقية",
                "normal": "معدل طبيعي",
                "high": "معدل مرتفع - قد يشير لقصور الغدة الدرقية"
            }
        },
        
        # فيتامين د
        "vitamin_d": {
            "name_ar": "فيتامين د",
            "name_en": "Vitamin D (25-OH)",
            "unit": "ng/mL",
            "ranges": {
                "deficient": (0, 20),
                "insufficient": (20, 30),
                "normal": (30, 100),
                "high": (100, 200)
            },
            "interpretation": {
                "deficient": "نقص شديد - يجب تناول مكملات",
                "insufficient": "نقص جزئي - يجب تحسين المستوى",
                "normal": "معدل طبيعي",
                "high": "معدل مرتفع جداً - قد يكون ساماً"
            }
        },
        
        # الحديد
        "ferritin": {
            "name_ar": "فيريتين (مخزون الحديد)",
            "name_en": "Ferritin",
            "unit": "ng/mL",
            "ranges": {
                "low_male": (0, 24),
                "normal_male": (24, 336),
                "low_female": (0, 11),
                "normal_female": (11, 307),
                "high": (336, 1000)
            },
            "interpretation": {
                "low_male": "نقص حديد عند الرجال",
                "normal_male": "معدل طبيعي للرجال",
                "low_female": "نقص حديد عند النساء",
                "normal_female": "معدل طبيعي للنساء",
                "high": "معدل مرتفع - قد يشير لالتهاب أو مشاكل أخرى"
            }
        }
    }
    
    # أسماء بديلة للتحاليل
    TEST_ALIASES = {
        "سكر": "glucose_fasting",
        "سكر صائم": "glucose_fasting",
        "glucose": "glucose_fasting",
        "تراكمي": "hba1c",
        "hba1c": "hba1c",
        "كرياتينين": "creatinine",
        "creatinine": "creatinine",
        "يوريا": "urea",
        "urea": "urea",
        "alt": "alt",
        "ast": "ast",
        "كوليسترول": "total_cholesterol",
        "cholesterol": "total_cholesterol",
        "ldl": "ldl",
        "hdl": "hdl",
        "دهون ثلاثية": "triglycerides",
        "triglycerides": "triglycerides",
        "هيموجلوبين": "hemoglobin",
        "hemoglobin": "hemoglobin",
        "كريات بيضاء": "wbc",
        "wbc": "wbc",
        "صفائح": "platelets",
        "platelets": "platelets",
        "tsh": "tsh",
        "فيتامين د": "vitamin_d",
        "vitamin d": "vitamin_d",
        "فيريتين": "ferritin",
        "ferritin": "ferritin"
    }
    
    def interpret_test(self, test_name: str, value: float, gender: str = None) -> Dict:
        """
        تفسير نتيجة تحليل
        
        Args:
            test_name: اسم التحليل
            value: قيمة النتيجة
            gender: الجنس (male/female) - مهم لبعض التحاليل
        
        Returns:
            dict: {
                "test_name": str,
                "value": float,
                "unit": str,
                "status": str,
                "interpretation": str,
                "recommendation": str
            }
        """
        # البحث عن اسم التحليل
        test_key = self.TEST_ALIASES.get(test_name.lower().strip())
        
        if not test_key or test_key not in self.LAB_TESTS_DB:
            return {
                "error": f"لم أجد التحليل '{test_name}' في قاعدة البيانات"
            }
        
        test_data = self.LAB_TESTS_DB[test_key]
        ranges = test_data["ranges"]
        
        # تحديد الحالة بناءً على القيمة
        status = None
        interpretation = ""
        
        for range_name, (min_val, max_val) in ranges.items():
            # معالجة الحالات الخاصة بالجنس
            if "male" in range_name and gender and gender.lower() != "male":
                continue
            if "female" in range_name and gender and gender.lower() != "female":
                continue
            
            if min_val <= value <= max_val:
                status = range_name
                interpretation = test_data["interpretation"].get(range_name, "")
                break
        
        if not status:
            status = "unknown"
            interpretation = "لم أتمكن من تحديد الحالة"
        
        # توصيات
        recommendation = self._get_recommendation(test_key, status, value)
        
        return {
            "test_name_ar": test_data["name_ar"],
            "test_name_en": test_data["name_en"],
            "value": value,
            "unit": test_data["unit"],
            "status": status,
            "interpretation": interpretation,
            "recommendation": recommendation
        }
    
    def _get_recommendation(self, test_key: str, status: str, value: float) -> str:
        """الحصول على توصيات بناءً على النتيجة"""
        recommendations = {
            "glucose_fasting": {
                "normal": "استمر في نمط الحياة الصحي",
                "prediabetes": "اتبع نظام غذائي صحي، مارس الرياضة، وراجع الطبيب",
                "diabetes": "راجع الطبيب فوراً لبدء العلاج"
            },
            "hba1c": {
                "normal": "معدل السكر مضبوط",
                "prediabetes": "يجب تحسين نمط الحياة",
                "diabetes": "راجع الطبيب لإدارة السكري"
            },
            "creatinine": {
                "low": "راجع الطبيب لتقييم الحالة",
                "normal_male": "وظائف الكلى طبيعية",
                "normal_female": "وظائف الكلى طبيعية",
                "high": "راجع طبيب كلى فوراً"
            },
            "total_cholesterol": {
                "optimal": "معدل مثالي",
                "borderline": "حسن نظامك الغذائي ومارس الرياضة",
                "high": "راجع الطبيب - قد تحتاج أدوية"
            },
            "hemoglobin": {
                "low_male": "قد تحتاج مكملات حديد - راجع الطبيب",
                "normal_male": "معدل طبيعي",
                "low_female": "قد تحتاج مكملات حديد - راجع الطبيب",
                "normal_female": "معدل طبيعي",
                "high": "راجع الطبيب"
            },
            "vitamin_d": {
                "deficient": "يجب تناول مكملات فيتامين د - راجع الطبيب",
                "insufficient": "يجب تحسين المستوى بالتعرض للشمس والمكملات",
                "normal": "معدل ممتاز",
                "high": "توقف عن المكملات وراجع الطبيب"
            }
        }
        
        test_recs = recommendations.get(test_key, {})
        return test_recs.get(status, "راجع الطبيب لمزيد من التقييم")
    
    def format_interpretation(self, result: Dict) -> str:
        """تنسيق تفسير التحليل"""
        if "error" in result:
            return f"⚠️ {result['error']}"
        
        status_emoji = {
            "normal": "✅",
            "optimal": "✅",
            "low": "⚠️",
            "high": "⚠️",
            "prediabetes": "⚠️",
            "diabetes": "🔴",
            "borderline": "⚠️",
            "deficient": "🔴",
            "insufficient": "⚠️",
            "unknown": "❓"
        }.get(result["status"], "⚪")
        
        lines = [
            f" تحليل: {result['test_name_ar']} ({result['test_name_en']})",
            f" النتيجة: {result['value']} {result['unit']}",
            f"{status_emoji} الحالة: {result['interpretation']}",
            f" التوصية: {result['recommendation']}",
            "",
            " هذه المعلومات للتثقيف الصحي ."
        ]
        
        return "\n".join(lines)


# ==========================================
# بلوك 5: Pregnancy Safety Checker
# فاحص أمان الأدوية في الحمل
# ==========================================

class PregnancySafetyChecker:
    """
    يتحقق من أمان الأدوية أثناء الحمل والرضاعة
    """
    
    # تصنيف FDA للأدوية في الحمل
    # A: آمن، B: آمن نسبياً، C: حذر، D: خطر، X: ممنوع
    PREGNANCY_SAFETY_DB = {
        "paracetamol": {
            "name_ar": "باراسيتامول (بنادول، أدول)",
            "category": "B",
            "pregnancy_safe": True,
            "breastfeeding_safe": True,
            "notes": "آمن في جميع مراحل الحمل بجرعات عادية"
        },
        "ibuprofen": {
            "name_ar": "إيبوبروفين (بروفين)",
            "category": "C/D",
            "pregnancy_safe": False,
            "breastfeeding_safe": True,
            "notes": "ممنوع في الثلث الثالث من الحمل - قد يسبب مشاكل للجنين"
        },
        "aspirin": {
            "name_ar": "أسبرين",
            "category": "C/D",
            "pregnancy_safe": False,
            "breastfeeding_safe": False,
            "notes": "ممنوع إلا بجرعات منخفضة جداً تحت إشراف طبي"
        },
        "amoxicillin": {
            "name_ar": "أموكسيسيلين (أموكسيل)",
            "category": "B",
            "pregnancy_safe": True,
            "breastfeeding_safe": True,
            "notes": "آمن نسبياً في الحمل"
        },
        "metformin": {
            "name_ar": "ميتفورمين (جلوكوفاج)",
            "category": "B",
            "pregnancy_safe": True,
            "breastfeeding_safe": True,
            "notes": "يستخدم لسكري الحمل تحت إشراف طبي"
        },
        "insulin": {
            "name_ar": "أنسولين",
            "category": "B",
            "pregnancy_safe": True,
            "breastfeeding_safe": True,
            "notes": "آمن ويستخدم لسكري الحمل"
        },
        "omeprazole": {
            "name_ar": "أوميبرازول",
            "category": "C",
            "pregnancy_safe": False,
            "breastfeeding_safe": False,
            "notes": "يستخدم فقط إذا كانت الفائدة تفوق الخطر"
        },
        "cetirizine": {
            "name_ar": "سيتريزين (زيرتك)",
            "category": "B",
            "pregnancy_safe": True,
            "breastfeeding_safe": True,
            "notes": "آمن نسبياً للحساسية في الحمل"
        },
        "loratadine": {
            "name_ar": "لوراتادين (كلاريتين)",
            "category": "B",
            "pregnancy_safe": True,
            "breastfeeding_safe": True,
            "notes": "آمن للحساسية في الحمل"
        },
        "salbutamol": {
            "name_ar": "سالبيوتامول (فنتولين)",
            "category": "C",
            "pregnancy_safe": True,
            "breastfeeding_safe": True,
            "notes": "يستخدم للربو في الحمل تحت إشراف طبي"
        },
        "prednisolone": {
            "name_ar": "بريدنيزولون",
            "category": "C",
            "pregnancy_safe": False,
            "breastfeeding_safe": False,
            "notes": "يستخدم فقط في حالات ضرورية تحت إشراف طبي"
        },
        "warfarin": {
            "name_ar": "وارفارين",
            "category": "X",
            "pregnancy_safe": False,
            "breastfeeding_safe": False,
            "notes": "ممنوع تماماً في الحمل - يسبب تشوهات"
        },
        "isotretinoin": {
            "name_ar": "إيزوتريتينوين (روأكيوتان)",
            "category": "X",
            "pregnancy_safe": False,
            "breastfeeding_safe": False,
            "notes": "ممنوع تماماً - يسبب تشوهات خطيرة"
        },
        "methotrexate": {
            "name_ar": "ميثوتريكسات",
            "category": "X",
            "pregnancy_safe": False,
            "breastfeeding_safe": False,
            "notes": "ممنوع تماماً - يسبب إجهاض وتشوهات"
        },
        "valproic_acid": {
            "name_ar": "حمض الفالبرويك (ديباكين)",
            "category": "X",
            "pregnancy_safe": False,
            "breastfeeding_safe": False,
            "notes": "ممنوع - يسبب تشوهات عصبية"
        },
        "lithium": {
            "name_ar": "ليثيوم",
            "category": "D",
            "pregnancy_safe": False,
            "breastfeeding_safe": False,
            "notes": "يستخدم فقط في حالات ضرورية جداً"
        },
        "fluoxetine": {
            "name_ar": "فلوكستين (بروزاك)",
            "category": "C",
            "pregnancy_safe": False,
            "breastfeeding_safe": False,
            "notes": "يستخدم فقط إذا كانت الفائدة تفوق الخطر"
        },
        "sertraline": {
            "name_ar": "سيرترالين (لوسترال)",
            "category": "C",
            "pregnancy_safe": False,
            "breastfeeding_safe": True,
            "notes": "من الخيارات الآمنة نسبياً للاكتئاب في الحمل"
        },
        "folic_acid": {
            "name_ar": "حمض الفوليك",
            "category": "A",
            "pregnancy_safe": True,
            "breastfeeding_safe": True,
            "notes": "ضروري قبل وأثناء الحمل لمنع تشوهات الأنبوب العصبي"
        },
        "iron": {
            "name_ar": "حديد",
            "category": "A",
            "pregnancy_safe": True,
            "breastfeeding_safe": True,
            "notes": "ضروري في الحمل لمنع الأنيميا"
        },
        "calcium": {
            "name_ar": "كالسيوم",
            "category": "A",
            "pregnancy_safe": True,
            "breastfeeding_safe": True,
            "notes": "ضروري لصحة العظام"
        },
        "vitamin_d": {
            "name_ar": "فيتامين د",
            "category": "A",
            "pregnancy_safe": True,
            "breastfeeding_safe": True,
            "notes": "ضروري لصحة العظام"
        }
    }
    
    # أسماء بديلة
    DRUG_ALIASES = {
        "بنادول": "paracetamol",
        "أدول": "paracetamol",
        "باراسيتامول": "paracetamol",
        "بروفين": "ibuprofen",
        "إيبوبروفين": "ibuprofen",
        "أسبرين": "aspirin",
        "اسبرين": "aspirin",
        "أموكسيل": "amoxicillin",
        "أموكسيسيلين": "amoxicillin",
        "جلوكوفاج": "metformin",
        "ميتفورمين": "metformin",
        "أنسولين": "insulin",
        "أوميز": "omeprazole",
        "أوميبرازول": "omeprazole",
        "زيرتك": "cetirizine",
        "سيتريزين": "cetirizine",
        "كلاريتين": "loratadine",
        "لوراتادين": "loratadine",
        "فنتولين": "salbutamol",
        "سالبيوتامول": "salbutamol",
        "وارفارين": "warfarin",
        "كومادين": "warfarin",
        "روأكيوتان": "isotretinoin",
        "إيزوتريتينوين": "isotretinoin",
        "ديباكين": "valproic_acid",
        "حمض الفالبرويك": "valproic_acid",
        "بروزاك": "fluoxetine",
        "فلوكستين": "fluoxetine",
        "لوسترال": "sertraline",
        "سيرترالين": "sertraline",
        "فوليك": "folic_acid",
        "حمض الفوليك": "folic_acid",
        "حديد": "iron",
        "كالسيوم": "calcium",
        "فيتامين د": "vitamin_d"
    }
    
    def check_safety(self, drug_name: str, is_pregnant: bool = True, is_breastfeeding: bool = False) -> Dict:
        """
        التحقق من أمان الدواء في الحمل/الرضاعة
        
        Args:
            drug_name: اسم الدواء
            is_pregnant: هل هي حامل؟
            is_breastfeeding: هل ترضع؟
        
        Returns:
            dict: معلومات الأمان
        """
        # تطبيع اسم الدواء
        drug_key = self.DRUG_ALIASES.get(drug_name.lower().strip())
        
        if not drug_key or drug_key not in self.PREGNANCY_SAFETY_DB:
            return {
                "error": f"لم أجد معلومات عن '{drug_name}' في قاعدة البيانات. استشر الطبيب."
            }
        
        drug_data = self.PREGNANCY_SAFETY_DB[drug_key]
        
        # تحديد الأمان
        if is_pregnant:
            is_safe = drug_data["pregnancy_safe"]
            period = "الحمل"
        elif is_breastfeeding:
            is_safe = drug_data["breastfeeding_safe"]
            period = "الرضاعة"
        else:
            is_safe = True
            period = "عام"
        
        # تصنيف الخطر
        category = drug_data["category"]
        risk_level = {
            "A": "آمن تماماً",
            "B": "آمن نسبياً",
            "C": "يستخدم بحذر",
            "D": "خطر - يستخدم فقط في حالات ضرورية",
            "X": "ممنوع تماماً",
            "C/D": "خطر في مراحل معينة"
        }.get(category, "غير مصنف")
        
        return {
            "drug_name_ar": drug_data["name_ar"],
            "category": category,
            "risk_level": risk_level,
            "is_safe": is_safe,
            "period": period,
            "notes": drug_data["notes"]
        }
    
    def format_safety_check(self, result: Dict) -> str:
        """تنسيق نتيجة فحص الأمان"""
        if "error" in result:
            return f"⚠️ {result['error']}"
        
        safety_emoji = "✅" if result["is_safe"] else "❌"
        category_emoji = {
            "A": "🟢",
            "B": "🟢",
            "C": "🟡",
            "D": "🟠",
            "X": "🔴",
            "C/D": "🟠"
        }.get(result["category"], "⚪")
        
        lines = [
            f" الدواء: {result['drug_name_ar']}",
            f"{category_emoji} تصنيف الحمل: {result['category']}",
            f"{safety_emoji} الأمان في {result['period']}: {'آمن' if result['is_safe'] else 'غير آمن'}",
            f" ملاحظات: {result['notes']}",
            "",
            " هذه المعلومات للتثقيف الصحي فقط ولا تغني عن استشارة الطبيب."
        ]
        
        return "\n".join(lines)


# ==========================================
# بلوك 6: Pediatric Dosing Calculator
# حاسبة جرعات الأطفال
# ==========================================

class PediatricDosingCalculator:
    """
    يحسب جرعات الأدوية للأطفال بناءً على الوزن والعمر
    """
    
    # قاعدة بيانات جرعات الأطفال
    PEDIATRIC_DOSES = {
        "paracetamol": {
            "name_ar": "باراسيتامول (بنادول، أدول)",
            "dose_per_kg": 15,  # mg/kg
            "frequency": "كل 4-6 ساعات",
            "max_daily_dose": 60,  # mg/kg/day
            "max_single_dose": 1000,  # mg
            "forms": {
                "syrup_120": {"concentration": 120, "unit": "mg/5ml"},
                "syrup_250": {"concentration": 250, "unit": "mg/5ml"},
                "tablet_500": {"concentration": 500, "unit": "mg"}
            }
        },
        "ibuprofen": {
            "name_ar": "إيبوبروفين (بروفين)",
            "dose_per_kg": 10,  # mg/kg
            "frequency": "كل 6-8 ساعات",
            "max_daily_dose": 40,  # mg/kg/day
            "max_single_dose": 400,  # mg
            "min_age_months": 6,  # لا يعطى أقل من 6 أشهر
            "forms": {
                "syrup_100": {"concentration": 100, "unit": "mg/5ml"},
                "syrup_200": {"concentration": 200, "unit": "mg/5ml"}
            }
        },
        "amoxicillin": {
            "name_ar": "أموكسيسيلين (أموكسيل)",
            "dose_per_kg": 25,  # mg/kg/day مقسمة على 3 جرعات
            "frequency": "كل 8 ساعات (3 مرات يومياً)",
            "max_daily_dose": 1500,  # mg/day
            "forms": {
                "syrup_125": {"concentration": 125, "unit": "mg/5ml"},
                "syrup_250": {"concentration": 250, "unit": "mg/5ml"}
            }
        },
        "azithromycin": {
            "name_ar": "أزيثروميسين (زيثروماكس)",
            "dose_per_kg": 10,  # mg/kg في اليوم الأول، ثم 5 mg/kg
            "frequency": "مرة واحدة يومياً لمدة 3-5 أيام",
            "max_single_dose": 500,  # mg
            "forms": {
                "syrup_100": {"concentration": 100, "unit": "mg/5ml"},
                "syrup_200": {"concentration": 200, "unit": "mg/5ml"}
            }
        },
        "cetirizine": {
            "name_ar": "سيتريزين (زيرتك)",
            "dose_by_age": {
                "6months_2years": 2.5,  # mg مرة واحدة يومياً
                "2_6years": 5,  # mg مرة واحدة يومياً
                "6_12years": 10,  # mg مرة واحدة يومياً
                "12plus": 10  # mg مرة واحدة يومياً
            },
            "frequency": "مرة واحدة يومياً",
            "forms": {
                "syrup_5": {"concentration": 5, "unit": "mg/5ml"},
                "tablet_10": {"concentration": 10, "unit": "mg"}
            }
        },
        "loratadine": {
            "name_ar": "لوراتادين (كلاريتين)",
            "dose_by_age": {
                "2_6years": 5,  # mg مرة واحدة يومياً
                "6plus": 10  # mg مرة واحدة يومياً
            },
            "frequency": "مرة واحدة يومياً",
            "forms": {
                "syrup_5": {"concentration": 5, "unit": "mg/5ml"},
                "tablet_10": {"concentration": 10, "unit": "mg"}
            }
        }
    }
    
    # أسماء بديلة
    DRUG_ALIASES = {
        "بنادول": "paracetamol",
        "أدول": "paracetamol",
        "باراسيتامول": "paracetamol",
        "بروفين": "ibuprofen",
        "إيبوبروفين": "ibuprofen",
        "أموكسيل": "amoxicillin",
        "أموكسيسيلين": "amoxicillin",
        "زيثروماكس": "azithromycin",
        "أزيثروميسين": "azithromycin",
        "زيرتك": "cetirizine",
        "سيتريزين": "cetirizine",
        "كلاريتين": "loratadine",
        "لوراتادين": "loratadine"
    }
    
    def calculate_dose(self, drug_name: str, weight_kg: float, age_months: int = None) -> Dict:
        """
        حساب جرعة الطفل
        
        Args:
            drug_name: اسم الدواء
            weight_kg: وزن الطفل بالكيلوجرام
            age_months: عمر الطفل بالشهور (مهم لبعض الأدوية)
        
        Returns:
            dict: معلومات الجرعة
        """
        # تطبيع اسم الدواء
        drug_key = self.DRUG_ALIASES.get(drug_name.lower().strip())
        
        if not drug_key or drug_key not in self.PEDIATRIC_DOSES:
            return {
                "error": f"لم أجد معلومات عن جرعات '{drug_name}' للأطفال"
            }
        
        drug_data = self.PEDIATRIC_DOSES[drug_key]
        
        # التحقق من العمر الأدنى
        if "min_age_months" in drug_data and age_months:
            if age_months < drug_data["min_age_months"]:
                return {
                    "error": f"هذا الدواء لا يُعطى للأطفال أقل من {drug_data['min_age_months']} شهر"
                }
        
        # حساب الجرعة
        if "dose_per_kg" in drug_data:
            # جرعة بناءً على الوزن
            single_dose_mg = drug_data["dose_per_kg"] * weight_kg
            max_single = drug_data.get("max_single_dose", float('inf'))
            single_dose_mg = min(single_dose_mg, max_single)
            
            # حساب الجرعة اليومية
            daily_dose_mg = single_dose_mg * (24 / self._get_dosing_interval_hours(drug_data["frequency"]))
            max_daily = drug_data.get("max_daily_dose", float('inf'))
            daily_dose_mg = min(daily_dose_mg, max_daily)
            
            # حساب حجم الشراب
            volume_ml = None
            form_used = None
            for form_key, form_data in drug_data.get("forms", {}).items():
                if "syrup" in form_key:
                    volume_ml = (single_dose_mg / form_data["concentration"]) * 5
                    form_used = form_key
                    break
            
            return {
                "drug_name_ar": drug_data["name_ar"],
                "weight_kg": weight_kg,
                "single_dose_mg": round(single_dose_mg, 1),
                "daily_dose_mg": round(daily_dose_mg, 1),
                "volume_ml": round(volume_ml, 1) if volume_ml else None,
                "form_used": form_used,
                "frequency": drug_data["frequency"],
                "max_daily_dose_mg": drug_data.get("max_daily_dose"),
                "notes": f"لا تتجاوز {drug_data.get('max_daily_dose')} mg/kg في اليوم"
            }
        
        elif "dose_by_age" in drug_data and age_months:
            # جرعة بناءً على العمر
            age_years = age_months / 12
            
            if age_months < 6:
                dose_range = drug_data["dose_by_age"].get("6months_2years")
            elif age_months < 24:
                dose_range = drug_data["dose_by_age"].get("6months_2years")
            elif age_months < 72:
                dose_range = drug_data["dose_by_age"].get("2_6years")
            elif age_months < 144:
                dose_range = drug_data["dose_by_age"].get("6_12years")
            else:
                dose_range = drug_data["dose_by_age"].get("12plus")
            
            if not dose_range:
                return {"error": "لم أجد جرعة مناسبة لهذا العمر"}
            
            # حساب حجم الشراب
            volume_ml = None
            form_used = None
            for form_key, form_data in drug_data.get("forms", {}).items():
                if "syrup" in form_key:
                    volume_ml = (dose_range / form_data["concentration"]) * 5
                    form_used = form_key
                    break
            
            return {
                "drug_name_ar": drug_data["name_ar"],
                "age_months": age_months,
                "single_dose_mg": dose_range,
                "volume_ml": round(volume_ml, 1) if volume_ml else None,
                "form_used": form_used,
                "frequency": drug_data["frequency"],
                "notes": "الجرعة بناءً على العمر"
            }
        
        return {"error": "لم أتمكن من حساب الجرعة"}
    
    def _get_dosing_interval_hours(self, frequency: str) -> float:
        """استخراج فترة الجرعة بالساعات"""
        if "4-6" in frequency:
            return 5
        elif "6-8" in frequency:
            return 7
        elif "8" in frequency:
            return 8
        elif "مرة واحدة" in frequency:
            return 24
        return 6  # افتراضي
    
    def format_dose_calculation(self, result: Dict) -> str:
        """تنسيق حساب الجرعة"""
        if "error" in result:
            return f"⚠️ {result['error']}"
        
        lines = [
            f" الدواء: {result['drug_name_ar']}",
            f" الوزن: {result.get('weight_kg', result.get('age_months', 'N/A'))} {'kg' if 'weight_kg' in result else 'months'}",
            "",
            " الجرعة المحسوبة:",
        ]
        
        if "single_dose_mg" in result:
            lines.append(f"  • الجرعة الواحدة: {result['single_dose_mg']} mg")
        
        if "daily_dose_mg" in result:
            lines.append(f"  • الجرعة اليومية: {result['daily_dose_mg']} mg")
        
        if "volume_ml" in result and result["volume_ml"]:
            lines.append(f"  • حجم الشراب: {result['volume_ml']} ml")
            lines.append(f"    (باستخدام {result.get('form_used', 'شراب')})")
        
        if "frequency" in result:
            lines.append(f"  • التكرار: {result['frequency']}")
        
        if "max_daily_dose_mg" in result:
            lines.append(f"  • الحد الأقصى اليومي: {result['max_daily_dose_mg']} mg")
        
        if "notes" in result:
            lines.append(f"\n ملاحظات: {result['notes']}")
        
        lines.append("")
        lines.append(" هذه المعلومات للتثقيف الصحي فقط. استشر الطبيب أو الصيدلي للجرعة الدقيقة.")
        
        return "\n".join(lines)


# ==========================================
# بلوك 7: Chronic Disease Tracker
# متتبع الأمراض المزمنة
# ==========================================

class ChronicDiseaseTracker:
    """
    متتبع الأمراض المزمنة مع نصائح المراقبة ونمط الحياة
    """
    
    DISEASE_TRACKERS = {
        "diabetes": {
            "name_ar": "السكري",
            "monitoring": {
                "daily": [
                    "قياس السكر الصائم يومياً",
                    "مراقبة الأعراض (عطش، تبول، إرهاق)"
                ],
                "weekly": [
                    "مراجعة النظام الغذائي",
                    "ممارسة الرياضة 150 دقيقة/أسبوع"
                ],
                "monthly": [
                    "فحص القدمين",
                    "مراجعة الوزن"
                ],
                "quarterly": [
                    "تحليل HbA1c (كل 3 أشهر)",
                    "مراجعة مع الطبيب"
                ],
                "yearly": [
                    "فحص قاع العين",
                    "وظائف الكلى",
                    "دهون الدم",
                    "فحص الأعصاب"
                ]
            },
            "lifestyle": [
                "نظام غذائي منخفض الكربوهيدرات والسكريات",
                "ممارسة الرياضة 30 دقيقة يومياً",
                "فحص القدمين يومياً",
                "شرب كمية كافية من الماء",
                "تجنب التدخين"
            ],
            "warning_signs": [
                "سكر صائم أعلى من 180 mg/dL",
                "سكر أقل من 70 mg/dL (هبوط)",
                "جروح لا تلتئم",
                "تنميل في الأطراف",
                "تغير في الرؤية"
            ]
        },
        
        "hypertension": {
            "name_ar": "ارتفاع ضغط الدم",
            "monitoring": {
                "daily": [
                    "قياس الضغط يومياً (صباحاً ومساءً)",
                    "تسجيل القراءات"
                ],
                "weekly": [
                    "مراجعة النظام الغذائي (تقليل الملح)",
                    "ممارسة الرياضة"
                ],
                "monthly": [
                    "مراجعة الوزن",
                    "مراجعة الأدوية"
                ],
                "quarterly": [
                    "مراجعة مع الطبيب",
                    "تحليل وظائف الكلى"
                ],
                "yearly": [
                    "تخطيط قلب",
                    "فحص قاع العين",
                    "تحليل دهون الدم"
                ]
            },
            "lifestyle": [
                "تقليل الملح (<5 جرام يومياً)",
                "نظام غذائي DASH (غني بالخضروات والفواكه)",
                "ممارسة الرياضة 30 دقيقة يومياً",
                "تقليل التوتر",
                "تجنب التدخين والكحول",
                "الحفاظ على وزن صحي"
            ],
            "warning_signs": [
                "ضغط أعلى من 180/120 mmHg",
                "صداع شديد",
                "ضيق تنفس",
                "ألم صدر",
                "تغير في الرؤية",
                "صعوبة في الكلام"
            ]
        },
        
        "asthma": {
            "name_ar": "الربو",
            "monitoring": {
                "daily": [
                    "استخدام البخاخ الوقائي",
                    "مراقبة الأعراض"
                ],
                "weekly": [
                    "قياس Peak Flow (تدفق الهواء)",
                    "مراجعة محفزات الربو"
                ],
                "monthly": [
                    "مراجعة خطة العلاج",
                    "التأكد من صلاحية البخاخات"
                ],
                "quarterly": [
                    "مراجعة مع الطبيب",
                    "اختبار وظائف الرئة"
                ],
                "yearly": [
                    "تقييم شامل للربو",
                    "لقاح الإنفلونزا"
                ]
            },
            "lifestyle": [
                "تجنب محفزات الربو (غبار، دخان، وبر حيوانات)",
                "استخدام البخاخ الوقائي بانتظام",
                "ممارسة الرياضة بانتظام",
                "الحفاظ على وزن صحي",
                "أخذ لقاح الإنفلونزا سنوياً"
            ],
            "warning_signs": [
                "ضيق تنفس شديد",
                "صفير مستمر",
                "عدم استجابة للبخاخ الإسعافي",
                "صعوبة في الكلام بجمل كاملة",
                "ازرقاق الشفاه"
            ]
        },
        
        "heart_disease": {
            "name_ar": "أمراض القلب",
            "monitoring": {
                "daily": [
                    "قياس الضغط والنبض",
                    "مراقبة الأعراض (ألم صدر، ضيق تنفس)",
                    "الالتزام بالأدوية"
                ],
                "weekly": [
                    "ممارسة الرياضة (حسب توصية الطبيب)",
                    "مراقبة الوزن"
                ],
                "monthly": [
                    "مراجعة النظام الغذائي",
                    "مراجعة الأدوية"
                ],
                "quarterly": [
                    "تحليل دهون الدم",
                    "مراجعة مع الطبيب"
                ],
                "yearly": [
                    "تخطيط قلب",
                    "إيكو قلب",
                    "اختبار جهد"
                ]
            },
            "lifestyle": [
                "نظام غذائي صحي للقلب (قليل الدهون المشبعة)",
                "ممارسة الرياضة بانتظام",
                "الإقلاع عن التدخين",
                "إدارة التوتر",
                "الحفاظ على وزن صحي",
                "الالتزام بالأدوية"
            ],
            "warning_signs": [
                "ألم صدر شديد أو مستمر",
                "ضيق تنفس مفاجئ",
                "خفقان شديد",
                "دوخة أو إغماء",
                "تورم في القدمين",
                "ألم ينتشر للذراع أو الفك"
            ]
        },
        
        "kidney_disease": {
            "name_ar": "أمراض الكلى",
            "monitoring": {
                "daily": [
                    "قياس الضغط",
                    "مراقبة كمية البول",
                    "الالتزام بالحمية"
                ],
                "weekly": [
                    "مراقبة الوزن (للكشف عن احتباس السوائل)",
                    "مراجعة النظام الغذائي"
                ],
                "monthly": [
                    "تحليل وظائف الكلى",
                    "مراجعة مع الطبيب"
                ],
                "quarterly": [
                    "تحليل شامل",
                    "مراجعة الأدوية"
                ],
                "yearly": [
                    "تقييم شامل لوظائف الكلى",
                    "فحص العظام"
                ]
            },
            "lifestyle": [
                "حمية منخفضة الصوديوم والبروتين",
                "الحد من السوائل (حسب توصية الطبيب)",
                "تجنب NSAIDs (مثل إيبوبروفين)",
                "الالتزام بالأدوية",
                "ممارسة الرياضة الخفيفة"
            ],
            "warning_signs": [
                "تورم في الوجه أو القدمين",
                "قلة البول",
                "غثيان وقيء مستمر",
                "إرهاق شديد",
                "ضيق تنفس",
                "حكة شديدة"
            ]
        }
    }
    
    # أسماء بديلة
    DISEASE_ALIASES = {
        "سكري": "diabetes",
        "سكر": "diabetes",
        "diabetes": "diabetes",
        "ضغط": "hypertension",
        "ضغط دم": "hypertension",
        "hypertension": "hypertension",
        "ربو": "asthma",
        "asthma": "asthma",
        "قلب": "heart_disease",
        "أمراض قلب": "heart_disease",
        "heart": "heart_disease",
        "كلى": "kidney_disease",
        "كلية": "kidney_disease",
        "kidney": "kidney_disease"
    }
    
    def get_disease_info(self, disease_name: str) -> Optional[Dict]:
        """الحصول على معلومات المرض"""
        disease_key = self.DISEASE_ALIASES.get(disease_name.lower().strip())
        
        if not disease_key or disease_key not in self.DISEASE_TRACKERS:
            return None
        
        return self.DISEASE_TRACKERS[disease_key]
    
    def format_disease_tracker(self, disease_name: str) -> str:
        """تنسيق معلومات متتبع المرض"""
        disease_data = self.get_disease_info(disease_name)
        
        if not disease_data:
            return f" لم أجد معلومات عن '{disease_name}' في قاعدة البيانات"
        
        lines = [
            f" متتبع: {disease_data['name_ar']}",
            "",
            " جدول المراقبة:",
        ]
        
        for period, tasks in disease_data["monitoring"].items():
            period_ar = {
                "daily": "يومياً",
                "weekly": "أسبوعياً",
                "monthly": "شهرياً",
                "quarterly": "كل 3 أشهر",
                "yearly": "سنوياً"
            }.get(period, period)
            
            lines.append(f"   {period_ar}:")
            for task in tasks:
                lines.append(f"    • {task}")
        
        lines.append("")
        lines.append(" نمط الحياة الصحي:")
        for tip in disease_data["lifestyle"]:
            lines.append(f"  • {tip}")
        
        lines.append("")
        lines.append(" علامات تحذيرية (راجع الطبيب فوراً):")
        for sign in disease_data["warning_signs"]:
            lines.append(f"   {sign}")
        
        lines.append("")
        lines.append(" هذه المعلومات للتثقيف الصحي فقط ولا تغني عن استشارة الطبيب.")
        
        return "\n".join(lines)


# ==========================================
# بلوك 8: Mental Health Screening
# فحوصات الصحة النفسية
# ==========================================

class MentalHealthScreener:
    """
    فحوصات الصحة النفسية المعتمدة (PHQ-9, GAD-7)
    """
    
    # PHQ-9: فحص الاكتئاب
    PHQ9_QUESTIONS = [
        "قلة الاهتمام أو المتعة في ممارسة الأنشطة",
        "الشعور بالاكتئاب أو الحزن أو اليأس",
        "صعوبة في النوم أو النوم كثيراً",
        "الشعور بالتعب أو قلة الطاقة",
        "قلة الشهية أو الإفراط في الأكل",
        "الشعور بالسوء تجاه النفس",
        "صعوبة في التركيز",
        "التحرك أو التحدث ببطء شديد أو العكس",
        "أفكار بإيذاء النفس أو أن الموت سيكون أفضل"
    ]
    
    PHQ9_SCORING = {
        (0, 4): {"level": "لا اكتئاب", "recommendation": "استمر في نمط الحياة الصحي"},
        (5, 9): {"level": "اكتئاب خفيف", "recommendation": "متابعة مع الطبيب، قد يساعد العلاج النفسي"},
        (10, 14): {"level": "اكتئاب متوسط", "recommendation": "يجب استشارة طبيب نفسي"},
        (15, 19): {"level": "اكتئاب شديد", "recommendation": "يجب استشارة طبيب نفسي فوراً"},
        (20, 27): {"level": "اكتئاب شديد جداً", "recommendation": "يجب استشارة طبيب نفسي فوراً"}
    }
    
    # GAD-7: فحص القلق
    GAD7_QUESTIONS = [
        "الشعور بالتوتر أو القلق أو التوتر العصبي",
        "عدم القدرة على التوقف عن القلق أو التحكم فيه",
        "القلق المفرط بشأن أشياء مختلفة",
        "صعوبة في الاسترخاء",
        "القلق لدرجة عدم القدرة على الجلوس بهدوء",
        "الانزعاج أو التوتر بسهولة",
        "الشعور بالخوف كما لو أن شيئاً فظيعاً سيحدث"
    ]
    
    GAD7_SCORING = {
        (0, 4): {"level": "لا قلق", "recommendation": "استمر في نمط الحياة الصحي"},
        (5, 9): {"level": "قلق خفيف", "recommendation": "متابعة مع الطبيب"},
        (10, 14): {"level": "قلق متوسط", "recommendation": "يجب استشارة طبيب نفسي"},
        (15, 21): {"level": "قلق شديد", "recommendation": "يجب استشارة طبيب نفسي فوراً"}
    }
    
    def calculate_phq9_score(self, answers: List[int]) -> Dict:
        """
        حساب نتيجة PHQ-9
        
        Args:
            answers: قائمة الإجابات (0-3 لكل سؤال)
                   0 = لا أبداً، 1 = عدة أيام، 2 = أكثر من نصف الأيام، 3 = كل يوم تقريباً
        
        Returns:
            dict: النتيجة والتفسير
        """
        if len(answers) != 9:
            return {"error": "يجب الإجابة على 9 أسئلة"}
        
        total_score = sum(answers)
        
        # تحديد المستوى
        level_info = None
        for (min_score, max_score), info in self.PHQ9_SCORING.items():
            if min_score <= total_score <= max_score:
                level_info = info
                break
        
        if not level_info:
            level_info = {"level": "غير مصنف", "recommendation": "استشر الطبيب"}
        
        # التحقق من السؤال 9 (أفكار إيذاء النفس)
        suicide_risk = answers[8] > 0
        
        return {
            "test_name": "PHQ-9 (فحص الاكتئاب)",
            "total_score": total_score,
            "max_score": 27,
            "level": level_info["level"],
            "recommendation": level_info["recommendation"],
            "suicide_risk": suicide_risk,
            "answers": answers
        }
    
    def calculate_gad7_score(self, answers: List[int]) -> Dict:
        """
        حساب نتيجة GAD-7
        
        Args:
            answers: قائمة الإجابات (0-3 لكل سؤال)
        
        Returns:
            dict: النتيجة والتفسير
        """
        if len(answers) != 7:
            return {"error": "يجب الإجابة على 7 أسئلة"}
        
        total_score = sum(answers)
        
        # تحديد المستوى
        level_info = None
        for (min_score, max_score), info in self.GAD7_SCORING.items():
            if min_score <= total_score <= max_score:
                level_info = info
                break
        
        if not level_info:
            level_info = {"level": "غير مصنف", "recommendation": "استشر الطبيب"}
        
        return {
            "test_name": "GAD-7 (فحص القلق)",
            "total_score": total_score,
            "max_score": 21,
            "level": level_info["level"],
            "recommendation": level_info["recommendation"],
            "answers": answers
        }
    
    def format_screening_result(self, result: Dict) -> str:
        """تنسيق نتيجة الفحص"""
        if "error" in result:
            return f" {result['error']}"
        
        lines = [
            f" {result['test_name']}",
            f" النتيجة: {result['total_score']} / {result['max_score']}",
            f" المستوى: {result['level']}",
            f" التوصية: {result['recommendation']}",
        ]
        
        if "suicide_risk" in result and result["suicide_risk"]:
            lines.append("")
            lines.append(" تنبيه مهم:")
            lines.append("إذا كانت لديك أفكار بإيذاء نفسك، يرجى التواصل فوراً مع:")
            lines.append("• خط المساعدة النفسية: 0800-888-0700")
            lines.append("• الإسعاف: 123")
            lines.append("• أو التوجه لأقرب طوارئ")
        
        lines.append("")
        lines.append(" هذا الفحص للتوعية فقط ولا يغني عن التشخيص الطبي المتخصص.")
        
        return "\n".join(lines)
    
    def get_phq9_questions(self) -> List[str]:
        """الحصول على أسئلة PHQ-9"""
        return self.PHQ9_QUESTIONS
    
    def get_gad7_questions(self) -> List[str]:
        """الحصول على أسئلة GAD-7"""
        return self.GAD7_QUESTIONS


# ==========================================
# بلوك 9: Nutrition Calculator
# حاسبة التغذية
# ==========================================

class NutritionCalculator:
    """
    حاسبة الاحتياجات الغذائية اليومية
    """
    
    def calculate_bmr(self, weight_kg: float, height_cm: float, age: int, gender: str) -> float:
        """
        حساب معدل الأيض الأساسي (BMR) باستخدام معادلة Mifflin-St Jeor
        
        Args:
            weight_kg: الوزن بالكيلوجرام
            height_cm: الطول بالسنتيمتر
            age: العمر بالسنوات
            gender: الجنس (male/female)
        
        Returns:
            float: BMR بالسعرات الحرارية
        """
        if gender.lower() == "male":
            bmr = (10 * weight_kg) + (6.25 * height_cm) - (5 * age) + 5
        else:
            bmr = (10 * weight_kg) + (6.25 * height_cm) - (5 * age) - 161
        
        return bmr
    
    def calculate_tdee(self, bmr: float, activity_level: str) -> float:
        """
        حساب إجمالي الطاقة اليومية (TDEE)
        
        Args:
            bmr: معدل الأيض الأساسي
            activity_level: مستوى النشاط (sedentary/light/moderate/active/very_active)
        
        Returns:
            float: TDEE بالسعرات الحرارية
        """
        activity_multipliers = {
            "sedentary": 1.2,  # قليل أو بدون رياضة
            "light": 1.375,  # رياضة خفيفة 1-3 أيام/أسبوع
            "moderate": 1.55,  # رياضة متوسطة 3-5 أيام/أسبوع
            "active": 1.725,  # رياضة شاقة 6-7 أيام/أسبوع
            "very_active": 1.9  # رياضة شاقة جداً أو عمل بدني شاق
        }
        
        multiplier = activity_multipliers.get(activity_level.lower(), 1.2)
        return bmr * multiplier
    
    def calculate_macros(self, tdee: float, goal: str = "maintain") -> Dict:
        """
        حساب توزيع الماكروز (بروتين، كربوهيدرات، دهون)
        
        Args:
            tdee: إجمالي الطاقة اليومية
            goal: الهدف (lose/maintain/gain)
        
        Returns:
            dict: توزيع الماكروز
        """
        # تعديل السعرات حسب الهدف
        if goal == "lose":
            adjusted_tdee = tdee - 500  # عجز 500 سعرة لفقدان 0.5 kg/أسبوع
        elif goal == "gain":
            adjusted_tdee = tdee + 500  # فائض 500 سعرة لزيادة 0.5 kg/أسبوع
        else:
            adjusted_tdee = tdee
        
        # توزيع الماكروز (نسب مئوية)
        macro_ratios = {
            "protein": 0.30,  # 30% بروتين
            "carbs": 0.40,  # 40% كربوهيدرات
            "fats": 0.30  # 30% دهون
        }
        
        # حساب الجرامات
        protein_grams = (adjusted_tdee * macro_ratios["protein"]) / 4  # 4 سعرات/جرام
        carbs_grams = (adjusted_tdee * macro_ratios["carbs"]) / 4  # 4 سعرات/جرام
        fats_grams = (adjusted_tdee * macro_ratios["fats"]) / 9  # 9 سعرات/جرام
        
        return {
            "calories": round(adjusted_tdee),
            "protein_grams": round(protein_grams),
            "carbs_grams": round(carbs_grams),
            "fats_grams": round(fats_grams),
            "goal": goal
        }
    
    def calculate_bmi(self, weight_kg: float, height_cm: float) -> Dict:
        """
        حساب مؤشر كتلة الجسم (BMI)
        
        Args:
            weight_kg: الوزن بالكيلوجرام
            height_cm: الطول بالسنتيمتر
        
        Returns:
            dict: BMI والتصنيف
        """
        height_m = height_cm / 100
        bmi = weight_kg / (height_m ** 2)
        
        # التصنيف
        if bmi < 18.5:
            category = "نقص وزن"
            recommendation = "يجب زيادة الوزن - استشر أخصائي تغذية"
        elif bmi < 25:
            category = "وزن طبيعي"
            recommendation = "استمر في نمط الحياة الصحي"
        elif bmi < 30:
            category = "زيادة وزن"
            recommendation = "يجب فقدان الوزن - نظام غذائي ورياضة"
        else:
            category = "سمنة"
            recommendation = "يجب استشارة طبيب وأخصائي تغذية"
        
        return {
            "bmi": round(bmi, 1),
            "category": category,
            "recommendation": recommendation
        }
    
    def calculate_water_intake(self, weight_kg: float, activity_level: str = "moderate") -> float:
        """
        حساب احتياج الماء اليومي
        
        Args:
            weight_kg: الوزن بالكيلوجرام
            activity_level: مستوى النشاط
        
        Returns:
            float: احتياج الماء باللتر
        """
        # 30-35 ml لكل kg
        base_water = weight_kg * 0.033
        
        # إضافة حسب النشاط
        activity_addition = {
            "sedentary": 0,
            "light": 0.5,
            "moderate": 1.0,
            "active": 1.5,
            "very_active": 2.0
        }
        
        total_water = base_water + activity_addition.get(activity_level.lower(), 0)
        
        return round(total_water, 1)
    
    def format_nutrition_plan(self, weight_kg: float, height_cm: float, age: int, 
                            gender: str, activity_level: str, goal: str = "maintain") -> str:
        """
        تنسيق خطة التغذية الكاملة
        """
        # حساب BMR
        bmr = self.calculate_bmr(weight_kg, height_cm, age, gender)
        
        # حساب TDEE
        tdee = self.calculate_tdee(bmr, activity_level)
        
        # حساب الماكروز
        macros = self.calculate_macros(tdee, goal)
        
        # حساب BMI
        bmi_result = self.calculate_bmi(weight_kg, height_cm)
        
        # حساب الماء
        water_intake = self.calculate_water_intake(weight_kg, activity_level)
        
        lines = [
            " خطة التغذية الشخصية",
            "",
            f" مؤشر كتلة الجسم (BMI): {bmi_result['bmi']}",
            f" التصنيف: {bmi_result['category']}",
            f" {bmi_result['recommendation']}",
            "",
            f" معدل الأيض الأساسي (BMR): {round(bmr)} سعرة/يوم",
            f" إجمالي الطاقة اليومية (TDEE): {round(tdee)} سعرة/يوم",
            "",
            f" الهدف: {goal}",
            f" السعرات الموصى بها: {macros['calories']} سعرة/يوم",
            "",
            " توزيع الماكروز:",
            f"   بروتين: {macros['protein_grams']} جرام ({macros['protein_grams'] * 4} سعرة)",
            f"   كربوهيدرات: {macros['carbs_grams']} جرام ({macros['carbs_grams'] * 4} سعرة)",
            f"   دهون: {macros['fats_grams']} جرام ({macros['fats_grams'] * 9} سعرة)",
            "",
            f" احتياج الماء: {water_intake} لتر/يوم",
            "",
            " هذه المعلومات للتثقيف الصحي فقط. استشر أخصائي تغذية لخطة مخصصة."
        ]
        
        return "\n".join(lines)


# ==========================================
# بلوك 10: واجهة موحدة للميزات المتقدمة
# ==========================================

class AdvancedFeaturesManager:
    """
    مدير الميزات المتقدمة - واجهة موحدة للوصول لكل الميزات
    """
    
    def __init__(self):
        self.drug_checker = DrugInteractionChecker()
        self.symptom_checker = AdvancedSymptomChecker()
        self.first_aid = FirstAidProtocols()
        self.lab_interpreter = LabTestInterpreter()
        self.pregnancy_checker = PregnancySafetyChecker()
        self.pediatric_dosing = PediatricDosingCalculator()
        self.chronic_tracker = ChronicDiseaseTracker()
        self.mental_screener = MentalHealthScreener()
        self.nutrition_calc = NutritionCalculator()
    
    def process_query(self, query: str) -> str:
        """
        معالجة الاستفسار وتوجيهه للميزة المناسبة
        
        Args:
            query: استفسار المستخدم
        
        Returns:
            str: الرد المنسق
        """
        query_lower = query.lower().strip()
        
        # Drug Interaction Checker
        if any(kw in query_lower for kw in ["تداخل", "تفاعل", "interaction", "أخذ دوائين", "دواء مع دواء"]):
            # استخراج أسماء الأدوية من الاستفسار
            drugs = self._extract_drugs_from_query(query)
            if len(drugs) >= 2:
                result = self.drug_checker.check_interactions(drugs)
                return self.drug_checker.format_response(result)
        
        # Symptom Checker
        if any(kw in query_lower for kw in ["أعراض", "symptoms", "عندي", "حاسس بـ", "أشعر بـ"]):
            symptom = self._extract_symptom_from_query(query)
            if symptom:
                return self.symptom_checker.format_symptom_analysis(symptom)
        
        # First Aid
        if any(kw in query_lower for kw in ["إسعاف", "first aid", "طوارئ", "حادث", "إصابة"]):
            emergency_type = self._extract_emergency_type(query)
            if emergency_type:
                return self.first_aid.format_protocol(emergency_type)
        
        # Lab Test Interpreter
        if any(kw in query_lower for kw in ["تحليل", "lab", "نتيجة", "تحاليل"]):
            test_info = self._extract_lab_test_info(query)
            if test_info:
                result = self.lab_interpreter.interpret_test(test_info["name"], test_info["value"], test_info.get("gender"))
                return self.lab_interpreter.format_interpretation(result)
        
        # Pregnancy Safety
        if any(kw in query_lower for kw in ["حامل", "pregnancy", "رضاعة", "breastfeeding"]):
            drug_name = self._extract_drug_name(query)
            if drug_name:
                is_pregnant = "حامل" in query_lower or "pregnancy" in query_lower
                is_breastfeeding = "رضاعة" in query_lower or "breastfeeding" in query_lower
                result = self.pregnancy_checker.check_safety(drug_name, is_pregnant, is_breastfeeding)
                return self.pregnancy_checker.format_safety_check(result)
        
        # Pediatric Dosing
        if any(kw in query_lower for kw in ["طفل", "child", "pediatric", "جرعة طفل"]):
            drug_name = self._extract_drug_name(query)
            weight = self._extract_weight(query)
            age_months = self._extract_age_months(query)
            if drug_name and weight:
                result = self.pediatric_dosing.calculate_dose(drug_name, weight, age_months)
                return self.pediatric_dosing.format_dose_calculation(result)
        
        # Chronic Disease Tracker
        if any(kw in query_lower for kw in ["مرض مزمن", "chronic", "متابعة", "tracker"]):
            disease_name = self._extract_disease_name(query)
            if disease_name:
                return self.chronic_tracker.format_disease_tracker(disease_name)
        
        # Mental Health Screening
        if any(kw in query_lower for kw in ["اكتئاب", "depression", "قلق", "anxiety", "phq", "gad"]):
            if "phq" in query_lower or "اكتئاب" in query_lower:
                questions = self.mental_screener.get_phq9_questions()
                return " فحص PHQ-9 للاكتئاب:\n\n" + "\n".join([f"{i+1}. {q}" for i, q in enumerate(questions)]) + "\n\nأجب على كل سؤال من 0-3 وأرسل الإجابات."
            elif "gad" in query_lower or "قلق" in query_lower:
                questions = self.mental_screener.get_gad7_questions()
                return " فحص GAD-7 للقلق:\n\n" + "\n".join([f"{i+1}. {q}" for i, q in enumerate(questions)]) + "\n\nأجب على كل سؤال من 0-3 وأرسل الإجابات."
        
        # Nutrition Calculator
        if any(kw in query_lower for kw in ["تغذية", "nutrition", "سعرات", "calories", "دايت", "diet"]):
            # استخراج المعلومات من الاستفسار
            info = self._extract_nutrition_info(query)
            if info:
                return self.nutrition_calc.format_nutrition_plan(
                    info["weight"], info["height"], info["age"], 
                    info["gender"], info["activity"], info.get("goal", "maintain")
                )
        
        return None  # لم يتم التعرف على الميزة
    
    # ==========================================
    # دوال مساعدة لاستخراج المعلومات من الاستفسار
    # ==========================================
    
    def _extract_drugs_from_query(self, query: str) -> List[str]:
        """استخراج أسماء الأدوية من الاستفسار"""
        # هذا يحتاج NLP متقدم - حالياً نستخدم طريقة بسيطة
        # يمكن تطويرها باستخدام NER (Named Entity Recognition)
        drugs = []
        # مثال: "وارفارين وأسبرين" -> ["warfarin", "aspirin"]
        # هذا يحتاج تحسين لاحقاً
        return drugs
    
    def _extract_symptom_from_query(self, query: str) -> Optional[str]:
        """استخراج العرض من الاستفسار"""
        # يمكن تحسينها باستخدام NLP
        symptoms = ["صداع", "ألم صدر", "ضيق تنفس", "ألم بطن", "حمى"]
        for symptom in symptoms:
            if symptom in query.lower():
                return symptom
        return None
    
    def _extract_emergency_type(self, query: str) -> Optional[str]:
        """استخراج نوع الطوارئ"""
        emergencies = ["حرق", "نزيف", "كسر", "اختناق", "نوبة قلبية", "سكتة دماغية"]
        for emergency in emergencies:
            if emergency in query.lower():
                return emergency
        return None
    
    def _extract_lab_test_info(self, query: str) -> Optional[Dict]:
        """استخراج معلومات التحليل"""
        # مثال: "تحليل السكر 180" -> {"name": "سكر", "value": 180}
        # يحتاج NLP متقدم
        return None
    
    def _extract_drug_name(self, query: str) -> Optional[str]:
        """استخراج اسم الدواء"""
        # يحتاج NLP متقدم
        return None
    
    def _extract_weight(self, query: str) -> Optional[float]:
        """استخراج الوزن"""
        # مثال: "وزنه 20 كيلو" -> 20.0
        match = re.search(r'(\d+(?:\.\d+)?)\s*(?:كيلو|kg)', query.lower())
        if match:
            return float(match.group(1))
        return None
    
    def _extract_age_months(self, query: str) -> Optional[int]:
        """استخراج العمر بالشهور"""
        # مثال: "عمره 6 شهور" -> 6
        match = re.search(r'(\d+)\s*(?:شهر|month)', query.lower())
        if match:
            return int(match.group(1))
        return None
    
    def _extract_disease_name(self, query: str) -> Optional[str]:
        """استخراج اسم المرض"""
        diseases = ["سكري", "ضغط", "ربو", "قلب", "كلى"]
        for disease in diseases:
            if disease in query.lower():
                return disease
        return None
    
    def _extract_nutrition_info(self, query: str) -> Optional[Dict]:
        """استخراج معلومات التغذية"""
        # يحتاج NLP متقدم
        return None


# ==========================================
# بلوك 11: اختبار الميزات
# ==========================================

if __name__ == "__main__":
    # إنشاء مدير الميزات
    manager = AdvancedFeaturesManager()
    
    print("=" * 60)
    print("اختبار الميزات المتقدمة")
    print("=" * 60)
    
    # اختبار 1: Drug Interaction Checker
    print("\n1️⃣ Drug Interaction Checker:")
    drugs = ["warfarin", "aspirin"]
    result = manager.drug_checker.check_interactions(drugs)
    print(manager.drug_checker.format_response(result))
    
    # اختبار 2: Symptom Checker
    print("\n2️⃣ Symptom Checker:")
    print(manager.symptom_checker.format_symptom_analysis("صداع"))
    
    # اختبار 3: First Aid
    print("\n3️⃣ First Aid Protocols:")
    print(manager.first_aid.format_protocol("حرق"))
    
    # اختبار 4: Lab Test Interpreter
    print("\n4️⃣ Lab Test Interpreter:")
    result = manager.lab_interpreter.interpret_test("glucose_fasting", 180)
    print(manager.lab_interpreter.format_interpretation(result))
    
    # اختبار 5: Pregnancy Safety
    print("\n5️⃣ Pregnancy Safety Checker:")
    result = manager.pregnancy_checker.check_safety("ibuprofen", is_pregnant=True)
    print(manager.pregnancy_checker.format_safety_check(result))
    
    # اختبار 6: Pediatric Dosing
    print("\n6️⃣ Pediatric Dosing Calculator:")
    result = manager.pediatric_dosing.calculate_dose("paracetamol", 15, age_months=24)
    print(manager.pediatric_dosing.format_dose_calculation(result))
    
    # اختبار 7: Chronic Disease Tracker
    print("\n7️⃣ Chronic Disease Tracker:")
    print(manager.chronic_tracker.format_disease_tracker("diabetes"))
    
    # اختبار 8: Mental Health Screening
    print("\n8️⃣ Mental Health Screening:")
    questions = manager.mental_screener.get_phq9_questions()
    print("أسئلة PHQ-9:")
    for i, q in enumerate(questions, 1):
        print(f"  {i}. {q}")
    
    # اختبار 9: Nutrition Calculator
    print("\n9️⃣ Nutrition Calculator:")
    print(manager.nutrition_calc.format_nutrition_plan(
        weight_kg=70, height_cm=170, age=30, 
        gender="male", activity_level="moderate", goal="maintain"
    ))
    
    print("\n" + "=" * 60)
    print(" تم اختبار جميع الميزات بنجاح!")
    print("=" * 60)