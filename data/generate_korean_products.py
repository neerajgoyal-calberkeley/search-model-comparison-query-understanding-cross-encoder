"""
Generator for 5,000 Korean ecommerce product records.
Produces data/products_korean.json and data/products_korean_summary.json
"""

import json
import random
from pathlib import Path

random.seed(42)

# ─── shared vocabulary ───────────────────────────────────────────────────────

COLORS = [
    "검정", "흰색", "빨간색", "파란색", "초록색", "노란색", "주황색", "보라색",
    "분홍색", "회색", "베이지", "네이비", "하늘색", "민트색", "갈색", "아이보리",
    "골드", "실버", "카키", "와인색", "연두색", "청록색", "살구색", "코랄",
]

RATINGS = [3.5, 3.6, 3.7, 3.8, 3.9, 4.0, 4.1, 4.2, 4.3, 4.4, 4.5, 4.6, 4.7, 4.8, 4.9, 5.0]
RATING_WEIGHTS = [1, 1, 2, 3, 4, 6, 8, 10, 10, 9, 8, 7, 5, 4, 2, 1]

def rand_rating():
    return random.choices(RATINGS, weights=RATING_WEIGHTS)[0]

def rand_reviews():
    return random.choices(
        population=list(range(10, 50000, 10)),
        weights=[max(1, 50000 - v) for v in range(10, 50000, 10)],
    )[0]

def rand_bool(p_true=0.85):
    return random.random() < p_true

# ─── 전자제품 (Electronics) ────────────────────────────────────────────────────

ELEC_BRANDS = [
    "삼성", "LG", "소니", "애플", "샤오미", "화웨이", "파나소닉", "필립스",
    "보스", "JBL", "하만카돈", "레이저", "로지텍", "인텔", "ASUS", "레노버",
    "델", "HP", "아이패드", "다이슨", "아남전자", "쿠쿠", "위닉스", "청호나이스",
]

