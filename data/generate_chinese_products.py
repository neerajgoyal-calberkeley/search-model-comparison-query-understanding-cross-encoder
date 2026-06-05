"""
Generator for 5,000 Mandarin Chinese ecommerce product records.
Produces data/products_zh.json and data/products_zh_summary.json

IDs: zh_00001 – zh_05000
Categories: electronics, fashion, home_goods, sports, beauty (1,000 each)
Currency: CNY (Chinese Yuan / RMB)
Language: Simplified Chinese text throughout name, description, subcategory, tags
"""

import json
import random
from collections import defaultdict
from pathlib import Path

random.seed(2024)

# ─── shared helpers ───────────────────────────────────────────────────────────

COLORS_ZH = [
    "黑色", "白色", "红色", "蓝色", "绿色", "黄色", "橙色", "紫色",
    "粉色", "灰色", "米色", "藏青色", "天蓝色", "薄荷绿", "棕色", "象牙色",
    "金色", "银色", "卡其色", "酒红色", "珊瑚色", "深蓝色", "浅灰色", "橄榄绿",
]

RATINGS = [3.5, 3.6, 3.7, 3.8, 3.9, 4.0, 4.1, 4.2, 4.3, 4.4, 4.5, 4.6, 4.7, 4.8, 4.9, 5.0]
RATING_WEIGHTS = [1, 1, 2, 3, 4, 6, 8, 10, 10, 9, 8, 7, 5, 4, 2, 1]


def rand_rating():
    return random.choices(RATINGS, weights=RATING_WEIGHTS)[0]


def rand_reviews():
    return random.choices(
        population=list(range(10, 100000, 10)),
        weights=[max(1, 100000 - v) for v in range(10, 100000, 10)],
    )[0]


def rand_bool(p_true=0.85):
    return random.random() < p_true


# ─── 电子产品 (Electronics) ───────────────────────────────────────────────────

ELEC_BRANDS = [
    "小米", "华为", "联想", "苹果", "三星", "OPPO", "vivo", "一加",
    "索尼", "飞利浦", "松下", "大疆", "海信", "创维", "TCL",
    "戴尔", "惠普", "华硕", "微软", "罗技", "博朗", "JBL", "漫步者",
]

ELEC_SUBCATS = {
    "智能手机": {
        "names": [
            "旗舰智能手机", "5G折叠屏手机", "大屏拍照手机", "轻薄游戏手机",
            "长续航智能手机", "双卡双待手机", "高刷新率旗舰机", "影像旗舰手机",
        ],
        "prices": (999, 9999),
        "attrs": {
            "颜色": COLORS_ZH[:12],
            "存储容量": ["128GB", "256GB", "512GB", "1TB"],
            "屏幕尺寸": ["6.1英寸", "6.4英寸", "6.7英寸", "6.9英寸"],
        },
        "tags": ["智能手机", "手机", "5G手机", "旗舰手机", "拍照手机", "Android", "折叠屏"],
        "desc_templates": [
            "{brand}{name}搭载{processor}处理器，性能强劲，多任务处理流畅无阻。"
            "配备{camera}MP超清主摄镜头，支持光学防抖，夜景拍照效果出色。"
            "{battery}mAh大容量电池配合{charging}W快充，满足全天使用需求。",
        ],
        "desc_vars": {
            "processor": ["骁龙8 Gen 3", "天玑9300", "麒麟9010", "苹果A17 Pro"],
            "camera": ["50", "64", "108", "200"],
            "battery": ["4500", "5000", "5500", "6000"],
            "charging": ["67", "90", "120", "240"],
        },
    },
    "笔记本电脑": {
        "names": [
            "轻薄商务笔记本", "游戏本", "全能创作本", "学生笔记本",
            "二合一平板笔记本", "超薄办公本", "高性能工作站笔记本",
        ],
        "prices": (2999, 9999),
        "attrs": {
            "颜色": ["深空灰", "银色", "黑色", "白色", "蓝色"],
            "内存": ["8GB", "16GB", "32GB", "64GB"],
            "存储": ["256GB SSD", "512GB SSD", "1TB SSD", "2TB SSD"],
        },
        "tags": ["笔记本", "电脑", "办公电脑", "游戏本", "轻薄本", "学生电脑", "商务本"],
        "desc_templates": [
            "{brand}{name}采用{cpu}处理器，搭配{ram}内存，轻松应对多任务办公。"
            "{display}英寸{panel}屏幕色彩还原真实，长时间使用不易疲劳。"
            "仅重{weight}kg，便携设计让您随时随地高效办公。",
        ],
        "desc_vars": {
            "cpu": ["Intel Core i7-13700H", "AMD Ryzen 7 7840HS", "Apple M3 Pro", "Intel Core i9-13900H"],
            "ram": ["16GB", "32GB", "64GB"],
            "display": ["13.3", "14", "15.6", "16"],
            "panel": ["IPS", "OLED", "Mini-LED", "2K液晶"],
            "weight": ["1.2", "1.5", "1.8", "2.1"],
        },
    },
    "平板电脑": {
        "names": [
            "高清学习平板", "旗舰绘画平板", "娱乐影音平板", "儿童学习平板",
            "轻薄办公平板", "游戏平板", "大屏电纸书平板",
        ],
        "prices": (799, 6999),
        "attrs": {
            "颜色": ["银色", "深空灰", "玫瑰金", "星光色", "蓝色"],
            "存储": ["64GB", "128GB", "256GB", "512GB"],
            "屏幕": ["8.7英寸", "10.4英寸", "11英寸", "12.9英寸"],
        },
        "tags": ["平板电脑", "iPad", "平板", "学习平板", "绘画", "娱乐", "儿童教育"],
        "desc_templates": [
            "{brand}{name}配备{display}英寸高分辨率屏幕，色彩鲜艳画面细腻，适合追剧学习。"
            "支持手写笔，手写识别精准，满足学生笔记记录和艺术创作需求。"
            "轻薄机身长续航，适合通勤出行和日常娱乐使用。",
        ],
        "desc_vars": {
            "display": ["8.7", "10.4", "11", "12.9"],
        },
    },
    "耳机音箱": {
        "names": [
            "主动降噪蓝牙耳机", "真无线运动耳机", "头戴式Hi-Fi耳机", "游戏耳机",
            "开放式骨传导耳机", "入耳式降噪耳机", "蓝牙音箱", "智能音箱",
        ],
        "prices": (99, 2999),
        "attrs": {
            "颜色": COLORS_ZH[:10],
            "连接方式": ["蓝牙5.3", "有线3.5mm", "蓝牙5.0", "USB-C", "2.4G无线"],
        },
        "tags": ["耳机", "蓝牙耳机", "降噪耳机", "音箱", "无线", "Hi-Fi", "运动耳机"],
        "desc_templates": [
            "{brand}{name}采用{anc}主动降噪技术，有效屏蔽外界噪音，沉浸音乐世界。"
            "长达{battery}小时超长续航，搭配充电盒可累计使用{total}小时。"
            "符合人体工学的佩戴设计，长时间使用舒适不压耳。",
        ],
        "desc_vars": {
            "anc": ["三重麦克风混合", "双麦克风自适应", "智能环境音"],
            "battery": ["8", "10", "12", "30"],
            "total": ["24", "36", "48", "72"],
        },
    },
    "家用电器": {
        "names": [
            "智能空气净化器", "扫地机器人", "变频空调", "智能电饭煲",
            "电热水器", "洗碗机", "无线吸尘器", "空气炸锅", "加湿器",
            "除湿机", "电磁炉", "破壁机", "电热毯", "智能冰箱",
        ],
        "prices": (199, 9999),
        "attrs": {
            "颜色": ["白色", "银色", "黑色", "灰色"],
            "功率": ["500W", "800W", "1000W", "1500W", "2000W"],
        },
        "tags": ["家电", "智能家电", "节能", "大家电", "小家电", "厨房电器", "清洁电器"],
        "desc_templates": [
            "{brand}{name}采用变频节能技术，能效等级达到一级，节省电费。"
            "支持APP智能控制，随时远程操控，让生活更加便捷舒适。"
            "低噪音运行设计，不影响睡眠，适合家庭全场景使用。",
        ],
        "desc_vars": {},
    },
}


