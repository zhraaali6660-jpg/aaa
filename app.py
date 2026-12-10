"""Grid Plant - identify a plant from a photo and get simple care instructions."""
import base64
import hashlib
import io
import json
import os
import re

import anthropic
import streamlit as st
from PIL import Image, ImageOps

APP_NAME = "Grid Plant"
MODEL = "claude-sonnet-5-5"

T = {
    "en": {
        "tagline": "Snap a photo of any plant and learn exactly how to care for it. No gardening experience needed.",
        "camera": "📷 Take a photo",
        "upload": "📁 Upload a photo",
        "cam_label": "Point the camera at the plant",
        "up_label": "Choose an image (JPG, PNG, WEBP)",
        "analyzing": "Analyzing your plant...",
        "not_plant": "This doesn't look like a plant. Try a clearer, closer photo of the leaves or the whole plant.",
        "no_key": "Missing API key. Add ANTHROPIC_API_KEY to Streamlit secrets (see README).",
        "error": "Something went wrong while analyzing the image. Please try again.",
        "confidence": "Confidence",
        "difficulty": "Care difficulty",
        "light": "☀️ Light",
        "water": "💧 Watering",
        "temperature": "🌡️ Temperature",
        "humidity": "💨 Humidity",
        "soil": "🪴 Soil",
        "fertilizer": "🌿 Fertilizer",
        "pets": "🐾 Pet safety",
        "tips": "Beginner tips",
        "problems": "Common problems",
        "health": "Health check",
        "sidebar_title": "About",
        "sidebar_text": "Grid Plant uses AI vision to identify plants and explain their ideal environment, so anyone can grow plants at home.",
        "disclaimer": "AI suggestions are a guide. For rare or valuable plants, double-check with a specialist.",
        "lang": "Language",
    },
    "ar": {
        "tagline": "صوّر أي نبات واعرف بالظبط إزاي تهتم بيه. مش لازم تكون خبير في الزراعة.",
        "camera": "📷 صوّر بالكاميرا",
        "upload": "📁 ارفع صورة",
        "cam_label": "وجّه الكاميرا ناحية النبات",
        "up_label": "اختار صورة (JPG, PNG, WEBP)",
        "analyzing": "بنحلل النبات...",
        "not_plant": "الصورة دي مش باين فيها نبات. جرّب صورة أوضح وأقرب للورق أو للنبات كله.",
        "no_key": "مفتاح الـ API مش موجود. ضيف ANTHROPIC_API_KEY في إعدادات Streamlit (شوف README).",
        "error": "حصلت مشكلة أثناء تحليل الصورة. جرّب تاني.",
        "confidence": "نسبة الثقة",
        "difficulty": "صعوبة العناية",
        "light": "☀️ الإضاءة",
        "water": "💧 الري",
        "temperature": "🌡️ درجة الحرارة",
        "humidity": "💨 الرطوبة",
        "soil": "🪴 التربة",
        "fertilizer": "🌿 السماد",
        "pets": "🐾 الأمان على الحيوانات الأليفة",
        "tips": "نصايح للمبتدئين",
        "problems": "مشاكل شائعة",
        "health": "فحص صحة النبات",
        "sidebar_title": "عن الموقع",
        "sidebar_text": "Grid Plant بيستخدم الذكاء الاصطناعي للتعرف على النبات وشرح البيئة المناسبة له، عشان أي حد يقدر يزرع في بيته.",
        "disclaimer": "اقتراحات الذكاء الاصطناعي إرشادية. للنباتات النادرة أو الغالية اتأكد من مختص.",
        "lang": "اللغة",
    },
}

PROMPT = """You are an expert botanist helping complete beginners care for plants.
Look at the image and respond with ONLY a JSON object (no markdown, no extra text).
Write all string values in {language}. Keep keys exactly as below, in English.

If the image does not clearly show a plant, return {{"is_plant": false}}.

Otherwise return:
{{
  "is_plant": true,
  "common_name": "...",
  "scientific_name": "...",
  "confidence": <integer 0-100>,
  "description": "1-2 simple sentences about the plant",
  "difficulty": "Easy | Medium | Hard (in {language})",
  "light": "how much light, and where to place it at home",
  "water": "how much and how often, with a simple way to check if it needs water",
  "temperature": "ideal range in °C",
  "humidity": "ideal level and how to achieve it",
  "soil": "best soil mix and pot tips",
  "fertilizer": "type of fertilizer, how often, and how much",
  "pet_safety": "safe or toxic to cats/dogs/children, in one sentence",
  "beginner_tips": ["3 to 5 short practical tips"],
  "common_problems": ["2 to 4 common problems with a one-line fix each"],
  "health_check": "short note on visible health issues in the photo (yellow leaves, pests, etc.), or that it looks healthy"
}}
If unsure between similar species, give the most likely one and lower the confidence."""


