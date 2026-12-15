import array
import base64
import hashlib
import hmac
import io
import math
import os
import random
import struct
import tempfile
import threading
import tkinter as tk
import wave
import pygame

# =====================================================================
# 【第一區：遊戲設定與資料庫】
# =====================================================================

START_LEVEL = 1
LEVEL_ONE_CUSTOMERS = 3
CUSTOMERS_PER_LEVEL = 3
ENDLESS_CUSTOMERS_PER_DAY = 5
TIMED_CUSTOMER_SECONDS = 75
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
ASSETS_DIR = os.path.join(BASE_DIR, "assets")
SFX_DIR = os.path.join(ASSETS_DIR, "sfx")
BGM_FILE = os.path.join(ASSETS_DIR, "bgm.wav")
ADMIN_PIN_SALT = b"fi-pr-admin-pin-v1:"
ADMIN_PIN_HASH_FILE = os.path.join(BASE_DIR, ".admin_pin_hash")


def _load_admin_pin_hash():
    try:
        with open(ADMIN_PIN_HASH_FILE, "r", encoding="ascii") as pin_file:
            pin_hash = bytes.fromhex(pin_file.read().strip())
    except FileNotFoundError:
        return None
    except ValueError as exc:
        raise ValueError("管理員 PIN 設定檔格式錯誤，請依 README.md 重新設定。") from exc

    if len(pin_hash) != hashlib.sha256().digest_size:
        raise ValueError("管理員 PIN 設定檔格式錯誤，請依 README.md 重新設定。")
    return pin_hash


ADMIN_PIN_HASH = _load_admin_pin_hash()

PASTA_SHAPES = ["經典直麵", "斜管麵", "寬扁麵"]
PASTA_SAUCE_INFO = {
    "番茄紅醬": {"base_score": 30, "tags": ["酸甜"], "image": "tomato_pasta"},
    "羅勒青醬": {"base_score": 30, "tags": ["草本"], "image": "basil_pasta"},
    "濃郁白醬": {"base_score": 30, "tags": ["奶製品", "濃郁"], "image": "white_pasta"},
}
PASTA_PROTEIN_TAGS = {
    "培根豬肉": ["豬肉", "鹹香"],
    "綜合海鮮": ["海鮮"],
    "香草雞肉": ["雞肉"],
}
PASTA_PROTEIN_CHOICES = ["綜合海鮮", "香草雞肉", "培根豬肉"]

MAIN_COURSE_RECIPES = {}
for _sauce_name, _sauce_info in PASTA_SAUCE_INFO.items():
    for _protein_name, _protein_tags in PASTA_PROTEIN_TAGS.items():
        _recipe_name = f"{_sauce_name}＋{_protein_name}義大利麵"
        MAIN_COURSE_RECIPES[_recipe_name] = {
            "category": "義大利麵",
            "ingredients": [_sauce_name, _protein_name],
            "ingredient_choice_groups": [
                {"label": "任選一種義大利麵", "options": PASTA_SHAPES},
            ],
            "base_score": _sauce_info["base_score"],
            "tags": list(dict.fromkeys(
                ["麵食", "義式", "熱食"] + _sauce_info["tags"] + _protein_tags
            )),
            "image": (
                "white_beacon"
                if _sauce_name == "濃郁白醬" and _protein_name == "培根豬肉"
                else _sauce_info["image"]
            ),
        }

MAIN_COURSE_RECIPES.update({
    "濃厚豚骨叉燒拉麵": {
        "category": "日式麵食",
        "ingredients": ["札幌粗捲麵", "濃厚豚骨", "炙燒叉燒豬"],
        "base_score": 35,
        "tags": ["麵食", "日式", "湯品", "熱食"],
        "image": "pork_ramen",
    },
    "香醇醬油叉燒拉麵": {
        "category": "日式麵食",
        "ingredients": ["札幌粗捲麵", "香醇醬油", "炙燒叉燒豬"],
        "base_score": 35,
        "tags": ["麵食", "日式", "湯品", "熱食"],
        "image": "soybean_ramen",
    },
    "海鮮烏龍麵": {
        "category": "日式麵食",
        "ingredients": ["烏龍麵", "日式白醬", "綜合海鮮"],
        "base_score": 35,
        "tags": ["麵食", "日式", "湯品", "熱食"],
        "image": "oolong_noodle",    
    },
    "日式醬油鮭魚壽司": {
        "category": "壽司",
        "ingredients": ["醋飯", "香醇醬油", "極上鮭魚", "哇沙米"],
        "base_score": 33,
        "tags": ["飯食", "日式", "海鮮", "冰涼"],
        "image": "salmon_sushi",
    },
    "柚香鮪魚壽司": {
        "category": "壽司",
        "ingredients": ["醋飯", "柚子胡椒", "特級鮪魚"],
        "base_score": 33,
        "tags": ["飯食", "日式", "海鮮", "冰涼"],
        "image": "tuna_sushi",
    },
    "鐵火卷": {
        "category": "壽司",
        "ingredients": ["醋飯", "柚子胡椒", "特級鮪魚"],
        "base_score": 33,
        "tags": ["飯食", "日式", "海鮮", "冰涼"],
        "image": "tekkamaki",
    },
})
MAIN_RECIPE_NAMES = list(MAIN_COURSE_RECIPES)
MAIN_RECIPE_CATEGORY_ORDER = ("義大利麵", "日式麵食", "壽司")
MAIN_RECIPE_NAMES_BY_CATEGORY = {
    category: [
        name for name, recipe in MAIN_COURSE_RECIPES.items()
        if recipe["category"] == category
    ]
    for category in MAIN_RECIPE_CATEGORY_ORDER
}
MAIN_RECIPE_NAMES_BY_CATEGORY["義大利麵"] = [
    f"{sauce}＋{protein}義大利麵"
    for sauce in PASTA_SAUCE_INFO
    for protein in PASTA_PROTEIN_CHOICES
    if f"{sauce}＋{protein}義大利麵" in MAIN_COURSE_RECIPES
]
MAIN_RECIPE_UNLOCK_CYCLE = ("義大利麵", "義大利麵", "日式麵食", "義大利麵", "壽司")
MAIN_RECIPE_UNLOCK_ORDER = []
_recipe_indices = {category: 0 for category in MAIN_RECIPE_CATEGORY_ORDER}
while any(
    _recipe_indices[category] < len(MAIN_RECIPE_NAMES_BY_CATEGORY[category])
    for category in MAIN_RECIPE_CATEGORY_ORDER
):
    for _category in MAIN_RECIPE_UNLOCK_CYCLE:
        _recipe_index = _recipe_indices[_category]
        _category_recipes = MAIN_RECIPE_NAMES_BY_CATEGORY[_category]
        if _recipe_index < len(_category_recipes):
            MAIN_RECIPE_UNLOCK_ORDER.append(_category_recipes[_recipe_index])
            _recipe_indices[_category] += 1
MAIN_STARTER_RECIPE_NAMES = MAIN_RECIPE_UNLOCK_ORDER[:1]
MAIN_PICKER_DEFAULTS = {
    "category": None,
    "step": 0,
    "sauce": None,
    "protein": None,
    "pasta_shape": None,
    "fish": None,
    "sushi_type": None,
    "noodle": None,
    "broth": None,
}
SUSHI_RECIPE_OPTIONS = {
    "極上鮭魚": {"壽司": "日式醬油鮭魚壽司"},
    "極上鮪魚": {"壽司": "柚香鮪魚壽司", "鐵火卷": "鐵火卷"},
}

DESSERT_RECIPES = {
    "法式草莓鮮奶油蛋糕": {
        "ingredients": ["海綿蛋糕", "打發鮮奶油", "新鮮草莓"],
        "tags": ["甜食", "水果", "奶製品", "常溫"],
        "base_score": 25,
        "image": "strawberry_cake",
    },
    "蜂蜜檸檬雪酪": {
        "ingredients": ["新鮮檸檬", "蜂蜜", "冰塊"],
        "tags": ["甜食", "水果", "酸甜", "冰涼"],
        "base_score": 24,
        "image": "honey_snow",
    },
    "焦糖烤布蕾": {
        "ingredients": ["雞蛋", "牛奶基底", "焦糖糖漿"],
        "tags": ["甜食", "奶製品", "常溫"],
        "base_score": 25,
        "image": "pudding",
    },
    "金典熔岩巧克力": {
        "ingredients": ["黑巧克力", "無鹽奶油", "雞蛋","金箔"],
        "tags": ["甜食", "濃郁", "奶製品", "熱食"],
        "base_score": 30,
        "image": "chocolate_cake",
    },
    "宇治抹茶冰淇淋": {
        "ingredients": ["宇治抹茶粉", "牛奶基底", "香草冰淇淋"],
        "tags": ["甜食", "茶類", "微苦", "冰涼", "奶製品"],
        "base_score": 28,
        "image": "ice_cream",
    },
    "柳橙奶酪": {
            "ingredients": ["新鮮柳橙", "牛奶基底" ],
            "tags": ["甜食", "茶類", "冰涼", "奶製品"],
            "base_score": 25,
            "image": "orange_cheese",
        },
}

DRINK_RECIPES = {
    "黑糖鮮奶茶": {
        "ingredients": ["黑糖糖漿", "紅茶葉", "牛奶基底"],
        "tags": ["茶類", "奶製品", "熱食"],
        "base_score": 20,
        "image": "milktea",
    },
    "青檸蜂蜜氣泡飲": {
        "ingredients": ["氣泡水", "新鮮檸檬", "蜂蜜"],
        "tags": ["水果", "酸甜", "冰涼"],
        "base_score": 18,
        "image": "lemon_honey",
    },
    "白桃烏龍冷泡茶": {
        "ingredients": ["烏龍茶葉", "白桃果露", "冰塊"],
        "tags": ["茶類", "水果", "冰涼"],
        "base_score": 20,
        "image": "peach_oolong_tea",
    },
    "黑糖卡布奇諾": {
        "ingredients": ["黑糖糖漿", "牛奶基底", "深培咖啡豆"],
        "tags": ["微苦", "熱食"],
        "base_score": 22,
        "image": "cappuccino",
    },
    "抹茶拿鐵": {
            "ingredients": ["深培咖啡豆", "牛奶基底", "宇治抹茶粉"],
            "tags": ["微苦", "冰涼", "奶製品", "茶類"],
            "base_score": 25,
            "image": "mocha_latte",
        },
}

MAIN_INGREDIENT_GROUPS = {
    "🍝 麵／飯": {
        "經典直麵": {"tags": ["麵食", "義式"]},
        "斜管麵": {"tags": ["麵食", "義式"]},
        "寬扁麵": {"tags": ["麵食", "義式"]},
        "札幌粗捲麵": {"tags": ["麵食", "日式"]},
        "讚岐烏龍麵": {"tags": ["麵食", "日式"]},
        "醋飯": {"tags": ["飯食", "日式", "冰涼"]},
    },
    "🫙 醬／湯": {
        "番茄紅醬": {"tags": ["義式", "酸甜"]},
        "羅勒青醬": {"tags": ["義式", "草本"]},
        "濃郁白醬": {"tags": ["義式", "奶製品", "濃郁"]},
        "濃厚豚骨": {"tags": ["日式", "湯品", "濃郁"]},
        "日式白醬": {"tags": ["日式", "奶製品", "濃郁"]},
        "柚子胡椒": {"tags": ["日式", "柑橘", "微辛"]},
        "香醇醬油": {"tags": ["日式", "鹹香"]},
    },
    "🥩 主配料": {
        "綜合海鮮": {"tags": ["海鮮"]},
        "香草雞肉": {"tags": ["雞肉"]},
        "培根豬肉": {"tags": ["豬肉", "鹹香"]},
        "炙燒叉燒豬": {"tags": ["日式", "豬肉"]},
        "極上鮭魚": {"tags": ["海鮮", "日式"]},
        "特級鮪魚": {"tags": ["海鮮", "日式"]},
        "哇沙米": {"tags": ["辛香", "提味"]},
    },
}

DESSERT_INGREDIENTS = {
    "海綿蛋糕": {"tags": ["烘焙", "甜食"]},
    "打發鮮奶油": {"tags": ["奶製品", "甜食"]},
    "新鮮草莓": {"tags": ["水果", "酸甜", "甜食"]},
    "新鮮柳橙": {"tags": ["水果", "酸甜", "甜食"]},
    "雞蛋": {"tags": ["蛋類"]},
    "牛奶基底": {"tags": ["奶製品"]},
    "燕麥奶": {"tags": ["植物奶", "燕麥", "溫潤"]},
    "新鮮檸檬": {"tags": ["水果", "酸甜"]},
    "蜂蜜": {"tags": ["甜食", "滑順"]},
    "冰塊": {"tags": ["冰涼"]},
    "焦糖糖漿": {"tags": ["甜食", "焦香"]},
    "黑巧克力": {"tags": ["甜食", "濃郁"]},
    "無鹽奶油": {"tags": ["奶製品"]},
    "宇治抹茶粉": {"tags": ["茶類", "微苦"]},
    "金箔": {"tags": ["奢華", "裝飾"]},
    "香草冰淇淋": {"tags": ["甜食", "冰涼", "奶製品"]},
}

DRINK_INGREDIENTS = {
    "黑糖糖漿": {"tags": ["甜食", "焦香"]},
    "紅茶葉": {"tags": ["茶類"]},
    "牛奶基底": {"tags": ["奶製品"]},
    "燕麥奶": {"tags": ["植物奶", "燕麥", "溫潤"]},
    "氣泡水": {"tags": ["冰涼", "清爽"]},
    "新鮮檸檬": {"tags": ["水果", "酸甜"]},
    "蜂蜜": {"tags": ["甜食", "滑順"]},
    "烏龍茶葉": {"tags": ["茶類"]},
    "白桃果露": {"tags": ["水果", "甜食"]},
    "冰塊": {"tags": ["冰涼"]},
    "深培咖啡豆": {"tags": ["咖啡", "微苦"]},
    "宇治抹茶粉": {"tags": ["茶類", "微苦"]},
}

ALL_BASE_INGREDIENTS = {}
for _grp_items in MAIN_INGREDIENT_GROUPS.values():
    ALL_BASE_INGREDIENTS.update(_grp_items)
ALL_BASE_INGREDIENTS.update(DESSERT_INGREDIENTS)
ALL_BASE_INGREDIENTS.update(DRINK_INGREDIENTS)


def format_recipe_ingredients(recipe):
    labels = list(recipe["ingredients"])
    labels.extend(group["label"] for group in recipe.get("ingredient_choice_groups", []))
    return " ＋ ".join(labels)


EXTRA_TOPPINGS = {
    "開心果碎": {"tags": ["堅果", "酥脆"], "type": "neutral", "tier": "normal"},
    "雙倍起司絲": {"tags": ["奶製品", "濃郁", "牽絲"], "type": "savory", "tier": "normal"},
    "溏心蛋": {"tags": ["蛋類", "滑嫩"], "type": "savory", "tier": "normal"},
    "濃郁巧克力醬": {"tags": ["甜食", "濃郁"], "type": "sweet", "tier": "normal"},
    "檸檬片": {"tags": ["水果", "酸甜", "清爽"], "type": "fruit", "tier": "normal"},
    "松露醬": {"tags": ["濃郁", "蔬食", "奢華"], "type": "savory", "tier": "special"},
    "炙燒明太子": {"tags": ["海鮮", "鹹香"], "type": "savory", "tier": "special"},
    "蒜酥與蔥花": {"tags": ["辛香", "蔬食", "提香"], "type": "savory", "tier": "special"},
    "辣椒": {"tags": ["辛香", "提味"], "type": "savory", "tier": "special"},
}

PLATE_PROFILES = {
    "純白極簡瓷盤": {
        "desc": "凸顯清爽與原味，適合酸甜、茶飲、冰涼與乾淨菜式",
        "favored_tags": {"清爽", "酸甜", "茶類", "冰涼", "水果"},
        "bonus": 4,
    },
    "溫潤手作木盤": {
        "desc": "散發自然木質溫度，適合熱食、常溫、麵食、飯食與蛋奶料理",
        "favored_tags": {"熱食", "常溫", "麵食", "飯食", "蛋類", "奶製品", "植物奶"},
        "bonus": 4,
    },
    "雕花復古銀盤": {
        "desc": "增添高級儀式感，適合濃郁、奢華、海鮮與甜點；但對暗黑料理更嚴格",
        "favored_tags": {"濃郁", "奢華", "海鮮", "甜食", "焦香"},
        "bonus": 5,
    },
}

SYNERGY_COMMENTS = {
    ("濃郁白醬", "雙倍起司絲"): "濃郁白醬加上雙倍起司絲，奶香與牽絲口感融合得真好！",
    ("濃厚豚骨", "溏心蛋"): "醇厚的豚骨湯底配上溏心蛋，蛋黃融進湯裡的滋味太幸福啦！",
    ("濃厚豚骨", "蒜酥與蔥花"): "炸蒜酥與蔥花的香氣直接把豚骨湯頭提升到另一個檔次，好強！",
    ("極上鮭魚", "炙燒明太子"): "鮭魚的油脂加上炙燒明太子的鹹香微辣，在嘴裡完全美味！",
    ("松露醬", "雙倍起司絲"): "與雙倍起司的雙重濃郁暴擊，起司控吃到絕對感動落淚！",
    ("番茄紅醬", "雙倍起司絲"): "酸甜開胃的番茄紅醬配上拉絲起司，經典不敗的絕妙美味！",
    ("法式草莓鮮奶油蛋糕", "開心果碎"): "草莓的酸甜遇上烘烤過的開心果碎，堅果香氣讓甜點變得好高級！",
    ("宇治抹茶冰淇淋", "開心果碎"): "微苦的宇治抹茶搭配香脆開心果，雙重綠色系的風味融合得太雅致！",
    ("古典熔岩巧克力", "香草冰淇淋球"): "熱騰騰的熔岩巧克力配上冰涼香草冰淇淋，冰火交融的口感太絕！",
    ("黑糖鮮奶茶", "蜂蜜"): "溫潤的蜂蜜中和了薑汁的辛辣，喝起來順口又暖心！",
    ("黑糖鮮奶茶", "燕麥奶"): "黑糖鮮奶茶遇上滑順燕麥奶，暖身又無負擔，喝起來超舒服！",
}

HELL_DISH_COMMENTS = [
    "「這道料理裡面加了太多不合的東西，味道根本食物大戰，簡直是視覺與味覺的雙重災難……！」",
    "「主廚，把不搭的配料混在一起到底是什麼神秘儀式？我的味蕾正在求救啊……！」",
    "「配料多到滿出來是怎，整盤根本看不出原本是什麼料理了，這根本地獄料理吧！」",
]

WEATHER_DATA = [
    {"weather": "綿綿細雨", "temp": 18, "favored_tag": "清爽", "hint": "細雨滴滴，但清爽的美食仍相當受歡迎！"},
    {"weather": "豔陽高照", "temp": 31, "favored_tag": "冰涼", "hint": "酷熱難耐，必須吃點冰涼的料理們！"},
    {"weather": "微風徐徐", "temp": 22, "favored_tag": "常溫", "hint": "氣候宜人，精緻的常溫美食最吸引人了！"},
    {"weather": "傾盆大雨", "temp": 13, "favored_tag": "熱食", "hint": "雨下得這麼大，適合吃點熱呼呼的料理！"},
]

TREND_RIDDLES = [
    {
        "riddle": "【流行謎語】穿著米色硬殼、裂開後露出翠綠果仁，最近甜點界與高級料理都在瘋狂使用它！",
        "answer": "開心果碎",
    },
    {
        "riddle": "【流行謎語】外表紅艷帶著點點雀斑，吃起來酸酸甜甜，是本週美食雜誌的封面主角！",
        "answer": "新鮮草莓",
    },
    {
        "riddle": "【流行謎語】來自地底的黑色鑽石，只要加一點點就能讓整盤料理散發奢華香氣！",
        "answer": "松露醬",
    },
    {
        "riddle": "【流行謎語】這一顆顆的小小紅球到底是什麼魚的孩子？",
        "answer": "炙燒明太子",
        
        "riddle": "【流行謎語】(噴火)",
                "answer": "辣椒",
    },
]

CUSTOMER_POOL = [
    {
        "name": "上班族 小蔡",
        "portrait_key": "ol",
        "intro": "加班到現在才吃飯...搭公車還被插隊...嗚嗚...",
        "dislikes": ["上班"],
        "dislike_msg": "「嗚……上班好累……」",
    },
    {
        "name": "貴婦 李女士",
        "portrait_key": "lee",
        "intro": "吃都吃，畢竟我可是出來玩的！",
        "dislikes": ["辛香"],
        "dislike_msg": "「吼呦，我最怕辣的東西！！！」",
    },
    {
        "name": "美食評論家 翰哥",
        "portrait_key": "commenter",
        "intro": "不知道什麼時候才能吃到讓我驚艷的料理呢？",
        "dislikes": ["奶製品"],
        "dislike_msg": "「奶製品容易掩蓋食材本味，這點我會扣分。」",
    },
    {
        "name": "甜點控 芳芳",
        "portrait_key": "sweet",
        "intro": "每天都好想吃甜點哇！！！",
        "dislikes": ["微苦", "湯品"],
        "dislike_msg": "「苦味跟濃湯系不是我的菜啦，我今天想吃清爽或香甜一點餒～」",
    },
    {
        "name": "大學生 酷姐阿文",
        "portrait_key": "student",
        "intro": "我的必修要被當光光了，哈哈。",
        "dislikes": ["甜食"],
        "dislike_msg": "「好...甜......」",
    },
    {
        "name": "挑嘴熟客 阿明",
        "portrait_key": "picky",
        "intro": "哈囉~我又來啦~來一份那個吧!",
        "dislikes": ["海鮮"],
        "dislike_msg": "「哎呀，我有點怕海鮮的味道，這道扣分囉～」",
    },
    {
        "name": "Foodie 大雄",
        "portrait_key": "foodie",
        "intro": "喵喵喵(好想睡覺...但好想吃東西...)",
        "dislikes": ["辛香"],
        "dislike_msg": "「喵喵喵!!!(辛辣的味道對我來說太刺激了!!!)」",
    },
    #{
    #    "name": "鱷魚龍 尾牙",
    #    "intro": "鱷魚鱷魚",
    #    "dislikes": ["海鮮", "酸甜"],
    #    "dislike_msg": "「鱷魚!!!」",
    #},
    #{
    #   "name": "亞洲桶什 加行",
    #    "intro": "鴨血豆腐鴨血豆腐白飯白飯白飯",
    #    "dislikes": ["海鮮", "奶酪"],
    #    "dislike_msg": "「我都有說我不愛什麼欸！好啦十塊給你啦!!!」",
    #},
    {
         "name": "？？？ ？？",
         "portrait_key": "mystery",
         "intro": "......",
         "dislikes": ["熱食", "微苦"],
         "dislike_msg": "......",
    },

]

TUTORIAL_CUSTOMERS = [
    {
        "name": "大學生 芳芳",
        "portrait_key": "sweet",
        "intro": "聽說這是家無菜單的店，我沒有任何忌口的食材！你隨意做吧～",
        "dislikes": [],
        "dislike_msg": "",
    },
    {
        "name": "挑嘴熟客 阿明",
        "portrait_key": "picky",
        "intro": "哈囉~我又來啦~來一份那個吧!",
        "dislikes": ["海鮮"],
        "dislike_msg": "「哎呀，我有點怕海鮮的味道，這道扣分囉～」",
    },
    {
        "name": "Foodie 大雄",
        "portrait_key": "foodie",
        "intro": "喵喵喵(好想睡覺...但好想吃東西...)",
        "dislikes": ["辛香"],
        "dislike_msg": "「喵喵喵!!!(辛辣的味道對我來說太刺激了!!!)」",
    },
]