def make_elec(idx):
    subcat_name = random.choices(list(ELEC_SUBCATS.keys()),
                                  weights=[8, 6, 5, 7, 6])[0]
    sc = ELEC_SUBCATS[subcat_name]
    brand = random.choice(ELEC_BRANDS)
    base_name = random.choice(sc["names"])
    suffix = random.choice(["", " Pro", " Ultra", " Plus", " Max", " 2024款", " 新款", ""])
    name = f"{brand}{base_name}{suffix}"

    lo, hi = sc["prices"]
    price = random.randint(lo, hi)

    attrs = {}
    for k, v in sc["attrs"].items():
        attrs[k] = random.choice(v)
    if "颜色" not in attrs:
        attrs["颜色"] = random.choice(COLORS_ZH[:14])
    if "材质" not in attrs:
        attrs["材质"] = random.choice(["塑料", "铝合金", "不锈钢", "碳纤维"])

    tmpl = random.choice(sc["desc_templates"])
    dvars = {k: random.choice(v) for k, v in sc.get("desc_vars", {}).items()}
    desc = tmpl.format(brand=brand, name=base_name, **dvars)

    tags = list(set(random.sample(sc["tags"], min(4, len(sc["tags"]))) + [subcat_name]))

    return {
        "id": f"zh_{idx:05d}",
        "name": name,
        "brand": brand,
        "category": "electronics",
        "subcategory": subcat_name,
        "price": price,
        "rating": rand_rating(),
        "review_count": rand_reviews(),
        "in_stock": rand_bool(),
        "description": desc,
        "attributes": {"color": attrs.get("颜色", random.choice(COLORS_ZH)),
                       "material": attrs.get("材质", "铝合金")},
        "tags": tags,
    }


# ─── 时尚 (Fashion) ───────────────────────────────────────────────────────────

FASHION_BRANDS = [
    "安踏", "李宁", "特步", "361°", "鸿星尔克", "波司登", "江南布衣",
    "太平鸟", "海澜之家", "雅戈尔", "优衣库", "Zara", "H&M", "Gap",
    "耐克", "阿迪达斯", "彪马", "新百伦", "斯凯奇", "回力",
    "花木深", "茵曼", "棉麻王国", "拉夏贝尔", "歌力思",
]