def get_api_key():
    try:
        return st.secrets["ANTHROPIC_API_KEY"]
    except Exception:
        return os.environ.get("ANTHROPIC_API_KEY")


def prepare_image(raw: bytes) -> bytes:
    """Fix rotation, shrink and convert to JPEG for faster, cheaper analysis."""
    img = Image.open(io.BytesIO(raw))
    img = ImageOps.exif_transpose(img).convert("RGB")
    img.thumbnail((1568, 1568))
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=88)
    return buf.getvalue()


@st.cache_data(show_spinner=False, max_entries=50)
def analyze(image_hash: str, jpeg: bytes, language: str, api_key: str) -> dict:
    client = anthropic.Anthropic(api_key=api_key)
    msg = client.messages.create(
        model=MODEL,
        max_tokens=1500,
        messages=[
            {
                "role": "user",
                "content": [
                    {
                        "type": "image",
                        "source": {
                            "type": "base64",
                            "media_type": "image/jpeg",
                            "data": base64.b64encode(jpeg).decode(),
                        },
                    },
                    {"type": "text", "text": PROMPT.format(language=language)},
                ],
            }
        ],
    )
    text = "".join(b.text for b in msg.content if b.type == "text")
    text = re.sub(r"^```(?:json)?|```$", "", text.strip(), flags=re.M).strip()
    return json.loads(text)


def info_card(title: str, body: str):
    with st.container(border=True):
        st.markdown(f"**{title}**")
        st.write(body)


def show_result(data: dict, t: dict):
    st.markdown(f"## 🌱 {data.get('common_name', '')}")
    st.caption(f"*{data.get('scientific_name', '')}*")
    st.write(data.get("description", ""))

    c1, c2 = st.columns(2)
    c1.metric(t["confidence"], f"{data.get('confidence', 0)}%")
    c2.metric(t["difficulty"], data.get("difficulty", "-"))
    st.progress(min(max(int(data.get("confidence", 0)), 0), 100) / 100)

    left, right = st.columns(2)
    with left:
        info_card(t["light"], data.get("light", "-"))
        info_card(t["temperature"], data.get("temperature", "-"))
        info_card(t["soil"], data.get("soil", "-"))
    with right:
        info_card(t["water"], data.get("water", "-"))
        info_card(t["humidity"], data.get("humidity", "-"))
        info_card(t["fertilizer"], data.get("fertilizer", "-"))

    info_card(t["pets"], data.get("pet_safety", "-"))
    info_card(t["health"], data.get("health_check", "-"))

    with st.expander(t["tips"], expanded=True):
        for tip in data.get("beginner_tips", []):
            st.markdown(f"- {tip}")
    with st.expander(t["problems"]):
        for p in data.get("common_problems", []):
            st.markdown(f"- {p}")


def main():
    st.set_page_config(page_title=APP_NAME, page_icon="🌿", layout="centered")

    with st.sidebar:
        lang_choice = st.radio("Language / اللغة", ["العربية", "English"], horizontal=True)
    lang = "ar" if lang_choice == "العربية" else "en"
    language_name = "Egyptian-friendly Modern Standard Arabic (simple wording)" if lang == "ar" else "English"
    t = T[lang]

    if lang == "ar":
        st.markdown(
            "<style>.stApp, .stMarkdown, [data-testid='stMetric'], [data-testid='stCaptionContainer']"
            "{direction: rtl; text-align: right;}</style>",
            unsafe_allow_html=True,
        )

    with st.sidebar:
        st.markdown(f"### {t['sidebar_title']}")
        st.write(t["sidebar_text"])

    st.markdown(f"# 🌿 {APP_NAME}")
    st.write(t["tagline"])

    tab_cam, tab_up = st.tabs([t["camera"], t["upload"]])
    with tab_cam:
        shot = st.camera_input(t["cam_label"])
    with tab_up:
        uploaded = st.file_uploader(t["up_label"], type=["jpg", "jpeg", "png", "webp"])

    source = shot or uploaded
    if source is None:
        st.caption(t["disclaimer"])
        return

    api_key = get_api_key()
    if not api_key:
        st.error(t["no_key"])
        return

    try:
        jpeg = prepare_image(source.getvalue())
    except Exception:
        st.error(t["error"])
        return

    if not shot:
        st.image(jpeg, use_container_width=True)

    try:
        with st.spinner(t["analyzing"]):
            data = analyze(hashlib.md5(jpeg).hexdigest(), jpeg, language_name, api_key)
    except Exception:
        st.error(t["error"])
        return

    if not data.get("is_plant"):
        st.warning(t["not_plant"])
        return

    show_result(data, t)
    st.caption(t["disclaimer"])


main()
