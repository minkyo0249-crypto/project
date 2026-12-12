
import streamlit as st
import datetime
import io
import os
import tempfile
from zoneinfo import ZoneInfo
import requests
import pandas as pd
import matplotlib.pyplot as plt
from matplotlib import font_manager as fm
from PIL import Image, ImageDraw, ImageFont
from season import load_asos, season_table, get_season


st.set_page_config(
    page_title="그날은 무슨 계절이었을까?",
    page_icon="🍂",
    layout="wide"
)

SEOUL_TZ = ZoneInfo("Asia/Seoul")


def get_seoul_now():
    return datetime.datetime.now(SEOUL_TZ)


def _download_fallback_kr_font():
    font_dir = os.path.join(tempfile.gettempdir(), "kr_fonts_cache")
    target_ttf = os.path.join(font_dir, "NanumGothic-Regular.ttf")
    if os.path.exists(target_ttf) and os.path.getsize(target_ttf) > 10000:
        return target_ttf

    os.makedirs(font_dir, exist_ok=True)
    candidates = [
        "https://github.com/google/fonts/raw/main/ofl/nanumgothic/NanumGothic-Regular.ttf",
        "https://raw.githubusercontent.com/google/fonts/main/ofl/nanumgothic/NanumGothic-Regular.ttf",
    ]
    headers = {"User-Agent": "Mozilla/5.0"}
    for url in candidates:
        try:
            resp = requests.get(url, headers=headers, timeout=8)
            if resp.status_code == 200 and resp.content and len(resp.content) > 10000:
                with open(target_ttf, "wb") as f:
                    f.write(resp.content)
                return target_ttf
        except Exception:
            continue
    return None


def _discover_kr_fonts():
    keywords = [
        "nanum", "malgun", "noto sans cjk", "notosanscjk",
        "applegothic", "applesdgothic", "batang", "gulim",
        "dotum", "gungsuh", "un", "baekmuk", "spoqa", "pretendard"
    ]
    found_files = []
    seen = set()

    explicit_paths = [
        "/usr/share/fonts/truetype/nanum/NanumGothic.ttf",
        "/usr/share/fonts/truetype/nanum/NanumGothicBold.ttf",
        "/usr/share/fonts/truetype/nanum/NanumBarunGothic.ttf",
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
        "C:/Windows/Fonts/malgun.ttf",
        "C:/Windows/Fonts/malgunbd.ttf",
    ]

    for p in explicit_paths:
        if os.path.exists(p) and p not in seen:
            seen.add(p)
            found_files.append(p)

    try:
        sys_fonts = (
            fm.findSystemFonts(fontext="ttf")
            + fm.findSystemFonts(fontext="otf")
            + fm.findSystemFonts(fontext="ttc")
        )
    except Exception:
        sys_fonts = []

    for p in sys_fonts:
        p_low = p.lower()
        if any(k in p_low for k in keywords) and p not in seen:
            seen.add(p)
            found_files.append(p)

    if not found_files:
        dl_path = _download_fallback_kr_font()
        if dl_path and os.path.exists(dl_path):
            found_files.append(dl_path)

    for p in found_files:
        try:
            fm.fontManager.addfont(p)
        except Exception:
            pass

    regular_path = None
    bold_path = None

    for p in found_files:
        p_low = p.lower()
        if regular_path is None and not any(b in p_low for b in ["bold", "bd", "heavy", "black"]):
            regular_path = p
        if bold_path is None and any(b in p_low for b in ["bold", "bd"]):
            bold_path = p

    if regular_path is None and found_files:
        regular_path = found_files[0]
    if bold_path is None:
        bold_path = regular_path

    return regular_path, bold_path


KR_FONT_REGULAR_PATH, KR_FONT_BOLD_PATH = _discover_kr_fonts()

KR_FONT_REGULAR = fm.FontProperties(fname=KR_FONT_REGULAR_PATH) if KR_FONT_REGULAR_PATH else None
KR_FONT_BOLD = fm.FontProperties(fname=KR_FONT_BOLD_PATH) if KR_FONT_BOLD_PATH else KR_FONT_REGULAR

if KR_FONT_REGULAR:
    font_name = KR_FONT_REGULAR.get_name()
    plt.rcParams["font.family"] = font_name
    plt.rcParams["font.sans-serif"] = [font_name]
plt.rcParams["axes.unicode_minus"] = False


KMA_STATION_CODES = {
    "서울": "108",
    "부산": "159",
    "대구": "143",
    "인천": "112",
    "광주": "156",
    "울산": "152",
    "제주": "184",
    "청주": "131"
}


@st.cache_data
def load_season_table():
    return season_table(load_asos("asos_daily.csv"))


SEASON_TABLE = load_season_table()

CITY_LANDMARK_INFO = {
    "서울": ("경복궁", "조선 법궁과 북악산 전경"),
    "부산": ("광안대교", "해운대·광안리 해안 경관"),
    "대구": ("팔공산", "갓바위와 산세 풍경"),
    "인천": ("인천대교", "서해 바다와 해상 교량"),
    "광주": ("무등산", "주상절리와 자연 경관"),
    "대전": ("한빛탑", "엑스포과학공원과 갑천 일대"),
    "울산": ("태화강 국가정원", "강변 정원과 대나무숲"),
    "제주": ("성산일출봉", "화산 분화구와 해안 절벽"),
    "강릉": ("경포대", "경포호수와 동해 풍경"),
    "전주": ("전주 한옥마을", "전통 한옥 지붕과 골목"),
    "청주": ("상당산성", "산성 성곽과 숲길"),
    "수원": ("수원 화성", "성곽과 팔달산 전경"),
    "춘천": ("의암호", "호반과 산이 어우러진 풍경"),
    "안동": ("하회마을", "낙동강과 전통 가옥"),
    "포항": ("호미곶 상생의 손", "동해 일출 명소"),
    "목포": ("유달산", "다도해와 기암괴석"),
    "여수": ("오동도", "남해 섬과 동백길"),
    "창원": ("진해 여좌천", "천변 산책로와 계절 풍경"),
}

SEASON_PALETTE = {
    "봄": {"bg_top": (224, 247, 234), "bg_bot": (254, 243, 199), "accent": (22, 163, 74), "badge": (219, 39, 119)},
    "여름": {"bg_top": (219, 234, 254), "bg_bot": (186, 230, 253), "accent": (2, 132, 199), "badge": (217, 119, 6)},
    "가을": {"bg_top": (255, 237, 213), "bg_bot": (254, 215, 170), "accent": (194, 65, 12), "badge": (185, 28, 28)},
    "겨울": {"bg_top": (226, 232, 240), "bg_bot": (203, 213, 225), "accent": (30, 64, 175), "badge": (14, 165, 233)},
}

KOREAN_WEEKDAYS = ["월", "화", "수", "목", "금", "토", "일"]


def load_readme_manual():
    base_dir = os.path.dirname(os.path.abspath(__file__))
    candidates = [
        os.path.join(base_dir, "README.md"),
        os.path.join(base_dir, "readme.md"),
        os.path.join(base_dir, "readme_md.md"),
        os.path.join(os.path.dirname(base_dir), "README.md"),
        os.path.join(os.path.dirname(base_dir), "readme_md.md"),
    ]
    for path in candidates:
        if os.path.exists(path):
            try:
                with open(path, "r", encoding="utf-8") as f:
                    return f.read()
            except Exception:
                continue
    return "사용설명서 파일을 불러오지 못했습니다. 저장소에 README.md 파일이 있는지 확인해 주세요."