FASHION_SUBCATS = {
    "上衣": {
        "names": [
            "纯棉圆领T恤", "休闲卫衣", "连帽卫衣", "针织毛衣",
            "短袖衬衫", "长袖T恤", "宽松上衣", "修身polo衫",
            "条纹海魂衫", "运动速干T恤", "纯色基础款T恤",
        ],
        "prices": (29, 499),
        "attrs": {
            "颜色": COLORS_ZH,
            "尺码": ["XS", "S", "M", "L", "XL", "2XL", "3XL"],
        },
        "tags": ["上衣", "T恤", "衬衫", "卫衣", "毛衣", "休闲", "日常穿搭"],
        "desc_templates": [
            "{brand}{name}采用{material}面料制作，触感柔软亲肤，穿着舒适透气。"
            "简洁的版型设计百搭实用，无论休闲出行还是日常通勤都轻松驾驭。"
            "精细车缝工艺保证耐洗耐穿，洗后不变形不褪色。",
        ],
        "desc_vars": {
            "material": ["100%纯棉", "棉麻混纺", "莫代尔", "竹纤维", "天丝"],
        },
    },
    "裤子": {
        "names": [
            "修身小脚牛仔裤", "宽松直筒裤", "休闲运动裤", "高腰阔腿裤",
            "工装裤", "亚麻长裤", "打底裤", "短裤", "半身裙",
            "连衣裙", "百褶裙", "运动短裤",
        ],
        "prices": (49, 699),
        "attrs": {
            "颜色": COLORS_ZH,
            "尺码": ["XS", "S", "M", "L", "XL", "26", "27", "28", "29", "30", "31", "32"],
        },
        "tags": ["裤子", "牛仔裤", "休闲裤", "运动裤", "裙子", "下装", "百搭"],
        "desc_templates": [
            "{brand}{name}版型修身时尚，穿上显高显腿长，轻松展现好身材。"
            "{material}面料弹力十足，行动自如，久坐不变形。"
            "多种颜色可选，搭配多样，是衣橱必备的百搭单品。",
        ],
        "desc_vars": {
            "material": ["弹力棉", "牛仔布", "雪纺", "莱卡", "亚麻"],
        },
    },
    "外套": {
        "names": [
            "羽绒服", "毛呢大衣", "风衣", "牛仔外套", "皮夹克",
            "棉服", "冲锋衣", "卫衣外套", "针织开衫", "夹克衫",
            "防风运动外套", "轻薄羽绒马甲",
        ],
        "prices": (99, 2999),
        "attrs": {
            "颜色": COLORS_ZH,
            "尺码": ["XS", "S", "M", "L", "XL", "2XL"],
        },
        "tags": ["外套", "羽绒服", "大衣", "夹克", "风衣", "秋冬", "保暖"],
        "desc_templates": [
            "{brand}{name}填充优质{fill}，保暖性能卓越，抵御严寒。"
            "防风防水面料，即便在恶劣天气下也能保持干爽舒适。"
            "时尚剪裁兼顾保暖与美观，是秋冬出行的必备单品。",
        ],
        "desc_vars": {
            "fill": ["90%白鹅绒", "天然羊毛", "高蓬松鸭绒", "再生羽绒"],
        },
    },
    "鞋子": {
        "names": [
            "休闲运动鞋", "跑步鞋", "板鞋", "高帮篮球鞋", "乐福鞋",
            "切尔西靴", "短靴", "穆勒鞋", "凉鞋", "帆布鞋",
            "老爹鞋", "登山鞋", "拖鞋", "增高厚底鞋",
        ],
        "prices": (79, 1299),
        "attrs": {
            "颜色": COLORS_ZH,
            "尺码": ["35", "36", "37", "38", "39", "40", "41", "42", "43", "44", "45"],
        },
        "tags": ["鞋子", "运动鞋", "跑步鞋", "板鞋", "靴子", "凉鞋", "休闲鞋"],
        "desc_templates": [
            "{brand}{name}采用{sole}大底，缓震回弹效果出色，长时间行走不疲累。"
            "鞋面采用透气网布材质，有效排汗除湿，保持脚部干爽清洁。"
            "经典百搭款式，轻松搭配多种日常穿搭，运动休闲两用皆宜。",
        ],
        "desc_vars": {
            "sole": ["橡胶发泡", "空气垫", "碳板", "EVA减震", "TPU"],
        },
    },
    "包袋": {
        "names": [
            "双肩背包", "斜挎包", "托特包", "手提包", "钱包",
            "腰包", "帆布袋", "单肩包", "迷你包", "购物袋",
            "笔记本电脑包", "运动健身包", "旅行拉杆箱",
        ],
        "prices": (39, 1999),
        "attrs": {
            "颜色": COLORS_ZH,
        },
        "tags": ["包包", "背包", "手提包", "斜挎包", "托特包", "时尚", "日常"],
        "desc_templates": [
            "{brand}{name}采用{material}材质精工制作，结实耐用经久不衰。"
            "内部分区合理，收纳空间充裕，日常物品一包搞定。"
            "简约大气的设计风格，无论通勤出行还是休闲逛街都能完美驾驭。",
        ],
        "desc_vars": {
            "material": ["优质PU皮", "帆布", "尼龙", "真皮", "牛皮"],
        },
    },
}


