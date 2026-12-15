
import pandas as pd

df = pd.read_csv("data/processed/eda_formulary_clean_matched.csv")
fuzzy_rows = df[df["match_method"].str.contains("fuzzy", na=False)]

print(f"عدد حالات Fuzzy: {len(fuzzy_rows)}\n")
for _, row in fuzzy_rows.iterrows():
    print(f"الاسم في الفورميولاري : {row['Drug']}")
    print(f"اتطابق مع             : {row['matched_active']}")
    print(f"نسبة التشابه          : {row['match_method']}")
    print("-" * 50)
    