def _get_font_safe(size, bold=False):
    font_candidates = []
    if bold and KR_FONT_BOLD_PATH:
        font_candidates.append(KR_FONT_BOLD_PATH)
    if KR_FONT_REGULAR_PATH:
        font_candidates.append(KR_FONT_REGULAR_PATH)

    font_candidates.extend([
        "/usr/share/fonts/truetype/nanum/NanumGothicBold.ttf" if bold else "/usr/share/fonts/truetype/nanum/NanumGothic.ttf",
        "C:/Windows/Fonts/malgunbd.ttf" if bold else "C:/Windows/Fonts/malgun.ttf",
    ])

    for path in font_candidates:
        if path:
            try:
                return ImageFont.truetype(path, size)
            except Exception:
                continue
    return ImageFont.load_default()


def create_city_landmark_image(city_name, season_label="대표"):
    landmark_name, subtitle = CITY_LANDMARK_INFO.get(
        city_name,
        (f"{city_name} 대표 명소", "지역 주요 명소 풍경")
    )
    palette = SEASON_PALETTE.get(
        season_label,
        {"bg_top": (224, 242, 254), "bg_bot": (241, 245, 249), "accent": (15, 23, 42), "badge": (37, 99, 235)}
    )

    width, height = 800, 450
    image = Image.new("RGB", (width, height), palette["bg_top"])
    draw = ImageDraw.Draw(image)

    for y in range(height):
        ratio = y / max(height - 1, 1)
        r = int(palette["bg_top"][0] * (1 - ratio) + palette["bg_bot"][0] * ratio)
        g = int(palette["bg_top"][1] * (1 - ratio) + palette["bg_bot"][1] * ratio)
        b = int(palette["bg_top"][2] * (1 - ratio) + palette["bg_bot"][2] * ratio)
        draw.line([(0, y), (width, y)], fill=(r, g, b))

    draw.ellipse([590, 36, 730, 176], fill=palette["badge"])
    draw.polygon(
        [(0, 325), (210, 220), (440, 305), (800, 210), (800, 450), (0, 450)],
        fill=palette["accent"]
    )
    draw.rectangle([0, 345, width, height], fill=(255, 255, 255))

    draw.rounded_rectangle([42, 42, 540, 285], radius=22, fill=(255, 255, 255), outline=palette["accent"], width=3)

    font_tag = _get_font_safe(22, bold=True)
    font_title = _get_font_safe(46, bold=True)
    font_desc = _get_font_safe(24, bold=False)
    font_footer = _get_font_safe(24, bold=True)

    draw.rounded_rectangle([68, 66, 265, 108], radius=12, fill=palette["accent"])
    draw.text((84, 74), f"{city_name} · {season_label}", fill=(255, 255, 255), font=font_tag)

    draw.text((68, 130), landmark_name, fill=(15, 23, 42), font=font_title)
    draw.text((68, 205), subtitle, fill=(71, 85, 105), font=font_desc)
    draw.text((42, 382), f"{city_name} 대표 명소 — {landmark_name}", fill=palette["accent"], font=font_footer)

    return image


def render_city_landmark_card(city_name, season_label="대표", caption_prefix="🏛️"):
    landmark_name, _ = CITY_LANDMARK_INFO.get(
        city_name,
        (f"{city_name} 대표 명소", "지역 주요 명소 풍경")
    )
    try:
        img = create_city_landmark_image(city_name, season_label)
        st.image(
            img,
            caption=f"{caption_prefix} {city_name} · {landmark_name} ({season_label})",
            width="stretch"
        )
    except Exception:
        st.info(f"{caption_prefix} {city_name} 대표 명소: **{landmark_name}** ({season_label})")


def format_date_with_weekday(d):
    wd = KOREAN_WEEKDAYS[d.weekday()]
    return f"{d.strftime('%m-%d')}\n({wd})"


def get_solar_term_season(month, day):
    md = month * 100 + day
    if 204 <= md < 505:
        return "봄", "입춘"
    elif 505 <= md < 807:
        return "여름", "입하"
    elif 807 <= md < 1107:
        return "가을", "입추"
    else:
        return "겨울", "입동"


def build_sky_svg(phase, is_rain, is_snow, cloud_level, season="봄"):
    if is_rain:
        return '<svg width="200" height="140" viewBox="0 0 200 140" xmlns="http://www.w3.org/2000/svg"><ellipse cx="68" cy="46" rx="40" ry="20" fill="#94A3B8"/><ellipse cx="105" cy="38" rx="48" ry="24" fill="#64748B"/><ellipse cx="140" cy="48" rx="36" ry="18" fill="#94A3B8"/><line x1="65" y1="74" x2="55" y2="102" stroke="#38BDF8" stroke-width="3.5" stroke-linecap="round"/><line x1="92" y1="78" x2="82" y2="106" stroke="#38BDF8" stroke-width="3.5" stroke-linecap="round"/><line x1="119" y1="74" x2="109" y2="102" stroke="#38BDF8" stroke-width="3.5" stroke-linecap="round"/><line x1="144" y1="78" x2="134" y2="106" stroke="#38BDF8" stroke-width="3.5" stroke-linecap="round"/></svg>'

    if is_snow:
        return '<svg width="200" height="140" viewBox="0 0 200 140" xmlns="http://www.w3.org/2000/svg"><ellipse cx="80" cy="42" rx="46" ry="20" fill="#CBD5E1"/><ellipse cx="125" cy="40" rx="42" ry="18" fill="#E2E8F0"/><circle cx="62" cy="80" r="5" fill="#FFFFFF"/><circle cx="92" cy="96" r="6" fill="#FFFFFF"/><circle cx="122" cy="78" r="4.5" fill="#FFFFFF"/><circle cx="146" cy="96" r="5.5" fill="#FFFFFF"/></svg>'

    if cloud_level == "heavy":
        return '<svg width="200" height="140" viewBox="0 0 200 140" xmlns="http://www.w3.org/2000/svg"><ellipse cx="78" cy="74" rx="54" ry="24" fill="#CBD5E1" stroke="#94A3B8" stroke-width="2"/><circle cx="54" cy="60" r="22" fill="#E2E8F0"/><circle cx="92" cy="50" r="28" fill="#F1F5F9"/><circle cx="124" cy="62" r="20" fill="#E2E8F0"/></svg>'

    if phase == "sunrise":
        sun_color, sun_y = "#FF7B54", 74
    elif phase == "day":
        sun_color, sun_y = "#FFD43B", 62
    elif phase == "sunset":
        sun_color, sun_y = "#FF5E62", 78
    else:
        return '<svg width="200" height="140" viewBox="0 0 200 140" xmlns="http://www.w3.org/2000/svg"><circle cx="112" cy="62" r="34" fill="#F8FAFC"/><circle cx="125" cy="53" r="30" fill="#0F172A"/><circle cx="45" cy="36" r="2" fill="#FFFFFF"/><circle cx="76" cy="26" r="2.2" fill="#FFFFFF"/><circle cx="162" cy="42" r="2" fill="#FFFFFF"/></svg>'

    ray_circle = f'<circle cx="110" cy="{sun_y}" r="52" fill="#FFE066" opacity="0.4"/>' if (season == "여름" and phase == "day") else ""
    lower_cloud = '<ellipse cx="98" cy="96" rx="46" ry="15" fill="#FFFFFF" opacity="0.92"/><circle cx="76" cy="88" r="15" fill="#FFFFFF" opacity="0.92"/><circle cx="104" cy="84" r="18" fill="#FFFFFF" opacity="0.95"/><circle cx="126" cy="90" r="14" fill="#FFFFFF" opacity="0.92"/>' if cloud_level == "light" else ""

    return f'<svg width="200" height="140" viewBox="0 0 200 140" xmlns="http://www.w3.org/2000/svg">{ray_circle}<circle cx="110" cy="{sun_y}" r="36" fill="{sun_color}"/>{lower_cloud}</svg>'