def make_fashion(idx):
    subcat_name = random.choices(list(FASHION_SUBCATS.keys()),
                                  weights=[7, 7, 5, 6, 5])[0]
    sc = FASHION_SUBCATS[subcat_name]
    brand = random.choice(FASHION_BRANDS)
    base_name = random.choice(sc["names"])
    name = f"{brand}{base_name}"

    lo, hi = sc["prices"]
    price = random.randint(lo, hi)

    color = random.choice(COLORS_ZH)
    size = random.choice(sc["attrs"].get("尺码", ["均码"]))

    tmpl = random.choice(sc["desc_templates"])
    dvars = {k: random.choice(v) for k, v in sc.get("desc_vars", {}).items()}
    desc = tmpl.format(brand=brand, name=base_name, **dvars)

    tags = list(set(random.sample(sc["tags"], min(4, len(sc["tags"]))) + [subcat_name]))
    if color not in tags:
        tags.append(color)

    return {
        "id": f"zh_{idx:05d}",
        "name": name,
        "brand": brand,
        "category": "fashion",
        "subcategory": subcat_name,
        "price": price,
        "rating": rand_rating(),
        "review_count": rand_reviews(),
        "in_stock": rand_bool(),
        "description": desc,
        "attributes": {"color": color, "material": dvars.get("material", "棉")},
        "tags": tags,
    }


# ─── 家居 (Home Goods) ────────────────────────────────────────────────────────

HOME_BRANDS = [
    "海尔", "美的", "格力", "苏泊尔", "九阳", "飞利浦", "3M", "WMF",
    "乐扣乐扣", "康宁", "双立人", "膳魔师", "无印良品", "宜家",
    "欧乐B", "博朗", "松下", "老板", "方太", "北鼎",
    "物鸣", "禧天龙", "天际", "爱仕达",
]

HOME_SUBCATS = {
    "厨具": {
        "names": [
            "不粘炒锅", "汤锅套装", "玻璃保鲜盒", "砧板", "刀具套装",
            "硅胶铲勺套装", "量杯量勺套装", "铸铁平底锅", "烤盘",
            "高压锅", "蒸锅", "电热水壶", "咖啡壶", "榨汁机",
        ],
        "prices": (49, 1999),
        "attrs": {
            "颜色": ["红色", "黑色", "白色", "银色", "绿色"],
        },
        "tags": ["厨具", "锅具", "烹饪", "炊具", "厨房用品", "家用", "礼品"],
        "desc_templates": [
            "{brand}{name}采用{material}制造，耐高温不变形，安全无毒无害。"
            "内胆涂层均匀细腻，不粘效果持久，食物不残留更易清洗。"
            "适配电磁炉、燃气灶等多种灶具，是厨房必备的优质厨具。",
        ],
        "desc_vars": {
            "material": ["304不锈钢", "铸铁", "进口陶瓷涂层铝合金", "钛合金", "强化玻璃"],
        },
    },
    "床上用品": {
        "names": [
            "鹅绒被", "羊毛被", "纯棉四件套", "记忆棉枕头",
            "乳胶床垫", "电热毯", "凉感夏被", "防螨床垫套",
            "蚕丝被", "竹纤维四件套", "水洗棉床单", "枕套组合",
        ],
        "prices": (99, 3999),
        "attrs": {
            "颜色": COLORS_ZH[:10],
            "尺寸": ["单人1.2m", "双人1.5m", "双人1.8m", "大床2.0m"],
        },
        "tags": ["床品", "被子", "枕头", "四件套", "床单", "睡眠", "家纺"],
        "desc_templates": [
            "{brand}{name}填充{material}，触感蓬松柔软，保暖透气兼顾。"
            "经过抗菌防螨处理，呵护家人健康睡眠，适合敏感肌使用。"
            "四季皆宜，多种尺寸规格满足不同床铺需求。",
        ],
        "desc_vars": {
            "material": ["优质白鹅绒", "澳洲羊毛", "天然蚕丝", "泰国天然乳胶", "竹纤维"],
        },
    },
    "家居装饰": {
        "names": [
            "香薰蜡烛", "扩香器", "绿植套装", "相框", "挂钟",
            "抱枕套", "窗帘", "地毯", "仿真花卉", "桌面收纳盒",
            "台灯", "落地灯", "装饰摆件", "花瓶",
        ],
        "prices": (49, 999),
        "attrs": {
            "颜色": COLORS_ZH,
        },
        "tags": ["家居", "装饰", "家装", "摆件", "灯具", "软装", "礼品"],
        "desc_templates": [
            "{brand}{name}采用{material}工艺，造型精美别致，为居家空间增添品位。"
            "精选高档原材料打造，细节处理考究，经久耐用不易褪色变形。"
            "简约北欧风格设计，与多种家居装修风格相融，送礼自用皆宜。",
        ],
        "desc_vars": {
            "material": ["原木", "天然大理石", "手工陶瓷", "优质黄铜", "钢化玻璃"],
        },
    },
    "收纳整理": {
        "names": [
            "多功能收纳盒", "衣橱整理箱", "抽屉分隔板", "鞋架",
            "多层置物架", "衣物折叠收纳袋", "透明整理箱", "真空压缩袋",
            "电线收纳盒", "冰箱收纳架", "浴室收纳篮", "桌面整理架",
        ],
        "prices": (49, 599),
        "attrs": {
            "颜色": ["白色", "灰色", "透明", "米色", "黑色"],
        },
        "tags": ["收纳", "整理", "储物", "收纳盒", "置物架", "家居", "整洁"],
        "desc_templates": [
            "{brand}{name}采用{material}材质，承重性强，安全环保无异味。"
            "模块化设计可自由拼接，灵活扩展收纳空间，适应各种场景需求。"
            "简洁设计既好看又实用，轻松打造整洁有序的生活空间。",
        ],
        "desc_vars": {
            "material": ["食品级PP", "天然竹制", "铝合金", "高密度板", "优质亚克力"],
        },
    },
    "浴室用品": {
        "names": [
            "纯棉浴巾套装", "硅藻泥浴室脚垫", "牙刷架", "按压皂液器",
            "浴室置物架", "防水浴帘", "毛巾挂杆", "浴室收纳架",
            "花洒喷头", "马桶刷套装", "浴室镜", "洗漱套装",
        ],
        "prices": (49, 699),
        "attrs": {
            "颜色": ["白色", "灰色", "米色", "薄荷绿", "黑色", "银色"],
        },
        "tags": ["浴室", "卫浴", "洗漱", "沐浴", "卫生间用品", "家居", "清洁"],
        "desc_templates": [
            "{brand}{name}采用高密度{material}制作，吸水性强，手感柔软蓬松。"
            "经过抗菌处理，有效抑制细菌滋生，保持清洁卫生的使用环境。"
            "简洁百搭的设计风格，为浴室空间增添高级感。",
        ],
        "desc_vars": {
            "material": ["新疆长绒棉", "硅藻土", "不锈钢", "太空铝", "ABS树脂"],
        },
    },
}