ELEC_SUBCATS = {
    "스마트폰": {
        "names": ["갤럭시 스마트폰", "아이폰 시리즈", "프리미엄 스마트폰", "5G 스마트폰",
                  "폴더블 스마트폰", "게이밍 스마트폰", "슬림 스마트폰", "대화면 스마트폰"],
        "prices": (300000, 1800000),
        "attrs": {"저장용량": ["64GB", "128GB", "256GB", "512GB", "1TB"],
                  "화면크기": ["5.8인치", "6.1인치", "6.4인치", "6.7인치", "6.9인치"],
                  "색상": COLORS[:12]},
        "tags": ["스마트폰", "휴대폰", "모바일", "5G", "카메라폰", "핸드폰"],
        "desc_templates": [
            "{brand} {name}은 최신 {processor} 프로세서를 탑재하여 빠른 성능을 자랑합니다. "
            "{camera}MP 트리플 카메라로 전문가 수준의 사진을 촬영할 수 있습니다. "
            "{battery}mAh 대용량 배터리로 하루 종일 편안하게 사용 가능합니다.",
        ],
        "desc_vars": {
            "processor": ["Snapdragon 8 Gen 3", "Apple A17 Pro", "Dimensity 9300", "Exynos 2400"],
            "camera": ["50", "64", "108", "200"],
            "battery": ["4000", "4500", "5000", "5500"],
        },
    },
    "노트북": {
        "names": ["울트라북", "게이밍 노트북", "비즈니스 노트북", "2-in-1 노트북",
                  "크리에이터 노트북", "학생용 노트북", "터치스크린 노트북"],
        "prices": (400000, 3000000),
        "attrs": {"저장용량": ["256GB SSD", "512GB SSD", "1TB SSD", "2TB SSD"],
                  "메모리": ["8GB", "16GB", "32GB", "64GB"],
                  "색상": ["스페이스 그레이", "실버", "검정", "화이트", "블루"]},
        "tags": ["노트북", "랩탑", "컴퓨터", "업무용", "게이밍", "포터블"],
        "desc_templates": [
            "{brand} {name}은 {cpu} CPU와 {ram}GB RAM으로 빠른 멀티태스킹을 지원합니다. "
            "{display}인치 {panel} 디스플레이로 선명하고 생동감 있는 화면을 제공합니다. "
            "경량 디자인으로 이동 중에도 편리하게 사용할 수 있습니다.",
        ],
        "desc_vars": {
            "cpu": ["Intel Core i7", "AMD Ryzen 7", "Apple M3", "Intel Core i9"],
            "ram": ["16", "32", "64"],
            "display": ["13.3", "14", "15.6", "16"],
            "panel": ["IPS", "OLED", "AMOLED", "Mini LED"],
        },
    },
    "태블릿": {
        "names": ["프리미엄 태블릿", "안드로이드 태블릿", "학습용 태블릿", "드로잉 태블릿",
                  "아이패드", "갤럭시 탭", "키즈 태블릿"],
        "prices": (150000, 1500000),
        "attrs": {"저장용량": ["64GB", "128GB", "256GB", "512GB"],
                  "화면크기": ["8.7인치", "10.4인치", "11인치", "12.9인치", "13인치"]},
        "tags": ["태블릿", "패드", "탭", "학습", "그림", "영상"],
        "desc_templates": [
            "{brand} {name}은 {display}인치 대화면으로 영화, 웹툰, 학습에 최적화되어 있습니다. "
            "가벼운 무게와 슬림한 디자인으로 휴대가 간편합니다. "
            "강력한 배터리로 장시간 사용이 가능하며 고속 충전을 지원합니다.",
        ],
        "desc_vars": {
            "display": ["8.7", "10.4", "11", "12.9"],
        },
    },
    "이어폰/헤드폰": {
        "names": ["무선 이어버드", "노이즈 캔슬링 헤드폰", "게이밍 헤드셋", "오픈형 이어폰",
                  "스포츠 이어폰", "인이어 이어폰", "본딩 헤드폰", "TWS 이어버드"],
        "prices": (15000, 500000),
        "attrs": {"색상": COLORS[:10],
                  "연결방식": ["블루투스 5.3", "유선", "블루투스 5.0", "USB-C"]},
        "tags": ["이어폰", "헤드폰", "무선", "노이즈캔슬링", "음악", "ANC"],
        "desc_templates": [
            "{brand} {name}은 {anc} 기술로 주변 소음을 효과적으로 차단합니다. "
            "{battery}시간의 긴 배터리 수명으로 하루 종일 음악을 즐길 수 있습니다. "
            "인체공학적 디자인으로 장시간 착용해도 편안합니다.",
        ],
        "desc_vars": {
            "anc": ["액티브 노이즈 캔슬링(ANC)", "하이브리드 ANC", "패시브 노이즈 아이솔레이션"],
            "battery": ["6", "8", "10", "24", "30", "36"],
        },
    },
    "가전제품": {
        "names": ["공기청정기", "로봇청소기", "에어프라이어", "전기밥솥", "인덕션",
                  "식기세척기", "의류건조기", "스탠드 선풍기", "가습기", "제습기",
                  "전자레인지", "냉장고", "세탁기", "에어컨"],
        "prices": (30000, 2000000),
        "attrs": {"색상": ["화이트", "실버", "검정", "그레이"],
                  "전압": ["220V", "110V/220V 겸용"]},
        "tags": ["가전", "생활가전", "주방", "청소", "환경", "편리"],
        "desc_templates": [
            "{brand} {name}은 에너지 효율 1등급으로 전기요금을 절약할 수 있습니다. "
            "스마트폰 앱과 연동하여 원격으로 편리하게 제어할 수 있습니다. "
            "조용한 작동 소음과 세련된 디자인으로 어느 공간에도 잘 어울립니다.",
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
    suffix = random.choice(["", " 최신형", " 프로", " 플러스", " 울트라", " 라이트", ""])
    name = f"{brand} {base_name}{suffix}"

    lo, hi = sc["prices"]
    price = random.randrange(lo, hi, 100)

    attrs = {}
    for k, v in sc["attrs"].items():
        attrs[k] = random.choice(v)
    if "색상" not in attrs:
        attrs["색상"] = random.choice(COLORS[:14])

    tmpl = random.choice(sc["desc_templates"])
    dvars = {k: random.choice(v) for k, v in sc.get("desc_vars", {}).items()}
    desc = tmpl.format(brand=brand, name=base_name, **dvars)

    tags = list(set(random.sample(sc["tags"], min(3, len(sc["tags"]))) + [subcat_name]))

    return {
        "id": f"K-{idx:04d}",
        "name": name,
        "brand": brand,
        "category": "전자제품",
        "subcategory": subcat_name,
        "price": price,
        "rating": rand_rating(),
        "review_count": rand_reviews(),
        "in_stock": rand_bool(),
        "description": desc,
        "attributes": attrs,
        "tags": tags,
    }


# ─── 패션 (Fashion) ────────────────────────────────────────────────────────────

FASHION_BRANDS_KR = ["무신사", "지오다노", "탑텐", "스파오", "유니클로", "자라", "H&M", "8seconds",
                      "MLB", "폴로", "나이키", "아디다스", "뉴발란스", "노스페이스", "네파",
                      "K2", "블랙야크", "코오롱스포츠", "빈폴", "타미힐피거", "캘빈클라인",
                      "리바이스", "게스", "클럽모나코", "띠어리"]

FASHION_SUBCATS = {
    "상의": {
        "names": ["면 티셔츠", "기본 맨투맨", "후드 티셔츠", "니트 스웨터", "캐시미어 니트",
                  "반팔 티셔츠", "긴팔 티셔츠", "슬리브리스 탑", "크롭 티셔츠", "오버핏 티셔츠",
                  "줄무늬 티셔츠", "래쉬가드", "폴로 셔츠"],
        "prices": (9900, 150000),
        "attrs": {"사이즈": ["XS", "S", "M", "L", "XL", "2XL", "3XL"],
                  "소재": ["면 100%", "폴리에스터", "코튼 혼방", "린넨", "모달", "뱀부"],
                  "색상": COLORS},
        "tags": ["상의", "티셔츠", "의류", "캐주얼", "데일리", "면티"],
        "desc_templates": [
            "{brand} {name}은 고품질 {material} 소재로 제작되어 피부에 부드럽게 닿습니다. "
            "베이직한 디자인으로 다양한 하의와 매치하기 좋습니다. "
            "세탁 후에도 형태가 유지되어 오래 착용할 수 있습니다.",
        ],
        "desc_vars": {
            "material": ["면", "코튼", "모달", "대나무 섬유", "린넨"],
        },
    },
    "하의": {
        "names": ["스키니 청바지", "와이드 팬츠", "슬랙스", "면 반바지", "미디 스커트",
                  "미니 스커트", "플리츠 스커트", "조거 팬츠", "트레이닝 팬츠", "린넨 팬츠",
                  "치노 팬츠", "버뮤다 쇼츠", "데님 쇼츠"],
        "prices": (15000, 200000),
        "attrs": {"사이즈": ["XS", "S", "M", "L", "XL", "28", "29", "30", "31", "32", "33", "34"],
                  "소재": ["면", "데님", "폴리에스터", "린넨", "울 혼방"],
                  "색상": COLORS},
        "tags": ["하의", "바지", "청바지", "스커트", "캐주얼", "데일리"],
        "desc_templates": [
            "{brand} {name}은 트렌디한 실루엣으로 세련된 룩을 완성해 줍니다. "
            "{material} 소재로 착용감이 편안하고 활동하기 좋습니다. "
            "다양한 상의와 매치하여 여러 스타일을 연출할 수 있습니다.",
        ],
        "desc_vars": {
            "material": ["신축성 있는", "부드러운", "통기성 좋은", "가벼운"],
        },
    },
    "아우터": {
        "names": ["패딩 점퍼", "울 코트", "트렌치 코트", "바람막이", "가죽 재킷",
                  "청 재킷", "블레이저", "후리스 자켓", "롱 패딩", "숏 패딩",
                  "봄 자켓", "봄버 자켓", "카디건"],
        "prices": (29000, 500000),
        "attrs": {"사이즈": ["XS", "S", "M", "L", "XL", "2XL"],
                  "소재": ["나일론", "울", "폴리에스터", "가죽", "면"],
                  "색상": COLORS},
        "tags": ["아우터", "코트", "자켓", "패딩", "겨울", "가을"],
        "desc_templates": [
            "{brand} {name}은 뛰어난 보온성으로 추운 날씨에도 따뜻하게 입을 수 있습니다. "
            "슬림한 핏으로 몸매를 돋보이게 해주며 세련된 디자인을 자랑합니다. "
            "다양한 계절에 레이어링하여 활용도 높게 사용할 수 있습니다.",
        ],
        "desc_vars": {},
    },
    "신발": {
        "names": ["운동화", "캔버스화", "슬립온", "하이탑 스니커즈", "로퍼", "첼시 부츠",
                  "앵클 부츠", "뮬", "슬라이드 샌들", "샌들", "옥스포드", "더비 슈즈",
                  "워커 부츠", "리플 솔 슈즈"],
        "prices": (19000, 400000),
        "attrs": {"사이즈": ["220", "225", "230", "235", "240", "245", "250", "255", "260", "265", "270", "275", "280"],
                  "소재": ["캔버스", "가죽", "합성피혁", "메시", "스웨이드"],
                  "색상": COLORS},
        "tags": ["신발", "운동화", "슈즈", "스니커즈", "부츠", "캐주얼"],
        "desc_templates": [
            "{brand} {name}은 쿠션감이 뛰어난 밑창으로 장시간 착용해도 발이 편안합니다. "
            "세련된 디자인으로 캐주얼부터 세미 포멀까지 다양한 스타일에 매치할 수 있습니다. "
            "내구성이 우수한 소재를 사용하여 오래도록 모양이 변형되지 않습니다.",
        ],
        "desc_vars": {},
    },
    "가방": {
        "names": ["백팩", "크로스백", "토트백", "클러치", "숄더백", "에코백",
                  "미니 백", "메신저 백", "웨이스트 백", "캔버스 토트",
                  "레더 핸드백", "보조 가방", "버킷 백"],
        "prices": (15000, 600000),
        "attrs": {"소재": ["나일론", "가죽", "합성피혁", "캔버스", "패브릭"],
                  "색상": COLORS},
        "tags": ["가방", "백팩", "크로스백", "토트백", "패션", "데일리"],
        "desc_templates": [
            "{brand} {name}은 실용적인 수납 공간과 트렌디한 디자인을 동시에 갖추고 있습니다. "
            "고품질 {material} 소재로 제작되어 내구성이 뛰어납니다. "
            "다양한 코디에 활용하기 좋은 베이직한 디자인으로 오랫동안 사용할 수 있습니다.",
        ],
        "desc_vars": {
            "material": ["나일론", "천연 가죽", "합성 가죽", "코듀라"],
        },
    },
}

def make_fashion(idx):
    subcat_name = random.choices(list(FASHION_SUBCATS.keys()),
                                  weights=[7, 7, 5, 6, 5])[0]
    sc = FASHION_SUBCATS[subcat_name]
    brand = random.choice(FASHION_BRANDS_KR)
    base_name = random.choice(sc["names"])
    name = f"{brand} {base_name}"

    lo, hi = sc["prices"]
    price = random.randrange(lo, hi, 100)

    attrs = {}
    for k, v in sc["attrs"].items():
        attrs[k] = random.choice(v)

    tmpl = random.choice(sc["desc_templates"])
    dvars = {k: random.choice(v) for k, v in sc.get("desc_vars", {}).items()}
    desc = tmpl.format(brand=brand, name=base_name, **dvars)

    tags = list(set(random.sample(sc["tags"], min(4, len(sc["tags"]))) + [subcat_name]))
    color = attrs.get("색상", random.choice(COLORS))
    if color not in tags:
        tags.append(color)

    return {
        "id": f"K-{idx:04d}",
        "name": name,
        "brand": brand,
        "category": "패션",
        "subcategory": subcat_name,
        "price": price,
        "rating": rand_rating(),
        "review_count": rand_reviews(),
        "in_stock": rand_bool(),
        "description": desc,
        "attributes": attrs,
        "tags": tags,
    }


# ─── 홈 (Home) ─────────────────────────────────────────────────────────────────

HOME_BRANDS = [
    "이케아", "한샘", "까사미아", "코웨이", "청호나이스", "다이슨", "3M", "테팔",
    "락앤락", "코렐", "해피콜", "키친아트", "르크루제", "스타우브", "발뮤다",
    "필립스", "오덴세", "룸앤홈", "자주", "생활공작소", "아이리스", "캐리마이키친",
]

HOME_SUBCATS = {
    "주방용품": {
        "names": ["프라이팬 세트", "냄비 세트", "유리 밀폐용기", "도마", "칼 세트",
                  "실리콘 주걱 세트", "믹싱볼 세트", "계량컵 세트", "오믈렛 팬",
                  "주철 냄비", "스테인리스 냄비", "압력솥", "찜기", "와인잔 세트"],
        "prices": (5000, 300000),
        "attrs": {"소재": ["스테인리스", "알루미늄", "주철", "유리", "세라믹", "실리콘"],
                  "색상": ["레드", "블랙", "화이트", "실버", "그린", "파랑"]},
        "tags": ["주방", "요리", "쿠킹", "주방용품", "생활용품", "선물"],
        "desc_templates": [
            "{brand} {name}은 우수한 {material} 소재로 내구성이 뛰어나고 관리가 쉽습니다. "
            "인덕션, 가스레인지 등 다양한 열원에서 사용 가능합니다. "
            "세련된 디자인으로 주방 인테리어를 한층 업그레이드해 드립니다.",
        ],
        "desc_vars": {
            "material": ["스테인리스", "알루미늄 합금", "강화 세라믹", "주철"],
        },
    },
    "침구/수면": {
        "names": ["구스다운 이불", "양모 이불", "면 침대 커버 세트", "메모리폼 베개",
                  "라텍스 매트리스 패드", "전기요", "세미 더블 침대 패드", "쿨링 베개",
                  "마이크로화이버 이불", "여름 이불", "겨울 이불", "다운 베개"],
        "prices": (15000, 400000),
        "attrs": {"사이즈": ["싱글", "더블", "퀸", "킹"],
                  "소재": ["면", "마이크로화이버", "구스다운", "양모", "텐셀"],
                  "색상": COLORS[:10]},
        "tags": ["침구", "이불", "베개", "수면", "침실", "홈리빙"],
        "desc_templates": [
            "{brand} {name}은 부드러운 {material} 소재로 편안한 수면 환경을 제공합니다. "
            "사계절 내내 쾌적하게 사용할 수 있도록 온도 조절 기능이 뛰어납니다. "
            "알레르기 방지 처리로 민감한 피부에도 안전하게 사용할 수 있습니다.",
        ],
        "desc_vars": {
            "material": ["면", "구스다운", "텐셀", "대나무 섬유", "마이크로화이버"],
        },
    },
    "인테리어": {
        "names": ["캔들 홀더", "아로마 디퓨저", "화분 세트", "액자", "벽시계",
                  "쿠션 커버", "커튼", "러그", "인공 화분", "책상 정리함",
                  "테이블 램프", "스탠드 조명", "장식 소품 세트", "화병"],
        "prices": (5000, 200000),
        "attrs": {"소재": ["원목", "금속", "유리", "패브릭", "세라믹", "플라스틱"],
                  "색상": COLORS},
        "tags": ["인테리어", "홈데코", "장식", "인테리어소품", "선물", "홈리빙"],
        "desc_templates": [
            "{brand} {name}은 트렌디한 디자인으로 공간에 감각적인 포인트를 더해줍니다. "
            "고급스러운 {material} 소재를 사용하여 오랫동안 변형 없이 사용할 수 있습니다. "
            "선물용으로도 인기가 높으며 다양한 인테리어 스타일에 잘 어울립니다.",
        ],
        "desc_vars": {
            "material": ["원목", "강화 유리", "세라믹", "황동", "대리석"],
        },
    },
    "수납/정리": {
        "names": ["수납 바스켓 세트", "옷장 정리함", "서랍 분리대", "신발장 정리대",
                  "다용도 선반", "옷 수납 박스", "투명 정리함", "진공 압축 백",
                  "케이블 정리함", "책상 서랍 정리", "주방 서랍 정리대", "냉장고 정리함"],
        "prices": (3000, 120000),
        "attrs": {"소재": ["PP 플라스틱", "패브릭", "금속", "대나무", "MDF"],
                  "색상": ["화이트", "그레이", "투명", "베이지", "검정"]},
        "tags": ["수납", "정리", "정리정돈", "수납용품", "생활용품", "집안정리"],
        "desc_templates": [
            "{brand} {name}은 공간을 효율적으로 활용할 수 있도록 설계된 제품입니다. "
            "견고한 {material} 소재로 무거운 물건도 안전하게 보관할 수 있습니다. "
            "모듈형 디자인으로 필요에 따라 구성을 자유롭게 변경할 수 있습니다.",
        ],
        "desc_vars": {
            "material": ["PP", "고강도 플라스틱", "대나무", "금속"],
        },
    },
    "욕실용품": {
        "names": ["면 수건 세트", "욕실 매트", "칫솔 홀더", "비누 디스펜서",
                  "욕실 선반", "샤워 커튼", "수건 걸이", "욕실 수납함",
                  "샤워 헤드", "화장실 브러시 세트", "욕실 거울", "물비누 세트"],
        "prices": (5000, 150000),
        "attrs": {"소재": ["면", "알루미늄", "스테인리스", "실리콘", "플라스틱"],
                  "색상": ["화이트", "그레이", "베이지", "민트", "블랙", "실버"]},
        "tags": ["욕실", "화장실", "목욕", "욕실용품", "생활용품", "청결"],
        "desc_templates": [
            "{brand} {name}은 흡수력이 뛰어난 소재로 제작되어 빠르게 물기를 제거합니다. "
            "항균 처리가 되어 있어 위생적으로 사용할 수 있습니다. "
            "심플한 디자인으로 욕실 인테리어와 잘 어울립니다.",
        ],
        "desc_vars": {},
    },
}

def make_home(idx):
    subcat_name = random.choices(list(HOME_SUBCATS.keys()),
                                  weights=[6, 5, 6, 5, 4])[0]
    sc = HOME_SUBCATS[subcat_name]
    brand = random.choice(HOME_BRANDS)
    base_name = random.choice(sc["names"])
    name = f"{brand} {base_name}"

    lo, hi = sc["prices"]
    price = random.randrange(lo, hi, 100)

    attrs = {}
    for k, v in sc["attrs"].items():
        attrs[k] = random.choice(v)

    tmpl = random.choice(sc["desc_templates"])
    dvars = {k: random.choice(v) for k, v in sc.get("desc_vars", {}).items()}
    desc = tmpl.format(brand=brand, name=base_name, **dvars)

    tags = list(set(random.sample(sc["tags"], min(4, len(sc["tags"]))) + [subcat_name]))

    return {
        "id": f"K-{idx:04d}",
        "name": name,
        "brand": brand,
        "category": "홈",
        "subcategory": subcat_name,
        "price": price,
        "rating": rand_rating(),
        "review_count": rand_reviews(),
        "in_stock": rand_bool(),
        "description": desc,
        "attributes": attrs,
        "tags": tags,
    }


# ─── 스포츠 (Sports) ───────────────────────────────────────────────────────────

SPORTS_BRANDS = [
    "나이키", "아디다스", "언더아머", "뉴발란스", "푸마", "아식스", "미즈노",
    "살로몬", "콜롬비아", "노스페이스", "K2", "블랙야크", "네파", "밀레",
    "데카트론", "스쿼시", "윌슨", "헤드", "요넥스", "미즈노",
    "스컬캔디", "트레일블레이저", "마무트", "파타고니아",
]

SPORTS_SUBCATS = {
    "헬스/피트니스": {
        "names": ["덤벨 세트", "케틀벨", "요가 매트", "폼 롤러", "저항 밴드 세트",
                  "점프 줄넘기", "운동용 장갑", "아령", "바벨 세트", "푸시업 바",
                  "복근 운동기구", "밸런스 볼", "시소형 스텝퍼", "악력기"],
        "prices": (5000, 300000),
        "attrs": {"무게": ["1kg", "2kg", "3kg", "5kg", "8kg", "10kg", "15kg", "20kg"],
                  "색상": COLORS[:10],
                  "소재": ["고무", "강철", "PVC", "폼", "네오프렌"]},
        "tags": ["헬스", "운동", "피트니스", "근력운동", "다이어트", "홈트레이닝"],
        "desc_templates": [
            "{brand} {name}은 전문가 수준의 품질로 효과적인 근력 운동을 돕습니다. "
            "논슬립 그립으로 안전하게 운동할 수 있으며 내구성이 뛰어납니다. "
            "집에서도 편리하게 사용할 수 있어 홈트레이닝에 최적화된 제품입니다.",
        ],
        "desc_vars": {},
    },
    "등산/아웃도어": {
        "names": ["등산화", "등산 배낭", "등산 폴대", "방풍 재킷", "등산 바지",
                  "등산 장갑", "등산 모자", "트레킹 스틱", "헬멧", "등산 양말",
                  "캠핑 텐트", "침낭", "등산용 물통", "헤드랜턴"],
        "prices": (15000, 600000),
        "attrs": {"사이즈": ["S", "M", "L", "XL", "230", "240", "250", "260", "270", "280"],
                  "색상": COLORS,
                  "소재": ["나일론", "고어텍스", "폴리에스터", "알루미늄"]},
        "tags": ["등산", "아웃도어", "트레킹", "캠핑", "산악", "하이킹"],
        "desc_templates": [
            "{brand} {name}은 고강도 아웃도어 환경에서도 뛰어난 성능을 발휘합니다. "
            "방수 및 방풍 기능으로 다양한 날씨 조건에서 쾌적하게 활동할 수 있습니다. "
            "경량 설계로 장거리 트레킹에서도 부담 없이 사용할 수 있습니다.",
        ],
        "desc_vars": {},
    },
    "자전거/라이딩": {
        "names": ["자전거 헬멧", "사이클링 반바지", "사이클링 장갑", "자전거 라이트",
                  "자전거 자물쇠", "자전거 안장", "자전거 물통 케이지",
                  "사이클링 저지", "자전거 백팩", "자전거 공구 세트",
                  "자전거 패니어 백", "사이클링 신발"],
        "prices": (10000, 400000),
        "attrs": {"사이즈": ["S", "M", "L", "XL"],
                  "색상": COLORS,
                  "호환성": ["MTB", "로드바이크", "생활자전거", "범용"]},
        "tags": ["자전거", "사이클링", "라이딩", "MTB", "로드바이크", "자전거용품"],
        "desc_templates": [
            "{brand} {name}은 안전하고 편안한 라이딩 경험을 위해 설계되었습니다. "
            "경량 소재를 사용하여 장거리 라이딩에서도 피로감을 최소화합니다. "
            "뛰어난 공기역학적 디자인으로 속도와 효율성을 높여줍니다.",
        ],
        "desc_vars": {},
    },
    "수영/수상스포츠": {
        "names": ["수영복", "수영 고글", "수영 모자", "핀 세트", "수영 킥보드",
                  "스노클링 세트", "워터슈즈", "래쉬가드", "서프보드 리쉬",
                  "수영 가방", "귀마개 세트", "코클립"],
        "prices": (5000, 200000),
        "attrs": {"사이즈": ["XS", "S", "M", "L", "XL"],
                  "색상": COLORS,
                  "소재": ["폴리우레탄", "나일론", "실리콘", "네오프렌"]},
        "tags": ["수영", "수상스포츠", "스노클링", "서핑", "물놀이", "여름"],
        "desc_templates": [
            "{brand} {name}은 내염소성 소재로 오래도록 선명한 색상을 유지합니다. "
            "유체역학적 설계로 물의 저항을 최소화하여 빠른 수영을 가능하게 합니다. "
            "UV 차단 기능이 있어 야외 활동 시 피부를 보호해 줍니다.",
        ],
        "desc_vars": {},
    },
    "구기 스포츠": {
        "names": ["축구공", "농구공", "배구공", "야구 글러브", "테니스 라켓",
                  "배드민턴 라켓 세트", "탁구 라켓 세트", "골프 클럽 세트",
                  "축구 스파이크", "농구화", "야구 배트", "볼링공"],
        "prices": (10000, 500000),
        "attrs": {"사이즈": ["3호", "4호", "5호", "남성용", "여성용", "주니어"],
                  "색상": COLORS,
                  "소재": ["천연 가죽", "PU 가죽", "고무", "탄소 섬유"]},
        "tags": ["구기", "스포츠", "축구", "농구", "테니스", "배드민턴"],
        "desc_templates": [
            "{brand} {name}은 공인 규격에 맞는 전문가용 제품입니다. "
            "고급 소재를 사용하여 내구성이 우수하며 일관된 성능을 발휘합니다. "
            "초보자부터 프로 선수까지 모든 수준의 플레이어에게 적합합니다.",
        ],
        "desc_vars": {},
    },
}

def make_sports(idx):
    subcat_name = random.choices(list(SPORTS_SUBCATS.keys()),
                                  weights=[7, 6, 5, 5, 7])[0]
    sc = SPORTS_SUBCATS[subcat_name]
    brand = random.choice(SPORTS_BRANDS)
    base_name = random.choice(sc["names"])
    name = f"{brand} {base_name}"

    lo, hi = sc["prices"]
    price = random.randrange(lo, hi, 100)

    attrs = {}
    for k, v in sc["attrs"].items():
        attrs[k] = random.choice(v)

    tmpl = random.choice(sc["desc_templates"])
    dvars = {k: random.choice(v) for k, v in sc.get("desc_vars", {}).items()}
    desc = tmpl.format(brand=brand, name=base_name, **dvars)

    tags = list(set(random.sample(sc["tags"], min(4, len(sc["tags"]))) + [subcat_name]))

    return {
        "id": f"K-{idx:04d}",
        "name": name,
        "brand": brand,
        "category": "스포츠",
        "subcategory": subcat_name,
        "price": price,
        "rating": rand_rating(),
        "review_count": rand_reviews(),
        "in_stock": rand_bool(),
        "description": desc,
        "attributes": attrs,
        "tags": tags,
    }


# ─── 뷰티 (Beauty) ─────────────────────────────────────────────────────────────

BEAUTY_BRANDS = [
    "설화수", "후", "헤라", "이니스프리", "에뛰드", "토니모리", "스킨푸드",
    "네이처리퍼블릭", "미샤", "더페이스샵", "라네즈", "아모레퍼시픽",
    "LG생활건강", "닥터자르트", "코스알엑스", "조선미녀", "클리오",
    "3CE", "롬앤", "웨이크메이크", "메디힐", "JMsolution",
    "맥", "샤넬", "디올", "랑콤", "에스티로더",
]

BEAUTY_SUBCATS = {
    "스킨케어": {
        "names": ["수분 에센스", "히알루론산 세럼", "레티놀 크림", "나이아신아마이드 토너",
                  "비타민 C 앰플", "EGF 크림", "콜라겐 마스크팩", "AHA/BHA 필링 패드",
                  "썬크림 SPF50+", "클렌징 폼", "미셀라 클렌징 워터", "아이 크림",
                  "수분 크림", "토닝 패드", "로션", "스킨 토너"],
        "prices": (3000, 150000),
        "attrs": {"피부타입": ["건성", "지성", "복합성", "민감성", "모든 피부"],
                  "용량": ["30ml", "50ml", "100ml", "150ml", "200ml", "250ml"],
                  "주요성분": ["히알루론산", "레티놀", "나이아신아마이드", "비타민C", "EGF", "펩타이드"]},
        "tags": ["스킨케어", "피부관리", "보습", "미백", "안티에이징", "수분"],
        "desc_templates": [
            "{brand} {name}은 {ingredient} 성분을 고농도로 함유하여 피부 고민을 효과적으로 개선합니다. "
            "피부 자극을 최소화한 저자극 포뮬러로 민감한 피부에도 안전하게 사용할 수 있습니다. "
            "빠른 흡수력으로 끈적임 없이 촉촉한 피부를 유지시켜 줍니다.",
        ],
        "desc_vars": {
            "ingredient": ["히알루론산", "레티놀", "나이아신아마이드", "비타민 C",
                           "EGF", "펩타이드", "세라마이드", "판테놀"],
        },
    },
    "메이크업": {
        "names": ["쿠션 파운데이션", "리퀴드 파운데이션", "비비 크림", "컨실러",
                  "파우더 팩트", "블러셔", "하이라이터", "아이섀도 팔레트",
                  "마스카라", "아이라이너", "립스틱", "립틴트", "립글로스",
                  "눈썹 펜슬", "컨투어 팔레트", "픽서 미스트"],
        "prices": (3000, 80000),
        "attrs": {"색상": ["#01 아이보리", "#02 베이지", "#21 웜 베이지", "#23 내추럴 베이지",
                           "코랄 핑크", "로즈 핑크", "레드", "뉴드", "버건디", "브라운"],
                  "피부톤": ["웜톤", "쿨톤", "뉴트럴"],
                  "마감감": ["매트", "세미매트", "새틴", "글로우", "데미글로우"]},
        "tags": ["메이크업", "화장품", "파운데이션", "립스틱", "아이메이크업", "코스메틱"],
        "desc_templates": [
            "{brand} {name}은 가볍고 촉촉한 텍스처로 자연스럽고 완벽한 커버력을 제공합니다. "
            "지속력이 뛰어나 오후에도 들뜸 없이 맑고 밀착감 있는 마무리가 유지됩니다. "
            "피부 전문가와 함께 개발한 스킨케어 성분이 포함되어 메이크업 하면서 피부도 가꿀 수 있습니다.",
        ],
        "desc_vars": {},
    },
    "헤어케어": {
        "names": ["손상 모발 샴푸", "두피 케어 트리트먼트", "헤어 마스크 팩",
                  "헤어 에센스", "볼륨업 드라이 샴푸", "열 보호 헤어 스프레이",
                  "컬링 크림", "헤어 왁스", "퍼밍 젤", "모발 영양 앰플",
                  "헤어 오일", "컨디셔너", "두피 스케일러"],
        "prices": (5000, 80000),
        "attrs": {"모발타입": ["손상모", "건성", "지성", "곱슬모", "가는모", "모든 모발"],
                  "용량": ["100ml", "150ml", "200ml", "250ml", "300ml", "400ml"]},
        "tags": ["헤어케어", "샴푸", "트리트먼트", "두피", "모발", "헤어"],
        "desc_templates": [
            "{brand} {name}은 손상된 모발을 집중적으로 케어하여 건강하고 윤기 나는 머리카락으로 회복시켜 줍니다. "
            "두피 자극 없는 순한 성분으로 매일 사용해도 안심할 수 있습니다. "
            "풍부한 거품과 상쾌한 향으로 샤워 시간을 더욱 즐겁게 만들어 줍니다.",
        ],
        "desc_vars": {},
    },
    "향수/바디케어": {
        "names": ["플로럴 퍼퓸", "머스크 향수", "오드 뚜왈렛", "바디 로션",
                  "바디 워시", "바디 스크럽", "핸드 크림", "풋 크림",
                  "데오도란트", "바디 오일", "입술 오일", "바스 솔트"],
        "prices": (3000, 200000),
        "attrs": {"용량": ["30ml", "50ml", "100ml", "150ml", "200ml", "250ml"],
                  "향": ["플로럴", "시트러스", "우디", "머스크", "오리엔탈", "아쿠아틱"]},
        "tags": ["향수", "바디케어", "보습", "바디로션", "핸드크림", "향기"],
        "desc_templates": [
            "{brand} {name}은 고급 향료를 사용하여 은은하고 오래 지속되는 향기를 제공합니다. "
            "피부에 빠르게 흡수되어 끈적임 없이 촉촉하고 부드러운 피부 결을 유지시켜 줍니다. "
            "자극성 성분을 배제한 더마 테스트 완료 제품으로 민감한 피부에도 사용 가능합니다.",
        ],
        "desc_vars": {},
    },
    "네일케어": {
        "names": ["젤 네일 폴리시", "일반 네일 폴리시", "네일 탑코트", "베이스코트",
                  "큐티클 오일", "네일 강화제", "속건 네일 폴리시", "글리터 네일",
                  "네일 스티커", "네일 리무버", "네일 케어 세트", "젤 램프"],
        "prices": (3000, 60000),
        "attrs": {"색상": ["레드", "핑크", "누드", "베이지", "버건디", "코랄",
                           "퍼플", "블루", "그린", "블랙", "화이트", "글리터"],
                  "타입": ["크림", "글리터", "홀로그램", "젤", "쉬머"]},
        "tags": ["네일", "네일아트", "매니큐어", "젤네일", "뷰티", "셀프네일"],
        "desc_templates": [
            "{brand} {name}은 발색력이 뛰어나고 한 번 발라도 깔끔한 마무리를 연출합니다. "
            "칩이 잘 되지 않아 오랫동안 선명한 색상을 유지할 수 있습니다. "
            "포름알데히드, 톨루엔 등 유해 성분을 배제하여 건강한 네일 케어가 가능합니다.",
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
    name = f"{brand} {base_name}"

    lo, hi = sc["prices"]
    price = random.randrange(lo, hi, 100)

    attrs = {}
    for k, v in sc["attrs"].items():
        attrs[k] = random.choice(v)

    tmpl = random.choice(sc["desc_templates"])
    dvars = {k: random.choice(v) for k, v in sc.get("desc_vars", {}).items()}
    desc = tmpl.format(brand=brand, name=base_name, **dvars)

    tags = list(set(random.sample(sc["tags"], min(4, len(sc["tags"]))) + [subcat_name]))

    return {
        "id": f"K-{idx:04d}",
        "name": name,
        "brand": brand,
        "category": "뷰티",
        "subcategory": subcat_name,
        "price": price,
        "rating": rand_rating(),
        "review_count": rand_reviews(),
        "in_stock": rand_bool(),
        "description": desc,
        "attributes": attrs,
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
    from collections import defaultdict

    cat_counts = defaultdict(int)
    cat_prices = defaultdict(list)
    cat_brands = defaultdict(set)

    for p in products:
        cat = p["category"]
        cat_counts[cat] += 1
        cat_prices[cat].append(p["price"])
        cat_brands[cat].add(p["brand"])

    summary = {
        "total_products": len(products),
        "categories": {},
    }
    for cat, count in cat_counts.items():
        prices = cat_prices[cat]
        summary["categories"][cat] = {
            "count": count,
            "price_range": {
                "min": min(prices),
                "max": max(prices),
                "avg": round(sum(prices) / len(prices)),
            },
            "brand_count": len(cat_brands[cat]),
        }
    return summary


if __name__ == "__main__":
    out_dir = Path(__file__).parent

    print("Generating 5,000 Korean product records...")
    products = build_products()

    products_path = out_dir / "products_korean.json"
    with open(products_path, "w", encoding="utf-8") as f:
        json.dump(products, f, ensure_ascii=False, indent=2)
    print(f"Wrote {len(products)} records → {products_path}")

    summary = build_summary(products)
    summary_path = out_dir / "products_korean_summary.json"
    with open(summary_path, "w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)
    print(f"Wrote summary → {summary_path}")

    # quick sanity
    for cat, info in summary["categories"].items():
        print(f"  {cat}: {info['count']} products, "
              f"₩{info['price_range']['min']:,}–₩{info['price_range']['max']:,} avg ₩{info['price_range']['avg']:,}, "
              f"{info['brand_count']} brands")