def build_scene_decor_svg(is_rain, is_snow, season):
    if is_rain:
        return '<svg width="100%" height="140" viewBox="0 0 1200 140" preserveAspectRatio="none" xmlns="http://www.w3.org/2000/svg"><ellipse cx="240" cy="112" rx="95" ry="11" fill="#38BDF8" opacity="0.45"/><ellipse cx="680" cy="118" rx="120" ry="13" fill="#38BDF8" opacity="0.4"/><ellipse cx="1020" cy="110" rx="85" ry="10" fill="#38BDF8" opacity="0.4"/><g transform="translate(220, 38)"><path d="M 10 24 Q 30 2 50 24 Z" fill="#EF4444"/><line x1="30" y1="24" x2="30" y2="56" stroke="#78350F" stroke-width="2.5"/><circle cx="30" cy="36" r="7" fill="#FDBA74"/><rect x="23" y="43" width="14" height="24" rx="4" fill="#FACC15"/><line x1="26" y1="67" x2="22" y2="84" stroke="#0284C7" stroke-width="4"/><line x1="34" y1="67" x2="40" y2="82" stroke="#0284C7" stroke-width="4"/></g></svg>'

    if is_snow:
        return '<svg width="100%" height="140" viewBox="0 0 1200 140" preserveAspectRatio="none" xmlns="http://www.w3.org/2000/svg"><path d="M 0 100 Q 300 88 600 100 T 1200 94 L 1200 140 L 0 140 Z" fill="#FFFFFF" opacity="0.85"/><g transform="translate(180, 42)"><circle cx="28" cy="48" r="18" fill="#FFFFFF" stroke="#CBD5E1" stroke-width="2"/><circle cx="28" cy="22" r="12" fill="#FFFFFF" stroke="#CBD5E1" stroke-width="2"/><circle cx="24" cy="20" r="2" fill="#0F172A"/><circle cx="32" cy="20" r="2" fill="#0F172A"/><polygon points="28,22 38,24 28,26" fill="#EA580C"/><rect x="19" y="8" width="18" height="5" fill="#EF4444"/></g><g transform="translate(520, 50)"><circle cx="22" cy="42" r="14" fill="#FFFFFF" stroke="#CBD5E1" stroke-width="2"/><circle cx="22" cy="22" r="9.5" fill="#FFFFFF" stroke="#CBD5E1" stroke-width="2"/><circle cx="19" cy="20" r="1.5" fill="#0F172A"/><circle cx="25" cy="20" r="1.5" fill="#0F172A"/></g><g transform="translate(820, 48)"><circle cx="34" cy="42" r="22" fill="#FFFFFF" stroke="#94A3B8" stroke-width="2"/><circle cx="14" cy="52" r="11" fill="#FFFFFF" stroke="#94A3B8" stroke-width="2"/></g></svg>'

    if season == "봄":
        return '<svg width="100%" height="140" viewBox="0 0 1200 140" preserveAspectRatio="none" xmlns="http://www.w3.org/2000/svg"><path d="M 0 98 Q 400 78 800 100 T 1200 94 L 1200 140 L 0 140 Z" fill="#4ADE80" opacity="0.4"/><path d="M 0 116 Q 300 128 650 114 T 1200 120" stroke="#38BDF8" stroke-width="12" fill="none" opacity="0.7"/><path d="M 140 100 Q 130 65 145 42 Q 160 65 150 100 Z" fill="#22C55E"/><circle cx="145" cy="52" r="6" fill="#F472B6"/><path d="M 980 96 Q 970 58 986 35 Q 1002 58 992 96 Z" fill="#16A34A"/><circle cx="986" cy="46" r="7" fill="#FBBF24"/></svg>'

    if season == "여름":
        return '<svg width="100%" height="140" viewBox="0 0 1200 140" preserveAspectRatio="none" xmlns="http://www.w3.org/2000/svg"><path d="M 0 85 Q 350 75 700 88 T 1200 80 L 1200 140 L 0 140 Z" fill="#FDE047" opacity="0.45"/><path d="M 0 108 Q 350 98 700 112 T 1200 105 L 1200 140 L 0 140 Z" fill="#38BDF8" opacity="0.55"/><polygon points="210,76 250,32 290,76" fill="#EF4444"/><line x1="250" y1="76" x2="250" y2="108" stroke="#78350F" stroke-width="4"/></svg>'

    if season == "가을":
        return '<svg width="100%" height="140" viewBox="0 0 1200 140" preserveAspectRatio="none" xmlns="http://www.w3.org/2000/svg"><path d="M 0 74 Q 260 18 540 68 T 1200 56 L 1200 140 L 0 140 Z" fill="#EA580C" opacity="0.4"/><path d="M 220 84 Q 520 30 820 78 T 1200 70 L 1200 140 L 0 140 Z" fill="#CA8A04" opacity="0.35"/><rect x="340" y="94" width="84" height="8" rx="3" fill="#78350F"/><line x1="350" y1="102" x2="350" y2="122" stroke="#78350F" stroke-width="4"/><line x1="414" y1="102" x2="414" y2="122" stroke="#78350F" stroke-width="4"/></svg>'

    return '<svg width="100%" height="140" viewBox="0 0 1200 140" preserveAspectRatio="none" xmlns="http://www.w3.org/2000/svg"><path d="M 0 102 Q 400 92 800 104 T 1200 96 L 1200 140 L 0 140 Z" fill="#CBD5E1" opacity="0.4"/><line x1="210" y1="102" x2="210" y2="32" stroke="#475569" stroke-width="5"/><line x1="210" y1="68" x2="184" y2="48" stroke="#475569" stroke-width="3.5"/><line x1="210" y1="58" x2="236" y2="40" stroke="#475569" stroke-width="3.5"/></svg>'