def make_home(idx):
    subcat_name = random.choices(list(HOME_SUBCATS.keys()),
                                  weights=[6, 5, 6, 5, 4])[0]
    sc = HOME_SUBCATS[subcat_name]
    brand = random.choice(HOME_BRANDS)
    base_name = random.choice(sc["names"])
    name = f"{brand}{base_name}"

    lo, hi = sc["prices"]
    price = random.randint(lo, hi)

    color = random.choice(sc["attrs"].get("颜色", COLORS_ZH[:8]))

    tmpl = random.choice(sc["desc_templates"])
    dvars = {k: random.choice(v) for k, v in sc.get("desc_vars", {}).items()}
    desc = tmpl.format(brand=brand, name=base_name, **dvars)

    tags = list(set(random.sample(sc["tags"], min(4, len(sc["tags"]))) + [subcat_name]))

    return {
        "id": f"zh_{idx:05d}",
        "name": name,
        "brand": brand,
        "category": "home_goods",
        "subcategory": subcat_name,
        "price": price,
        "rating": rand_rating(),
        "review_count": rand_reviews(),
        "in_stock": rand_bool(),
        "description": desc,
        "attributes": {"color": color, "material": dvars.get("material", "优质材料")},
        "tags": tags,
    }


# ─── 运动 (Sports) ────────────────────────────────────────────────────────────

SPORTS_BRANDS = [
    "安踏", "李宁", "特步", "361°", "耐克", "阿迪达斯", "彪马", "新百伦",
    "迪卡侬", "威尔逊", "尤尼克斯", "禧玛诺", "美津浓", "亚瑟士",
    "攀山鼠", "始祖鸟", "巴塔哥尼亚", "探路者", "凯乐石", "牧高笛",
    "Keep", "懒人健身", "奥义", "多威", "乔丹体育",
]