CUSTOMER_DISLIKE_TAGS = [
    "冰涼",
    "海鮮",
    "奢華",
    "奶製品",
    "微苦",
    "湯品",
    "熱食",
    "辛香",
    "茶類",
    "濃郁",
    "酸甜",
    "水果",
]


# =====================================================================
# 【第二區：食譜比對（含燕麥奶替代牛奶基底）與多樣化評分引擎】
# =====================================================================


def adjust_hex_brightness(hex_color, factor):
    hex_color = hex_color.lstrip("#")
    r = max(0, min(255, int(int(hex_color[0:2], 16) * factor)))
    g = max(0, min(255, int(int(hex_color[2:4], 16) * factor)))
    b = max(0, min(255, int(int(hex_color[4:6], 16) * factor)))
    return f"#{r:02x}{g:02x}{b:02x}"


def _ingredient_satisfies_requirement(req_ing, dropped_set):
    if req_ing in dropped_set:
        return True
    # 奶製品忌口替代：若食譜需要「牛奶基底」，放「燕麥奶」即可視為完成該基礎原料
    if req_ing == "牛奶基底" and "燕麥奶" in dropped_set:
        return True
    return False


def match_recipe_from_pot(slot_type, target_recipe_name, dropped_ingredients, selected_pasta_shape=None):
    if slot_type == "主食":
        recipe = MAIN_COURSE_RECIPES[target_recipe_name]
    elif slot_type == "甜品":
        recipe = DESSERT_RECIPES[target_recipe_name]
    else:
        recipe = DRINK_RECIPES[target_recipe_name]

    needed_list = recipe["ingredients"]
    choice_groups = recipe.get("ingredient_choice_groups", [])
    dropped_set = set(dropped_ingredients)

    matched = [ing for ing in needed_list if _ingredient_satisfies_requirement(ing, dropped_set)]
    missing = [ing for ing in needed_list if not _ingredient_satisfies_requirement(ing, dropped_set)]
    selected_choices = set()
    for group in choice_groups:
        options = group["options"]
        if selected_pasta_shape is not None:
            options = [selected_pasta_shape] if selected_pasta_shape in options else []
        selected = next(
            (option for option in options if _ingredient_satisfies_requirement(option, dropped_set)),
            None,
        )
        if selected is None:
            missing.append(group["label"])
        else:
            matched.append(selected)
            selected_choices.add(selected)

    used_as_milk_sub = ("牛奶基底" in needed_list) and ("牛奶基底" not in dropped_set) and ("燕麥奶" in dropped_set)
    extra_wrong = [
        ing for ing in dropped_ingredients
        if ing not in needed_list
        and ing not in selected_choices
        and not (used_as_milk_sub and ing == "燕麥奶")
    ]

    is_base_ready = len(missing) == 0
    return {
        "is_complete": is_base_ready,
        "matched": matched,
        "missing": missing,
        "selected_choices": selected_choices,
        "extra_wrong": extra_wrong,
        "used_oat_milk_sub": used_as_milk_sub,
        "recipe": recipe,
    }


def _is_creative_ingredient_compatible(slot_type, recipe_tags, ing_name, ing_tags):
    t_set = set(ing_tags)
    r_set = set(recipe_tags)
    if slot_type == "主食":
        if t_set & {"咖啡", "烘焙", "甜食", "焦香"}:
            return False
        if "冰涼" in r_set and "熱食" in t_set:
            return False
        return True
    elif slot_type == "甜品":
        if t_set & {"海鮮", "豬肉", "牛肉", "雞肉", "辛香", "湯品"}:
            return False
        return True
    else:
        if t_set & {"海鮮", "豬肉", "牛肉", "雞肉", "湯品", "烘焙"}:
            return False
        return True


def build_dish_result(slot_type, target_recipe_name, dropped_ingredients, extra_toppings, selected_pasta_shape=None):
    check = match_recipe_from_pot(slot_type, target_recipe_name, dropped_ingredients, selected_pasta_shape)
    recipe = check["recipe"]
    creative_ings = check["extra_wrong"]

    compatible_creative = []
    clashing_creative = []
    for c_ing in creative_ings:
        c_tags = ALL_BASE_INGREDIENTS.get(c_ing, {}).get("tags", [])
        if _is_creative_ingredient_compatible(slot_type, recipe["tags"], c_ing, c_tags):
            compatible_creative.append(c_ing)
        else:
            clashing_creative.append(c_ing)

    has_sweet_in_savory = (slot_type == "主食") and any(
        EXTRA_TOPPINGS[item]["type"] in ("sweet", "fruit") for item in extra_toppings
    )
    has_savory_in_sweet = (slot_type in ("甜品", "飲料")) and any(
        EXTRA_TOPPINGS[item]["type"] == "savory" for item in extra_toppings
    )
    has_special_topping = any(EXTRA_TOPPINGS[item].get("tier") == "special" for item in extra_toppings)

    is_half_finished = (not check["is_complete"]) and (len(dropped_ingredients) > 0 or len(extra_toppings) > 0)
    is_empty = (not check["is_complete"]) and len(dropped_ingredients) == 0 and len(extra_toppings) == 0

    is_special = (
        is_empty
        or (len(clashing_creative) >= 2)
        or (len(extra_toppings) >= 3)
        or has_sweet_in_savory
        or has_savory_in_sweet
        or (has_special_topping and len(extra_toppings) >= 2)
    )

    is_creative = (not is_special) and check["is_complete"] and (len(compatible_creative) > 0 or len(clashing_creative) == 1)

    if is_empty:
        final_name = f"☠️【空盤未做】{target_recipe_name}"
    elif is_half_finished and not is_special:
        final_name = f"🥣【半成品】{target_recipe_name}"
    elif is_special:
        if not check["is_complete"]:
            final_name = f"☠️【超雷半成品】{target_recipe_name}"
        else:
            mix_txt = "、".join(extra_toppings + clashing_creative) or "亂搭食材"
            final_name = f"☠️【地獄料理】{target_recipe_name}＋{mix_txt}"
    elif is_creative:
        c_label = "、".join(compatible_creative + clashing_creative)
        top_label = f"佐{'、'.join(extra_toppings)}" if extra_toppings else ""
        final_name = f"💡【創意融合】{target_recipe_name}＋{c_label}{top_label}"
    elif extra_toppings:
        final_name = f"{target_recipe_name}佐{'、'.join(extra_toppings)}"
    else:
        final_name = target_recipe_name

    # 若使用了「燕麥奶」替換「牛奶基底」，這道菜不再帶「奶製品」忌口標籤
    has_oat_milk = "燕麥奶" in dropped_ingredients
    keywords = {target_recipe_name}
    for t in recipe["tags"]:
        if has_oat_milk and t == "奶製品":
            continue
        keywords.add(t)
    for ing in dropped_ingredients:
        keywords.add(ing)
        if ing in ALL_BASE_INGREDIENTS:
            for t in ALL_BASE_INGREDIENTS[ing]["tags"]:
                if has_oat_milk and t == "奶製品":
                    continue
                keywords.add(t)
    for ex in extra_toppings:
        keywords.add(ex)
        for t in EXTRA_TOPPINGS[ex]["tags"]:
            if has_oat_milk and t == "奶製品":
                continue
            keywords.add(t)

    temp_tag = "冰涼" if "冰涼" in recipe["tags"] else ("熱食" if "熱食" in recipe["tags"] else "常溫")
    signature = (
        f"{target_recipe_name}|{'+'.join(sorted(dropped_ingredients))}|"
        f"{'+'.join(sorted(extra_toppings))}"
    )

    return {
        "final_name": final_name,
        "base_name": target_recipe_name,
        "signature": signature,
        "base_score": recipe["base_score"],
        "is_empty": is_empty,
        "is_half_finished": is_half_finished,
        "is_special": is_special,
        "is_complete": check["is_complete"],
        "is_creative": is_creative,
        "compatible_creative": compatible_creative,
        "clashing_creative": clashing_creative,
        "extra_list": extra_toppings,
        "dropped_ingredients": dropped_ingredients,
        "used_oat_milk_sub": check["used_oat_milk_sub"],
        "keywords": keywords,
        "temp_tag": temp_tag,
        "art_key": recipe.get("image", recipe.get("category", target_recipe_name)),
    }


def evaluate_full_combo(combo_name, dishes, customer, plate_choice="純白極簡瓷盤", weather_info=None, trend_answer=None):
    total_score = 0
    feedback_lines = []
    all_keywords = set()
    plate_info = PLATE_PROFILES.get(plate_choice, {})
    favored_plate_tags = plate_info.get("favored_tags", set())
    plate_bonus_unit = plate_info.get("bonus", 3)

    for dish in dishes:
        all_keywords.update(dish["keywords"])

        if dish.get("used_oat_milk_sub") and not dish["is_special"] and not dish["is_empty"]:
            feedback_lines.append(
                f"🌾 燕麥奶替換【{dish['final_name']}】：將牛奶換成燕麥奶，巧妙避開奶製品忌口！"
            )

        if dish["is_empty"]:
            score = -12
            feedback_lines.append(
                f"💥 針對【{dish['final_name']}】（{score} 分）：\n   「這道完全沒備料就端上來，太敷衍了ㄅ！」"
            )
        elif dish["is_half_finished"] and not dish["is_special"]:
            matched_cnt = len(dish["dropped_ingredients"])
            score = max(4, min(10, 4 + matched_cnt * 2 + random.randint(0, 2)))
            feedback_lines.append(
                f"🥣 針對【{dish['final_name']}】（{score} 分）：\n   「基礎原料差一點的半成品，先給一點辛苦分鼓勵一下！」"
            )
        elif dish["is_special"]:
            score = random.randint(-20, -10)
            feedback_lines.append(
                f"💥 針對【{dish['final_name']}】（{score} 分）：\n   {random.choice(HELL_DISH_COMMENTS)}"
            )
        else:
            nuance_jitter = random.randint(-2, 4)
            score = dish["base_score"] + nuance_jitter

            if dish["is_creative"]:
                c_gain = 8 * len(dish["compatible_creative"]) - 5 * len(dish["clashing_creative"]) + random.randint(2, 6)
                score += c_gain
                if dish["compatible_creative"]:
                    feedback_lines.append(
                        f"💡 創意融合加分【{dish['final_name']}】（{score} 分）：\n   「大膽加入『{'、'.join(dish['compatible_creative'])}』，意外地跟主菜很搭，很有想法！」"
                    )
                else:
                    feedback_lines.append(
                        f"⚡ 冒險混搭【{dish['final_name']}】（{score} 分）：\n   「加了『{'、'.join(dish['clashing_creative'])}』有點衝擊，但整體還算可以啦！」"
                    )

            matched_synergies = []
            for (k1, k2), comment in SYNERGY_COMMENTS.items():
                if k1 in dish["keywords"] and k2 in dish["keywords"]:
                    syn_gain = random.randint(6, 10)
                    score += syn_gain
                    matched_synergies.append(comment)

            if matched_synergies:
                for syn_msg in matched_synergies:
                    feedback_lines.append(f"👍 食材融合【{dish['final_name']}】：\n   「{syn_msg}」")
            elif not dish["is_creative"]:
                if dish["extra_list"]:
                    ext_gain = sum(random.randint(4, 7) for _ in dish["extra_list"])
                    score += ext_gain
                    feedback_lines.append(
                        f"👌 針對【{dish['final_name']}】（{score} 分）：\n   「搭上{'、'.join(dish['extra_list'])}，讓口感更有層次！」"
                    )
                else:
                    feedback_lines.append(
                        f"🙂 針對【{dish['final_name']}】（{score} 分）：\n   「穩穩完成基礎食譜，吃得出食材原本的風味。」"
                    )

        if dish["keywords"] & favored_plate_tags and not dish["is_special"] and not dish["is_empty"]:
            p_gain = plate_bonus_unit + random.randint(0, 2)
            score += p_gain
            feedback_lines.append(
                f"🍽️ 擺盤契合（{plate_choice} +{p_gain} 分）：盤器襯托出了這道菜的氣質！"
            )

        if any(dis in dish["keywords"] for dis in customer["dislikes"]):
            score -= random.randint(20, 26)

        if weather_info and dish["temp_tag"] == weather_info["favored_tag"] and not dish["is_special"]:
            w_gain = random.randint(8, 12)
            score += w_gain
            feedback_lines.append(
                f"🌤️ 天氣加分（+{w_gain} 分）：【{dish['final_name']}】很符合今天{weather_info['weather']}（{weather_info['temp']}°C）！"
            )

        if trend_answer and trend_answer in dish["keywords"] and not dish["is_special"]:
            t_gain = random.randint(17, 23)
            score += t_gain
            feedback_lines.append(
                f"🔮 流行謎語命中（+{t_gain} 分）：融入了熱門的「{trend_answer}」，很有話題感！"
            )

        total_score += score

    if any(dis in all_keywords for dis in customer["dislikes"]):
        feedback_lines.append(f"\n⚠️ 客人忌口反應：{customer['dislike_msg']}")

    return total_score, "\n".join(feedback_lines)


# =====================================================================
# 【第三區：音效引擎 ＋ 關卡解鎖 ＋ 燕麥奶替換 ＋ 打光＋圖鑑】
# =====================================================================