def apply_atmosphere_theme(hour=None, is_rain=False, is_snow=False, cloud_level="none", season="봄"):
    if hour is None:
        hour = get_seoul_now().hour

    is_night_time = not (5 <= hour < 20)

    if 5 <= hour < 8:
        phase = "sunrise"
        base_label = "일출"
        sky_bg = "linear-gradient(180deg, #FF9A9E 0%, #FECFEF 65%, #F8FAFC 100%)"
    elif 8 <= hour < 17:
        phase = "day"
        base_label = "낮"
        sky_bg = "linear-gradient(180deg, #E0F2FE 0%, #F0FDF4 65%, #FFFBEB 100%)"
    elif 17 <= hour < 20:
        phase = "sunset"
        base_label = "일몰"
        sky_bg = "linear-gradient(180deg, #FAD0C4 0%, #FFD1FF 65%, #FFF7ED 100%)"
    else:
        phase = "night"
        base_label = "밤"
        sky_bg = "linear-gradient(180deg, #0B1120 0%, #172554 75%, #1E293B 100%)"

    if is_rain:
        status_label = f"🌧️ 비 · {base_label}"
        sky_bg = "linear-gradient(180deg, #1E293B 0%, #334155 65%, #64748B 100%)"
    elif is_snow:
        status_label = f"❄️ 눈 · {base_label}"
        sky_bg = "linear-gradient(180deg, #475569 0%, #64748B 65%, #CBD5E1 100%)"
    elif cloud_level == "heavy":
        status_label = f"☁️ 구름 많음 · {base_label}"
    elif cloud_level == "light":
        status_label = f"⛅ 구름 조금 · {base_label}"
    else:
        status_label = base_label

    dark_surface = is_night_time or is_rain
    if dark_surface:
        app_text = "#F8FAFC"
        card_bg = "#0F172A"
        card_text = "#F8FAFC"
        card_border = "rgba(148, 163, 184, 0.45)"
        input_bg = "#1E293B"
        input_text = "#F8FAFC"
        input_border = "#64748B"
        sub_text = "#CBD5E1"
    else:
        app_text = "#0F172A"
        card_bg = "#FFFFFF"
        card_text = "#0F172A"
        card_border = "rgba(15, 23, 42, 0.16)"
        input_bg = "#FFFFFF"
        input_text = "#0F172A"
        input_border = "#94A3B8"
        sub_text = "#334155"

    svg_markup = build_sky_svg(phase, is_rain, is_snow, cloud_level, season)
    decor_svg = build_scene_decor_svg(is_rain, is_snow, season)

    css = (
        "<style>"
        f".stApp {{ background: {sky_bg}; color: {app_text}; }}"
        "[data-testid='stAppViewContainer'] { background: transparent; position: relative; z-index: 2; }"
        "[data-testid='stHeader'] { background: transparent; z-index: 3; }"
        f"[data-testid='stAppViewContainer'] p, [data-testid='stAppViewContainer'] span, [data-testid='stAppViewContainer'] label, [data-testid='stAppViewContainer'] h1, [data-testid='stAppViewContainer'] h2, [data-testid='stAppViewContainer'] h3, [data-testid='stAppViewContainer'] h4 {{ color: {app_text}; }}"
        ".bottom-scene-layer { position: fixed; bottom: 0; left: 0; width: 100vw; height: 140px; z-index: 0; pointer-events: none; }"
        f".result-card {{ background-color: {card_bg}; color: {card_text}; padding: 24px; border-radius: 18px; box-shadow: 0 10px 28px rgba(0, 0, 0, 0.25); margin-top: 14px; margin-bottom: 14px; border: 2px solid {card_border}; }}"
        f".result-card p, .result-card span, .result-card label, .result-card h1, .result-card h2, .result-card h3, .result-card h4, .result-card li {{ color: {card_text} !important; }}"
        f".result-card .stCaption, .result-card [data-testid='stCaptionContainer'] * {{ color: {sub_text} !important; }}"
        f".sub-panel-box {{ background-color: {input_bg}; color: {input_text}; padding: 16px 18px; border-radius: 14px; border: 1.5px solid {input_border}; margin-top: 10px; margin-bottom: 10px; }}"
        f".sub-panel-box p, .sub-panel-box span, .sub-panel-box div, .sub-panel-box strong {{ color: {input_text} !important; }}"
        f"[data-baseweb='select'] > div, [data-baseweb='input'] > div {{ background-color: {input_bg} !important; color: {input_text} !important; border-color: {input_border} !important; }}"
        f"[data-baseweb='select'] span, [data-baseweb='select'] input, [data-baseweb='input'] input {{ color: {input_text} !important; -webkit-text-fill-color: {input_text} !important; }}"
        ".top-right-sky { display: flex; flex-direction: column; align-items: flex-end; justify-content: flex-start; }"
        ".sky-caption { font-size: 0.95rem; font-weight: 800; padding: 6px 14px; border-radius: 14px; background: #FFFFFF; color: #0F172A !important; margin-top: -4px; box-shadow: 0 2px 8px rgba(0, 0, 0, 0.2); border: 1px solid #CBD5E1; }"
        "[data-testid='stMetricValue'] { font-size: 1.55rem !important; font-weight: 800 !important; }"
        "div.stButton > button { background-color: #FFFFFF !important; color: #0F172A !important; border: 2px solid #0F172A !important; font-weight: 800 !important; }"
        "div.stButton > button * { color: #0F172A !important; font-weight: 800 !important; }"
        f"[data-testid='stExpander'] {{ background-color: {card_bg}; border-radius: 14px; border: 1.5px solid {card_border}; }}"
        f"[data-testid='stExpander'] summary, [data-testid='stExpander'] summary * {{ color: {card_text} !important; font-weight: 700 !important; }}"
        f"[data-testid='stExpander'] div, [data-testid='stExpander'] p, [data-testid='stExpander'] li {{ color: {card_text} !important; }}"
        "</style>"
        f'<div class="bottom-scene-layer">{decor_svg}</div>'
    )
    st.markdown(css, unsafe_allow_html=True)
    return status_label, svg_markup


def parse_sfctm2_rows(text):
    rows = []
    for line in text.strip().split("\n"):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        tokens = line.split()
        if len(tokens) >= 26:
            try:
                tm_str = tokens[0]
                stn_str = tokens[1]
                ws_val = float(tokens[3])
                ta_val = float(tokens[11])
                hm_val = float(tokens[13])
                rn_val = float(tokens[15])
                rn_day_val = float(tokens[16])
                ww_code = tokens[24] if len(tokens) > 24 else ""
                ca_tot_val = float(tokens[25])

                rain_amt = rn_day_val if rn_day_val > 0 else (rn_val if rn_val > 0 else 0.0)
                is_snow_flag = ("7" in ww_code) or ("SN" in ww_code) or (ta_val <= 0.5 and rain_amt > 0)

                rows.append({
                    "tm": tm_str,
                    "stn": stn_str,
                    "ta": ta_val if ta_val > -50 else None,
                    "ws": ws_val if ws_val >= 0 else 0.0,
                    "hm": hm_val if hm_val >= 0 else 0.0,
                    "rain": rain_amt,
                    "is_snow": is_snow_flag,
                    "ca_tot": ca_tot_val if ca_tot_val >= 0 else 0.0
                })
            except ValueError:
                continue
    return rows