SPORTS_SUBCATS = {
    "健身器材": {
        "names": [
            "哑铃套装", "壶铃", "瑜伽垫", "泡沫轴", "弹力带套装",
            "跳绳", "健身手套", "杠铃片", "俯卧撑支架", "腹肌轮",
            "平衡球", "筋膜枪", "仰卧起坐辅助器", "握力器",
        ],
        "prices": (39, 1999),
        "attrs": {
            "颜色": COLORS_ZH[:10],
        },
        "tags": ["健身", "运动", "器材", "瑜伽", "力量训练", "减脂", "居家健身"],
        "desc_templates": [
            "{brand}{name}采用{material}制作，经久耐用，适合长期高强度训练使用。"
            "防滑纹路设计提升握感，安全稳定，有效防止运动伤害。"
            "居家健身必备，无需去健身房也能实现专业训练效果。",
        ],
        "desc_vars": {
            "material": ["优质橡胶", "铸铁镀铬", "TPE环保材料", "碳钢", "天然橡木"],
        },
    },
    "户外登山": {
        "names": [
            "登山鞋", "登山背包", "登山杖", "冲锋衣", "速干裤",
            "登山手套", "户外帽", "徒步鞋", "头灯", "登山袜",
            "帐篷", "睡袋", "户外水壶", "户外折叠椅",
        ],
        "prices": (99, 2999),
        "attrs": {
            "颜色": COLORS_ZH,
        },
        "tags": ["登山", "户外", "徒步", "露营", "野外", "爬山", "越野"],
        "desc_templates": [
            "{brand}{name}采用{material}面料，防水防风性能出色，应对恶劣天气游刃有余。"
            "人体工学设计减少肌肉疲劳，长距离徒步更省力舒适。"
            "专业户外级别标准制造，轻量化设计不增加负担。",
        ],
        "desc_vars": {
            "material": ["GTX防水", "DWR防泼水", "超轻尼龙", "Gore-Tex", "软壳"],
        },
    },
    "骑行装备": {
        "names": [
            "骑行头盔", "骑行短裤", "骑行手套", "自行车灯", "车锁",
            "骑行坐垫", "水壶架", "骑行服", "骑行背包", "工具组合套装",
            "骑行鞋", "码表", "车载充气泵", "尾灯",
        ],
        "prices": (49, 1999),
        "attrs": {
            "颜色": COLORS_ZH,
        },
        "tags": ["骑行", "自行车", "单车", "公路车", "山地车", "骑行装备", "户外"],
        "desc_templates": [
            "{brand}{name}经过专业风洞测试，空气动力学外形减少风阻提升骑行效率。"
            "轻量化{material}构造，舒适贴合不压头，安全防护性能达到国际认证标准。"
            "多色可选，既实用又展现个人骑行风采。",
        ],
        "desc_vars": {
            "material": ["PC+EPS", "碳纤维", "航空铝合金", "TPU", "记忆棉"],
        },
    },
    "游泳水上运动": {
        "names": [
            "竞速泳衣", "游泳镜", "泳帽", "脚蹼套装", "游泳浮板",
            "浮潜三宝套装", "沙滩鞋", "防晒衣", "冲浪绳",
            "游泳包", "耳塞套装", "鼻夹", "救生圈",
        ],
        "prices": (39, 999),
        "attrs": {
            "颜色": COLORS_ZH,
        },
        "tags": ["游泳", "水上运动", "潜水", "冲浪", "水上", "夏季", "水上乐园"],
        "desc_templates": [
            "{brand}{name}采用{material}材质，耐氯耐盐水腐蚀，长期使用色泽依然鲜亮。"
            "流线型设计降低水阻，助力游泳者提升速度和竞技表现。"
            "贴合人体曲线剪裁，活动自如舒适，适合各水平游泳爱好者。",
        ],
        "desc_vars": {
            "material": ["高弹力聚氨酯", "尼龙莱卡", "硅胶", "EPDM橡胶", "防紫外线莱卡"],
        },
    },
    "球类运动": {
        "names": [
            "足球", "篮球", "排球", "棒球手套", "网球拍",
            "羽毛球拍套装", "乒乓球拍套装", "高尔夫球杆套装",
            "足球鞋", "篮球鞋", "棒球棒", "保龄球",
        ],
        "prices": (59, 2999),
        "attrs": {
            "颜色": COLORS_ZH,
        },
        "tags": ["球类", "运动", "足球", "篮球", "网球", "羽毛球", "乒乓球"],
        "desc_templates": [
            "{brand}{name}符合国际比赛标准规格，专业认证品质有保障。"
            "采用{material}材质，弹性优异耐磨损，性能表现稳定一致。"
            "从入门到专业全覆盖，帮助运动员更好地发挥竞技水平。",
        ],
        "desc_vars": {
            "material": ["天然皮革", "PU合成皮", "碳纤维", "铝合金", "天然橡胶"],
        },
    },
}


def make_sports(idx):
    subcat_name = random.choices(list(SPORTS_SUBCATS.keys()),
                                  weights=[7, 6, 5, 5, 7])[0]
    sc = SPORTS_SUBCATS[subcat_name]
    brand = random.choice(SPORTS_BRANDS)
    base_name = random.choice(sc["names"])
    name = f"{brand}{base_name}"

    lo, hi = sc["prices"]
    price = random.randint(lo, hi)

    color = random.choice(COLORS_ZH)

    tmpl = random.choice(sc["desc_templates"])
    dvars = {k: random.choice(v) for k, v in sc.get("desc_vars", {}).items()}
    desc = tmpl.format(brand=brand, name=base_name, **dvars)

    tags = list(set(random.sample(sc["tags"], min(4, len(sc["tags"]))) + [subcat_name]))

    return {
        "id": f"zh_{idx:05d}",
        "name": name,
        "brand": brand,
        "category": "sports",
        "subcategory": subcat_name,
        "price": price,
        "rating": rand_rating(),
        "review_count": rand_reviews(),
        "in_stock": rand_bool(),
        "description": desc,
        "attributes": {"color": color, "material": dvars.get("material", "合成材料")},
        "tags": tags,
    }


# ─── 美妆 (Beauty) ────────────────────────────────────────────────────────────

BEAUTY_BRANDS = [
    "完美日记", "百雀羚", "珀莱雅", "自然堂", "薇诺娜", "花西子", "韩束",
    "一叶子", "相宜本草", "丸美", "佰草集", "谷雨", "夸迪", "溪木源",
    "兰蔻", "雅诗兰黛", "香奈儿", "迪奥", "SK-II", "纪梵希",
    "欧莱雅", "玉兰油", "妮维雅", "资生堂", "科颜氏",
]