class SoundEffectsManager:
    def __init__(self, root, get_volume_fn, get_muted_fn):
        self.root = root
        self.get_volume_fn = get_volume_fn
        self.get_muted_fn = get_muted_fn
        self._temp_files = {}
        self._winsound = None
        self._pygame = None
        self._pygame_mixer_ready = False
        self._pygame_mixer_attempted = False
        self._pygame_bgm_loaded = False
        self.supports_live_bgm_volume = False
        self._pygame_mixer_error = None
        self._bgm_temp_path = None
        self._bgm_playing = False
        self._bgm_generation = 0
        self._bgm_lock = threading.Lock()
        self.bgm_status = "尚未設定 BGM"
        try:
            import winsound
            self._winsound = winsound
        except Exception:
            self._winsound = None
        try:
            import pygame
            self._pygame = pygame
        except (ImportError, OSError) as exc:
            self._pygame = None
            self._pygame_mixer_error = f"pygame-ce 無法載入：{exc}"

    def _effective_gain(self):
        if self.get_muted_fn():
            return 0.0
        vol = max(0, min(100, int(self.get_volume_fn())))
        return vol / 100.0

    def _synthesize_wav_bytes(self, event_name, gain):
        sample_rate = 22050
        segments = {
            "click": [(780, 0.045, "sine")],
            "customer_enter": [(523.25, 0.09, "sine"), (659.25, 0.09, "sine"), (783.99, 0.14, "sine")],
            "drop_pot": [(440, 0.06, "triangle"), (660, 0.07, "sine")],
            "remove_pot": [(520, 0.05, "sine"), (360, 0.06, "sine")],
            "serve_success": [(587.33, 0.09, "sine"), (783.99, 0.10, "sine"), (1046.5, 0.18, "sine")],
            "hell_dish": [(240, 0.14, "sawtooth"), (180, 0.18, "sawtooth")],
            "timeout": [(330, 0.12, "square"), (261.63, 0.18, "square")],
        }.get(event_name, [(660, 0.05, "sine")])

        buf = io.BytesIO()
        with wave.open(buf, "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(sample_rate)

            frames = bytearray()
            amp_scale = 9500 * gain
            for freq, dur, wave_type in segments:
                n_samples = max(1, int(sample_rate * dur))
                for i in range(n_samples):
                    t = i / sample_rate
                    env = math.sin(math.pi * (i / n_samples))
                    phase = 2.0 * math.pi * freq * t
                    if wave_type == "sine":
                        raw = math.sin(phase)
                    elif wave_type == "triangle":
                        raw = 2.0 * abs(2.0 * ((freq * t) % 1.0) - 1.0) - 1.0
                    elif wave_type == "sawtooth":
                        raw = 2.0 * ((freq * t) % 1.0) - 1.0
                    else:
                        raw = 1.0 if math.sin(phase) >= 0 else -1.0
                    val = int(max(-32767, min(32767, raw * env * amp_scale)))
                    frames.extend(struct.pack("<h", val))

            wf.writeframes(bytes(frames))
        return buf.getvalue()

    def _get_wav_path(self, event_name, gain):
        custom_path = os.path.join(SFX_DIR, f"{event_name}.wav")
        if os.path.exists(custom_path):
            return custom_path

        bucket = round(gain, 1)
        key = (event_name, bucket)
        if key in self._temp_files and os.path.exists(self._temp_files[key]):
            return self._temp_files[key]

        wav_bytes = self._synthesize_wav_bytes(event_name, bucket)
        fd, temp_path = tempfile.mkstemp(prefix=f"sfx_{event_name}_", suffix=".wav")
        os.close(fd)
        with open(temp_path, "wb") as f:
            f.write(wav_bytes)
        self._temp_files[key] = temp_path
        return temp_path

    def play(self, event_name="click"):
        gain = self._effective_gain()
        if gain <= 0.0 or self._bgm_playing or self._winsound is None:
            return
        try:
            wav_path = self._get_wav_path(event_name, gain)
            self._winsound.PlaySound(
                wav_path,
                self._winsound.SND_FILENAME | self._winsound.SND_ASYNC | self._winsound.SND_NODEFAULT,
            )
        except Exception:
            pass

    def set_bgm(self, volume, muted=False):
        volume = max(0, min(100, int(volume)))
        if not os.path.isfile(BGM_FILE):
            self.stop_bgm()
            self.bgm_status = "尚未找到 assets/bgm.wav"
            return self.bgm_status

        if self._pygame is not None and not self._pygame_mixer_attempted:
            self._pygame_mixer_attempted = True
            try:
                if self._pygame.mixer.get_init() is None:
                    self._pygame.mixer.init()
                self._pygame_mixer_ready = True
                self.supports_live_bgm_volume = True
            except self._pygame.error as exc:
                self._pygame_mixer_error = str(exc)

        if self._pygame_mixer_ready:
            try:
                music = self._pygame.mixer.music
                gain = 0.0 if muted else volume / 100.0
                if gain > 0 and not self._pygame_bgm_loaded:
                    music.load(BGM_FILE)
                    self._pygame_bgm_loaded = True
                if self._pygame_bgm_loaded:
                    music.set_volume(gain)
                    if gain > 0 and not music.get_busy():
                        music.play(-1)
                self._bgm_playing = self._pygame_bgm_loaded and music.get_busy()
                self.bgm_status = (
                    "已靜音"
                    if muted or volume <= 0
                    else f"播放中（音量 {volume}%）"
                )
                return self.bgm_status
            except self._pygame.error as exc:
                self._pygame_mixer_error = str(exc)
                self.stop_bgm()
                self._pygame_mixer_ready = False
                self.supports_live_bgm_volume = False

        return self._set_bgm_with_winsound(volume, muted)

    def _set_bgm_with_winsound(self, volume, muted):
        self.stop_bgm()
        if muted or volume <= 0:
            self.bgm_status = "已靜音"
            return self.bgm_status
        if self._winsound is None:
            self.bgm_status = "此平台不支援 BGM 播放"
            return self.bgm_status
        if not os.path.isfile(BGM_FILE):
            self.bgm_status = "尚未找到 assets/bgm.wav"
            return self.bgm_status

        with self._bgm_lock:
            generation = self._bgm_generation
            self.bgm_status = f"正在調整 BGM 音量（{volume}%）"

        worker = threading.Thread(
            target=self._start_bgm,
            args=(volume, generation),
            daemon=True,
        )
        worker.start()
        return self.bgm_status

    def _start_bgm(self, volume, generation):
        playback_path = BGM_FILE
        try:
            playback_path = self._get_bgm_path(volume)
            with self._bgm_lock:
                if generation != self._bgm_generation:
                    is_stale = True
                else:
                    self._winsound.PlaySound(
                        playback_path,
                        self._winsound.SND_FILENAME
                        | self._winsound.SND_ASYNC
                        | self._winsound.SND_LOOP
                        | self._winsound.SND_NODEFAULT,
                    )
                    self._bgm_temp_path = playback_path if playback_path != BGM_FILE else None
                    self._bgm_playing = True
                    fallback_note = (
                        f"；即時調整不可用：{self._pygame_mixer_error}"
                        if self._pygame_mixer_error
                        else ""
                    )
                    self.bgm_status = f"播放中（音量 {volume}%）{fallback_note}"
                    is_stale = False
            if is_stale and playback_path != BGM_FILE and os.path.exists(playback_path):
                os.remove(playback_path)
        except (OSError, RuntimeError, ValueError, wave.Error) as exc:
            if playback_path != BGM_FILE and os.path.exists(playback_path):
                os.remove(playback_path)
            with self._bgm_lock:
                if generation == self._bgm_generation:
                    self._bgm_playing = False
                    self.bgm_status = f"BGM 載入失敗：{exc}"

    def _get_bgm_path(self, volume):
        with wave.open(BGM_FILE, "rb") as source:
            params = source.getparams()
            if params.comptype != "NONE" or params.sampwidth != 2:
                raise ValueError("請使用未壓縮的 16-bit PCM WAV 音檔")
            if volume >= 100:
                return BGM_FILE
            samples = array.array("h")
            samples.frombytes(source.readframes(params.nframes))

        gain = max(0, min(100, int(volume))) / 100.0
        for idx, sample in enumerate(samples):
            samples[idx] = int(sample * gain)

        fd, temp_path = tempfile.mkstemp(prefix="bgm_", suffix=".wav")
        os.close(fd)
        try:
            with wave.open(temp_path, "wb") as output:
                output.setparams(params)
                output.writeframes(samples.tobytes())
        except (OSError, wave.Error):
            if os.path.exists(temp_path):
                os.remove(temp_path)
            raise
        return temp_path

    def stop_bgm(self):
        with self._bgm_lock:
            self._bgm_generation += 1
            stop_error = None
            if self._pygame is not None and self._pygame_mixer_ready:
                try:
                    self._pygame.mixer.music.stop()
                    if self._pygame_bgm_loaded:
                        self._pygame.mixer.music.unload()
                    self._pygame_bgm_loaded = False
                except self._pygame.error as exc:
                    stop_error = str(exc)
            if self._bgm_playing and self._winsound is not None:
                self._winsound.PlaySound(None, 0)
            self._bgm_playing = False
            self.bgm_status = f"BGM 停止失敗：{stop_error}" if stop_error else "已停止"
            temp_path = self._bgm_temp_path
            self._bgm_temp_path = None
        if temp_path and os.path.exists(temp_path):
            os.remove(temp_path)

    def cleanup(self):
        self.stop_bgm()
        if self._pygame is not None and self._pygame_mixer_ready:
            self._pygame.mixer.quit()
            self._pygame_mixer_ready = False
            self.supports_live_bgm_volume = False
        for path in list(self._temp_files.values()):
            try:
                if os.path.exists(path):
                    os.remove(path)
            except Exception:
                pass
        self._temp_files.clear()


class SoundEnabledKitchenApp:
    def __init__(self, root):
        self.root = root
        self.root.title("無菜單料理小館")
        self.root.geometry("1366x768")
        try:
            self.root.state("zoomed")
        except Exception:
            try:
                self.root.attributes("-zoomed", True)
            except Exception:
                pass

        self.bgm_volume = 80
        self.sfx_volume = 90
        self.is_muted = False
        self.brightness = 100
        self.is_fullscreen = False

        self.sfx = SoundEffectsManager(
            self.root,
            get_volume_fn=lambda: self.sfx_volume,
            get_muted_fn=lambda: self.is_muted,
        )
        self.sfx.set_bgm(self.bgm_volume, self.is_muted)

        self.base_bg_main = "#FDF8F2"
        self.base_bg_panel = "#FFFDF9"
        self.base_bg_header = "#3E2723"
        self.accent_gold = "#D97706"
        self.accent_green = "#15803D"
        self.accent_red = "#DC2626"
        self.text_dark = "#292524"
        self.apply_brightness_colors()

        self.image_cache = {}
        self.pot_photo = self.load_optional_image("pot.png", (220, 145))

        self.unlocked_customers = set()
        self.unlocked_toppings = set()
        self.unlocked_dishes = set()
        self.unlocked_creative = set()
        self.unlocked_hell = set()

        self.unlocked_recipe_pool = {
            "主食": list(MAIN_STARTER_RECIPE_NAMES),
            "甜品": [list(DESSERT_RECIPES.keys())[0]],
            "飲料": [list(DRINK_RECIPES.keys())[0]],
        }

        self.has_started_game = False
        self.highest_unlocked_level = START_LEVEL
        # 無限模式解鎖後，仍需從主畫面的「進入遊戲」開啟選關視窗
        self.endless_unlocked = False
        self.admin_content_unlocked = False
        self.admin_recipes_unlocked = False
        self.admin_toppings_unlocked = False
        self.admin_guests_unlocked = False
        self.admin_unlock_controls = {}
        self._admin_unlock_syncing = False
        self.admin_authenticated = False
        self.admin_force_timed_order = False
        self.admin_forced_level4_task = None
        self.level_scores = {1: 0, 2: 0, 3: 0, 4: 0}
        self.level_best_scores = {1: 0, 2: 0, 3: 0, 4: 0}
        self.endless_cumulative_score = 0
        self.endless_best_score = 0

        self.shop_name = "深夜食堂"
        self.player_name = "天才主廚"
        self.total_score = 0
        self.current_level = START_LEVEL
        self.customer_index = 0
        self.endless_day = 1
        self.total_guests_served = 0
        self.step_counter = 0

        self.active_slot = "主食"
        self.completed_slots = {"主食": False, "甜品": False, "飲料": False}

        self.slot_state = {
            "主食": {"target": MAIN_STARTER_RECIPE_NAMES[0], "ingredients": [], "toppings": [], "picker": MAIN_PICKER_DEFAULTS.copy()},
            "甜品": {"target": list(DESSERT_RECIPES.keys())[0], "ingredients": [], "toppings": []},
            "飲料": {"target": list(DRINK_RECIPES.keys())[0], "ingredients": [], "toppings": []},
        }

        self.plate_choice = "純白極簡瓷盤"

        self.drag_state = {
            "pressing": False,
            "dragging": False,
            "kind": None,
            "value": None,
            "start_x": 0,
            "start_y": 0,
        }
        self.drag_popup = None
        self.drag_popup_label = None
        self.bubble_popup = None
        self.bubble_label = None
        self.bubble_active_widget = None
        self.pot_drop_widget = None
        self.overlay_frame = None
        self.spotlight_widgets = []
        self.spotlight_steps = []
        self.spotlight_idx = 0
        self.spotlight_targets = {}
        self.scroll_canvases = []
        self._wheel_accum = 0.0
        self.raw_ingredient_sections = []
        self.raw_ingredient_section_index = 0

        self.current_screen = "start"
        self.weather_info = None
        self.trend_answer = None
        self.trend_riddle_text = ""
        self.forbid_duplicate = False
        self.used_combos = []
        self.current_customer = None
        self.order_submitted = False
        self.is_timed_round = False
        self.remaining_seconds = 0
        self.timer_after_id = None
        self.timer_paused = False

        self.root.bind("<Escape>", self._on_escape)
        self.root.bind("<Motion>", self.on_any_motion)
        self.root.bind("<ButtonRelease-1>", self.on_global_release)
        self.root.bind_all("<MouseWheel>", self.on_mouse_wheel)
        self.root.bind_all("<Button-4>", self.on_mouse_wheel)
        self.root.bind_all("<Button-5>", self.on_mouse_wheel)
        self.root.protocol("WM_DELETE_WINDOW", self.quit_game)

        self.show_start_screen()

    def _on_escape(self, _event=None):
        if self.spotlight_widgets:
            self.clear_spotlight_guide()
            return
        if self.current_screen != "start":
            self.sfx.play("click")
            self.toggle_inline_panel("menu")

    def _add_score(self, delta):
        if self.current_level == 5:
            self.endless_cumulative_score += delta
            if self.endless_cumulative_score > self.endless_best_score:
                self.endless_best_score = self.endless_cumulative_score
            self.total_score = self.endless_cumulative_score
        else:
            self.level_scores[self.current_level] = self.level_scores.get(self.current_level, 0) + delta
            cur_lv_score = self.level_scores[self.current_level]
            if cur_lv_score > self.level_best_scores.get(self.current_level, 0):
                self.level_best_scores[self.current_level] = cur_lv_score
            self.total_score = cur_lv_score

    def _format_level_score_display(self):
        if self.current_level == 5:
            return f"💰 無限累計：{self.endless_cumulative_score} 分（最高：{self.endless_best_score}）"
        cur = self.level_scores.get(self.current_level, 0)
        best = self.level_best_scores.get(self.current_level, 0)
        return f"💰 本關得分：{cur} 分（最高：{best}）"

    def get_topping_unlock_stage(self):
        if self.admin_toppings_unlocked:
            return "all"
        if self.current_level == 1 and self.customer_index <= 2:
            return "none"
        if self.current_level == 1:
            return "normal"
        return "all"

    def is_topping_item_unlocked(self, top_name):
        stage = self.get_topping_unlock_stage()
        if stage == "none":
            return False
        tier = EXTRA_TOPPINGS[top_name].get("tier", "normal")
        if stage == "normal":
            return tier == "normal"
        return True

    def _advance_recipe_unlock_pool(self):
        m_all = MAIN_RECIPE_UNLOCK_ORDER
        d_all = list(DESSERT_RECIPES.keys())
        dr_all = list(DRINK_RECIPES.keys())
        newly_unlocked = []

        m_target_count = min(len(m_all), 1 + self.step_counter)
        d_target_count = min(len(d_all), 1 + self.step_counter // 2)
        dr_target_count = min(len(dr_all), 1 + self.step_counter // 2)

        for name in m_all[:m_target_count]:
            if name not in self.unlocked_recipe_pool["主食"]:
                self.unlocked_recipe_pool["主食"].append(name)
                newly_unlocked.append(("主食", name))
        for name in d_all[:d_target_count]:
            if name not in self.unlocked_recipe_pool["甜品"]:
                self.unlocked_recipe_pool["甜品"].append(name)
                newly_unlocked.append(("甜品", name))
        for name in dr_all[:dr_target_count]:
            if name not in self.unlocked_recipe_pool["飲料"]:
                self.unlocked_recipe_pool["飲料"].append(name)
                newly_unlocked.append(("飲料", name))
        return newly_unlocked

    def get_unlocked_recipe_names(self, slot_type):
        if self.admin_recipes_unlocked:
            recipe_groups = {
                "主食": MAIN_COURSE_RECIPES,
                "甜品": DESSERT_RECIPES,
                "飲料": DRINK_RECIPES,
            }
            return list(recipe_groups[slot_type])
        return list(self.unlocked_recipe_pool.get(slot_type, []))

    # -----------------------------------------------------------------
    # 教學指引
    # -----------------------------------------------------------------
    def clear_spotlight_guide(self):
        for w in self.spotlight_widgets:
            try:
                if w and w.winfo_exists():
                    w.destroy()
            except Exception:
                pass
        self.spotlight_widgets = []
        self.spotlight_steps = []
        self.spotlight_idx = 0

    def start_spotlight_guide(self, steps):
        self.clear_spotlight_guide()
        if not steps:
            return
        self.spotlight_steps = steps
        self.spotlight_idx = 0
        self.root.update_idletasks()
        self._render_spotlight_step()

    def _render_spotlight_step(self):
        for w in self.spotlight_widgets:
            try:
                if w and w.winfo_exists():
                    w.destroy()
            except Exception:
                pass
        self.spotlight_widgets = []

        if self.spotlight_idx >= len(self.spotlight_steps):
            self.clear_spotlight_guide()
            return

        self.root.update_idletasks()
        step = self.spotlight_steps[self.spotlight_idx]
        target_key = step.get("target")
        target_widget = self.spotlight_targets.get(target_key)

        rx = self.root.winfo_rootx()
        ry = self.root.winfo_rooty()
        rw = max(400, self.root.winfo_width())
        rh = max(300, self.root.winfo_height())

        if target_widget and target_widget.winfo_exists() and target_widget.winfo_width() > 4 and target_widget.winfo_height() > 4:
            raw_x1 = target_widget.winfo_rootx() - rx
            raw_y1 = target_widget.winfo_rooty() - ry
            raw_x2 = raw_x1 + target_widget.winfo_width()
            raw_y2 = raw_y1 + target_widget.winfo_height()

            hx1 = max(8, min(rw - 24, raw_x1 - 5))
            hy1 = max(52, min(rh - 24, raw_y1 - 5))
            hx2 = max(hx1 + 20, min(rw - 8, raw_x2 + 5))
            hy2 = max(hy1 + 20, min(rh - 8, raw_y2 + 5))
        else:
            hx1, hy1 = int(rw * 0.25), int(rh * 0.25)
            hx2, hy2 = int(rw * 0.75), int(rh * 0.70)

        dim_bg = "#1C1917"
        masks = [
            (0, 0, rw, hy1),
            (0, hy2, rw, max(0, rh - hy2)),
            (0, hy1, hx1, max(0, hy2 - hy1)),
            (hx2, hy1, max(0, rw - hx2), max(0, hy2 - hy1)),
        ]
        for mx, my, mw, mh in masks:
            if mw > 2 and mh > 2:
                m_frame = tk.Frame(self.root, bg=dim_bg)
                m_frame.place(x=mx, y=my, width=mw, height=mh)
                m_frame.lift()
                self.spotlight_widgets.append(m_frame)

        top_bar_hl = tk.Frame(self.root, bg="#FBBF24")
        top_bar_hl.place(x=hx1, y=hy1, width=max(4, hx2 - hx1), height=3)
        top_bar_hl.lift()
        self.spotlight_widgets.append(top_bar_hl)

        card_w = min(380, max(280, rw - 40))
        card_h = 210
        min_x, max_x = 16, max(16, rw - card_w - 16)
        min_y, max_y = 56, max(56, rh - card_h - 16)
        target_center_x = (hx1 + hx2) // 2
        candidates = [
            (hx2 + 16, max(min_y, min(max_y, hy1))),
            (hx1 - card_w - 16, max(min_y, min(max_y, hy1))),
            (target_center_x - card_w // 2, hy2 + 16),
            (target_center_x - card_w // 2, hy1 - card_h - 16),
        ]

        def overlaps_target(x, y):
            return x < hx2 and x + card_w > hx1 and y < hy2 and y + card_h > hy1

        available = [
            (x, y)
            for x, y in candidates
            if min_x <= x <= max_x and min_y <= y <= max_y and not overlaps_target(x, y)
        ]
        if available:
            card_x, card_y = available[0]
        else:
            corners = [(min_x, min_y), (max_x, min_y), (min_x, max_y), (max_x, max_y)]
            card_x, card_y = min(
                corners,
                key=lambda pos: max(0, min(pos[0] + card_w, hx2) - max(pos[0], hx1))
                * max(0, min(pos[1] + card_h, hy2) - max(pos[1], hy1)),
            )

        card = tk.Frame(self.root, bg="#FFFBEB", bd=3, relief="ridge", padx=14, pady=10)
        card.place(x=card_x, y=card_y, width=card_w, height=card_h)
        card.lift()
        self.spotlight_widgets.append(card)

        total_steps = len(self.spotlight_steps)
        tk.Label(
            card,
            text=f"🎓 新手指引（{self.spotlight_idx + 1}/{total_steps}）：{step['title']}",
            font=("Microsoft JhengHei", 13, "bold"),
            fg="#9A3412",
            bg="#FFFBEB",
            anchor="w",
        ).pack(fill="x")

        tk.Label(
            card,
            text=step["body"],
            font=("Microsoft JhengHei", 12),
            fg="#292524",
            bg="#FFFBEB",
            justify="left",
            anchor="nw",
            wraplength=card_w - 32,
        ).pack(expand=True, fill="both", pady=(6, 8))

        btn_bar = tk.Frame(card, bg="#FFFBEB")
        btn_bar.pack(fill="x")

        tk.Button(
            btn_bar,
            text="略過指引",
            font=("Microsoft JhengHei", 13, "bold"),
            bg="#E7E5E4",
            fg="#44403C",
            padx=8,
            pady=2,
            cursor="hand2",
            command=self.clear_spotlight_guide,
        ).pack(side="left")

        is_last = (self.spotlight_idx + 1 >= total_steps)
        tk.Button(
            btn_bar,
            text="教學結束，開始做菜！" if is_last else "下一項指引 →",
            font=("Microsoft JhengHei", 13, "bold"),
            bg="#15803D" if is_last else "#D97706",
            fg="white",
            padx=10,
            pady=2,
            cursor="hand2",
            command=self._next_spotlight_step,
        ).pack(side="right")

    def _next_spotlight_step(self):
        self.sfx.play("click")
        self.spotlight_idx += 1
        self._render_spotlight_step()

    def _build_level1_guide_steps(self, guest_no):
        if guest_no == 1:
            return [
                {
                    "target": "recipe_card",
                    "title": "目標食譜與分菜切換",
                    "body": "主食種類會隨營業進度逐步解鎖。依序選好要做的料理類型；選好目標後就把食材拖進鍋裡吧！",
                },
                {
                    "target": "raw_box",
                    "title": "主配料區",
                    "body": "這裡是製作基礎料理的原料，按住原料拖曳到中央大鍋子即可加入。",
                },
                {
                    "target": "pot_drop_widget",
                    "title": "中央大鍋子",
                    "body": "原料放進鍋子後會顯示是否湊齊基礎食譜。半成品會給少量分數，但超雷或踩忌口可能變成 0 分甚至負分喔！",
                },
                {
                    "target": "slot_bar",
                    "title": "確認料理與上菜",
                    "body": "每完成一道料理，就在這裡按【標記此道完成】；主食、甜品和飲料都確認後，按鈕會變成上菜。記得選個適合的上好美盤哇！",
                },
            ]
        elif guest_no == 2:
            return [
                {
                    "target": "customer_info",
                    "title": "客人忌口與喜好",
                    "body": "每位客人都有忌口標籤！要好好確認客人不吃什麼喔！",
                },
                {
                    "target": "serve_box",
                    "title": "分數、擺盤與套餐命名",
                    "body": "第 1～4 關每關分數各自獨立計算，第 5 關無限模式則為累計分數；選對擺盤可多拿分。",
                },
            ]
        elif guest_no == 3:
            return [
                {
                    "target": "top_box",
                    "title": "額外配料區",
                    "body": "從第 3 位客人起開放額外配料！拖曳進鍋子可增加口味層次，但加太多或加不合的配料可能變成地獄料理喔！",
                },
                {
                    "target": "pot_drop_widget",
                    "title": "食材融合與創意融合",
                    "body": "特定食材＋配料會觸發「食材融合」加分；湊齊基礎原料後再加合拍的額外原料，可能做出「創意融合」料理！",
                },
            ]
        return []

    # -----------------------------------------------------------------
    # 游標旁氣泡對話框（Tooltip）
    # -----------------------------------------------------------------
    def _ensure_bubble_popup(self):
        if self.bubble_popup and self.bubble_popup.winfo_exists():
            return
        win = tk.Toplevel(self.root)
        win.wm_overrideredirect(True)
        try:
            win.wm_attributes("-topmost", True)
        except Exception:
            pass
        win.configure(bg="#78350F")

        inner = tk.Frame(win, bg="#FFFBEB", bd=1, relief="solid", padx=12, pady=8)
        inner.pack(padx=1, pady=1)

        lbl = tk.Label(
            inner,
            text="",
            font=("Microsoft JhengHei", 12, "bold"),
            fg="#292524",
            bg="#FFFBEB",
            justify="left",
            anchor="w",
            wraplength=360,
        )
        lbl.pack()
        win.withdraw()
        self.bubble_popup = win
        self.bubble_label = lbl

    def _position_bubble_near_cursor(self, x_root=None, y_root=None):
        if not self.bubble_popup or not self.bubble_popup.winfo_exists():
            return
        if x_root is None or y_root is None:
            x_root = self.root.winfo_pointerx()
            y_root = self.root.winfo_pointery()

        self.bubble_popup.update_idletasks()
        bw = self.bubble_popup.winfo_reqwidth()
        bh = self.bubble_popup.winfo_reqheight()
        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()

        px = x_root + 16
        py = y_root + 16

        if px + bw > sw - 10:
            px = max(10, x_root - bw - 14)
        if py + bh > sh - 10:
            py = max(10, y_root - bh - 14)

        self.bubble_popup.geometry(f"+{px}+{py}")

    def show_bubble_tag(self, widget, title_text, tags_list, extra_note="", event=None):
        if self.drag_state["dragging"] or self.spotlight_widgets:
            self.hide_bubble_tag()
            return
        self._ensure_bubble_popup()
        tag_str = "、".join(tags_list) if tags_list else "無特殊標籤"
        msg = f"💬 {title_text}\n🏷️ 標籤：{tag_str}"
        if extra_note:
            msg += f"\n✨ {extra_note}"

        self.bubble_label.config(text=msg)
        self.bubble_active_widget = widget
        xr = event.x_root if event else None
        yr = event.y_root if event else None
        self._position_bubble_near_cursor(xr, yr)
        self.bubble_popup.deiconify()
        try:
            self.bubble_popup.lift()
        except Exception:
            pass

    def hide_bubble_tag(self, _widget=None):
        self.bubble_active_widget = None
        if self.bubble_popup and self.bubble_popup.winfo_exists():
            self.bubble_popup.withdraw()

    def bind_hover_tags(self, widget, title_text, tags_list, extra_note=""):
        def on_enter(e):
            self.show_bubble_tag(widget, title_text, tags_list, extra_note, event=e)

        def on_motion(e):
            if self.bubble_active_widget is widget and self.bubble_popup and self.bubble_popup.winfo_exists():
                if not self.drag_state["dragging"]:
                    self._position_bubble_near_cursor(e.x_root, e.y_root)

        def on_leave(_):
            if self.bubble_active_widget is widget:
                self.hide_bubble_tag(widget)

        widget.bind("<Enter>", on_enter)
        widget.bind("<Motion>", on_motion)
        widget.bind("<Leave>", on_leave)

    # -----------------------------------------------------------------
    # 筆電相容滑鼠／觸控板捲動
    # -----------------------------------------------------------------
    def register_scroll_canvas(self, canvas):
        if canvas not in self.scroll_canvases:
            self.scroll_canvases.append(canvas)

    def scroll_canvas_by(self, canvas, units):
        self.sfx.play("click")
        if canvas and canvas.winfo_exists():
            canvas.yview_scroll(units, "units")

    def scroll_raw_ingredient_group(self, canvas, direction):
        if self.active_slot != "主食" or len(self.raw_ingredient_sections) < 2:
            self.scroll_canvas_by(canvas, direction * 4)
            return

        next_index = max(
            0,
            min(len(self.raw_ingredient_sections) - 1, self.raw_ingredient_section_index + direction),
        )
        if next_index == self.raw_ingredient_section_index:
            return

        self.sfx.play("click")
        self.raw_grid_holder.update_idletasks()
        canvas.update_idletasks()
        bounds = canvas.bbox("all")
        if not bounds:
            return
        canvas_height = canvas.winfo_height()
        scroll_bottom = max(
            bounds[3],
            self.raw_ingredient_sections[-1].winfo_y() + canvas_height,
        )
        canvas.configure(scrollregion=(bounds[0], bounds[1], bounds[2], scroll_bottom))
        content_height = scroll_bottom - bounds[1]
        if content_height <= 0:
            return
        max_scroll = max(0, content_height - canvas.winfo_height())
        target_y = min(self.raw_ingredient_sections[next_index].winfo_y() - bounds[1], max_scroll)
        canvas.yview_moveto(target_y / content_height)
        self.raw_ingredient_section_index = next_index

    def on_mouse_wheel(self, event):
        self.hide_bubble_tag()
        if self.spotlight_widgets or not self.scroll_canvases:
            return

        if getattr(event, "num", None) == 4:
            units = -3
        elif getattr(event, "num", None) == 5:
            units = 3
        else:
            delta = float(getattr(event, "delta", 0) or 0)
            if delta == 0:
                return
            self._wheel_accum += (-delta / 20.0)
            units = int(self._wheel_accum)
            if units != 0:
                self._wheel_accum -= units
            else:
                return

        for canvas in reversed(self.scroll_canvases):
            if not canvas.winfo_exists():
                continue
            x1, y1 = canvas.winfo_rootx(), canvas.winfo_rooty()
            x2, y2 = x1 + canvas.winfo_width(), y1 + canvas.winfo_height()
            if x1 <= event.x_root <= x2 and y1 <= event.y_root <= y2:
                canvas.yview_scroll(units, "units")
                return "break"

        for canvas in reversed(self.scroll_canvases):
            if canvas.winfo_exists():
                canvas.yview_scroll(units, "units")
                return "break"

    def load_optional_image(self, item_name_or_file, target_size, cover=False):
        fit_mode = "cover" if cover else "contain"
        cache_key = f"{item_name_or_file}_{target_size[0]}x{target_size[1]}_{fit_mode}"
        if cache_key in self.image_cache:
            return self.image_cache[cache_key]

        base, ext = os.path.splitext(item_name_or_file)
        candidates = []
        if ext:
            candidates.append(os.path.join(ASSETS_DIR, item_name_or_file))
        else:
            for e in (".png", ".jpg", ".jpeg", ".webp"):
                candidates.append(os.path.join(ASSETS_DIR, f"{base}{e}"))

        found_path = next((p for p in candidates if os.path.exists(p)), None)
        if not found_path:
            return None

        try:
            if os.path.splitext(found_path)[1].lower() in (".jpg", ".jpeg"):
                image = pygame.image.load(found_path)
                if cover:
                    scale = max(
                        target_size[0] / image.get_width(),
                        target_size[1] / image.get_height(),
                    )
                    scaled_size = (
                        math.ceil(image.get_width() * scale),
                        math.ceil(image.get_height() * scale),
                    )
                    image = pygame.transform.smoothscale(image, scaled_size)
                    crop_x = (scaled_size[0] - target_size[0]) // 2
                    crop_y = (scaled_size[1] - target_size[1]) // 2
                    image = image.subsurface(
                        (crop_x, crop_y, target_size[0], target_size[1])
                    ).copy()
                else:
                    scale = max(
                        1,
                        math.ceil(
                            max(
                                image.get_width() / target_size[0],
                                image.get_height() / target_size[1],
                            )
                        ),
                    )
                    if scale > 1:
                        image = pygame.transform.smoothscale(
                            image,
                            (
                                max(1, image.get_width() // scale),
                                max(1, image.get_height() // scale),
                            ),
                        )
                image_buffer = io.BytesIO()
                pygame.image.save(image, image_buffer, "image.png")
                image_data = base64.b64encode(image_buffer.getvalue()).decode("ascii")
                photo = tk.PhotoImage(master=self.root, data=image_data, format="png")
            else:
                photo = tk.PhotoImage(master=self.root, file=found_path)
                scale = max(
                    1,
                    math.ceil(
                        max(
                            photo.width() / target_size[0],
                            photo.height() / target_size[1],
                        )
                    ),
                )
                if scale > 1:
                    photo = photo.subsample(scale, scale)
        except (pygame.error, tk.TclError) as exc:
            print(f"無法載入圖片 {found_path}: {exc}")
            return None

        self.image_cache[cache_key] = photo
        return photo

    def set_customer_portrait(self, expression):
        if not self.customer_portrait_label.winfo_exists():
            return

        portrait_key = self.customer_portrait_key
        photo = None
        if portrait_key:
            filenames = [f"{portrait_key}_{expression}.jpeg"]
            if portrait_key == "commenter" and expression == "default":
                filenames.insert(0, "commenter__default.jpeg")
            if expression != "default":
                filenames.append(f"{portrait_key}_default.jpeg")

            for filename in filenames:
                photo = self.load_optional_image(filename, (274, 178), cover=True)
                if photo:
                    break

        if photo:
            self.customer_portrait_label.config(image=photo, text="")
            self.customer_portrait_label.image = photo
        else:
            self.customer_portrait_label.config(
                image="",
                text="🎨 [客人立繪區]\n（可放 PNG 角色圖）",
            )
            self.customer_portrait_label.image = None

    def apply_brightness_colors(self):
        factor = self.brightness / 100.0
        self.bg_main = adjust_hex_brightness(self.base_bg_main, factor)
        self.bg_panel = adjust_hex_brightness(self.base_bg_panel, factor)
        self.bg_header = adjust_hex_brightness(self.base_bg_header, factor)
        self.root.configure(bg=self.bg_main)

    def clear_window(self):
        self.stop_timer()
        self.clear_spotlight_guide()
        self.hide_bubble_tag()
        self.cleanup_drag_ghost(destroy=True)
        self.overlay_frame = None
        self.spotlight_targets = {}
        self.scroll_canvases = []
        self._wheel_accum = 0.0
        for widget in self.root.winfo_children():
            if widget is self.bubble_popup:
                continue
            widget.destroy()

    def stop_timer(self):
        if self.timer_after_id is not None:
            self.root.after_cancel(self.timer_after_id)
            self.timer_after_id = None

    def show_game_dialog(self, title, message, ask=False, warning=False):
        dialog = tk.Toplevel(self.root)
        dialog.title(title)
        dialog.transient(self.root)
        dialog.resizable(False, False)
        dialog.configure(bg="#FFFDF9")
        result = {"confirmed": False}

        def close(confirmed=False):
            result["confirmed"] = confirmed
            if dialog.winfo_exists():
                dialog.destroy()

        content = tk.Frame(dialog, bg="#FFFDF9", padx=28, pady=22)
        content.pack(fill="both", expand=True)
        tk.Label(
            content,
            text=title,
            font=("Microsoft JhengHei", 17, "bold"),
            fg="#B91C1C" if warning else "#3E2723",
            bg="#FFFDF9",
            justify="left",
            wraplength=680,
        ).pack(anchor="w", pady=(0, 14))
        tk.Label(
            content,
            text=message,
            font=("Microsoft JhengHei", 14),
            fg="#292524",
            bg="#FFFDF9",
            justify="left",
            anchor="w",
            wraplength=680,
        ).pack(fill="x")

        buttons = tk.Frame(content, bg="#FFFDF9")
        buttons.pack(fill="x", pady=(20, 0))
        if ask:
            tk.Button(
                buttons,
                text="否" if ask else "取消",
                font=("Microsoft JhengHei", 13, "bold"),
                bg="#78716C",
                fg="white",
                padx=20,
                pady=6,
                command=lambda: close(False),
            ).pack(side="right", padx=(8, 0))
        confirm_button = tk.Button(
            buttons,
            text="是" if ask else "知道ㄌ",
            font=("Microsoft JhengHei", 13, "bold"),
            bg="#15803D",
            fg="white",
            padx=20,
            pady=6,
            command=lambda: close(True),
        )
        confirm_button.pack(side="right")

        dialog.protocol("WM_DELETE_WINDOW", lambda: close(False))
        dialog.bind("<Escape>", lambda _event: close(False))
        dialog.bind("<Return>", lambda _event: close(True))
        dialog.update_idletasks()
        width = min(760, max(480, dialog.winfo_reqwidth()))
        height = dialog.winfo_reqheight()
        x = self.root.winfo_rootx() + max(0, (self.root.winfo_width() - width) // 2)
        y = self.root.winfo_rooty() + max(0, (self.root.winfo_height() - height) // 2)
        dialog.geometry(f"{width}x{height}+{x}+{y}")
        dialog.grab_set()
        dialog.lift()
        confirm_button.focus_set()
        self.root.wait_window(dialog)
        return result["confirmed"]

    def quit_game(self):
        self.sfx.play("click")
        if self.show_game_dialog("結束遊戲確認", "確定要關閉《無菜單料理小館》嗎？", ask=True):
            self.stop_timer()
            self.clear_spotlight_guide()
            self.hide_bubble_tag()
            self.cleanup_drag_ghost(destroy=True)
            self.sfx.cleanup()
            self.root.destroy()

    # -----------------------------------------------------------------
    # 選單系統
    # -----------------------------------------------------------------
    def close_inline_panel(self):
        self.sfx.play("click")
        if self.overlay_frame and self.overlay_frame.winfo_exists():
            if hasattr(self.overlay_frame, "panel_canvas") and self.overlay_frame.panel_canvas in self.scroll_canvases:
                self.scroll_canvases.remove(self.overlay_frame.panel_canvas)
            self.overlay_frame.destroy()
        self.overlay_frame = None
        if self.timer_paused:
            self.timer_paused = False
            self.tick_timer()

    def toggle_inline_panel(self, panel_type, show_back_to_menu=True):
        if panel_type == "admin" and not self.admin_authenticated:
            return
        self.sfx.play("click")
        self.clear_spotlight_guide()
        self.hide_bubble_tag()
        self.cleanup_drag_ghost(destroy=False)
        if self.overlay_frame and self.overlay_frame.winfo_exists():
            current_type = getattr(self.overlay_frame, "panel_type", None)
            self.close_inline_panel()
            if current_type == panel_type:
                return

        if self.is_timed_round and self.timer_after_id is not None:
            self.stop_timer()
            self.timer_paused = True

        panel = tk.Frame(self.root, bg="#FFFDF9", bd=3, relief="ridge", padx=24, pady=18)
        panel.panel_type = panel_type
        if panel_type in ("menu", "admin"):
            panel_width, panel_height = 0.82, 0.92
        else:
            panel_width, panel_height = 0.72, 0.78
        panel.place(
            relx=0.5,
            rely=0.5,
            anchor="center",
            relwidth=panel_width,
            relheight=panel_height,
        )
        panel.lift()
        self.overlay_frame = panel

        header = tk.Frame(panel, bg="#3E2723", padx=14, pady=8)
        header.pack(fill="x", pady=(0, 12))

        title_map = {
            "menu": "☰ 功能選單（選擇要執行的項目）",
            "settings": "⚙️ 遊戲設定（音量即時生效）",
            "encyclopedia": "📚 主廚圖鑑（已解鎖才顯示名稱｜支援圖片）",
            "help": "📖 玩法與操作說明",
            "level_select": "📍 選擇關卡（僅可進入已到達的關卡）",
            "admin": "🔐 管理員測試面板",
        }
        tk.Label(
            header,
            text=title_map.get(panel_type, "選單"),
            font=("Microsoft JhengHei", 16, "bold"),
            fg="#FEF3C7",
            bg="#3E2723",
        ).pack(side="left")

        if panel_type not in ("menu", "level_select") and show_back_to_menu:
            tk.Button(
                header,
                text="← 回選單",
                font=("Microsoft JhengHei", 12, "bold"),
                bg="#D97706",
                fg="white",
                padx=10,
                pady=2,
                cursor="hand2",
                command=lambda: self.toggle_inline_panel("menu"),
            ).pack(side="right", padx=(6, 0))

        tk.Button(
            header,
            text="✕ 關閉",
            font=("Microsoft JhengHei", 12, "bold"),
            bg="#B91C1C",
            fg="white",
            padx=10,
            pady=2,
            cursor="hand2",
            command=self.close_inline_panel,
        ).pack(side="right")

        if panel_type == "menu":
            self._build_action_menu(panel)
        elif panel_type == "settings":
            self._build_inline_settings(panel)
        elif panel_type == "encyclopedia":
            self._build_inline_encyclopedia(panel)
        elif panel_type == "help":
            self._build_inline_help(panel)
        elif panel_type == "level_select":
            self._build_level_select_panel(panel)
        elif panel_type == "admin":
            self._build_admin_panel(panel)

    def _build_level_select_panel(self, parent):
        box = tk.Frame(parent, bg="#FAF5EE", padx=24, pady=18)
        box.pack(expand=True, fill="both")

        tk.Label(
            box,
            text=(
                "無限模式已解鎖！請選擇要進入的關卡："
                if self.endless_unlocked or self.admin_guests_unlocked
                else "已完成的關卡可重新挑戰；繼續營業即可解鎖新關卡："
            ),
            font=("Microsoft JhengHei", 16, "bold"),
            fg="#3E2723",
            bg="#FAF5EE",
        ).pack(pady=(0, 14))

        levels_info = [
            (1, "第 1 關｜新手教學", f"最高分：{self.level_best_scores[1]} 分"),
            (2, "第 2 關｜天氣系統與特殊配料", f"最高分：{self.level_best_scores[2]} 分"),
            (3, "第 3 關｜天氣、流行謎語與限時急單", f"最高分：{self.level_best_scores[3]} 分"),
            (4, "第 4 關｜綜合隨機任務", f"最高分：{self.level_best_scores[4]} 分"),
            (5, "第 5 關｜無限累計模式", f"累計分數：{self.endless_cumulative_score} 分｜最高分：{self.endless_best_score} 分"),
        ]

        for lv_num, lv_title, score_desc in levels_info:
            row = tk.Frame(box, bg="#FFFFFF", bd=1, relief="solid", padx=14, pady=8)
            row.pack(fill="x", pady=4)
#解鎖無限關卡
            is_unlocked = self.admin_guests_unlocked or (
                lv_num <= self.highest_unlocked_level
                if lv_num < 5
                else self.endless_unlocked
            )
            tk.Label(row, text=lv_title, font=("Microsoft JhengHei", 13, "bold"), fg="#292524", bg="#FFFFFF").pack(side="left")
            tk.Button(
                row,
                text="進入此關" if is_unlocked else "尚未到達",
                font=("Microsoft JhengHei", 12, "bold"),
                state="normal" if is_unlocked else "disabled",
                bg=("#15803D" if lv_num == 5 else "#D97706") if is_unlocked else "#A8A29E",
                fg="white",
                padx=14,
                pady=5,
                cursor="hand2",
                command=lambda n=lv_num: self._launch_chosen_level(n),
            ).pack(side="right")
            tk.Label(row, text=score_desc, font=("Microsoft JhengHei", 12, "bold"), fg="#9A3412", bg="#FFFFFF").pack(side="right", padx=14)

    def _launch_chosen_level(self, lv_num):
        self.sfx.play("click")
        if not START_LEVEL <= lv_num <= 5:
            return
        if not self.admin_guests_unlocked and (
            (lv_num == 5 and not self.endless_unlocked)
            or (lv_num < 5 and lv_num > self.highest_unlocked_level)
        ):
            return
        self.overlay_frame = None
        self.current_level = lv_num
        self.total_guests_served = 0
        self.step_counter = 0

        if lv_num == 5:
            self.total_score = self.endless_cumulative_score
        else:
            self.level_scores[lv_num] = 0
            self.total_score = 0

        self.unlocked_recipe_pool = {
            "主食": list(MAIN_STARTER_RECIPE_NAMES),
            "甜品": [list(DESSERT_RECIPES.keys())[0]],
            "飲料": [list(DRINK_RECIPES.keys())[0]],
        }
        self.slot_state = {
            "主食": {"target": MAIN_STARTER_RECIPE_NAMES[0], "ingredients": [], "toppings": [], "picker": MAIN_PICKER_DEFAULTS.copy()},
            "甜品": {"target": list(DESSERT_RECIPES.keys())[0], "ingredients": [], "toppings": []},
            "飲料": {"target": list(DRINK_RECIPES.keys())[0], "ingredients": [], "toppings": []},
        }
        self.setup_level(lv_num)

    def _build_action_menu(self, parent):
        box = tk.Frame(parent, bg="#FAF5EE", padx=24, pady=12)
        box.pack(expand=True, fill="both")

        tk.Label(
            box,
            text="請選擇您要執行的功能：",
            font=("Microsoft JhengHei", 16, "bold"),
            fg="#3E2723",
            bg="#FAF5EE",
        ).pack(pady=(0, 12))

        menu_items = [
            ("📖 查看玩法與操作說明", "#D97706", lambda: self.toggle_inline_panel("help")),
            ("📚 開啟主廚圖鑑（客人／配料／料理）", "#0369A1", lambda: self.toggle_inline_panel("encyclopedia")),
            ("⚙️ 調整遊戲設定（音量／全螢幕）", "#57534E", lambda: self.toggle_inline_panel("settings")),
        ]
        if self.current_screen == "game" and self.current_level == 1:
            guide_steps = self._build_level1_guide_steps(self.customer_index)
            if guide_steps:
                menu_items.insert(0, ("🎓 重播新手教學", "#15803D", lambda s=guide_steps: (self.close_inline_panel(), self.start_spotlight_guide(s))))
        if self.current_screen == "game":
            menu_items.append(("🚪 打烊並結算成績", "#B45309", self.show_final_summary))
        menu_items.append(("❌ 結束遊戲並離開", "#DC2626", self.quit_game))

        for label_txt, bg_col, cmd in menu_items:
            tk.Button(
                box,
                text=label_txt,
                font=("Microsoft JhengHei", 15, "bold"),
                bg=bg_col,
                fg="white",
                width=34,
                pady=9,
                cursor="hand2",
                command=cmd,
            ).pack(pady=4)

    def _build_inline_settings(self, parent):
        form = tk.Frame(parent, bg="#FFFDF9", padx=20, pady=10)
        form.pack(fill="both", expand=True)

        audio_status = tk.Label(form, text="", font=("Microsoft JhengHei", 13, "bold"), fg="#15803D", bg="#FFFDF9")
        audio_status.pack(anchor="e")
        status_poll_after_id = None
        bgm_update_after_id = None

        def update_audio_status():
            nonlocal status_poll_after_id
            if not audio_status.winfo_exists():
                return
            if self.is_muted:
                audio_status.config(text="🔇 目前狀態：已靜音 (BGM 0% / SFX 0%)", fg="#B91C1C")
            else:
                status_color = (
                    "#B45309"
                    if self.sfx.bgm_status.startswith(("尚未", "正在", "已停止", "此平台不支援"))
                    or "失敗" in self.sfx.bgm_status
                    else "#15803D"
                )
                audio_status.config(
                    text=f"🔊 即時音量：BGM {self.bgm_volume}%｜SFX {self.sfx_volume}%｜{self.sfx.bgm_status}",
                    fg=status_color,
                )
            if self.sfx.bgm_status.startswith("正在") and status_poll_after_id is None:
                status_poll_after_id = self.root.after(150, poll_bgm_status)
            elif not self.sfx.bgm_status.startswith("正在") and status_poll_after_id is not None:
                self.root.after_cancel(status_poll_after_id)
                status_poll_after_id = None

        def poll_bgm_status():
            nonlocal status_poll_after_id
            status_poll_after_id = None
            update_audio_status()

        def update_audio(update_bgm=False):
            nonlocal bgm_update_after_id
            if update_bgm and bgm_update_after_id is not None:
                self.root.after_cancel(bgm_update_after_id)
                bgm_update_after_id = None
            self.bgm_volume = bgm_s.get()
            self.sfx_volume = sfx_s.get()
            self.is_muted = mute_v.get()
            if update_bgm:
                self.sfx.set_bgm(self.bgm_volume, self.is_muted)
            update_audio_status()

        def apply_bgm_volume():
            nonlocal bgm_update_after_id
            bgm_update_after_id = None
            self.sfx.set_bgm(self.bgm_volume, self.is_muted)
            update_audio_status()

        def schedule_bgm_volume(value):
            nonlocal bgm_update_after_id
            self.bgm_volume = int(float(value))
            if self.sfx.supports_live_bgm_volume:
                if bgm_update_after_id is not None:
                    self.root.after_cancel(bgm_update_after_id)
                    bgm_update_after_id = None
                self.sfx.set_bgm(self.bgm_volume, self.is_muted)
                update_audio_status()
                return
            if bgm_update_after_id is not None:
                self.root.after_cancel(bgm_update_after_id)
            bgm_update_after_id = self.root.after(350, apply_bgm_volume)

        tk.Label(form, text="🎵 背景音樂音量 (BGM)：", font=("Microsoft JhengHei", 14, "bold"), bg="#FFFDF9").pack(anchor="w")
        bgm_s = tk.Scale(form, from_=0, to=100, orient="horizontal", bg="#FFFDF9", highlightthickness=0, command=schedule_bgm_volume)
        bgm_s.set(self.bgm_volume)
        bgm_s.pack(fill="x", pady=(0, 10))

        tk.Label(form, text="🔔 料理與按鍵音效 (SFX)：", font=("Microsoft JhengHei", 14, "bold"), bg="#FFFDF9").pack(anchor="w")
        sfx_s = tk.Scale(form, from_=0, to=100, orient="horizontal", bg="#FFFDF9", highlightthickness=0, command=lambda _v: update_audio())
        sfx_s.set(self.sfx_volume)
        sfx_s.pack(fill="x", pady=(0, 10))

        #tk.Label(form, text="☀️ 畫面亮度調整（拉動時背景立刻變亮／變暗）：", font=("Microsoft JhengHei", 12, "bold"), bg="#FFFDF9").pack(anchor="w")

        #def update_brightness(val):
        #    self.brightness = int(float(val))
        #   self.apply_brightness_colors()
        #    self.apply_live_theme_to_widgets()

        #bright_s = tk.Scale(form, from_=50, to=100, orient="horizontal", bg="#FFFDF9", highlightthickness=0, command=update_brightness)
        #bright_s.set(self.brightness)
        #bright_s.pack(fill="x", pady=(0, 14))

        row = tk.Frame(form, bg="#FFFDF9")
        row.pack(fill="x")

        mute_v = tk.BooleanVar(value=self.is_muted)
        tk.Checkbutton(row, text="🔇 全部靜音", variable=mute_v, font=("Microsoft JhengHei", 14, "bold"), bg="#FFFDF9", command=lambda: update_audio(True)).pack(side="left", padx=(0, 24))

        fs_v = tk.BooleanVar(value=self.is_fullscreen)

        def update_fs():
            self.sfx.play("click")
            self.is_fullscreen = fs_v.get()
            try:
                self.root.attributes("-fullscreen", self.is_fullscreen)
                if not self.is_fullscreen:
                    self.root.state("zoomed")
            except Exception:
                pass

        tk.Checkbutton(row, text="🖥️ 全螢幕模式", variable=fs_v, font=("Microsoft JhengHei", 14, "bold"), bg="#FFFDF9", command=update_fs).pack(side="left")

        admin_row = tk.Frame(form, bg="#FFFDF9")
        admin_row.pack(fill="x", pady=(12, 0))
        admin_mode_frame = tk.Frame(admin_row, bg="#FFFDF9")
        admin_mode_frame.pack(side="left", fill="x", expand=True)

        def update_admin_mode(enabled):
            if enabled:
                if self.admin_authenticated:
                    self.toggle_inline_panel("admin")
                else:
                    self.open_admin_login()
                    if not self.admin_authenticated:
                        admin_mode_scale.set(0)
                        admin_mode_label.config(text="否")
            elif self.admin_authenticated:
                self._disable_admin_mode()

        admin_mode_label = tk.Label(
            admin_mode_frame,
            text="否" if not self.admin_authenticated else "是",
            font=("Microsoft JhengHei", 11, "bold"),
            bg="#FFFDF9",
            width=3,
        )
        admin_mode_scale = self._add_admin_yes_no_toggle(
            admin_mode_frame,
            "管理員模式",
            self.admin_authenticated,
            update_admin_mode,
            value_label=admin_mode_label,
        )
        tk.Button(
            admin_row,
            text="🔐 開啟管理員模式",
            font=("Microsoft JhengHei", 11, "bold"),
            bg="#CDAF1A",
            fg="white",
            padx=10,
            pady=3,
            cursor="hand2",
            state="normal" if self.admin_authenticated else "disabled",
            command=lambda: self.toggle_inline_panel("admin"),
        ).pack(side="right", padx=(6, 0))
        update_audio()

    def _add_admin_yes_no_toggle(
        self,
        parent,
        title,
        enabled,
        command,
        value_label=None,
        option_key=None,
    ):
        row = tk.Frame(parent, bg="#FAF5EE")
        row.pack(fill="x", pady=2)
        tk.Label(
            row,
            text=title,
            font=("Microsoft JhengHei", 11, "bold"),
            fg="#3E2723",
            bg="#FAF5EE",
        ).pack(side="left", padx=(8, 4))

        if value_label is None:
            value_label = tk.Label(
                row,
                text="是" if enabled else "否",
                font=("Microsoft JhengHei", 11, "bold"),
                bg="#FAF5EE",
                width=3,
            )
        value_label.pack(side="right", padx=(4, 8))

        scale = tk.Scale(
            row,
            from_=0,
            to=1,
            resolution=1,
            orient="horizontal",
            showvalue=False,
            length=110,
            sliderlength=24,
            bg="#FAF5EE",
            highlightthickness=0,
            troughcolor="#D6D3D1",
        )
        scale.set(int(enabled))

        def update_value(raw_value):
            is_enabled = int(float(raw_value)) == 1
            value_label.config(text="是" if is_enabled else "否")
            command(is_enabled)

        scale.configure(command=update_value)
        scale.pack(side="right")
        if option_key is not None:
            self.admin_unlock_controls[option_key] = (scale, value_label, update_value)
        return scale

    def open_admin_login(self):
        if self.admin_authenticated:
            self.toggle_inline_panel("admin")
            return
        dialog = tk.Toplevel(self.root)
        dialog.title("管理員驗證")
        dialog.transient(self.root)
        dialog.resizable(False, False)
        dialog.configure(bg="#FFFDF9")
        authenticated = False

        content = tk.Frame(dialog, bg="#FFFDF9", padx=28, pady=22)
        content.pack(fill="both", expand=True)
        tk.Label(
            content,
            text="輸入四位數管理員密碼",
            font=("Microsoft JhengHei", 16, "bold"),
            fg="#3E2723",
            bg="#FFFDF9",
        ).pack(anchor="w", pady=(0, 10))
        pin_entry = tk.Entry(content, font=("Microsoft JhengHei", 18), show="*", justify="center", width=8)
        pin_entry.pack(anchor="w")
        error_label = tk.Label(
            content,
            text="",
            font=("Microsoft JhengHei", 12, "bold"),
            fg="#B91C1C",
            bg="#FFFDF9",
        )
        error_label.pack(anchor="w", pady=(6, 0))

        def submit_pin():
            nonlocal authenticated
            pin = pin_entry.get()
            if len(pin) != 4 or not pin.isascii() or not pin.isdigit():
                error_label.config(text="請輸入四位數字。")
                return
            if ADMIN_PIN_HASH is None:
                error_label.config(text="管理員 PIN 尚未設定，請依 README.md 設定。")
                return
            candidate_hash = hashlib.sha256(ADMIN_PIN_SALT + pin.encode("ascii")).digest()
            if hmac.compare_digest(candidate_hash, ADMIN_PIN_HASH):
                authenticated = True
                dialog.destroy()
                return
            error_label.config(text="密碼不正確，請再試一次。")
            pin_entry.delete(0, "end")
            pin_entry.focus_set()

        buttons = tk.Frame(content, bg="#FFFDF9")
        buttons.pack(fill="x", pady=(16, 0))
        tk.Button(
            buttons,
            text="取消",
            font=("Microsoft JhengHei", 12, "bold"),
            bg="#78716C",
            fg="white",
            padx=18,
            pady=5,
            command=dialog.destroy,
        ).pack(side="right", padx=(8, 0))
        tk.Button(
            buttons,
            text="驗證",
            font=("Microsoft JhengHei", 12, "bold"),
            bg="#7C3AED",
            fg="white",
            padx=18,
            pady=5,
            command=submit_pin,
        ).pack(side="right")

        def handle_pin_enter(event):
            if event.widget is pin_entry:
                submit_pin()
            return "break"

        def handle_pin_escape(event):
            event.widget.winfo_toplevel().destroy()
            return "break"

        dialog.protocol("WM_DELETE_WINDOW", dialog.destroy)
        pin_entry.bind("<Return>", handle_pin_enter)
        dialog.bind("<Escape>", handle_pin_escape)
        dialog.update_idletasks()
        width = max(390, dialog.winfo_reqwidth())
        height = dialog.winfo_reqheight()
        x = self.root.winfo_rootx() + max(0, (self.root.winfo_width() - width) // 2)
        y = self.root.winfo_rooty() + max(0, (self.root.winfo_height() - height) // 2)
        dialog.geometry(f"{width}x{height}+{x}+{y}")
        dialog.grab_set()
        pin_entry.focus_set()
        self.root.wait_window(dialog)

        if authenticated:
            self.admin_authenticated = True
            self.toggle_inline_panel("admin")

    def _enable_admin_test_content(self):
        self.admin_recipes_unlocked = True
        self.admin_toppings_unlocked = True
        self.admin_guests_unlocked = True
        self.admin_content_unlocked = True
        self._sync_admin_unlock_controls()

    def _admin_unlock_all_content(self):
        self._enable_admin_test_content()
        if self.current_screen == "game":
            self.render_active_slot_workspace()
        self.show_game_dialog(
            "管理員測試模式",
            "所有料理、配料、客人與關卡已開放。本次執行期間有效；可直接測試各種玩法。",
        )

    def _set_admin_unlock_option(self, option, enabled):
        if self._admin_unlock_syncing:
            return
        if option == "all":
            self.admin_recipes_unlocked = enabled
            self.admin_toppings_unlocked = enabled
            self.admin_guests_unlocked = enabled
            self.admin_content_unlocked = enabled
        elif option == "recipes":
            self.admin_recipes_unlocked = enabled
        elif option == "toppings":
            self.admin_toppings_unlocked = enabled
        elif option == "guests":
            self.admin_guests_unlocked = enabled
        else:
            raise ValueError(f"未知的管理員解鎖選項：{option}")

        self.admin_content_unlocked = all(
            (
                self.admin_recipes_unlocked,
                self.admin_toppings_unlocked,
                self.admin_guests_unlocked,
            )
        )
        self._sync_admin_unlock_controls(option)
        if self.current_screen == "game":
            self.render_active_slot_workspace()

    def _sync_admin_unlock_controls(self, changed_option=None):
        values = {
            "all": self.admin_content_unlocked,
            "recipes": self.admin_recipes_unlocked,
            "toppings": self.admin_toppings_unlocked,
            "guests": self.admin_guests_unlocked,
        }
        options_to_sync = (
            self.admin_unlock_controls
            if changed_option in (None, "all")
            else ("all",)
        )
        self._admin_unlock_syncing = True
        try:
            for option in options_to_sync:
                scale, value_label, callback = self.admin_unlock_controls[option]
                if not scale.winfo_exists() or not value_label.winfo_exists():
                    continue
                enabled = values[option]
                scale.configure(command="")
                scale.set(int(enabled))
                scale.configure(command=callback)
                value_label.config(text="是" if enabled else "否")
        finally:
            self._admin_unlock_syncing = False

    def _disable_admin_mode(self):
        self.admin_authenticated = False
        self.admin_content_unlocked = False
        self.admin_recipes_unlocked = False
        self.admin_toppings_unlocked = False
        self.admin_guests_unlocked = False
        self._sync_admin_unlock_controls()
        if self.current_screen == "game":
            self.render_active_slot_workspace()

    def _admin_start_level(self, level, force_timed_order=False, forced_level4_task=None):
        if not START_LEVEL <= level <= 5:
            return
        if forced_level4_task not in (None, "多重忌口挑戰", "突發天氣變化", "限時流行謎語"):
            return
        self.close_inline_panel()
        self.stop_timer()
        self.timer_paused = False
        self.admin_force_timed_order = force_timed_order
        self.admin_forced_level4_task = forced_level4_task
        self.current_level = level
        self.total_guests_served = 0
        self.step_counter = 0
        self.active_slot = "主食"
        self.completed_slots = {"主食": False, "甜品": False, "飲料": False}
        self.order_submitted = False
        self.is_timed_round = False
        self.plate_choice = "純白極簡瓷盤"
        self.slot_state = {
            "主食": {"target": MAIN_STARTER_RECIPE_NAMES[0], "ingredients": [], "toppings": [], "picker": MAIN_PICKER_DEFAULTS.copy()},
            "甜品": {"target": list(DESSERT_RECIPES)[0], "ingredients": [], "toppings": []},
            "飲料": {"target": list(DRINK_RECIPES)[0], "ingredients": [], "toppings": []},
        }
        if level == 5:
            self.endless_day = 1
            self.total_score = self.endless_cumulative_score
        else:
            self.level_scores[level] = 0
            self.total_score = 0
        self.setup_level(level)

    def _admin_reset_progress(self):
        if not self.show_game_dialog(
            "重置本次遊戲進度",
            "這會清除目前執行期間的解鎖、關卡分數與無限模式分數，確定要重置嗎？",
            ask=True,
            warning=True,
        ):
            return
        self.close_inline_panel()
        self.stop_timer()
        self.timer_paused = False
        self.admin_content_unlocked = False
        self.admin_recipes_unlocked = False
        self.admin_toppings_unlocked = False
        self.admin_guests_unlocked = False
        self.admin_force_timed_order = False
        self.admin_forced_level4_task = None
        self.unlocked_customers.clear()
        self.unlocked_toppings.clear()
        self.unlocked_dishes.clear()
        self.unlocked_creative.clear()
        self.unlocked_hell.clear()
        self.unlocked_recipe_pool = {
            "主食": list(MAIN_STARTER_RECIPE_NAMES),
            "甜品": [list(DESSERT_RECIPES)[0]],
            "飲料": [list(DRINK_RECIPES)[0]],
        }
        self.has_started_game = False
        self.highest_unlocked_level = START_LEVEL
        self.endless_unlocked = False
        self.level_scores = {1: 0, 2: 0, 3: 0, 4: 0}
        self.level_best_scores = {1: 0, 2: 0, 3: 0, 4: 0}
        self.endless_cumulative_score = 0
        self.endless_best_score = 0
        self.endless_day = 1
        self.current_level = START_LEVEL
        self.customer_index = 0
        self.total_guests_served = 0
        self.total_score = 0
        self.step_counter = 0
        self.show_start_screen()

    def _build_admin_panel(self, parent):
        box = tk.Frame(parent, bg="#FAF5EE", padx=24, pady=12)
        box.pack(expand=True, fill="both")
        tk.Label(
            box,
            text="管理員模式會保持開啟，直到你在設定中關閉；以下開關只影響本次執行。",
            font=("Microsoft JhengHei", 13, "bold"),
            fg="#3E2723",
            bg="#FAF5EE",
            wraplength=760,
            justify="left",
        ).pack(anchor="w", pady=(0, 8))
        tk.Label(
            box,
            text="解鎖內容：",
            font=("Microsoft JhengHei", 12, "bold"),
            fg="#3E2723",
            bg="#FAF5EE",
            wraplength=760,
            justify="left",
        ).pack(anchor="w", pady=(0, 2))
        self.admin_unlock_controls = {}
        self._add_admin_yes_no_toggle(
            box,
            "全部內容（料理、配料、客人／關卡）",
            self.admin_content_unlocked,
            lambda value: self._set_admin_unlock_option("all", value),
            option_key="all",
        )
        self._add_admin_yes_no_toggle(
            box,
            "所有料理配方",
            self.admin_recipes_unlocked,
            lambda value: self._set_admin_unlock_option("recipes", value),
            option_key="recipes",
        )
        self._add_admin_yes_no_toggle(
            box,
            "一般與特殊配料",
            self.admin_toppings_unlocked,
            lambda value: self._set_admin_unlock_option("toppings", value),
            option_key="toppings",
        )
        self._add_admin_yes_no_toggle(
            box,
            "客人與關卡",
            self.admin_guests_unlocked,
            lambda value: self._set_admin_unlock_option("guests", value),
            option_key="guests",
        )

        level_grid = tk.Frame(box, bg="#FAF5EE")
        level_grid.pack(fill="x")
        for index, (level, title) in enumerate(
            [
                (1, "第 1 關：新手教學"),
                (2, "第 2 關：天氣與特殊配料"),
                (3, "第 3 關：限時與流行謎語"),
                (4, "第 4 關：隨機任務"),
                (5, "第 5 關：無限模式"),
            ]
        ):
            tk.Button(
                level_grid,
                text=title,
                font=("Microsoft JhengHei", 12, "bold"),
                bg="#D97706" if level < 5 else "#15803D",
                fg="white",
                padx=8,
                pady=8,
                cursor="hand2",
                command=lambda selected=level: self._admin_start_level(selected),
            ).grid(row=index // 2, column=index % 2, sticky="ew", padx=4, pady=3)
        level_grid.grid_columnconfigure(0, weight=1)
        level_grid.grid_columnconfigure(1, weight=1)

        tk.Label(
            box,
            text="強制測試情境",
            font=("Microsoft JhengHei", 13, "bold"),
            fg="#3E2723",
            bg="#FAF5EE",
        ).pack(anchor="w", pady=(8, 2))
        scenario_grid = tk.Frame(box, bg="#FAF5EE")
        scenario_grid.pack(fill="x")
        tk.Button(
            scenario_grid,
            text="⏱ 限時急單",
            font=("Microsoft JhengHei", 11, "bold"),
            bg="#B45309",
            fg="white",
            padx=8,
            pady=6,
            command=lambda: self._admin_start_level(3, force_timed_order=True),
        ).grid(row=0, column=0, sticky="ew", padx=4, pady=3)
        for column, (label, task) in enumerate(
            [
                ("多重忌口", "多重忌口挑戰"),
                ("突發天氣", "突發天氣變化"),
                ("流行謎語", "限時流行謎語"),
            ],
            start=1,
        ):
            tk.Button(
                scenario_grid,
                text=label,
                font=("Microsoft JhengHei", 11, "bold"),
                bg="#0369A1",
                fg="white",
                padx=8,
                pady=6,
                command=lambda selected=task: self._admin_start_level(4, forced_level4_task=selected),
            ).grid(row=0, column=column, sticky="ew", padx=4, pady=3)
        for column in range(4):
            scenario_grid.grid_columnconfigure(column, weight=1)

        tk.Button(
            box,
            text="重置本次遊戲進度與分數",
            font=("Microsoft JhengHei", 12, "bold"),
            bg="#B91C1C",
            fg="white",
            padx=14,
            pady=6,
            cursor="hand2",
            command=self._admin_reset_progress,
        ).pack(anchor="e", pady=(8, 0))

    def _build_inline_encyclopedia(self, parent):
        tab_bar = tk.Frame(parent, bg="#FFFDF9")
        tab_bar.pack(pady=(0, 8))

        scroll_canvas = tk.Canvas(parent, bg="#FAF5EE", highlightthickness=1, highlightbackground="#D6D3D1")
        scrollbar = tk.Scrollbar(parent, orient="vertical", command=scroll_canvas.yview)
        cards_holder = tk.Frame(scroll_canvas, bg="#FAF5EE", padx=12, pady=10)

        cards_holder.bind("<Configure>", lambda e: scroll_canvas.configure(scrollregion=scroll_canvas.bbox("all")))
        scroll_canvas.create_window((0, 0), window=cards_holder, anchor="nw")
        scroll_canvas.configure(yscrollcommand=scrollbar.set)
        self.register_scroll_canvas(scroll_canvas)
        parent.panel_canvas = scroll_canvas

        scroll_canvas.pack(side="left", expand=True, fill="both")
        scrollbar.pack(side="right", fill="y")

        def add_entry_card(img_key, fallback_icon, unlocked, real_title, desc_text):
            card = tk.Frame(cards_holder, bg="#FFFFFF" if unlocked else "#F5F5F4", bd=1, relief="solid", padx=10, pady=8)
            card.pack(fill="x", pady=4)

            pic_box = tk.Frame(card, bg="#E7E5E4", width=76, height=64, bd=1, relief="flat")
            pic_box.pack(side="left", padx=(0, 12))
            pic_box.pack_propagate(False)

            photo = self.load_optional_image(img_key, (72, 60)) if unlocked else None
            if photo:
                tk.Label(pic_box, image=photo, bg="#E7E5E4").pack(expand=True)
            else:
                tk.Label(
                    pic_box,
                    text=fallback_icon if unlocked else "🔒",
                    font=("Microsoft JhengHei", 16),
                    fg="#292524" if unlocked else "#78716C",
                    bg="#E7E5E4",
                ).pack(expand=True)

            info_col = tk.Frame(card, bg=card["bg"])
            info_col.pack(side="left", expand=True, fill="both")

            display_name = real_title if unlocked else "？？？"
            tk.Label(
                info_col,
                text=display_name,
                font=("Microsoft JhengHei", 13, "bold"),
                fg="#292524" if unlocked else "#78716C",
                bg=card["bg"],
                anchor="w",
            ).pack(fill="x")

            tk.Label(
                info_col,
                text=desc_text if unlocked else "尚未解鎖（完成對應條件後解鎖名稱與詳細資訊）",
                font=("Microsoft JhengHei", 12),
                fg="#57534E" if unlocked else "#A8A29E",
                bg=card["bg"],
                anchor="w",
                justify="left",
            ).pack(fill="x", pady=(2, 0))

        def show_tab(key):
            self.sfx.play("click")
            for w in cards_holder.winfo_children():
                w.destroy()
            scroll_canvas.yview_moveto(0)

            if key == "customers":
                def add_customer_entry(c, dislike_description):
                    unlocked = self.admin_guests_unlocked or c["name"] in self.unlocked_customers
                    portrait_key = c["portrait_key"]
                    portrait_file = (
                        f"{portrait_key}__default.jpeg"
                        if portrait_key == "commenter"
                        else f"{portrait_key}_default.jpeg"
                    )
                    add_entry_card(
                        portrait_file,
                        "👤",
                        unlocked,
                        c["name"],
                        f"口頭禪：「{c['intro']}」｜{dislike_description}",
                    )

                for c in CUSTOMER_POOL:
                    dis = "、".join(c["dislikes"]) if c["dislikes"] else "無"
                    add_customer_entry(c, f"固定忌口標籤：{dis}")
            elif key == "ingredients":
                kind_map = {"savory": "鹹食配料", "sweet": "甜食配料", "fruit": "水果配料", "neutral": "萬用中性"}
                for name, info in EXTRA_TOPPINGS.items():
                    unlocked = self.admin_toppings_unlocked or name in self.unlocked_toppings
                    tier_txt = "特殊配料" if info.get("tier") == "special" else "正常配料"
                    add_entry_card(name, "🥕", unlocked, name, f"{tier_txt}｜類別：{kind_map.get(info['type'], '')}｜標籤：{'、'.join(info['tags'])}")
            else:
                for r_name, r_info in MAIN_COURSE_RECIPES.items():
                    unlocked = self.admin_recipes_unlocked or r_name in self.unlocked_dishes
                    add_entry_card(
                        r_info.get("image", r_info["category"]),
                        "🍝",
                        unlocked,
                        f"[一般主食] {r_name}",
                        f"食譜：{format_recipe_ingredients(r_info)}",
                    )
                for d_name, d_info in DESSERT_RECIPES.items():
                    unlocked = self.admin_recipes_unlocked or d_name in self.unlocked_dishes
                    add_entry_card(
                        d_info.get("image", d_name),
                        "🍰",
                        unlocked,
                        f"[一般甜品] {d_name}",
                        f"食譜：{format_recipe_ingredients(d_info)}",
                    )
                for dr_name, dr_info in DRINK_RECIPES.items():
                    unlocked = self.admin_recipes_unlocked or dr_name in self.unlocked_dishes
                    add_entry_card(
                        dr_info.get("image", dr_name),
                        "🍹",
                        unlocked,
                        f"[一般飲料] {dr_name}",
                        f"食譜：{format_recipe_ingredients(dr_info)}",
                    )

                creative_count = len(self.unlocked_creative)
                creative_preview = self.admin_recipes_unlocked and creative_count == 0
                add_entry_card(
                    "pot",
                    "💡",
                    creative_count > 0 or self.admin_recipes_unlocked,
                    f"創意融合料理（已發現 {creative_count} 種）" if creative_count else ("創意融合料理（測試預覽）" if creative_preview else "創意融合料理"),
                    "基礎原料與一些額外原料相遇，即可觸發創意融合。",
                )

                for h_title in sorted(self.unlocked_hell):
                    add_entry_card("pot", "☠️", True, h_title, "特殊地獄料理紀錄（未完成食譜、混搭過多或配料衝突觸發）")
                if self.admin_recipes_unlocked or self.admin_toppings_unlocked:
                    add_entry_card("pot", "☠️", True, "地獄料理（測試預覽）", "使用尚未完成的食譜或測試特殊配料組合，可觸發地獄料理。")
                elif not self.unlocked_hell:
                    add_entry_card("pot", "☠️", False, "地獄料理紀錄", "端出未完成食譜或混搭失控的料理後解鎖紀錄")

        for lbl, k in [("👤 客人圖鑑", "customers"), ("🥕 配料圖鑑", "ingredients"), ("🍽️ 料理與特殊成品", "dishes")]:
            tk.Button(tab_bar, text=lbl, font=("Microsoft JhengHei", 13, "bold"), bg="#D97706", fg="white", padx=14, pady=5, cursor="hand2", command=lambda key=k: show_tab(key)).pack(side="left", padx=6)
        show_tab("customers")

    def _build_inline_help(self, parent):
        txt = tk.Text(parent, font=("Microsoft JhengHei", 13), bg="#FAF5EE", fg="#292524", wrap="word", padx=18, pady=14)
        txt.pack(expand=True, fill="both")
        txt.insert("1.0", self._get_gameplay_instructions())
        txt.config(state="disabled")

#玩法說明介紹
    def _get_gameplay_instructions(self):
        return (
            "【🍳 玩法與操作說明】\n"
            #"• 義大利麵：先選醬料與肉類食譜，再從原料區任選直麵、斜管麵或寬扁麵；其他料理照食譜加入指定原料。\n"
            "• 選關：返回主選單後再次按【進入遊戲】，即可重玩已到達的關卡；繼續營業可解鎖後續關卡。\n"
            "\n"
            "• 關卡進度：每關都有特定的目標和挑戰，完成後可陸續解鎖新內容！\n"
            "\n"
            "• 計分方式：第 1～4 關各自獨立計分，前 4 關皆順利打烊後可開啟第 5 關：無限模式。\n"
            "  無限模式為累計分數，看看你可以拿幾分吧！\n"
            "\n"
            "• 成品展示：上菜後可在中央料理區查看這次做出的主食、甜點與飲料，看了都餓了。\n"
            #"• 圖片與 BGM：圖片放在 assets 資料夾；背景音樂請使用未壓縮 16-bit PCM WAV，檔名為 assets/bgm.wav。\n"
            "\n"
            "• 超雷料理：半成品和超雷混搭、空盤或踩到客人忌口會大大影響分數喔，請維護好做為大廚的專業度！！！\n"
            "\n"
            "作為大廚，對食材搭配的敏銳度是很重要的，來去試試看各種不同的有趣搭配吧！"
        )

    def apply_live_theme_to_widgets(self):
        for attr in ("main_screen_bg", "game_body_bg", "summary_bg"):
            w = getattr(self, attr, None)
            if w and w.winfo_exists():
                w.configure(bg=self.bg_main)
        for attr in ("top_nav_bar", "game_top_bar"):
            w = getattr(self, attr, None)
            if w and w.winfo_exists():
                w.configure(bg=self.bg_header)
        for w in getattr(self, "panel_frames", []):
            if w and w.winfo_exists():
                w.configure(bg=self.bg_panel)

    # -----------------------------------------------------------------
    # 無殘影拖曳系統
    # -----------------------------------------------------------------
    def _ensure_drag_popup(self):
        if self.drag_popup and self.drag_popup.winfo_exists():
            return
        win = tk.Toplevel(self.root)
        win.wm_overrideredirect(True)
        try:
            win.wm_attributes("-topmost", True)
        except Exception:
            pass
        win.configure(bg="#78350F")

        lbl = tk.Label(
            win,
            text="",
            font=("Microsoft JhengHei", 13, "bold"),
            fg="white",
            bg="#B45309",
            padx=12,
            pady=5,
        )
        lbl.pack(padx=1, pady=1)
        win.withdraw()
        self.drag_popup = win
        self.drag_popup_label = lbl

    def bind_draggable_item(self, widget, kind, item_name):
        def on_press(e):
            if self.order_submitted:
                return
            if self.spotlight_widgets:
                for overlay in self.spotlight_widgets:
                    if overlay and overlay.winfo_exists():
                        overlay.destroy()
                self.spotlight_widgets = []
            self.sfx.play("click")
            self.hide_bubble_tag()
            self.cleanup_drag_ghost(destroy=False)
            self.drag_state = {
                "pressing": True,
                "dragging": False,
                "kind": kind,
                "value": item_name,
                "start_x": e.x_root,
                "start_y": e.y_root,
            }

        widget.bind("<ButtonPress-1>", on_press)

    def on_any_motion(self, event):
        if not self.drag_state["pressing"]:
            return
        dx = abs(event.x_root - self.drag_state["start_x"])
        dy = abs(event.y_root - self.drag_state["start_y"])
        if not self.drag_state["dragging"] and (dx + dy) > 8:
            self.drag_state["dragging"] = True
            self.hide_bubble_tag()
            self._ensure_drag_popup()
            prefix = "🧺" if self.drag_state["kind"] == "ingredient" else "✨"
            self.drag_popup_label.config(text=f"{prefix} {self.drag_state['value']}")
            self.drag_popup.deiconify()
            try:
                self.drag_popup.lift()
            except Exception:
                pass

        if self.drag_state["dragging"] and self.drag_popup and self.drag_popup.winfo_exists():
            gx = event.x_root + 14
            gy = event.y_root + 14
            self.drag_popup.geometry(f"+{gx}+{gy}")
            self.drag_popup.update_idletasks()

    def on_global_release(self, event):
        if not self.drag_state["pressing"]:
            return
        was_dragging = self.drag_state["dragging"]
        kind = self.drag_state["kind"]
        value = self.drag_state["value"]
        self.drag_state["pressing"] = False
        self.drag_state["dragging"] = False
        self.cleanup_drag_ghost(destroy=False)

        if was_dragging and kind and self.pot_drop_widget and self.pot_drop_widget.winfo_exists():
            x1 = self.pot_drop_widget.winfo_rootx()
            y1 = self.pot_drop_widget.winfo_rooty()
            x2 = x1 + self.pot_drop_widget.winfo_width()
            y2 = y1 + self.pot_drop_widget.winfo_height()
            if x1 <= event.x_root <= x2 and y1 <= event.y_root <= y2:
                if kind == "ingredient":
                    self.drop_ingredient_into_pot(value)
                elif kind == "topping":
                    if self.is_topping_item_unlocked(value):
                        self.drop_topping_into_pot(value)
                    elif self.get_topping_unlock_stage() == "none":
                        self.sfx.play("click")
                        self.show_game_dialog("尚未解鎖額外配料", "前兩位客人先熟悉基礎烹飪，第 3 位客人起就會開放額外配料囉！")
                    else:
                        self.sfx.play("click")
                        self.show_game_dialog("尚未解鎖特殊配料", "「特殊配料」將於第 2 關起逐步開放，先把正常配料玩熟吧！")

        if self.spotlight_steps and self.current_screen == "game":
            self._render_spotlight_step()

    def cleanup_drag_ghost(self, destroy=False):
        if self.drag_popup and self.drag_popup.winfo_exists():
            if destroy:
                self.drag_popup.destroy()
                self.drag_popup = None
                self.drag_popup_label = None
            else:
                self.drag_popup.withdraw()

    # -----------------------------------------------------------------
    # 畫面一：登入／主選單（返回後可選擇已到達的關卡）
    # -----------------------------------------------------------------
    def show_start_screen(self):
        self.clear_window()
        self.current_screen = "start"
        self.panel_frames = []

        self.top_nav_bar = tk.Frame(self.root, bg=self.bg_header, height=50, padx=24)
        self.top_nav_bar.pack(fill="x")
        tk.Label(self.top_nav_bar, text="🍳 無菜單料理小館", font=("Microsoft JhengHei", 13, "bold"), fg="#FEF3C7", bg=self.bg_header).pack(side="left", pady=10)

        self.main_screen_bg = tk.Frame(self.root, bg=self.bg_main)
        self.main_screen_bg.pack(expand=True, fill="both", padx=40, pady=24)

        tk.Label(self.main_screen_bg, text="🍳 無菜單料理小館 🍳", font=("Microsoft JhengHei", 30, "bold"), fg=self.bg_header, bg=self.bg_main).pack(pady=(6, 4))
        start_prompt = (
            "返回營業！點擊【▶ 進入遊戲】選擇已到達的關卡。"
            if self.has_started_game
            else "輸入店名與主廚名稱，點擊【▶ 進入遊戲】即可開始營業！"
        )
        tk.Label(self.main_screen_bg, text=start_prompt, font=("Microsoft JhengHei", 13, "bold"), fg="#9A3412", bg=self.bg_main).pack(pady=(0, 18))

        card = tk.Frame(self.main_screen_bg, bg=self.bg_panel, bd=2, relief="groove", padx=36, pady=24)
        card.pack()
        self.panel_frames.append(card)

        input_grid = tk.Frame(card, bg=self.bg_panel)
        input_grid.pack()
        self.panel_frames.append(input_grid)

        tk.Label(input_grid, text="🏠 料理店名稱：", font=("Microsoft JhengHei", 13, "bold"), bg=self.bg_panel).grid(row=0, column=0, sticky="w", pady=8)
        self.shop_entry = tk.Entry(input_grid, font=("Microsoft JhengHei", 13), width=26)
        self.shop_entry.insert(0, self.shop_name)
        self.shop_entry.grid(row=0, column=1, padx=12, pady=8)
        self.shop_entry.bind("<Return>", lambda e: self.start_game())

        tk.Label(input_grid, text="👨‍🍳 主廚名稱：", font=("Microsoft JhengHei", 13, "bold"), bg=self.bg_panel).grid(row=1, column=0, sticky="w", pady=8)
        self.player_entry = tk.Entry(input_grid, font=("Microsoft JhengHei", 13), width=26)
        self.player_entry.insert(0, self.player_name)
        self.player_entry.grid(row=1, column=1, padx=12, pady=8)
        self.player_entry.bind("<Return>", lambda e: self.start_game())

        rules_text = (
            "【營業與特色說明】\n"
            "• 每一輪需完成「主食、甜品、飲料」三道菜；不同做法和搭配都能拿到不同分數呦！\n"
            "• 返回主選單後再次按【▶ 進入遊戲】，可選擇已到達的關卡；繼續營業即可解鎖後續關卡。\n"
            "• *為確保最佳遊玩體驗，建議進入選單開啟全螢幕模式。*"
        )
        tk.Label(card, text=rules_text, font=("Microsoft JhengHei", 12), fg="#44403C", bg="#FEF3C7", justify="left", padx=16, pady=12).pack(pady=(16, 20), fill="x")

        action_bar = tk.Frame(card, bg=self.bg_panel)
        action_bar.pack()
        self.panel_frames.append(action_bar)

        tk.Button(action_bar, text="▶ 進入遊戲 (Enter)", font=("Microsoft JhengHei", 14, "bold"), bg=self.accent_green, fg="white", activebackground="#166534", padx=28, pady=10, cursor="hand2", command=self.start_game).pack(side="left", padx=10)
        tk.Button(action_bar, text="☰ 開啟功能選單", font=("Microsoft JhengHei", 14, "bold"), bg="#ECA234", fg="white", activebackground="#075985", padx=28, pady=10, cursor="hand2", command=lambda: self.toggle_inline_panel("menu")).pack(side="left", padx=10)

        self.shop_entry.focus_set()

    def start_game(self):
        self.sfx.play("click")
        s_name = self.shop_entry.get().strip()
        p_name = self.player_entry.get().strip()
        if s_name:
            self.shop_name = s_name
        if p_name:
            self.player_name = p_name

        if self.has_started_game or self.admin_guests_unlocked:
            self.toggle_inline_panel("level_select")
            return

        self.has_started_game = True
        self.current_level = START_LEVEL
        self.level_scores[START_LEVEL] = 0
        self.total_score = 0
        self.total_guests_served = 0
        self.step_counter = 0
        self.unlocked_recipe_pool = {
            "主食": list(MAIN_STARTER_RECIPE_NAMES),
            "甜品": [list(DESSERT_RECIPES.keys())[0]],
            "飲料": [list(DRINK_RECIPES.keys())[0]],
        }
        self.slot_state = {
            "主食": {"target": MAIN_STARTER_RECIPE_NAMES[0], "ingredients": [], "toppings": [], "picker": MAIN_PICKER_DEFAULTS.copy()},
            "甜品": {"target": list(DESSERT_RECIPES.keys())[0], "ingredients": [], "toppings": []},
            "飲料": {"target": list(DRINK_RECIPES.keys())[0], "ingredients": [], "toppings": []},
        }
        self.setup_level(START_LEVEL)

    # -----------------------------------------------------------------
    # 關卡初始化與推進
    # -----------------------------------------------------------------
    def setup_level(self, level):
        if level == 1:
            self.toggle_inline_panel("help", show_back_to_menu=False)
            help_panel = self.overlay_frame
            if help_panel and help_panel.winfo_exists():
                self.root.wait_window(help_panel)
        self.current_level = level
        if not self.admin_authenticated:
            if level == 5:
                self.endless_unlocked = True
            elif START_LEVEL <= level <= 4:
                self.highest_unlocked_level = max(self.highest_unlocked_level, level)

        self.customer_index = 0
        self.used_combos = []
        self.used_customer_portraits = set()
        self.weather_info = None
        self.trend_answer = None
        self.trend_riddle_text = ""
        self.forbid_duplicate = False
        non_dairy_dessert_unlocked = False
        non_dairy_dessert = "蜂蜜檸檬雪酪"
        if level >= 2 and non_dairy_dessert not in self.unlocked_recipe_pool["甜品"]:
            self.unlocked_recipe_pool["甜品"].append(non_dairy_dessert)
            non_dairy_dessert_unlocked = True

        if level == 5:
            self.total_score = self.endless_cumulative_score
        else:
            self.total_score = self.level_scores.get(level, 0)

        if level == 1:
            announcement = (
                "【第 1 關：新手教學】\n"
                "• 本關共 3 位客人：依序介紹操作欄位、忌口與分數、額外配料與融合。\n"
                "• 完成教學後將進入第 2 關，開始自由搭配料理。"
            )
        elif level == 2:
            self.weather_info = random.choice(WEATHER_DATA)
            self.forbid_duplicate = True
            announcement = (
                f"【第 2 關：天氣系統 ＋ 特殊配料解鎖！】\n"
                f"今日天氣：{self.weather_info['weather']}（{self.weather_info['temp']}°C）\n"
                f"提示：{self.weather_info['hint']}\n"
                f"🔥 額外加料區現已解鎖「特殊配料」！\n"
                f"⚠️ 注意：本關三位客人的料理組合不可重複！"
            )
        elif level == 3:
            self.weather_info = random.choice(WEATHER_DATA)
            riddle_obj = random.choice(TREND_RIDDLES)
            self.trend_answer = riddle_obj["answer"]
            self.trend_riddle_text = riddle_obj["riddle"]
            announcement = (
                f"【第 3 關：天氣 ＋ 流行謎語 ＋ 限時急單登場！】\n"
                f"今日天氣：{self.weather_info['weather']}（{self.weather_info['temp']}°C）｜{self.weather_info['hint']}\n"
                f"{self.trend_riddle_text}\n"
                f"⏰ 注意：本關起部分客人會伴有倒數計時器，超時未上菜客人會氣到走人！"
            )
        elif level == 4:
            announcement = (
                "【第 4 關：綜合隨機任務關！】\n"
                "每位客人進店時，將隨機觸發「多重忌口」、「突發天氣變化」或「流行謎語」，且可能遇到限時急單！"
            )
        else:
            self.weather_info = random.choice(WEATHER_DATA)
            riddle_obj = random.choice(TREND_RIDDLES)
            self.trend_answer = riddle_obj["answer"]
            self.trend_riddle_text = riddle_obj["riddle"]
            self.forbid_duplicate = True
            announcement = (
                f"【第 5 關無限模式已解鎖：第 {self.endless_day} 天營業開始！】\n"
                f"今日天氣：{self.weather_info['weather']}（{self.weather_info['temp']}°C）｜{self.weather_info['hint']}\n"
                f"{self.trend_riddle_text}\n"
                f"⚠️ 當天 5 位客人組合不可重複；之後回主選單按【進入遊戲】可自由選關！"
            )

        if non_dairy_dessert_unlocked:
            announcement += "\n🍋 已解鎖非奶製品甜點「蜂蜜檸檬雪酪」，可提供給忌口奶製品的客人。"
        self.show_game_dialog(f"{self.shop_name} - 營業公告", announcement)
        self.next_customer()

    def _available_customers(self):
        return [
            customer
            for customer in CUSTOMER_POOL
            if customer["portrait_key"] not in self.used_customer_portraits
        ]

    def _choose_unused_customer(self):
        available_customers = self._available_customers()
        if not available_customers:
            raise RuntimeError("當日沒有尚未出場的客人可供選擇。")
        customer = random.choice(available_customers)
        self.used_customer_portraits.add(customer["portrait_key"])
        return customer

    def _draw_extra_customer_dislikes(self, customers, existing_dislikes):
        excluded_tags = set(existing_dislikes)
        if any(customer["portrait_key"] == "sweet" for customer in customers):
            excluded_tags.update({"甜食", "奶製品"})

        candidates = [
            tag for tag in CUSTOMER_DISLIKE_TAGS
            if tag not in excluded_tags
        ]
        if not candidates:
            raise RuntimeError("沒有可供多重忌口任務抽取的額外忌口標籤。")
        extra_count = random.randint(1, min(2, len(candidates)))
        return random.sample(candidates, extra_count)

    def next_customer(self):
        self.stop_timer()
        self.customer_index += 1

        if self.current_level == 1:
            max_guests = LEVEL_ONE_CUSTOMERS
        elif self.current_level == 5:
            max_guests = ENDLESS_CUSTOMERS_PER_DAY
        else:
            max_guests = CUSTOMERS_PER_LEVEL

        if self.customer_index > max_guests:
            if self.current_level < 4:
                self.setup_level(self.current_level + 1)
                return
            elif self.current_level == 4:
                if not self.admin_authenticated:
                    self.endless_unlocked = True
                self.sfx.play("serve_success")
                self.show_game_dialog(
                    "主線通關！無限模式解鎖！",
                    f"恭喜主廚 {self.player_name} 通關第 4 關（本關得分：{self.level_scores[4]} 分）！\n"
                    f"第 5 關【無限模式】與【自由選關】已解鎖！現在將進入第 5 關！",
                )
                self.setup_level(5)
                return
            else:
                day_bonus = random.randint(25, 38)
                self._add_score(day_bonus)
                self.sfx.play("serve_success")
                cont = self.show_game_dialog(
                    f"第 {self.endless_day} 天營業結束",
                    f"🌙 第 {self.endless_day} 天順利打烊！獲得單日全勤獎金 +{day_bonus} 分！\n"
                    f"無限模式累計總分：{self.endless_cumulative_score} 分（最高：{self.endless_best_score} 分）\n\n是否繼續挑戰第 {self.endless_day + 1} 天？",
                    ask=True,
                )
                if cont:
                    self.endless_day += 1
                    self.setup_level(5)
                else:
                    self.show_final_summary()
                return

        if not (self.current_level == 1 and self.customer_index == 1):
            self.step_counter += 1
        newly_unlocked_recipes = self._advance_recipe_unlock_pool()

        self.is_timed_round = False
        task_badge = ""

        if self.current_level == 1 and self.customer_index == 1:
            self.current_customer = TUTORIAL_CUSTOMERS[0]
            task_badge = "🎓 新手教學 1/3（認識各欄位與上菜）"
        elif self.current_level == 1 and self.customer_index == 2:
            self.current_customer = TUTORIAL_CUSTOMERS[1]
            task_badge = "🎓 新手教學 2/3（忌口、喜好、分數與擺盤）"
        elif self.current_level == 1 and self.customer_index == 3:
            self.current_customer = TUTORIAL_CUSTOMERS[2]
            task_badge = "🎓 新手教學 3/3（額外配料、融合與創意）"
        elif self.current_level == 4:
            self.weather_info = None
            self.trend_answer = None
            self.trend_riddle_text = ""
            self.forbid_duplicate = False
            task_type = self.admin_forced_level4_task
            self.admin_forced_level4_task = None
            if task_type is None:
                task_type = random.choice(["多重忌口挑戰", "突發天氣變化", "限時流行謎語"])
            task_badge = f"🎲 隨機任務：{task_type}"

            if task_type == "多重忌口挑戰":
                available_customers = [
                    customer
                    for customer in self._available_customers()
                    if customer["portrait_key"] != "mystery"
                ]
                if len(available_customers) < 2:
                    raise RuntimeError("當日沒有足夠的未出場客人可組成多重忌口挑戰。")
                c1, c2 = random.sample(available_customers, 2)
                merged_dislikes = []
                for tag in c1["dislikes"] + c2["dislikes"]:
                    if tag not in merged_dislikes:
                        merged_dislikes.append(tag)
                merged_dislikes.extend(
                    self._draw_extra_customer_dislikes(
                        (c1, c2),
                        merged_dislikes,
                    )
                )
                self.current_customer = {
                    "name": f"挑嘴貴賓 {c1['name'].split()[-1]}",
                    "portrait_key": c1["portrait_key"],
                    "intro": "我對食材非常挑剔，踩到我任何一個雷點都會扣分喔！",
                    "dislikes": merged_dislikes,
                    "dislike_msg": (
                        f"「這次我不吃{'、'.join(merged_dislikes)}，請記得避開喔！」"
                    ),
                }
            elif task_type == "突發天氣變化":
                self.current_customer = self._choose_unused_customer()
                self.weather_info = random.choice(WEATHER_DATA)
                self.forbid_duplicate = True
            else:
                self.current_customer = self._choose_unused_customer()
                riddle_obj = random.choice(TREND_RIDDLES)
                self.trend_answer = riddle_obj["answer"]
                self.trend_riddle_text = riddle_obj["riddle"]
        else:
            self.current_customer = self._choose_unused_customer()

        portrait_key = self.current_customer.get("portrait_key")
        if portrait_key:
            self.used_customer_portraits.add(portrait_key)
        self.unlocked_customers.add(self.current_customer["name"])

        self.active_slot = "主食"
        self.order_submitted = False
        self.completed_slots = {"主食": False, "甜品": False, "飲料": False}

        for s_name in ("主食", "甜品", "飲料"):
            pool = self.get_unlocked_recipe_names(s_name)
            prev_target = self.slot_state[s_name]["target"]
            chosen_target = prev_target if prev_target in pool else pool[0]
            next_slot_state = {
                "target": chosen_target,
                "ingredients": [],
                "toppings": [],
            }
            if s_name == "主食":
                next_slot_state["picker"] = self.slot_state[s_name].get("picker", MAIN_PICKER_DEFAULTS).copy()
            self.slot_state[s_name] = next_slot_state
        self.plate_choice = "純白極簡瓷盤"

        force_timed_order = self.admin_force_timed_order
        self.admin_force_timed_order = False
        if self.current_level >= 3 and (force_timed_order or random.random() < 0.45):
            self.is_timed_round = True
            self.remaining_seconds = TIMED_CUSTOMER_SECONDS

        self.build_gameplay_ui(task_badge, max_guests)
        self.sfx.play("customer_enter")

        if newly_unlocked_recipes:
            unlocked_lines = [
                f"・{slot_type}：{recipe_name}"
                for slot_type, recipe_name in newly_unlocked_recipes
            ]
            self.show_game_dialog(
                "料理解鎖！",
                "營業進度提升，剛剛解鎖了以下料理：\n" + "\n".join(unlocked_lines),
            )

        if self.current_level == 1 and self.customer_index <= LEVEL_ONE_CUSTOMERS:
            steps = self._build_level1_guide_steps(self.customer_index)
            self.root.after(140, lambda s=steps: self.start_spotlight_guide(s))

        if self.is_timed_round:
            self.tick_timer()

    # -----------------------------------------------------------------
    # 畫面二：遊戲主畫面
    # -----------------------------------------------------------------
    def build_gameplay_ui(self, task_badge, max_guests):
        self.clear_window()
        self.current_screen = "game"
        self.last_task_badge = task_badge
        self.last_max_guests = max_guests
        self.panel_frames = []

        self.game_top_bar = tk.Frame(self.root, bg=self.bg_header, height=48, padx=16)
        self.game_top_bar.pack(fill="x", side="top")

        level_title = f"無限模式｜第 {self.endless_day} 天" if self.current_level == 5 else f"第 {self.current_level} 關"
        tk.Label(
            self.game_top_bar,
            text=f"🏠 {self.shop_name} | 👨‍🍳 {self.player_name} | 📍 {level_title}（客人 {self.customer_index}/{max_guests}）",
            font=("Microsoft JhengHei", 12, "bold"),
            fg="#FEF3C7",
            bg=self.bg_header,
        ).pack(side="left", pady=9)

        tk.Button(
            self.game_top_bar,
            text="☰ 選單",
            font=("Microsoft JhengHei", 11, "bold"),
            bg=self.accent_gold,
            fg="white",
            padx=14,
            pady=3,
            cursor="hand2",
            command=lambda: self.toggle_inline_panel("menu"),
        ).pack(side="right", pady=7)

        self.score_label = tk.Label(self.game_top_bar, text=self._format_level_score_display(), font=("Microsoft JhengHei", 12, "bold"), fg="#FDE047", bg=self.bg_header)
        self.score_label.pack(side="right", padx=12, pady=9)

        self.timer_label = tk.Label(self.game_top_bar, text="", font=("Microsoft JhengHei", 13, "bold"), fg="#FCA5A5", bg=self.bg_header)
        self.timer_label.pack(side="right", padx=8, pady=9)
        if self.is_timed_round:
            self.timer_label.config(text=f"⏰ {self.remaining_seconds}s")

        banner_texts = [t for t in [task_badge] if t]
        if self.weather_info:
            banner_texts.append(f"🌤️ 天氣：{self.weather_info['weather']}（{self.weather_info['temp']}°C）— {self.weather_info['hint']}")
        if self.trend_riddle_text:
            banner_texts.append(self.trend_riddle_text)

        if banner_texts:
            env_bar = tk.Frame(self.root, bg="#FEF3C7", padx=16, pady=4)
            env_bar.pack(fill="x", side="top")
            tk.Label(env_bar, text="  ｜  ".join(banner_texts), font=("Microsoft JhengHei", 10, "bold"), fg="#92400E", bg="#FEF3C7", wraplength=1320, justify="left").pack(anchor="w")

        self.game_body_bg = tk.Frame(self.root, bg=self.bg_main, padx=14, pady=8)
        self.game_body_bg.pack(expand=True, fill="both")

        left_panel = tk.Frame(self.game_body_bg, bg=self.bg_panel, bd=2, relief="groove", width=300, padx=10, pady=8)
        left_panel.pack(side="left", fill="y", padx=(0, 10))
        left_panel.pack_propagate(False)
        self.panel_frames.append(left_panel)
        self.spotlight_targets["customer_info"] = left_panel

        portrait_frame = tk.Frame(left_panel, bg="#E7E5E4", height=180, bd=1, relief="solid")
        portrait_frame.pack(fill="x", pady=(0, 5))
        portrait_frame.pack_propagate(False)
        self.customer_portrait_key = self.current_customer.get("portrait_key")
        self.customer_portrait_label = tk.Label(
            portrait_frame,
            text="🎨 [客人立繪區]\n（可放 PNG 角色圖）",
            font=("Microsoft JhengHei", 9),
            fg="#57534E",
            bg="#E7E5E4",
        )
        self.customer_portrait_label.pack(fill="both", expand=True)
        self.set_customer_portrait("default")

        tk.Label(left_panel, text=f"客人：{self.current_customer['name']}", font=("Microsoft JhengHei", 11, "bold"), fg=self.bg_header, bg=self.bg_panel, wraplength=275, justify="left").pack(anchor="w")
        dislike_str = "、".join(self.current_customer["dislikes"]) if self.current_customer["dislikes"] else "無特殊忌口"
        tk.Label(left_panel, text=f"🚫 忌口：{dislike_str}", font=("Microsoft JhengHei", 10, "bold"), fg=self.accent_red, bg=self.bg_panel, wraplength=275, justify="left").pack(anchor="w", pady=(1, 5))

        self.dialogue_text = tk.Text(left_panel, font=("Microsoft JhengHei", 10), bg="#FAF5EE", fg=self.text_dark, wrap="word", bd=1, relief="solid", padx=8, pady=5)
        self.dialogue_text.pack(expand=True, fill="both")
        intro_msg = f"「{self.current_customer['intro']}」\n\n"
        if self.is_timed_round:
            intro_msg += "⚡【限時急單】請在倒數結束前完成並上菜！\n"
        self.dialogue_text.insert("1.0", intro_msg)
        self.dialogue_text.config(state="disabled")

        right_panel = tk.Frame(self.game_body_bg, bg=self.bg_panel, bd=2, relief="groove", padx=12, pady=8)
        right_panel.pack(side="right", expand=True, fill="both")
        self.panel_frames.append(right_panel)

        serve_box = tk.Frame(right_panel, bg="#FEF3C7", bd=1, relief="solid", padx=10, pady=6)
        serve_box.pack(side="bottom", fill="x", pady=(6, 0))
        self.spotlight_targets["serve_box"] = serve_box

        tk.Label(serve_box, text="🍽️ 擺盤：", font=("Microsoft JhengHei", 10, "bold"), bg="#FEF3C7").pack(side="left")
        self.plate_btns = {}
        for p_name, p_prof in PLATE_PROFILES.items():
            pb = tk.Button(
                serve_box,
                text=p_name,
                font=("Microsoft JhengHei", 9, "bold" if p_name == self.plate_choice else "normal"),
                bg="#F59E0B" if p_name == self.plate_choice else "#FFFBEB",
                fg="white" if p_name == self.plate_choice else "#292524",
                padx=7,
                pady=2,
                cursor="hand2",
                command=lambda n=p_name: self.select_plate(n),
            )
            pb.pack(side="left", padx=2)
            self.bind_hover_tags(pb, p_name, sorted(p_prof["favored_tags"]), p_prof["desc"])
            self.plate_btns[p_name] = pb

        tk.Label(serve_box, text="✍️ 套餐名：", font=("Microsoft JhengHei", 10, "bold"), bg="#FEF3C7").pack(side="left", padx=(6, 2))
        self.combo_name_entry = tk.Entry(serve_box, font=("Microsoft JhengHei", 10), width=13)
        self.combo_name_entry.insert(0, "無菜單饗宴")
        self.combo_name_entry.pack(side="left", padx=(0, 6))

        slot_bar = tk.Frame(right_panel, bg="#FFF7ED", bd=1, relief="solid", padx=10, pady=5)
        slot_bar.pack(side="top", fill="x", pady=(0, 6))
        self.spotlight_targets["slot_bar"] = slot_bar
        tk.Label(slot_bar, text="👉 現在要做：", font=("Microsoft JhengHei", 10, "bold"), fg="#9A3412", bg="#FFF7ED").pack(side="left")

        self.slot_btns = {}
        for slot_name, emoji in [("主食", "🍝"), ("甜品", "🍰"), ("飲料", "🍹")]:
            done_mark = " ✅" if self.completed_slots[slot_name] else ""
            is_curr = (slot_name == self.active_slot)
            btn = tk.Button(
                slot_bar,
                text=f"{emoji} {slot_name}{done_mark}",
                font=("Microsoft JhengHei", 10, "bold"),
                bg="#F59E0B" if is_curr else ("#DCFCE7" if self.completed_slots[slot_name] else "#F5F5F4"),
                fg="white" if is_curr else "#292524",
                padx=10,
                pady=2,
                cursor="hand2",
                command=lambda s=slot_name: self.switch_active_slot(s),
            )
            btn.pack(side="left", padx=5)
            self.slot_btns[slot_name] = btn

        self.slot_action_btn = tk.Button(
            slot_bar,
            text="✅ 標記此道完成",
            font=("Microsoft JhengHei", 9, "bold"),
            bg="#0284C7",
            fg="white",
            padx=9,
            pady=2,
            cursor="hand2",
            command=self.mark_current_slot_done,
        )
        self.slot_action_btn.pack(side="right")
        self.update_slot_action_button()

        kitchen_split = tk.Frame(right_panel, bg=self.bg_panel)
        kitchen_split.pack(side="top", expand=True, fill="both")
        self.panel_frames.append(kitchen_split)

        pot_col = tk.Frame(kitchen_split, bg=self.bg_panel, padx=2)
        pot_col.pack(side="left", expand=True, fill="both", padx=(0, 8))
        self.panel_frames.append(pot_col)

        recipe_card = tk.LabelFrame(
            pot_col,
            text=" 📜 已解鎖料理食譜 ",
            font=("Microsoft JhengHei", 10, "bold"),
            fg=self.bg_header,
            bg="#FFFBEB",
            padx=8,
            pady=5,
        )
        recipe_card.pack(fill="x", pady=(0, 6))
        self.spotlight_targets["recipe_card"] = recipe_card

        self.target_picker_frame = tk.Frame(recipe_card, bg="#FFFBEB")
        self.target_picker_frame.pack(fill="x", pady=(0, 3))

        self.recipe_hint_label = tk.Label(
            recipe_card,
            text="",
            font=("Microsoft JhengHei", 9, "bold"),
            fg="#92400E",
            bg="#FEF3C7",
            padx=8,
            pady=5,
            wraplength=410,
            justify="left",
        )
        self.recipe_hint_label.pack(fill="x")

        self.pot_drop_widget = tk.LabelFrame(
            pot_col,
            text=" 🍲 中央大鍋子（拖曳原料／配料到此；點鍋內物品可取出） ",
            font=("Microsoft JhengHei", 10, "bold"),
            fg=self.bg_header,
            bg="#FFFBEB",
            padx=8,
            pady=6,
        )
        self.pot_drop_widget.pack(expand=True, fill="both")
        self.spotlight_targets["pot_drop_widget"] = self.pot_drop_widget

        pot_visual_box = tk.Frame(self.pot_drop_widget, bg="#FEF3C7", bd=2, relief="ridge", width=200, height=145)
        pot_visual_box.pack(pady=(2, 5))
        pot_visual_box.pack_propagate(False)
        if self.pot_photo:
            tk.Label(pot_visual_box, image=self.pot_photo, bg="#FEF3C7").pack(expand=True)
        else:
            tk.Label(
                pot_visual_box,
                text="🍲\n[中央大鍋子]\n（可放 assets/pot.png）",
                font=("Microsoft JhengHei", 12, "bold"),
                fg="#92400E",
                bg="#FEF3C7",
            ).pack(expand=True)

        self.pot_status_label = tk.Label(
            self.pot_drop_widget,
            text="",
            font=("Microsoft JhengHei", 9, "bold"),
            fg="#15803D",
            bg="#F0FDF4",
            padx=8,
            pady=4,
            wraplength=410,
            justify="center",
        )
        self.pot_status_label.pack(fill="x", pady=(0, 3))

        self.pot_contents_frame = tk.Frame(self.pot_drop_widget, bg="#FFFBEB")
        self.pot_contents_frame.pack(fill="x")

        ing_col = tk.Frame(kitchen_split, bg=self.bg_panel, width=430)
        ing_col.pack(side="right", fill="both", padx=(2, 0))
        ing_col.pack_propagate(False)
        ing_col.grid_rowconfigure(0, weight=1, uniform="half_ing")
        ing_col.grid_rowconfigure(1, weight=1, uniform="half_ing")
        ing_col.grid_columnconfigure(0, weight=1)
        self.panel_frames.append(ing_col)

        self.raw_box = tk.LabelFrame(
            ing_col,
            text=" 🧺 獨立食譜原料區",
            font=("Microsoft JhengHei", 10, "bold"),
            fg=self.bg_header,
            bg=self.bg_panel,
            padx=8,
            pady=4,
        )
        self.raw_box.grid(row=0, column=0, sticky="nsew", pady=(0, 4))
        self.raw_box.grid_propagate(False)
        self.panel_frames.append(self.raw_box)
        self.spotlight_targets["raw_box"] = self.raw_box

        scroll_ctrl = tk.Frame(self.raw_box, bg=self.bg_panel)
        scroll_ctrl.pack(side="top", fill="x", pady=(0, 2))
        self.raw_scroll_hint = tk.Label(
            scroll_ctrl,
            text="按 ▲▼ 切換／瀏覽原料：",
            font=("Microsoft JhengHei", 9, "bold"),
            fg="#57534E",
            bg=self.bg_panel,
        )
        self.raw_scroll_hint.pack(side="left")

        raw_body = tk.Frame(self.raw_box, bg=self.bg_panel)
        raw_body.pack(expand=True, fill="both")
        raw_canvas = tk.Canvas(raw_body, bg=self.bg_panel, highlightthickness=0, width=10, height=10)
        self.raw_ingredients_canvas = raw_canvas

        tk.Button(
            scroll_ctrl,
            text="▼ 往下",
            font=("Microsoft JhengHei", 8, "bold"),
            bg="#E7E5E4",
            fg="#292524",
            padx=6,
            pady=1,
            cursor="hand2",
            command=lambda c=raw_canvas: self.scroll_raw_ingredient_group(c, 1),
        ).pack(side="right", padx=(2, 0))
        tk.Button(
            scroll_ctrl,
            text="▲ 往上",
            font=("Microsoft JhengHei", 8, "bold"),
            bg="#E7E5E4",
            fg="#292524",
            padx=6,
            pady=1,
            cursor="hand2",
            command=lambda c=raw_canvas: self.scroll_raw_ingredient_group(c, -1),
        ).pack(side="right")

        self.raw_grid_holder = tk.Frame(raw_canvas, bg=self.bg_panel)
        self.raw_grid_holder.bind("<Configure>", lambda e, c=raw_canvas: c.configure(scrollregion=c.bbox("all")))
        raw_window = raw_canvas.create_window((0, 0), window=self.raw_grid_holder, anchor="nw")
        raw_canvas.bind(
            "<Configure>",
            lambda event, c=raw_canvas, item=raw_window: c.itemconfigure(item, width=event.width),
        )

        raw_canvas.pack(expand=True, fill="both")

        stage = self.get_topping_unlock_stage()
        top_title_map = {
            "none": " 🔒 額外配料區（第 3 位起開正常配料） ",
            "normal": " ✨ 額外配料區（一般配料已開） ",
            "all": " 🔥 額外配料區（一般＋特殊配料全開） ",
        }
        top_bg = self.bg_panel if stage != "none" else "#F5F5F4"
        self.top_box = tk.LabelFrame(
            ing_col,
            text=top_title_map[stage],
            font=("Microsoft JhengHei", 10, "bold"),
            fg=self.bg_header if stage != "none" else "#78716C",
            bg=top_bg,
            padx=8,
            pady=4,
        )
        self.top_box.grid(row=1, column=0, sticky="nsew", pady=(4, 0))
        self.top_box.grid_propagate(False)
        self.spotlight_targets["top_box"] = self.top_box

        top_ctrl = tk.Frame(self.top_box, bg=top_bg)
        self.top_ctrl = top_ctrl
        top_ctrl.pack(side="top", fill="x", pady=(0, 2))
        tk.Label(
            top_ctrl,
            text="使用 ▲▼ 按鈕瀏覽更多配料：",
            font=("Microsoft JhengHei", 9, "bold"),
            fg="#57534E",
            bg=top_bg,
        ).pack(side="left")

        top_body = tk.Frame(self.top_box, bg=top_bg)
        self.top_body = top_body
        top_body.pack(expand=True, fill="both")
        top_canvas = tk.Canvas(top_body, bg=top_bg, highlightthickness=0, width=10, height=10)
        self.top_canvas = top_canvas

        tk.Button(
            top_ctrl,
            text="▼ 往下",
            font=("Microsoft JhengHei", 8, "bold"),
            bg="#E7E5E4",
            fg="#292524",
            padx=6,
            pady=1,
            cursor="hand2",
            command=lambda c=top_canvas: self.scroll_canvas_by(c, 3),
        ).pack(side="right", padx=(2, 0))
        tk.Button(
            top_ctrl,
            text="▲ 往上",
            font=("Microsoft JhengHei", 8, "bold"),
            bg="#E7E5E4",
            fg="#292524",
            padx=6,
            pady=1,
            cursor="hand2",
            command=lambda c=top_canvas: self.scroll_canvas_by(c, -3),
        ).pack(side="right")

        top_grid = tk.Frame(top_canvas, bg=top_bg)
        self.top_grid = top_grid
        top_grid.bind("<Configure>", lambda e, c=top_canvas: c.configure(scrollregion=c.bbox("all")))
        top_window = top_canvas.create_window((0, 0), window=top_grid, anchor="nw")
        top_canvas.bind(
            "<Configure>",
            lambda event, c=top_canvas, item=top_window: c.itemconfigure(item, width=event.width),
        )

        top_canvas.pack(expand=True, fill="both")

        self.topping_cards = {}
        for idx, (top_name, t_info) in enumerate(EXTRA_TOPPINGS.items()):
            unlocked = self.is_topping_item_unlocked(top_name)
            is_special_tier = (t_info.get("tier") == "special")
            if unlocked:
                label_txt = f"🔥 {top_name}" if is_special_tier else f"🖐 {top_name}"
            else:
                label_txt = "🔒 特殊配料" if is_special_tier else "🔒 未解鎖"

            chip = tk.Label(
                top_grid,
                text=label_txt,
                font=("Microsoft JhengHei", 9, "bold" if unlocked and is_special_tier else "normal"),
                bg="#FFF1F2" if (unlocked and is_special_tier) else ("#FFFFFF" if unlocked else "#E7E5E4"),
                fg="#9F1239" if (unlocked and is_special_tier) else ("#292524" if unlocked else "#A8A29E"),
                padx=7,
                pady=3,
                bd=1,
                relief="raised" if unlocked else "flat",
                cursor="fleur" if unlocked else "arrow",
            )
            chip.grid(row=idx // 2, column=idx % 2, sticky="w", padx=3, pady=3)
            if unlocked:
                self.bind_draggable_item(chip, "topping", top_name)
                kind_desc = {"savory": "鹹食配料", "sweet": "甜食配料", "fruit": "水果配料", "neutral": "萬用中性"}.get(t_info["type"], "")
                tier_desc = "特殊配料" if is_special_tier else "正常配料"
                self.bind_hover_tags(chip, top_name, t_info["tags"], f"{tier_desc}（{kind_desc}）")
            self.topping_cards[top_name] = chip

        self.render_active_slot_workspace()

    def render_dish_showcase(self, dishes):
        self.final_dishes = dishes
        self.final_dish_photos = []
        for widget in self.pot_drop_widget.winfo_children():
            widget.destroy()

        self.pot_drop_widget.config(text="🍽️ 今日完成的三道料理")
        slot_labels = ["🍝 主食", "🍰 甜點", "🍹 飲料"]
        fallback_icons = ["🍝", "🍰", "🍹"]

        for dish, slot_label, fallback_icon in zip(dishes, slot_labels, fallback_icons):
            card = tk.Frame(self.pot_drop_widget, bg="#FFFBEB", bd=1, relief="solid", padx=5, pady=4)
            card.pack(side="left", expand=True, fill="both", padx=3, pady=4)
            tk.Label(
                card,
                text=slot_label,
                font=("Microsoft JhengHei", 10, "bold"),
                fg="#92400E",
                bg="#FFFBEB",
            ).pack(fill="x", pady=(0, 3))

            if dish["is_empty"]:
                tk.Label(
                    card,
                    text="空盤",
                    font=("Microsoft JhengHei", 16, "bold"),
                    fg="#78716C",
                    bg="#FFFBEB",
                ).pack(expand=True, pady=(20, 28))
            else:
                photo = self.load_optional_image(dish["art_key"], (150, 112))
                if photo:
                    tk.Label(card, image=photo, bg="#FFFBEB").pack(pady=(0, 4))
                    self.final_dish_photos.append(photo)
                else:
                    tk.Label(
                        card,
                        text=fallback_icon,
                        font=("Microsoft JhengHei", 36),
                        bg="#FFFBEB",
                    ).pack(expand=True, pady=(8, 12))

            tk.Label(
                card,
                text=dish["final_name"],
                font=("Microsoft JhengHei", 9, "bold"),
                fg="#B91C1C" if dish["is_special"] else ("#0369A1" if dish["is_creative"] else "#292524"),
                bg="#FFFBEB",
                wraplength=150,
                justify="center",
            ).pack(fill="x", pady=(2, 3))
            ingredients = "、".join(dish["dropped_ingredients"]) or "無"
            toppings = "、".join(dish["extra_list"]) or "無"
            tk.Label(
                card,
                text=f"食材：{ingredients}\n額外配料：{toppings}",
                font=("Microsoft JhengHei", 8),
                fg="#57534E",
                bg="#FFFBEB",
                wraplength=150,
                justify="center",
            ).pack(fill="x")

    def switch_active_slot(self, slot_name):
        if self.order_submitted:
            return
        self.sfx.play("click")
        self.hide_bubble_tag()
        self.active_slot = slot_name
        for s, btn in self.slot_btns.items():
            done_mark = " ✅" if self.completed_slots[s] else ""
            is_curr = (s == slot_name)
            btn.config(
                text=f"{'🍝' if s=='主食' else ('🍰' if s=='甜品' else '🍹')} {s}{done_mark}",
                bg="#F59E0B" if is_curr else ("#DCFCE7" if self.completed_slots[s] else "#F5F5F4"),
                fg="white" if is_curr else "#292524",
            )
        self.update_slot_action_button()
        self.render_active_slot_workspace()

    def update_slot_action_button(self):
        if not hasattr(self, "slot_action_btn") or not self.slot_action_btn.winfo_exists():
            return

        if self.order_submitted:
            self.slot_action_btn.config(
                text="➡️ 迎接下一位客人",
                bg=self.accent_gold,
                state="normal",
                command=self.next_customer,
            )
        elif all(self.completed_slots.values()):
            self.slot_action_btn.config(
                text="🔔 全部完成並上菜！",
                bg=self.accent_green,
                state="normal",
                command=self.submit_order,
            )
        elif self.completed_slots[self.active_slot]:
            self.slot_action_btn.config(
                text="✅ 此道已完成",
                bg="#78716C",
                state="disabled",
                command=self.mark_current_slot_done,
            )
        else:
            self.slot_action_btn.config(
                text="✅ 標記此道完成",
                bg="#0284C7",
                state="normal",
                command=self.mark_current_slot_done,
            )

    def mark_current_slot_done(self):
        if self.order_submitted:
            return
        if self.completed_slots[self.active_slot]:
            return
        self.sfx.play("click")
        self.completed_slots[self.active_slot] = True
        order = ["主食", "甜品", "飲料"]
        cur_idx = order.index(self.active_slot)
        for offset in range(1, 4):
            nxt = order[(cur_idx + offset) % 3]
            if not self.completed_slots[nxt]:
                self.switch_active_slot(nxt)
                return
        self.switch_active_slot(self.active_slot)

    def get_recipe_dict_for_active_slot(self):
        if self.active_slot == "主食":
            return MAIN_COURSE_RECIPES
        elif self.active_slot == "甜品":
            return DESSERT_RECIPES
        return DRINK_RECIPES

    def _add_main_picker_choice_row(self, parent, title, choices, selected, command, disabled_choices=()):
        row = tk.Frame(parent, bg="#FFFBEB")
        row.pack(fill="x", anchor="w", pady=1)
        tk.Label(
            row,
            text=f"{title}：",
            font=("Microsoft JhengHei", 9, "bold"),
            fg="#92400E",
            bg="#FFFBEB",
        ).pack(side="left")

        for choice in choices:
            is_selected = choice == selected
            is_disabled = choice in disabled_choices
            tk.Button(
                row,
                text=f"🔒 {choice}" if is_disabled else choice,
                font=("Microsoft JhengHei", 8, "bold" if is_selected else "normal"),
                bg="#E7E5E4" if is_disabled else ("#F59E0B" if is_selected else "#FFFFFF"),
                fg="#78716C" if is_disabled else ("white" if is_selected else "#292524"),
                state="disabled" if is_disabled else "normal",
                padx=6,
                pady=1,
                cursor="arrow" if is_disabled else "hand2",
                command=None if is_disabled else lambda value=choice: command(value),
            ).pack(side="left", padx=2)

    def _get_unlocked_main_recipe_names(self, category=None):
        names = self.get_unlocked_recipe_names("主食")
        return [
            name for name in names
            if category is None or MAIN_COURSE_RECIPES[name]["category"] == category
        ]

    def render_main_recipe_picker(self, slot_state):
        picker = slot_state["picker"]
        category_names = ["義大利麵", "壽司", "日式麵食"]
        unlocked_names = self._get_unlocked_main_recipe_names()
        unlocked_categories = {
            MAIN_COURSE_RECIPES[name]["category"] for name in unlocked_names
        }
        self._add_main_picker_choice_row(
            self.target_picker_frame,
            "主食種類",
            category_names,
            picker["category"],
            self.select_main_recipe_category,
            set(category_names) - unlocked_categories,
        )

        category = picker["category"]
        if category not in unlocked_categories:
            tk.Label(
                self.target_picker_frame,
                text="主食配方會隨營業進度逐步解鎖。",
                font=("Microsoft JhengHei", 9),
                fg="#57534E",
                bg="#FFFBEB",
            ).pack(anchor="w", pady=2)
            return "請選擇已解鎖的主食種類"

        if category == "義大利麵":
            pasta_names = self._get_unlocked_main_recipe_names("義大利麵")
            sauces = list(dict.fromkeys(
                MAIN_COURSE_RECIPES[name]["ingredients"][0] for name in pasta_names
            ))
            self._add_main_picker_choice_row(
                self.target_picker_frame,
                "1. 醬料",
                sauces,
                picker["sauce"],
                lambda value: self.select_main_recipe_option("sauce", value),
            )
            if picker["step"] >= 1:
                proteins = [
                    protein for protein in PASTA_PROTEIN_CHOICES
                    if any(
                        MAIN_COURSE_RECIPES[name]["ingredients"][0] == picker["sauce"]
                        and MAIN_COURSE_RECIPES[name]["ingredients"][1] == protein
                        for name in pasta_names
                    )
                ]
                self._add_main_picker_choice_row(
                    self.target_picker_frame,
                    "2. 主配料",
                    proteins,
                    picker["protein"],
                    lambda value: self.select_main_recipe_option("protein", value),
                )
            if picker["step"] >= 2:
                self._add_main_picker_choice_row(
                    self.target_picker_frame,
                    "3. 麵體",
                    PASTA_SHAPES,
                    picker["pasta_shape"],
                    lambda value: self.select_main_recipe_option("pasta_shape", value),
                )
            step_names = ["醬料", "主配料", "麵體"]
            return (
                f"已選麵體：{picker['pasta_shape']}"
                if picker["step"] == 3
                else f"下一步選擇{step_names[picker['step']]}"
            )

        if category == "壽司":
            sushi_names = self._get_unlocked_main_recipe_names("壽司")
            fish_choices = [
                fish for fish, types in SUSHI_RECIPE_OPTIONS.items()
                if any(name in sushi_names for name in types.values())
            ]
            self._add_main_picker_choice_row(
                self.target_picker_frame,
                "1. 魚種",
                fish_choices,
                picker["fish"],
                lambda value: self.select_main_recipe_option("fish", value),
            )
            if picker["step"] >= 1:
                sushi_types = [
                    sushi_type
                    for sushi_type, name in SUSHI_RECIPE_OPTIONS[picker["fish"]].items()
                    if name in sushi_names
                ]
                self._add_main_picker_choice_row(
                    self.target_picker_frame,
                    "2. 種類",
                    sushi_types,
                    picker["sushi_type"],
                    lambda value: self.select_main_recipe_option("sushi_type", value),
                )
            return (
                f"已選{picker['fish']}・{picker['sushi_type']}"
                if picker["step"] == 2
                else ("下一步選擇種類" if picker["step"] == 1 else "下一步選擇魚種")
            )

        if category == "日式麵食":
            ramen_recipes = {
                name: recipe
                for name, recipe in MAIN_COURSE_RECIPES.items()
                if name in self._get_unlocked_main_recipe_names("日式麵食")
            }
            noodles = list(dict.fromkeys(recipe["ingredients"][0] for recipe in ramen_recipes.values()))
            self._add_main_picker_choice_row(
                self.target_picker_frame,
                "1. 麵體",
                noodles,
                picker["noodle"],
                lambda value: self.select_main_recipe_option("noodle", value),
            )
            if picker["step"] >= 1:
                broths = list(dict.fromkeys(
                    recipe["ingredients"][1]
                    for recipe in ramen_recipes.values()
                    if picker["noodle"] in recipe["ingredients"]
                ))
                self._add_main_picker_choice_row(
                    self.target_picker_frame,
                    "2. 湯頭",
                    broths,
                    picker["broth"],
                    lambda value: self.select_main_recipe_option("broth", value),
                )
            return (
                f"已選麵體：{picker['noodle']}・湯頭：{picker['broth']}"
                if picker["step"] == 2
                else ("下一步選擇湯頭" if picker["step"] == 1 else "下一步選擇麵體")
            )

        tk.Label(
            self.target_picker_frame,
            text="先選主食種類，再依序選擇配方。",
            font=("Microsoft JhengHei", 9),
            fg="#57534E",
            bg="#FFFBEB",
        ).pack(anchor="w", pady=2)
        return "請先選主食種類"

    def select_main_recipe_category(self, category):
        if self.order_submitted:
            return
        available_recipes = self._get_unlocked_main_recipe_names(category)
        if not available_recipes:
            return
        picker = self.slot_state["主食"]["picker"]
        if category == picker["category"]:
            return

        self.sfx.play("click")
        self.hide_bubble_tag()
        picker.update(MAIN_PICKER_DEFAULTS)
        picker["category"] = category
        self.slot_state["主食"]["target"] = available_recipes[0]
        self.render_active_slot_workspace()

    def select_main_recipe_option(self, field, value):
        if self.order_submitted:
            return
        slot_state = self.slot_state["主食"]
        picker = slot_state["picker"]
        category = picker["category"]
        if picker.get(field) == value:
            return
        unlocked_names = set(self._get_unlocked_main_recipe_names())

        self.sfx.play("click")
        self.hide_bubble_tag()
        recipe_name = None

        if category == "義大利麵":
            if field == "sauce":
                recipe_name = next(
                    (
                        name for name in self._get_unlocked_main_recipe_names("義大利麵")
                        if MAIN_COURSE_RECIPES[name]["ingredients"][0] == value
                    ),
                    None,
                )
                if recipe_name is None:
                    raise ValueError(f"尚未解鎖此義大利麵醬料：{value}")
                picker.update({"sauce": value, "protein": None, "pasta_shape": None, "step": 1})
            elif field == "protein" and picker["step"] >= 1:
                recipe_name = next(
                    (
                        name for name in self._get_unlocked_main_recipe_names("義大利麵")
                        if MAIN_COURSE_RECIPES[name]["ingredients"][0] == picker["sauce"]
                        and MAIN_COURSE_RECIPES[name]["ingredients"][1] == value
                    ),
                    None,
                )
                if recipe_name is None:
                    raise ValueError(f"尚未解鎖此義大利麵主配料：{value}")
                picker.update({"protein": value, "pasta_shape": None, "step": 2})
            elif field == "pasta_shape" and picker["step"] >= 2:
                recipe_name = f"{picker['sauce']}＋{picker['protein']}義大利麵"
                picker.update({"pasta_shape": value, "step": 3})
        elif category == "壽司":
            if field == "fish":
                recipe_name = next(
                    (name for name in SUSHI_RECIPE_OPTIONS[value].values() if name in unlocked_names),
                    None,
                )
                if recipe_name is None:
                    raise ValueError(f"尚未解鎖此壽司魚種：{value}")
                picker.update({"fish": value, "sushi_type": None, "step": 1})
            elif field == "sushi_type" and picker["step"] >= 1:
                recipe_name = SUSHI_RECIPE_OPTIONS[picker["fish"]][value]
                if recipe_name not in unlocked_names:
                    raise ValueError(f"尚未解鎖此壽司種類：{value}")
                picker.update({"sushi_type": value, "step": 2})
        elif category == "日式麵食":
            if field == "noodle":
                recipe_name = next(
                    (
                        name for name in self._get_unlocked_main_recipe_names("日式麵食")
                        if value in MAIN_COURSE_RECIPES[name]["ingredients"]
                    ),
                    None,
                )
                if recipe_name is None:
                    raise ValueError(f"尚未解鎖此日式麵食麵體：{value}")
                picker.update({"noodle": value, "broth": None, "step": 1})
            elif field == "broth" and picker["step"] >= 1:
                recipe_name = next(
                    (
                        name for name in self._get_unlocked_main_recipe_names("日式麵食")
                        if picker["noodle"] in MAIN_COURSE_RECIPES[name]["ingredients"]
                        and value in MAIN_COURSE_RECIPES[name]["ingredients"]
                    ),
                    None,
                )
                if recipe_name is None:
                    raise ValueError(f"尚未解鎖此日式麵食湯頭：{value}")
                picker.update({"broth": value, "step": 2})

        if recipe_name is None or recipe_name not in MAIN_COURSE_RECIPES:
            raise ValueError(f"找不到符合目前選擇的主食食譜：{category}／{field}／{value}")
        if recipe_name not in unlocked_names:
            raise ValueError(f"主食食譜尚未解鎖：{recipe_name}")
        slot_state["target"] = recipe_name

        self.render_active_slot_workspace()

    def select_target_recipe(self, recipe_name):
        if self.order_submitted:
            return
        self.sfx.play("click")
        self.hide_bubble_tag()
        self.slot_state[self.active_slot]["target"] = recipe_name
        self.render_active_slot_workspace()

    def drop_ingredient_into_pot(self, ing_name):
        self.sfx.play("drop_pot")
        ing_list = self.slot_state[self.active_slot]["ingredients"]
        if ing_name not in ing_list:
            ing_list.append(ing_name)
        self.refresh_cooking_zone_display()

    def remove_ingredient_from_pot(self, ing_name):
        self.sfx.play("remove_pot")
        ing_list = self.slot_state[self.active_slot]["ingredients"]
        if ing_name in ing_list:
            ing_list.remove(ing_name)
        self.refresh_cooking_zone_display()

    def drop_topping_into_pot(self, top_name):
        self.sfx.play("drop_pot")
        top_list = self.slot_state[self.active_slot]["toppings"]
        if top_name not in top_list:
            top_list.append(top_name)
        self.refresh_cooking_zone_display()

    def remove_topping_from_pot(self, top_name):
        self.sfx.play("remove_pot")
        top_list = self.slot_state[self.active_slot]["toppings"]
        if top_name in top_list:
            top_list.remove(top_name)
        self.refresh_cooking_zone_display()

    def _populate_ingredient_chips(self, parent_frame, ing_dict, cols=3):
        for idx, (ing_name, ing_info) in enumerate(ing_dict.items()):
            extra_tip = "（可替代牛奶基底，避開奶製品忌口）" if ing_name == "燕麥奶" else "拖曳進鍋子湊食譜或做創意融合"
            chip = tk.Label(
                parent_frame,
                text=f"🧺 {ing_name}",
                font=("Microsoft JhengHei", 9),
                bg="#FFFFFF",
                fg="#292524",
                padx=6,
                pady=2,
                bd=1,
                relief="raised",
                cursor="fleur",
            )
            chip.grid(row=idx // cols, column=idx % cols, sticky="w", padx=3, pady=2)
            self.bind_draggable_item(chip, "ingredient", ing_name)
            self.bind_hover_tags(chip, ing_name, ing_info["tags"], extra_tip)

    def render_active_slot_workspace(self):
        for w in self.target_picker_frame.winfo_children():
            w.destroy()
        self.raw_ingredient_sections = []
        self.raw_ingredient_section_index = 0
        self.raw_scroll_hint.config(
            text="按 ▲▼ 切換麵／醬／主配料區："
            if self.active_slot == "主食"
            else "按 ▲▼ 瀏覽原料："
        )

        recipe_dict = self.get_recipe_dict_for_active_slot()
        unlocked_names = self.get_unlocked_recipe_names(self.active_slot)
        cur_state = self.slot_state[self.active_slot]
        if cur_state["target"] not in unlocked_names:
            cur_state["target"] = unlocked_names[0]
            if self.active_slot == "主食":
                cur_state["picker"] = MAIN_PICKER_DEFAULTS.copy()
        target_name = cur_state["target"]

        main_picker_status = None
        if self.active_slot == "主食":
            main_picker_status = self.render_main_recipe_picker(cur_state)
        else:
            for idx, r_name in enumerate(unlocked_names):
                r_info = recipe_dict[r_name]
                b = tk.Button(
                    self.target_picker_frame,
                    text=r_name,
                    font=("Microsoft JhengHei", 9, "bold" if r_name == target_name else "normal"),
                    bg="#F59E0B" if r_name == target_name else "#FFFFFF",
                    fg="white" if r_name == target_name else "#292524",
                    padx=8,
                    pady=2,
                    cursor="hand2",
                    command=lambda n=r_name: self.select_target_recipe(n),
                )
                b.grid(row=idx // 3, column=idx % 3, sticky="w", padx=3, pady=2)
                self.bind_hover_tags(b, r_name, r_info["tags"], f"基礎食譜：{format_recipe_ingredients(r_info)}")

    #    locked_count = len(recipe_dict) - len(unlocked_names)
    #    lock_note = (
    #        f"（已解鎖 {len(unlocked_names)}/{len(recipe_dict)} 道主食）"
    #        if self.active_slot == "主食"
    #        else (f"（另有 {locked_count} 道隨進度解鎖）" if locked_count > 0 else "（本類已全開）")
    #    )
        target_recipe = recipe_dict[target_name]
        needed_list = target_recipe["ingredients"]
        milk_sub_hint = "（提示：如客人不吃奶製品，可以試試另一種材料呦）" if "牛奶基底" in needed_list else ""
        selection_hint = (
            f"｜主食選擇：{main_picker_status}；食材仍需拖入鍋中"
            if main_picker_status is not None
            else ""
        )
        self.recipe_hint_label.config(
            text=f"📖 目標【{target_name}】需：{format_recipe_ingredients(target_recipe)}  {milk_sub_hint}{selection_hint}"
        )

        for w in self.raw_grid_holder.winfo_children():
            w.destroy()

        if self.active_slot == "主食":
            self.raw_box.config(text=" 🧺 主食獨立原料區（分格：麵/飯、醬/湯、主配料） ")
            for grp_title, grp_items in MAIN_INGREDIENT_GROUPS.items():
                grp_box = tk.LabelFrame(
                    self.raw_grid_holder,
                    text=f" {grp_title} ",
                    font=("Microsoft JhengHei", 9, "bold"),
                    fg="#9A3412",
                    bg="#FFFBEB",
                    padx=6,
                    pady=3,
                )
                grp_box.pack(fill="x", pady=(0, 4))
                self.raw_ingredient_sections.append(grp_box)
                grid_inner = tk.Frame(grp_box, bg="#FFFBEB")
                grid_inner.pack(fill="x")
                self._populate_ingredient_chips(grid_inner, grp_items, cols=3)
        elif self.active_slot == "甜品":
            self.raw_box.config(text=" 🧺 甜品獨立原料區")
            grid_inner = tk.Frame(self.raw_grid_holder, bg=self.bg_panel)
            grid_inner.pack(fill="x")
            self._populate_ingredient_chips(grid_inner, DESSERT_INGREDIENTS, cols=3)
        else:
            self.raw_box.config(text=" 🧺 飲料獨立原料區 ")
            grid_inner = tk.Frame(self.raw_grid_holder, bg=self.bg_panel)
            grid_inner.pack(fill="x")
            self._populate_ingredient_chips(grid_inner, DRINK_INGREDIENTS, cols=3)

        self.raw_ingredients_canvas.yview_moveto(0)
        self.refresh_cooking_zone_display()

    def refresh_cooking_zone_display(self):
        cur_state = self.slot_state[self.active_slot]
        target_name = cur_state["target"]
        ings = cur_state["ingredients"]
        tops = cur_state["toppings"]
        picker = cur_state.get("picker", {})
        selected_pasta_shape = (
            picker.get("pasta_shape")
            if self.active_slot == "主食"
            and picker.get("category") == "義大利麵"
            and picker.get("step") == 3
            else None
        )

        check = match_recipe_from_pot(self.active_slot, target_name, ings, selected_pasta_shape)
        res = build_dish_result(self.active_slot, target_name, ings, tops, selected_pasta_shape)

        if check["is_complete"] and not res["is_special"]:
            sub_txt = "（已用燕麥奶替換牛奶基底）" if check["used_oat_milk_sub"] else ""
            self.pot_status_label.config(
                text=f"✅ 成品就緒：{res['final_name']}{sub_txt}",
                fg="#0369A1" if res["is_creative"] else "#15803D",
                bg="#E0F2FE" if res["is_creative"] else "#F0FDF4",
            )
        elif res["is_special"]:
            self.pot_status_label.config(
                text=f"⚠️ 風險提示：{res['final_name']}",
                fg="#B91C1C",
                bg="#FEE2E2",
            )
        else:
            miss_txt = f"尚缺基礎原料：{'、'.join(check['missing'])}" if check["missing"] else "基礎原料已齊"
            self.pot_status_label.config(
                text=f"⏳ 半成品狀態（{miss_txt}）",
                fg="#92400E",
                bg="#FEF3C7",
            )

        for w in self.pot_contents_frame.winfo_children():
            w.destroy()

        if not ings and not tops:
            tk.Label(self.pot_contents_frame, text="鍋內目前空空如也（從右邊拖曳原料或配料進來）", font=("Microsoft JhengHei", 9), fg="#78716C", bg="#FFFBEB").pack()
        else:
            def render_removable_items(title, items, bg, fg, remove_item):
                group = tk.Frame(self.pot_contents_frame, bg="#FFFBEB")
                group.pack(fill="x", pady=1)
                tk.Label(
                    group,
                    text=title,
                    font=("Microsoft JhengHei", 9, "bold"),
                    bg="#FFFBEB",
                ).pack(anchor="w")
                buttons = tk.Frame(group, bg="#FFFBEB")
                buttons.pack(fill="x")
                for index, item in enumerate(items):
                    tk.Button(
                        buttons,
                        text=f"{item} ✕",
                        font=("Microsoft JhengHei", 8, "bold"),
                        bg=bg,
                        fg=fg,
                        padx=6,
                        pady=1,
                        cursor="hand2",
                        command=lambda selected=item: remove_item(selected),
                    ).grid(row=index // 2, column=index % 2, sticky="w", padx=2, pady=1)

            if ings:
                render_removable_items(
                    "鍋內原料（點一下取出）：",
                    ings,
                    "#DBEAFE",
                    "#1E3A8A",
                    self.remove_ingredient_from_pot,
                )

            if tops:
                render_removable_items(
                    "鍋內加料（點一下取出）：",
                    tops,
                    "#FDE68A",
                    "#9A3412",
                    self.remove_topping_from_pot,
                )

        self.refresh_topping_cards(tops)

    def refresh_topping_cards(self, selected_toppings=None):
        if not hasattr(self, "topping_cards") or not hasattr(self, "top_box"):
            return

        stage = self.get_topping_unlock_stage()
        top_title_map = {
            "none": " 🔒 額外配料區（第 3 位起開正常配料） ",
            "normal": " ✨ 額外配料區（一般配料已開） ",
            "all": " 🔥 額外配料區（一般＋特殊配料全開） ",
        }
        top_bg = self.bg_panel if stage != "none" else "#F5F5F4"
        self.top_box.config(
            text=top_title_map[stage],
            fg=self.bg_header if stage != "none" else "#78716C",
            bg=top_bg,
        )
        for panel in (
            self.top_ctrl,
            self.top_body,
            self.top_canvas,
            self.top_grid,
        ):
            panel.config(bg=top_bg)

        tops = selected_toppings if selected_toppings is not None else []
        for name, chip in self.topping_cards.items():
            topping = EXTRA_TOPPINGS[name]
            unlocked = self.is_topping_item_unlocked(name)
            is_special_tier = topping.get("tier") == "special"
            if unlocked:
                chip.config(
                    text=f"🔥 {name}" if is_special_tier else f"🖐 {name}",
                    font=("Microsoft JhengHei", 9, "bold" if is_special_tier else "normal"),
                    cursor="fleur",
                )
                self.bind_draggable_item(chip, "topping", name)
                kind_desc = {
                    "savory": "鹹食配料",
                    "sweet": "甜食配料",
                    "fruit": "水果配料",
                    "neutral": "萬用中性",
                }.get(topping.get("type"), "")
                tier_desc = "特殊配料" if is_special_tier else "正常配料"
                self.bind_hover_tags(
                    chip,
                    name,
                    topping["tags"],
                    f"{tier_desc}（{kind_desc}）",
                )
                if name in tops:
                    chip.config(bg="#FDE68A", fg="#9A3412", relief="sunken")
                elif is_special_tier:
                    chip.config(bg="#FFF1F2", fg="#9F1239", relief="raised")
                else:
                    chip.config(bg="#FFFFFF", fg="#292524", relief="raised")
            else:
                if self.bubble_active_widget is chip:
                    self.hide_bubble_tag(chip)
                for sequence in ("<ButtonPress-1>", "<Enter>", "<Motion>", "<Leave>"):
                    chip.unbind(sequence)
                chip.config(
                    text="🔒 特殊配料" if is_special_tier else "🔒 未解鎖",
                    font=("Microsoft JhengHei", 9),
                    bg="#E7E5E4",
                    fg="#A8A29E",
                    relief="flat",
                    cursor="arrow",
                )

    def select_plate(self, name):
        self.sfx.play("click")
        self.plate_choice = name
        for n, pb in self.plate_btns.items():
            pb.config(
                bg="#F59E0B" if n == name else "#FFFBEB",
                fg="white" if n == name else "#292524",
                font=("Microsoft JhengHei", 9, "bold" if n == name else "normal"),
            )

    # -----------------------------------------------------------------
    # 限時倒數與上菜結算
    # -----------------------------------------------------------------
    def tick_timer(self):
        if not self.is_timed_round or self.timer_paused:
            return
        if self.remaining_seconds > 0:
            self.timer_label.config(text=f"⏰ {self.remaining_seconds}s")
            self.remaining_seconds -= 1
            self.timer_after_id = self.root.after(1000, self.tick_timer)
        else:
            self.timer_label.config(text="⏰ 時間到！")
            self.handle_timeout()

    def handle_timeout(self):
        self.stop_timer()
        self.clear_spotlight_guide()
        self.hide_bubble_tag()
        self.cleanup_drag_ghost(destroy=False)
        self.sfx.play("timeout")
        self.set_customer_portrait("dislike")
        self.total_guests_served += 1
        self.show_game_dialog(
            "客人氣到走人了！天啊！",
            f"💢 {self.current_customer['name']} 等太久直接拍桌走人了！\n「慢吞吞的，我不吃了！」\n\n本回合得分：0 分",
            warning=True,
        )
        self.next_customer()

    def submit_order(self):
        self.clear_spotlight_guide()
        self.hide_bubble_tag()
        self.cleanup_drag_ghost(destroy=False)
        if not all(self.completed_slots.values()):
            self.show_game_dialog(
                "尚未確認完成",
                "請先分別標記主食、甜品和飲料完成再上菜。",
            )
            return
        m_st = self.slot_state["主食"]
        d_st = self.slot_state["甜品"]
        dr_st = self.slot_state["飲料"]

        main_picker = m_st.get("picker", {})
        selected_pasta_shape = (
            main_picker.get("pasta_shape")
            if main_picker.get("category") == "義大利麵" and main_picker.get("step") == 3
            else None
        )
        main_dish = build_dish_result(
            "主食",
            m_st["target"],
            m_st["ingredients"],
            m_st["toppings"],
            selected_pasta_shape,
        )
        dessert_dish = build_dish_result("甜品", d_st["target"], d_st["ingredients"], d_st["toppings"])
        drink_dish = build_dish_result("飲料", dr_st["target"], dr_st["ingredients"], dr_st["toppings"])

        combo_sig = (main_dish["signature"], dessert_dish["signature"], drink_dish["signature"])
        if self.forbid_duplicate and combo_sig in self.used_combos:
            self.sfx.play("hell_dish")
            self.show_game_dialog(
                "組合重複提醒",
                "❌ 本關卡／本日規定不能端出完全相同的料理組合！\n請稍微更換料理或原料／配料再上菜喔～",
                warning=True,
            )
            return

        self.stop_timer()
        self.order_submitted = True
        if self.forbid_duplicate:
            self.used_combos.append(combo_sig)

        for d_res in (main_dish, dessert_dish, drink_dish):
            if d_res["is_special"]:
                self.unlocked_hell.add(d_res["final_name"])
            elif d_res["is_creative"]:
                self.unlocked_creative.add(d_res["final_name"])
            elif d_res["is_complete"]:
                self.unlocked_dishes.add(d_res["base_name"])

            for tp in d_res["extra_list"]:
                self.unlocked_toppings.add(tp)

        combo_name = self.combo_name_entry.get().strip() or "神仙美味"
        dishes = [main_dish, dessert_dish, drink_dish]
        round_score, feedback_report = evaluate_full_combo(
            combo_name,
            dishes,
            self.current_customer,
            plate_choice=self.plate_choice,
            weather_info=self.weather_info,
            trend_answer=self.trend_answer,
        )
        hit_customer_dislike = any(
            dislike in dish["keywords"]
            for dish in dishes
            for dislike in self.current_customer["dislikes"]
        )
        current_score = (
            self.endless_cumulative_score
            if self.current_level == 5
            else self.level_scores.get(self.current_level, 0)
        )
        score_after_order = current_score + round_score
        self.set_customer_portrait(
            "like"
            if round_score > 0 and score_after_order > 0 and not hit_customer_dislike
            else "dislike"
        )

        any_hell = any(d["is_special"] for d in dishes)
        self.sfx.play("hell_dish" if (any_hell or round_score <= 0) else "serve_success")

        self._add_score(round_score)
        self.total_guests_served += 1
        self.score_label.config(text=self._format_level_score_display())

        self.render_dish_showcase(dishes)

        self.dialogue_text.config(state="normal")
        self.dialogue_text.delete("1.0", "end")
        result_text = (
            f"🍽️ 上菜：【{combo_name}】（{self.plate_choice}）\n"
            f"{'-' * 24}\n"
            f"{feedback_report}\n"
            f"{'-' * 24}\n"
            f"📊 本回合獲得：{round_score} 分！"
        )
        self.dialogue_text.insert("1.0", result_text)
        self.dialogue_text.config(state="disabled")

        self.update_slot_action_button()

    # -----------------------------------------------------------------
    # 畫面三：最終營業榮譽結算畫面
    # -----------------------------------------------------------------
    def show_final_summary(self):
        self.sfx.play("serve_success")
        self.clear_window()
        self.current_screen = "summary"
        self.panel_frames = []

        self.summary_bg = tk.Frame(self.root, bg=self.bg_main)
        self.summary_bg.pack(expand=True, fill="both", padx=80, pady=36)

        tk.Label(self.summary_bg, text="🏆 營業總結算榮譽榜 🏆", font=("Microsoft JhengHei", 28, "bold"), fg=self.bg_header, bg=self.bg_main).pack(pady=(6, 14))

        card = tk.Frame(self.summary_bg, bg=self.bg_panel, bd=3, relief="ridge", padx=40, pady=24)
        card.pack()
        self.panel_frames.append(card)

        display_pts = self.endless_cumulative_score if self.current_level == 5 else self.level_scores.get(self.current_level, 0)
        if display_pts >= 500:
            rank_title = "🌟 傳說級米其林料理殿堂"
        elif display_pts >= 300:
            rank_title = "🥇 排隊名店・Foodie們大推的優質好店"
        elif display_pts >= 200:
            rank_title = "🥈 社區人氣小館・溫暖人心的好味道"
        else:
            rank_title = "🍳 充滿實驗精神的新手料理實驗室"

        summary_lines = [
            f"🏠 餐廳招牌：【{self.shop_name}】",
            f"👨‍🍳 負責主廚：{self.player_name}",
            f"📅 本次結算關卡：第 {self.current_level} 關" + (f"（無限模式第 {self.endless_day} 天）" if self.current_level == 5 else ""),
            f"👥 本次接待客人：{self.total_guests_served} 位",
            f"💰 本次關卡得分：{display_pts} 分",
            f"🏅 各關最高分：第1關 {self.level_best_scores[1]}｜第2關 {self.level_best_scores[2]}｜第3關 {self.level_best_scores[3]}｜第4關 {self.level_best_scores[4]}｜無限累計 {self.endless_cumulative_score}（最高 {self.endless_best_score}）",
            f"🎖️ 獲得稱號：{rank_title}",
        ]

        for line in summary_lines:
            tk.Label(card, text=line, font=("Microsoft JhengHei", 13, "bold"), fg=self.text_dark, bg=self.bg_panel, anchor="w", wraplength=760, justify="left").pack(fill="x", pady=4)

        btn_row = tk.Frame(self.summary_bg, bg=self.bg_main)
        btn_row.pack(pady=18)

        tk.Button(btn_row, text="🔄 返回主選單", font=("Microsoft JhengHei", 13, "bold"), bg=self.accent_green, fg="white", padx=22, pady=8, cursor="hand2", command=self.show_start_screen).pack(side="left", padx=10)
        tk.Button(btn_row, text="☰ 開啟功能選單", font=("Microsoft JhengHei", 13, "bold"), bg="#0369A1", fg="white", padx=22, pady=8, cursor="hand2", command=lambda: self.toggle_inline_panel("menu")).pack(side="left", padx=10)

if __name__ == "__main__":
    root = tk.Tk()
    app = SoundEnabledKitchenApp(root)
    root.mainloop()