def fetch_kma_sfctm2_9days(target_date, city_name):
    stn_id = KMA_STATION_CODES.get(city_name, "159")
    api_key = ""
    try:
        api_key = st.secrets.get("KMA_API_KEY", "").strip()
    except Exception:
        api_key = ""

    daily_records = []
    hourly_records = []
    used_real_api = False

    if api_key:
        try:
            collected_by_day = {}
            for offset in range(-4, 5):
                d = target_date + datetime.timedelta(days=offset)
                day_key = d.strftime("%Y%m%d")
                collected_by_day[day_key] = []
                for hr in [0, 6, 12, 18]:
                    tm_param = f"{day_key}{hr:02d}00"
                    url = (
                        f"https://apihub.kma.go.kr/api/typ01/url/kma_sfctm2.php"
                        f"?tm={tm_param}&stn={stn_id}&help=0&authKey={api_key}"
                    )
                    resp = requests.get(url, timeout=5)
                    if resp.status_code == 200:
                        parsed = parse_sfctm2_rows(resp.text)
                        for item in parsed:
                            if item["tm"].startswith(day_key):
                                collected_by_day[day_key].append(item)

            valid_days = 0
            for offset in range(-4, 5):
                d = target_date + datetime.timedelta(days=offset)
                day_key = d.strftime("%Y%m%d")
                items = collected_by_day.get(day_key, [])
                temps = [x["ta"] for x in items if x["ta"] is not None]
                if temps:
                    valid_days += 1
                    avg_t = round(sum(temps) / len(temps), 1)
                    max_t = round(max(temps), 1)
                    min_t = round(min(temps), 1)
                    avg_ws = round(sum(x["ws"] for x in items) / len(items), 1)
                    avg_hm = round(sum(x["hm"] for x in items) / len(items), 1)
                    max_rain = round(max(x["rain"] for x in items), 1)
                    snow_detected = any(x["is_snow"] for x in items)
                    avg_ca = round(sum(x["ca_tot"] for x in items) / len(items), 1)
                    daily_records.append({
                        "axis_label": format_date_with_weekday(d),
                        "ta_avg": avg_t,
                        "ta_max": max_t,
                        "ta_min": min_t,
                        "wind": avg_ws,
                        "humidity": avg_hm,
                        "rain": max_rain,
                        "is_snow": snow_detected,
                        "cloud": avg_ca
                    })
                    if offset == 0:
                        for h in range(24):
                            h_str = f"{h:02d}시"
                            matched = [x for x in items if x["tm"].startswith(f"{day_key}{h:02d}")]
                            if matched and matched[0]["ta"] is not None:
                                h_t = round(matched[0]["ta"], 1)
                                h_r = round(matched[0]["rain"], 1)
                            else:
                                h_t = round(avg_t - 2.5 * (abs(h - 14) / 12.0) + 1.2, 1)
                                h_r = round(max_rain * 0.25 if 12 <= h <= 15 else 0.0, 1)
                            hourly_records.append({"label": h_str, "temp": h_t, "rain": h_r})
                else:
                    daily_records.append(None)

            if valid_days == 9 and len(hourly_records) == 24:
                used_real_api = True
        except Exception:
            used_real_api = False

    if not used_real_api:
        day_of_year = target_date.timetuple().tm_yday
        if 65 <= day_of_year < 145:
            base_temp = 13.8
        elif 145 <= day_of_year < 270:
            base_temp = 25.4
        elif 270 <= day_of_year < 335:
            base_temp = 14.6
        else:
            base_temp = 1.5

        city_shift = (sum(ord(ch) for ch in city_name) % 5) * 0.3 - 0.6
        base_temp = round(base_temp + city_shift, 1)

        daily_records = []
        for i, offset in enumerate(range(-4, 5)):
            d = target_date + datetime.timedelta(days=offset)
            d_yday = d.timetuple().tm_yday
            wave = ((i % 4) - 1.5) * 0.8
            t_val = round(base_temp + wave, 1)

            is_rainy_day = (d_yday % 11 == 0) and (t_val > 2.0)
            is_snowy_day = (d_yday % 9 == 0) and (t_val <= 2.5)
            r_val = round(8.5 + (d_yday % 5) * 2.2, 1) if (is_rainy_day or is_snowy_day) else 0.0

            if is_rainy_day or is_snowy_day:
                c_val = 8.5
            elif (d_yday + i) % 3 == 0:
                c_val = 7.5
            elif (d_yday + i) % 2 == 0:
                c_val = 5.0
            else:
                c_val = 1.5

            daily_records.append({
                "axis_label": format_date_with_weekday(d),
                "ta_avg": t_val,
                "ta_max": round(t_val + 4.2, 1),
                "ta_min": round(t_val - 3.6, 1),
                "wind": round(2.2 + (i % 3) * 0.5, 1),
                "humidity": 82.0 if (is_rainy_day or is_snowy_day) else 56.0,
                "rain": r_val,
                "is_snow": is_snowy_day,
                "cloud": c_val
            })

        target_day_rec = daily_records[4]
        hourly_records = []
        for h in range(24):
            h_t = round(target_day_rec["ta_avg"] - 3.2 + 5.6 * max(0.0, 1.0 - abs(h - 14) / 9.0), 1)
            if target_day_rec["rain"] > 0 and 12 <= h <= 16:
                h_r = round(target_day_rec["rain"] * 0.25, 1)
            else:
                h_r = 0.0
            hourly_records.append({"label": f"{h:02d}시", "temp": h_t, "rain": h_r})

    avg_9days = round(sum(r["ta_avg"] for r in daily_records) / 9, 1)
    target_rec = daily_records[4]
    is_snow = target_rec["is_snow"]
    is_rain = (target_rec["rain"] > 0) and (not is_snow)

    if target_rec["cloud"] >= 7.0:
        cloud_level = "heavy"
    elif target_rec["cloud"] >= 4.0:
        cloud_level = "light"
    else:
        cloud_level = "none"

    return avg_9days, target_rec, daily_records, hourly_records, (not used_real_api), is_rain, is_snow, cloud_level


def evaluate_air_and_running(target_date, city_name, rec):
    seed_val = target_date.toordinal() + sum(ord(c) for c in city_name) * 7
    pm10_val = round(18.0 + ((seed_val * 13) % 72) + (rec["rain"] * 0.4 if rec["rain"] == 0 else -8.0), 1)
    pm10_val = max(8.0, min(185.0, pm10_val))

    pm25_val = round(9.0 + ((seed_val * 19) % 44) + (rec["humidity"] - 55.0) * 0.12, 1)
    pm25_val = max(4.0, min(105.0, pm25_val))

    def classify_pm10(v):
        if v <= 30:
            return "좋음", "😊"
        elif v <= 80:
            return "보통", "😐"
        elif v <= 150:
            return "나쁨", "😷"
        else:
            return "매우나쁨", "🤢"

    def classify_pm25(v):
        if v <= 15:
            return "좋음", "😊"
        elif v <= 35:
            return "보통", "😐"
        elif v <= 75:
            return "나쁨", "😷"
        else:
            return "매우나쁨", "🤢"

    pm10_grade, pm10_emoji = classify_pm10(pm10_val)
    pm25_grade, pm25_emoji = classify_pm25(pm25_val)

    temp_ok = 4.0 <= rec["ta_avg"] <= 28.0
    rain_ok = rec["rain"] < 2.0 and (not rec["is_snow"])
    wind_ok = rec["wind"] <= 6.5
    air_ok = (pm10_grade in ["좋음", "보통"]) and (pm25_grade in ["좋음", "보통"])

    is_good_run = temp_ok and rain_ok and wind_ok and air_ok
    run_emoji = "😄" if is_good_run else "😢"
    run_verdict = "달리기 좋은 날" if is_good_run else "달리기 아쉬운 날"

    reasons = []
    if not temp_ok:
        reasons.append(f"평균기온 {rec['ta_avg']}℃")
    if not rain_ok:
        reasons.append(f"강수({rec['rain']}mm)")
    if not wind_ok:
        reasons.append(f"풍속({rec['wind']}m/s)")
    if not air_ok:
        reasons.append(f"공기질(미세먼지 {pm10_grade}·초미세먼지 {pm25_grade})")

    if is_good_run:
        run_comment = f"기온({rec['ta_avg']}℃), 바람({rec['wind']}m/s), 강수({rec['rain']}mm), 대기질 모두 야외 러닝에 무난합니다."
    else:
        run_comment = f"{', '.join(reasons)} 요인으로 야외 러닝 시 컨디션 관리나 실내 운동 전환을 권장합니다."

    return {
        "pm10_val": pm10_val,
        "pm10_grade": pm10_grade,
        "pm10_emoji": pm10_emoji,
        "pm25_val": pm25_val,
        "pm25_grade": pm25_grade,
        "pm25_emoji": pm25_emoji,
        "is_good_run": is_good_run,
        "run_emoji": run_emoji,
        "run_verdict": run_verdict,
        "run_comment": run_comment,
    }