BEAUTY_SUBCATS = {
    "护肤品": {
        "names": [
            "玻尿酸精华液", "烟酰胺美白水乳", "视黄醇抗皱霜", "防晒霜SPF50+",
            "氨基酸洁面乳", "卸妆膏", "米卡保湿面霜", "胶原蛋白面膜",
            "AHA果酸焕肤水", "虾青素精华油", "眼霜", "隔离霜",
            "爽肤水", "乳液", "精华素",
        ],
        "prices": (19, 799),
        "attrs": {
            "肤质": ["干性肌肤", "油性肌肤", "混合性肌肤", "敏感肌肤", "所有肤质"],
            "规格": ["30ml", "50ml", "100ml", "150ml", "200ml"],
        },
        "tags": ["护肤", "美容", "保湿", "美白", "抗衰老", "防晒", "精华"],
        "desc_templates": [
            "{brand}{name}添加高浓度{ingredient}成分，直达真皮层修护肌肤底层。"
            "轻薄水感质地，快速渗透吸收，不油腻不搓泥，适合日常叠加使用。"
            "经皮肤科测试，低刺激配方，敏感肌可安心使用。",
        ],
        "desc_vars": {
            "ingredient": ["玻尿酸", "烟酰胺", "维生素C衍生物", "EGF表皮生长因子",
                           "胶原蛋白肽", "神经酰胺", "虾青素", "积雪草提取物"],
        },
    },
    "彩妆": {
        "names": [
            "气垫粉底液", "持久定妆散粉", "遮瑕膏", "修容高光盘",
            "眼影盘", "睫毛膏", "眼线笔", "口红", "唇釉",
            "腮红", "眉笔", "定妆喷雾", "BB霜", "粉底棒",
        ],
        "prices": (29, 499),
        "attrs": {
            "色号": ["#01 自然裸", "#02 蜜桃粉", "#03 玫瑰红", "#04 大地色", "#05 珊瑚橙"],
            "肤色": ["冷白皮", "暖黄皮", "自然色"],
        },
        "tags": ["彩妆", "化妆品", "口红", "粉底", "眼影", "妆容", "美妆"],
        "desc_templates": [
            "{brand}{name}质地轻盈服帖，遮瑕力强，妆感持久不脱妆不氧化。"
            "护肤级别成分添加，边化妆边养肤，打造无暇底妆的同时滋润肌肤。"
            "多色可选，满足日常通勤妆到派对夜妆各种场合妆容需求。",
        ],
        "desc_vars": {},
    },
    "护发": {
        "names": [
            "氨基酸洗发水", "损伤修复护发素", "发膜", "护发精华油",
            "免洗护发喷雾", "热防护喷雾", "卷发定型霜", "发蜡",
            "造型喷胶", "头皮净化水", "防脱洗发套装", "深层修护发膜",
        ],
        "prices": (29, 499),
        "attrs": {
            "发质": ["受损发质", "干性发质", "油性发质", "卷发", "细软发", "所有发质"],
            "规格": ["100ml", "200ml", "300ml", "400ml", "500ml"],
        },
        "tags": ["护发", "洗发水", "护发素", "发膜", "头皮", "防脱", "修护"],
        "desc_templates": [
            "{brand}{name}富含{ingredient}成分，深层滋养修护受损发丝，恢复秀发光泽弹性。"
            "温和无硅油配方，清洁头皮油脂同时不带走必要水分，每天使用也放心。"
            "丰富细腻泡沫，清洁彻底，令秀发蓬松柔顺香气宜人。",
        ],
        "desc_vars": {
            "ingredient": ["角蛋白", "氨基酸", "摩洛哥坚果油", "椰子油", "生物素", "胶原蛋白"],
        },
    },
    "香水身体护理": {
        "names": [
            "花香淡香水", "麝香香水", "淡香体喷", "身体乳",
            "沐浴露", "磨砂膏", "护手霜", "足跟霜",
            "止汗走珠", "身体精油", "润唇膏", "泡澡盐",
        ],
        "prices": (19, 699),
        "attrs": {
            "香型": ["花香调", "果香调", "木质调", "海洋调", "东方调", "清新调"],
            "规格": ["30ml", "50ml", "100ml", "150ml", "200ml", "250ml"],
        },
        "tags": ["香水", "身体护理", "保湿", "沐浴", "护手", "香体", "放松"],
        "desc_templates": [
            "{brand}{name}精选天然{ingredient}香料，前中后调层次分明，留香持久。"
            "质地轻盈易吸收，不油腻不黏腻，全天保持肌肤水嫩柔滑。"
            "经过皮肤科测试，安全温和，日常护肤与享受放松两者兼得。",
        ],
        "desc_vars": {
            "ingredient": ["玫瑰精油", "茉莉花", "依兰依兰", "广藿香", "柑橘", "薰衣草"],
        },
    },
    "美甲": {
        "names": [
            "持久甲油胶", "普通指甲油", "亮油封层", "底油底层",
            "护甲液", "甲片套装", "速干指甲油", "闪粉甲油",
            "美甲贴纸", "卸甲水", "美甲工具套装", "光疗灯",
        ],
        "prices": (19, 299),
        "attrs": {
            "颜色": ["红色", "粉色", "裸色", "米色", "酒红色", "珊瑚色",
                     "紫色", "蓝色", "绿色", "黑色", "白色", "闪粉"],
            "类型": ["奶油色", "闪粉", "变色", "渐变", "纯色"],
        },
        "tags": ["美甲", "指甲油", "甲油胶", "nail", "美甲贴", "自助美甲", "美容"],
        "desc_templates": [
            "{brand}{name}色泽饱满发色均匀，一刷即可呈现专业美甲效果。"
            "配方不含甲醛苯类有害物质，健康呵护指甲，安全环保。"
            "持久不脱落不掉色，指甲长期保持亮丽色彩。",
        ],
        "desc_vars": {},
    },
}


