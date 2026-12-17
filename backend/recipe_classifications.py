"""Batch 17 固定分類詞彙，代碼為 API/DB 契約；不可由 LLM 自創代碼。"""
from typing import Literal, Annotated
from pydantic import Field

CUISINES = {'taiwanese': '台式', 'chinese': '中式', 'japanese': '日式', 'korean': '韓式', 'thai': '泰式', 'vietnamese': '越式', 'indian': '印度式', 'italian': '義式', 'french': '法式', 'american': '美式', 'mediterranean': '地中海式', 'fusion': '融合料理'}
METHODS = {'steam': '蒸', 'boil': '煮', 'stir_fry': '炒', 'deep_fry': '炸', 'pan_fry': '煎', 'bake': '烤', 'stew': '燉', 'braise': '滷', 'cold_mix': '涼拌', 'air_fry': '氣炸', 'sous_vide': '舒肥', 'blanch': '汆燙'}
CuisineCode = Literal['taiwanese', 'chinese', 'japanese', 'korean', 'thai', 'vietnamese', 'indian', 'italian', 'french', 'american', 'mediterranean', 'fusion']
MethodCode = Literal['steam', 'boil', 'stir_fry', 'deep_fry', 'pan_fry', 'bake', 'stew', 'braise', 'cold_mix', 'air_fry', 'sous_vide', 'blanch']
CuisineCodes = Annotated[list[CuisineCode], Field(max_length=12)]
MethodCodes = Annotated[list[MethodCode], Field(max_length=12)]

def unique_codes(codes):
    if len(codes) != len(set(codes)):
        raise ValueError("分類不得重複")
    # 用代碼排序：推薦回應與之後從資料庫讀出的順序一致。
    return sorted(codes)


def matches_selection(actual, selected):
    """空選擇不限；選擇非空時允許其中任意一種或多種，不允許未選的標籤。"""
    return not selected or (bool(actual) and set(actual) <= set(selected))