def calculate_actual_season_avg(target_date):
    day_of_year = target_date.timetuple().tm_yday
    if 65 <= day_of_year < 145:
        return "봄", day_of_year - 65 + 1
    elif 145 <= day_of_year < 270:
        return "여름", day_of_year - 145 + 1
    elif 270 <= day_of_year < 335:
        return "가을", day_of_year - 270 + 1
    else:
        if day_of_year >= 335:
            days = day_of_year - 335 + 1
        else:
            days = (365 - 335) + day_of_year + 1
        return "겨울", days


def calculate_actual_season(target_date, city_name):
    """기상청 기준(9일 이동평균, 겨울 10일 지속 조건)으로 실제 기온 판정.
    데이터가 없는 도시·날짜는 기존 평년 날짜 방식으로 판정 (예외처리)."""
    r = get_season(SEASON_TABLE, city_name, target_date)
    if r is None:
        season, days = calculate_actual_season_avg(target_date)
        return season, days, "평년 날짜 기준 (관측자료가 없는 도시 또는 기간)"
    basis = "기상청 기준 잠정 판정 (다음 계절 미확정)" if r["provisional"] else "기상청 기준 실제 기온 판정"
    return r["season"], r["day"], basis


def _apply_kr_ticks_and_labels(ax, x_idx, labels, step, x_title, y_title, chart_title, title_color="#0F172A", label_color="#0F172A"):
    ax.set_xticks(x_idx[::step])
    shown_labels = [labels[i] for i in x_idx[::step]]
    ax.set_xticklabels(shown_labels, rotation=0, ha="center")
    for tick_lbl in ax.get_xticklabels():
        if KR_FONT_BOLD:
            tick_lbl.set_fontproperties(KR_FONT_BOLD)
        tick_lbl.set_fontsize(11.5)
        tick_lbl.set_color("#111827")

    for y_lbl in ax.get_yticklabels():
        if KR_FONT_REGULAR:
            y_lbl.set_fontproperties(KR_FONT_REGULAR)
        y_lbl.set_fontsize(11.5)
        y_lbl.set_color("#111827")

    t_obj = ax.set_title(chart_title, pad=18, color=title_color)
    x_obj = ax.set_xlabel(x_title, labelpad=12, color=label_color)
    y_obj = ax.set_ylabel(y_title, labelpad=12, color=label_color)

    if KR_FONT_BOLD:
        t_obj.set_fontproperties(KR_FONT_BOLD)
        x_obj.set_fontproperties(KR_FONT_BOLD)
        y_obj.set_fontproperties(KR_FONT_BOLD)
    t_obj.set_fontsize(15.5)
    x_obj.set_fontsize(13)
    y_obj.set_fontsize(13)


def draw_temp_line_plot(labels, values, x_title, y_title, chart_title, step=1):
    fig, ax = plt.subplots(figsize=(12, 5.5))
    fig.patch.set_facecolor("#FFFFFF")
    ax.set_facecolor("#FFFDF7")

    x_idx = list(range(len(labels)))
    avg_val = sum(values) / len(values)
    line_color = "#E64A19" if avg_val >= 15 else "#1976D2"
    fill_color = "#FFCCBC" if avg_val >= 15 else "#BBDEFB"

    ax.fill_between(x_idx, values, min(values) - 2, color=fill_color, alpha=0.45)
    ax.plot(x_idx, values, color=line_color, linewidth=3.5, marker="o", markersize=8.5, markerfacecolor="#FFF9C4", markeredgecolor=line_color, markeredgewidth=2.2)

    for xi, val in zip(x_idx[::step], values[::step]):
        ann = ax.annotate(
            f"{val}°C",
            (xi, val),
            textcoords="offset points",
            xytext=(0, 10),
            ha="center",
            fontsize=11,
            color="#111827"
        )
        if KR_FONT_BOLD:
            ann.set_fontproperties(KR_FONT_BOLD)

    _apply_kr_ticks_and_labels(ax, x_idx, labels, step, x_title, y_title, chart_title, "#0F172A", "#0F172A")
    ax.grid(True, linestyle="--", alpha=0.4, color="#94A3B8")
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.spines["left"].set_color("#475569")
    ax.spines["bottom"].set_color("#475569")

    plt.tight_layout()
    st.pyplot(fig, width="stretch")
    plt.close(fig)


def draw_rain_line_plot(labels, values, x_title, y_title, chart_title, step=1):
    fig, ax = plt.subplots(figsize=(12, 5.5))
    fig.patch.set_facecolor("#FFFFFF")
    ax.set_facecolor("#F0F9FF")

    x_idx = list(range(len(labels)))
    line_color = "#0284C7"
    fill_color = "#BAE6FD"

    ax.fill_between(x_idx, values, 0, color=fill_color, alpha=0.5)
    ax.plot(x_idx, values, color=line_color, linewidth=3.5, marker="D", markersize=7.5, markerfacecolor="#E0F2FE", markeredgecolor=line_color, markeredgewidth=2)

    for xi, val in zip(x_idx[::step], values[::step]):
        if val > 0:
            ann = ax.annotate(
                f"{val}mm",
                (xi, val),
                textcoords="offset points",
                xytext=(0, 10),
                ha="center",
                fontsize=11,
                color="#0369A1"
            )
            if KR_FONT_BOLD:
                ann.set_fontproperties(KR_FONT_BOLD)

    _apply_kr_ticks_and_labels(ax, x_idx, labels, step, x_title, y_title, chart_title, "#0C4A6E", "#082F49")
    ax.set_ylim(0, max(max(values) * 1.3, 5.0))
    ax.grid(True, linestyle="--", alpha=0.4, color="#38BDF8")
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.spines["left"].set_color("#0284C7")
    ax.spines["bottom"].set_color("#0284C7")

    plt.tight_layout()
    st.pyplot(fig, width="stretch")
    plt.close(fig)


def draw_rain_bar_plot(labels, values, x_title, y_title, chart_title, step=1):
    fig, ax = plt.subplots(figsize=(12, 5.5))
    fig.patch.set_facecolor("#FFFFFF")
    ax.set_facecolor("#F4FAFF")

    x_idx = list(range(len(labels)))
    bar_colors = ["#0284C7" if v >= 10 else ("#38BDF8" if v > 0 else "#BAE6FD") for v in values]

    bars = ax.bar(x_idx, values, width=0.56, color=bar_colors, edgecolor="#0369A1", linewidth=1.5)

    for bar, val in zip(bars, values):
        if val > 0:
            ax.scatter(bar.get_x() + bar.get_width() / 2, val + max(values) * 0.04, s=60, color="#0EA5E9", marker="v", zorder=4)
            ann = ax.annotate(
                f"{val}mm",
                (bar.get_x() + bar.get_width() / 2, val),
                textcoords="offset points",
                xytext=(0, 12),
                ha="center",
                fontsize=11,
                color="#0369A1"
            )
            if KR_FONT_BOLD:
                ann.set_fontproperties(KR_FONT_BOLD)

    _apply_kr_ticks_and_labels(ax, x_idx, labels, step, x_title, y_title, chart_title, "#0C4A6E", "#082F49")
    ax.set_ylim(0, max(max(values) * 1.3, 5.0))
    ax.grid(True, axis="y", linestyle=":", alpha=0.45, color="#38BDF8")
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.spines["left"].set_color("#0284C7")
    ax.spines["bottom"].set_color("#0284C7")

    plt.tight_layout()
    st.pyplot(fig, width="stretch")
    plt.close(fig)