def make_beauty(idx):
    subcat_name = random.choices(list(BEAUTY_SUBCATS.keys()),
                                  weights=[8, 7, 6, 5, 4])[0]
    sc = BEAUTY_SUBCATS[subcat_name]
    brand = random.choice(BEAUTY_BRANDS)
    base_name = random.choice(sc["names"])
    name = f"{brand}{base_name}"

    lo, hi = sc["prices"]
    price = random.randint(lo, hi)

    color = random.choice(sc["attrs"].get("颜色", COLORS_ZH[:8]))

    tmpl = random.choice(sc["desc_templates"])
    dvars = {k: random.choice(v) for k, v in sc.get("desc_vars", {}).items()}
    desc = tmpl.format(brand=brand, name=base_name, **dvars)

    tags = list(set(random.sample(sc["tags"], min(4, len(sc["tags"]))) + [subcat_name]))

    return {
        "id": f"zh_{idx:05d}",
        "name": name,
        "brand": brand,
        "category": "beauty",
        "subcategory": subcat_name,
        "price": price,
        "rating": rand_rating(),
        "review_count": rand_reviews(),
        "in_stock": rand_bool(),
        "description": desc,
        "attributes": {"color": color, "material": dvars.get("ingredient", "天然成分")},
        "tags": tags,
    }


# ─── main ─────────────────────────────────────────────────────────────────────

def build_products():
    makers = [make_elec, make_fashion, make_home, make_sports, make_beauty]
    products = []
    idx = 1
    for maker in makers:
        for _ in range(1000):
            products.append(maker(idx))
            idx += 1
    return products


def build_summary(products):
    cat_counts = defaultdict(int)
    cat_prices = defaultdict(list)
    brand_counts = defaultdict(int)
    in_stock_count = 0

    for p in products:
        cat = p["category"]
        cat_counts[cat] += 1
        cat_prices[cat].append(p["price"])
        brand_counts[p["brand"]] += 1
        if p["in_stock"]:
            in_stock_count += 1

    top_brands = sorted(brand_counts.items(), key=lambda x: -x[1])[:10]

    summary = {
        "total_count": len(products),
        "in_stock_pct": round(in_stock_count / len(products) * 100, 1),
        "top_10_brands": [{"brand": b, "count": c} for b, c in top_brands],
        "by_category": {},
    }
    for cat in ["electronics", "fashion", "home_goods", "sports", "beauty"]:
        prices = cat_prices[cat]
        summary["by_category"][cat] = {
            "count": cat_counts[cat],
            "avg_price_cny": round(sum(prices) / len(prices), 2),
            "min_price_cny": min(prices),
            "max_price_cny": max(prices),
        }
    return summary


def validate(products):
    errors = []
    ids = set()
    for p in products:
        pid = p["id"]
        if pid in ids:
            errors.append(f"Duplicate id: {pid}")
        ids.add(pid)
        for field in ["id", "name", "brand", "category", "subcategory",
                      "price", "rating", "review_count", "in_stock",
                      "description", "attributes", "tags"]:
            if p.get(field) is None:
                errors.append(f"{pid} missing field {field}")
        # check Chinese chars present
        text = p.get("name", "") + p.get("description", "")
        if not any('一' <= c <= '鿿' for c in text):
            errors.append(f"{pid} has no Chinese characters in name/description")
        # check tags count
        ntags = len(p.get("tags", []))
        if not (3 <= ntags <= 8):
            errors.append(f"{pid} has {ntags} tags (expected 3-8)")
    return errors


if __name__ == "__main__":
    out_dir = Path(__file__).parent

    print("Generating 5,000 Mandarin Chinese product records...")
    products = build_products()

    # validate
    errors = validate(products)
    if errors:
        print(f"VALIDATION ERRORS ({len(errors)}):")
        for e in errors[:20]:
            print(f"  {e}")
        if len(errors) > 20:
            print(f"  ... and {len(errors) - 20} more")
    else:
        print("Validation passed.")

    products_path = out_dir / "products_zh.json"
    with open(products_path, "w", encoding="utf-8") as f:
        json.dump(products, f, ensure_ascii=False, indent=2)
    print(f"Wrote {len(products)} records → {products_path}")

    summary = build_summary(products)
    summary_path = out_dir / "products_zh_summary.json"
    with open(summary_path, "w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)
    print(f"Wrote summary → {summary_path}")

    print("\nCategory breakdown:")
    for cat, info in summary["by_category"].items():
        print(f"  {cat:12s}: {info['count']} products, "
              f"¥{info['min_price_cny']}–¥{info['max_price_cny']}, "
              f"avg ¥{info['avg_price_cny']:.0f}")

    print(f"\nIn stock: {summary['in_stock_pct']}%")
    print("Top 10 brands:")
    for b in summary["top_10_brands"]:
        print(f"  {b['brand']:12s}: {b['count']} products")
