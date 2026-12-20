"""Batch21: fixed, source-linked reminder rules, NOT a food safety assessment.

Do not infer preparation state or a specific product's expiry from a food name.
Only the nine exact W1 names and their specified storage methods are supported.
"""
from dataclasses import dataclass
from datetime import date, timedelta
from types import MappingProxyType
import unicodedata

VERSION = "w1-reminder-2026-12-20-v1"
WARNING = ("僅為家庭備忘提醒日，不是有效期限或食用安全保證。產品標示及較早的使用期限優先。"
           "須確認食材狀況、保存條件與冷鏈；不確定時勿依估算判定可食用。")
COLD = "冷藏須持續維持 4°C 以下，並符合產品標示及衛生保存條件。"
NCSU = "https://foodsafety.ces.ncsu.edu/wp-content/uploads/2020/04/Storing-and-Freezing-Produce_April2020.pdf"
USDA = "https://www.foodsafety.gov/food-safety-charts/cold-food-storage-charts"
UCONN = "https://foodsafety.uconn.edu/storing-fresh-garden-produce/"
PURDUE = "https://extension.purdue.edu/foodlink/food.php?food=bok+choy"
TOFU = "https://extension.oregonstate.edu/ask-extension/featured/does-tofu-expire"
PORK = "https://www.fda.gov.tw/tc/includes/GetFile.ashx?id=f639083075615333779&type=1#page=59"

@dataclass(frozen=True)
class Rule:
    storage: str
    days: int
    source: str
    url: str
    condition: str
    anchor: str = "purchase_date"

W1_STORAGE_RULES = MappingProxyType({
    "高麗菜": Rule("refrigerated", 7, "NC State Extension（整顆高麗菜品質保存）", NCSU, "完整、未切、未烹調的高麗菜。"),
    "菠菜": Rule("refrigerated", 2, "UConn Extension（葉菜保存）", UCONN, "未切、未烹調的菠菜。"),
    "小白菜": Rule("refrigerated", 2, "Purdue Extension（bok choy 保存）", PURDUE, "未切、未烹調的小白菜。"),
    "紅蘿蔔": Rule("refrigerated", 14, "NC State Extension（紅蘿蔔品質保存）", NCSU, "完整、未切、未烹調的紅蘿蔔。"),
    "牛番茄": Rule("room_temperature", 2, "NC State Extension（完整番茄於涼爽室溫的品質保存）", NCSU, "完整未切、成熟、涼爽通風且避免日曬；高溫環境不適用。"),
    "雞蛋": Rule("refrigerated", 14, "FoodSafety.gov（完整帶殼生雞蛋）", USDA, "完整未破殼生雞蛋且冷鏈可信；非熟蛋、蛋液或不明保存史的蛋。"),
    "雞胸肉": Rule("refrigerated", 1, "FoodSafety.gov（生禽肉切塊）", USDA, "新鮮未解凍重存的生雞胸肉；購買當天即提醒。"),
    "豬肉片": Rule("refrigerated", 1, "TFDA（一般豬肉冷藏條件；薄切採更早提醒）", PORK, "新鮮生豬肉薄片、非加工或解凍重存；購買當天即提醒，非來源保證的薄片保存期限。"),
    "板豆腐": Rule("refrigerated", 3, "Oregon State University Extension（開封水裝豆腐）", TOFU, "已開封水裝生板豆腐，潔淨容器與清水冷藏；散裝、保存史不明者不適用。未開封依標示。", "opened_date"),
})

def unknown(reason):
    return {"estimated_date": None, "basis": reason, "warning": WARNING}

def estimate_expiry(name: str, storage: str, purchase_date: date,
                    opened_date: date | None, *, today: date) -> dict:
    # No fuzzy/substring matching: generic names or processed foods are not identical.
    name = unicodedata.normalize("NFC", name.strip())
    if purchase_date > today or (opened_date is not None and
                                 (opened_date < purchase_date or opened_date > today)):
        return unknown("購買日／開封日順序不合法或晚於今天，請確認日期。")
    rule = W1_STORAGE_RULES.get(name)
    if rule is None:
        return unknown("食材未列入已核對的 W1 提醒規則，請依產品標示或人工確認。")
    if storage != rule.storage:
        return unknown("此食材的保存方式無已核對規則，請依產品標示或人工確認。")
    if rule.anchor == "opened_date" and opened_date is None:
        return unknown("板豆腐未開封或開封日期未知，請依產品標示；不可由購買日推算。")
    base = opened_date if rule.anchor == "opened_date" else purchase_date
    try:
        result = base + timedelta(days=rule.days - 1)
    except (OverflowError, ValueError):
        return unknown("日期超出可計算範圍，請人工確認。")
    basis = (f"{VERSION}｜{name}｜{rule.days} 天提醒（起算日為第 1 天："
             f"{'開封日' if rule.anchor == 'opened_date' else '購買日'} {base.isoformat()}）；"
             f"{rule.source}。適用條件：{rule.condition}"
             + (COLD if storage == "refrigerated" else ""))
    return {"estimated_date": result.isoformat(), "basis": basis, "warning": WARNING,
            "source_url": rule.url, "rule_version": VERSION, "reference_date": base.isoformat(),
            "days": rule.days}