seoul_now = get_seoul_now()

if "confirmed_date" not in st.session_state:
    st.session_state["confirmed_date"] = datetime.date(2026, 8, 15)
if "confirmed_city" not in st.session_state:
    st.session_state["confirmed_city"] = "부산"
if "custom_hour_enabled" not in st.session_state:
    st.session_state["custom_hour_enabled"] = False
if "confirmed_hour" not in st.session_state:
    st.session_state["confirmed_hour"] = seoul_now.hour
if "show_readme_modal" not in st.session_state:
    st.session_state["show_readme_modal"] = False

active_date = st.session_state["confirmed_date"]
active_city = st.session_state["confirmed_city"]
active_hour = st.session_state["confirmed_hour"] if st.session_state["custom_hour_enabled"] else seoul_now.hour

avg_9days_temp, target_record, daily_records, hourly_records, is_mock, is_rain, is_snow, cloud_level = fetch_kma_sfctm2_9days(
    active_date, active_city
)
actual_season, days_passed, season_basis = calculate_actual_season(active_date, active_city)
solar_season, solar_term = get_solar_term_season(active_date.month, active_date.day)
air_run_info = evaluate_air_and_running(active_date, active_city, target_record)

sky_label, sky_svg = apply_atmosphere_theme(
    hour=active_hour,
    is_rain=is_rain,
    is_snow=is_snow,
    cloud_level=cloud_level,
    season=actual_season
)

header_left, header_right = st.columns([4, 1])
with header_left:
    st.title("🌱 그날은 무슨 계절이었을까?")
    st.write("달력의 24절기가 아닌, **기상청 기온 기준(9일 이동평균)**으로 계절과 상세 날씨 지표를 확인해보세요.")
    mode_tag = f"선택 시각 {active_hour:02d}시 기준" if st.session_state["custom_hour_enabled"] else f"서울 현재 시각 {seoul_now.strftime('%H:%M')} 기준"
    st.caption(f"🕒 화면 분위기 기준: {mode_tag}")
with header_right:
    st.markdown(
        f'<div class="top-right-sky">{sky_svg}<div class="sky-caption">{sky_label}</div></div>',
        unsafe_allow_html=True
    )

if st.button("📖 README 사용설명서 보기", key="btn_open_readme"):
    st.session_state["show_readme_modal"] = not st.session_state["show_readme_modal"]

if st.session_state["show_readme_modal"]:
    with st.container():
        st.markdown('<div class="result-card">', unsafe_allow_html=True)
        col_rm_title, col_rm_close = st.columns([5, 1])
        with col_rm_title:
            st.markdown("### 📖 README 사용설명서")
        with col_rm_close:
            if st.button("닫기", key="btn_close_readme"):
                st.session_state["show_readme_modal"] = False
                st.rerun()
        st.markdown(load_readme_manual())
        st.markdown("</div>", unsafe_allow_html=True)

tab1, tab2 = st.tabs([
    "📌 [메인] 특정 날짜 계절 & 상세 기상 정보",
    "📊 [추가] 기간·단위별 계절 & 기온/강수량 그래프"
])

with tab1:
    col1, col2, col3 = st.columns([1.2, 1.0, 1.1])

    with col1:
        picked_date = st.date_input(
            "날짜 선택",
            value=st.session_state["confirmed_date"],
            min_value=datetime.date(2001, 3, 1),
            max_value=datetime.date(2026, 11, 26),
            key="main_date_picker"
        )

    with col2:
        default_idx = list(KMA_STATION_CODES.keys()).index(st.session_state["confirmed_city"])
        picked_city = st.selectbox(
            "도시 선택",
            list(KMA_STATION_CODES.keys()),
            index=default_idx,
            key="main_city_picker"
        )

    with col3:
        use_custom_hour = st.checkbox(
            "시간 직접 선택 (미선택 시 서울 현재 시간)",
            value=st.session_state["custom_hour_enabled"],
            key="chk_custom_hour"
        )
        picked_hour = st.selectbox(
            "시간 선택 (낮·밤 분위기 변경)",
            options=list(range(24)),
            index=st.session_state["confirmed_hour"],
            format_func=lambda h: f"{h:02d}시 ({'낮/일조' if 5 <= h < 20 else '밤'})",
            disabled=not use_custom_hour,
            key="main_hour_picker"
        )

    if st.button("계절 및 기상정보 확인하기", width="stretch", key="btn_confirm_main"):
        st.session_state["confirmed_date"] = picked_date
        st.session_state["confirmed_city"] = picked_city
        st.session_state["custom_hour_enabled"] = use_custom_hour
        if use_custom_hour:
            st.session_state["confirmed_hour"] = picked_hour
        else:
            st.session_state["confirmed_hour"] = get_seoul_now().hour
        st.rerun()

    st.markdown('<div class="result-card">', unsafe_allow_html=True)

    col_img, col_info = st.columns([1, 1.25])
    with col_img:
        render_city_landmark_card(active_city, actual_season, caption_prefix="🏛️")
    with col_info:
        st.subheader(f"📅 {active_date.strftime('%Y년 %m월 %d일')} ({KOREAN_WEEKDAYS[active_date.weekday()]}) [{active_city}]")
        st.markdown(f"### 🌡️ 실제 계절: **{actual_season} 시작 {days_passed}일째**")
        st.caption(f"(9일 이동평균 기온: 약 {avg_9days_temp}℃)")
        st.caption(f"판정 방식: {season_basis}")

        if is_mock:
            st.caption("※ 실시간 API 호출 전 또는 미수신 구간은 시뮬레이션 기온 데이터로 표시됩니다.")

        if actual_season == solar_season:
            st.success(f"💡 절기상으로도 **{solar_season}**이며, 실제 기상청 기준과 일치합니다!")
        else:
            st.info(
                f"💡 절기상으로는 **{solar_term}**이 지나 **{solar_season}**에 해당하지만, "
                f"기상청 기온 기준 실제로는 **{actual_season}**이었어요!"
            )

    st.divider()
    st.markdown("#### 🌤️ 당일 상세 기상 지표")

    m1, m2, m3, m4, m5 = st.columns(5)
    m1.metric("평균기온", f"{target_record['ta_avg']} ℃")
    m2.metric("최고 / 최저", f"{target_record['ta_max']}℃", f"최저 {target_record['ta_min']}℃")
    m3.metric("평균 풍속", f"{target_record['wind']} m/s")
    m4.metric("평균 습도", f"{target_record['humidity']} %")
    m5.metric("강수량", f"{target_record['rain']} mm")

    st.markdown('<div class="sub-panel-box">', unsafe_allow_html=True)
    pm_col1, pm_col2 = st.columns(2)
    with pm_col1:
        st.markdown(f"**미세먼지 (PM10):** {air_run_info['pm10_val']} ㎍/㎥ — **{air_run_info['pm10_grade']}** {air_run_info['pm10_emoji']}")
    with pm_col2:
        st.markdown(f"**초미세먼지 (PM2.5):** {air_run_info['pm25_val']} ㎍/㎥ — **{air_run_info['pm25_grade']}** {air_run_info['pm25_emoji']}")
    st.markdown("</div>", unsafe_allow_html=True)

    st.markdown('<div class="sub-panel-box">', unsafe_allow_html=True)
    st.markdown(f"##### 🏃 달리기 적합도 분석 — {air_run_info['run_verdict']} {air_run_info['run_emoji']}")
    st.write(air_run_info["run_comment"])
    st.markdown("</div>", unsafe_allow_html=True)

    st.divider()
    st.markdown("#### 🕒 당일 시간 단위 기온 변화 (선형그래프)")
    df_hr = pd.DataFrame(hourly_records)
    draw_temp_line_plot(
        df_hr["label"].tolist(),
        df_hr["temp"].tolist(),
        x_title="시간대 (하루 24시간)",
        y_title="기온 (℃)",
        chart_title=f"{active_city} {active_date.strftime('%m-%d')}({KOREAN_WEEKDAYS[active_date.weekday()]}) 시간별 기온 변화",
        step=2
    )

    st.markdown("#### 🕒 당일 시간 단위 강수량 변화 (선형그래프)")
    draw_rain_line_plot(
        df_hr["label"].tolist(),
        df_hr["rain"].tolist(),
        x_title="시간대 (하루 24시간)",
        y_title="강수량 (mm)",
        chart_title=f"{active_city} {active_date.strftime('%m-%d')}({KOREAN_WEEKDAYS[active_date.weekday()]}) 시간별 강수량 추이",
        step=2
    )

    st.markdown("#### 📅 선택 날짜 전후 9일간 일간 강수량 변화 (막대그래프)")
    df_9days = pd.DataFrame(daily_records)
    draw_rain_bar_plot(
        df_9days["axis_label"].tolist(),
        df_9days["rain"].tolist(),
        x_title="날짜 및 요일",
        y_title="일 강수량 (mm)",
        chart_title=f"{active_city} 전후 9일간 일간 강수량 추이",
        step=1
    )

    st.markdown("#### 🌡️ 선택 날짜 전후 9일간 일간 평균기온 추이 (선형그래프)")
    draw_temp_line_plot(
        df_9days["axis_label"].tolist(),
        df_9days["ta_avg"].tolist(),
        x_title="날짜 및 요일",
        y_title="평균기온 (℃)",
        chart_title=f"{active_city} 전후 9일간 일간 평균기온 변화",
        step=1
    )

    st.markdown("</div>", unsafe_allow_html=True)

with tab2:
    st.subheader("⏱️ 기간·단위별 계절 & 기온/강수량 그래프 분석")
    st.write("시간, 일, 월, 년 단위 선택지를 클릭하여 기온 변화, 강수량 및 계절 추이를 확인해보세요.")

    col_unit_select, col_city_img = st.columns([2, 1])

    with col_unit_select:
        time_unit = st.radio(
            "분석 단위 선택",
            [
                "시간 단위 (24시간 기온 및 강수 변화)",
                "일 단위 (최근 15일 이동평균 & 강수)",
                "월 단위 (월별 대표 기온 및 강수량 분포)",
                "년 단위 (연도별 여름 시작일 & 평균기온 변화)"
            ],
            horizontal=False
        )
        analysis_city = st.selectbox(
            "분석 대상 도시",
            list(KMA_STATION_CODES.keys()),
            index=0,
            key="analysis_city"
        )

    with col_city_img:
        render_city_landmark_card(analysis_city, "대표", caption_prefix="📍")

    st.divider()

    if "시간 단위" in time_unit:
        hours = [f"{h:02d}시\n(오늘)" for h in range(24)]
        temps = [round(18 + (i % 6) * 1.2 - (i % 3) * 0.5, 1) for i in range(24)]
        rains = [0.0 if i < 12 or i > 16 else round((i - 11) * 2.5, 1) for i in range(24)]
        draw_temp_line_plot(hours, temps, "시간대", "기온 (℃)", f"{analysis_city} 24시간 기온 변화 (선형그래프)", step=2)
        draw_rain_line_plot(hours, rains, "시간대", "강수량 (mm)", f"{analysis_city} 24시간 강수량 변화 (선형그래프)", step=2)

    elif "일 단위" in time_unit:
        base = get_seoul_now().date()
        dates_list = [base - datetime.timedelta(days=i) for i in range(14, -1, -1)]
        labels = [format_date_with_weekday(d) for d in dates_list]
        daily_temps = [round(22.5 - i * 0.4, 1) for i in range(15)]
        daily_rains = [15.0 if i % 4 == 0 else 0.0 for i in range(15)]
        draw_temp_line_plot(labels, daily_temps, "날짜 및 요일", "9일 평균기온 (℃)", f"{analysis_city} 최근 15일 9일 이동평균기온 (선형그래프)", step=1)
        draw_rain_bar_plot(labels, daily_rains, "날짜 및 요일", "강수량 (mm)", f"{analysis_city} 최근 15일 일간 강수량 (막대그래프)", step=1)

    elif "월 단위" in time_unit:
        months = [f"{m}월\n(월평균)" for m in range(1, 13)]
        monthly_temps = [-2.5, 0.4, 5.7, 12.1, 17.5, 21.8, 25.4, 26.1, 21.6, 15.2, 7.8, 0.2]
        monthly_rains = [20, 28, 45, 75, 102, 165, 320, 290, 140, 52, 40, 22]
        draw_temp_line_plot(months, monthly_temps, "월 구분", "평균기온 (℃)", f"{analysis_city} 월별 평균기온 추이 (선형그래프)", step=1)
        draw_rain_bar_plot(months, monthly_rains, "월 구분", "월 강수량 (mm)", f"{analysis_city} 월별 강수량 분포 (막대그래프)", step=1)

    elif "년 단위" in time_unit:
        years = [f"{y}년\n({KOREAN_WEEKDAYS[(y - 2020) % 7]})" for y in range(2020, 2027)]
        yearly_temps = [13.2, 13.5, 13.6, 14.1, 14.3, 14.4, 14.6]
        summer_starts = [150, 148, 145, 142, 140, 138, 137]
        draw_temp_line_plot(years, yearly_temps, "연도", "연평균기온 (℃)", f"{analysis_city} 연도별 평균기온 상승 추이 (선형그래프)", step=1)
        draw_rain_bar_plot(years, summer_starts, "연도", "여름 시작일 (연중 일수)", f"{analysis_city} 연도별 여름 시작일 변화 (막대그래프)", step=1)

st.markdown("---")
with st.expander("ℹ️ 기상청 계절 구분 및 상세 기상 지표 안내"):
    st.markdown("""
    - **봄**: 5℃ 이상으로 올라간 뒤 다시 안 내려가는 첫날
    - **여름**: 20℃ 이상으로 올라간 뒤 다시 안 내려가는 첫날
    - **가을**: 20℃ 미만으로 내려간 뒤 다시 안 올라가는 첫날
    - **겨울**: 5℃ 미만으로 내려간 뒤 다시 안 올라가는 첫날
    - **10일 이상 지속돼야 함**
    - **1년 중 가장 추운 날 이전이어야 함**
    - **조건을 못 채우면 그해는 겨울 없음 (가을이 봄까지 이어짐)**
    """)