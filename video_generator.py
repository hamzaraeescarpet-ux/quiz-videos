import os
import shutil
import random
import asyncio
import numpy as np
import edge_tts
from moviepy.editor import *
from moviepy.config import change_settings
from moviepy.video.fx.all import loop, fadein
from PIL import Image, ImageDraw, ImageFilter

magick_path = shutil.which("magick")
if magick_path:
    os.environ["IMAGEMAGICK_BINARY"] = magick_path
    change_settings({"IMAGEMAGICK_BINARY": magick_path})

try:
    if not hasattr(Image, "ANTIALIAS"):
        Image.ANTIALIAS = Image.Resampling.LANCZOS
except Exception:
    pass

def _load_pil_font(font_path, fontsize):
    from PIL import ImageFont
    candidates = [
        font_path,
        os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "fonts", "Milker.ttf"),
        "C:\\Windows\\Fonts\\arialbd.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    ]
    for path in candidates:
        if path and os.path.exists(str(path)):
            try:
                return ImageFont.truetype(str(path), int(fontsize))
            except Exception:
                pass
    try:
        return ImageFont.truetype("arialbd.ttf", int(fontsize))
    except Exception:
        return ImageFont.load_default()

def _wrap_text_to_width(draw, text, font, max_width):
    """Word-wraps text cleanly so every line stays strictly inside max_width."""
    # Remove unsupported emoji glyphs (like 🎉) that display as tofu in display TTF fonts
    clean_text = re.sub(r'[^\x20-\x7E\n\u2013\u2014\u2018\u2019\u201C\u201D]', '', str(text)).strip()
    paragraphs = clean_text.split('\n')
    wrapped_lines = []
    for para in paragraphs:
        words = para.split()
        if not words:
            wrapped_lines.append("")
            continue
        curr_line = words[0]
        for w in words[1:]:
            test_line = f"{curr_line} {w}"
            if draw.textlength(test_line, font=font) <= max_width:
                curr_line = test_line
            else:
                wrapped_lines.append(curr_line)
                curr_line = w
        wrapped_lines.append(curr_line)
    return "\n".join(wrapped_lines)

def create_rounded_text(text, fontsize, txt_color, bg_color, font_path, size, align='center', radius=40, padding=70, border_color=None, border_width=0):
    import math
    from PIL import ImageColor
    font = _load_pil_font(font_path, fontsize)

    max_text_w = int(size[0]) if (isinstance(size, (tuple, list)) and size[0]) else 840
    dummy_img = Image.new('RGBA', (10, 10), (0, 0, 0, 0))
    dummy_draw = ImageDraw.Draw(dummy_img)

    wrapped = _wrap_text_to_width(dummy_draw, text, font, max_text_w)
    if not wrapped or not wrapped.strip():
        wrapped = " "
    stroke_w = max(2, int(round(fontsize / 16)))
    shadow_off = max(2, int(round(fontsize / 16)))
    line_spacing = max(6, int(round(fontsize * 0.22)))

    pil_align = 'center'
    if str(align).lower() in ('west', 'left'):
        pil_align = 'left'
    elif str(align).lower() in ('east', 'right'):
        pil_align = 'right'

    bbox = dummy_draw.multiline_textbbox((0, 0), wrapped, font=font, spacing=line_spacing, align=pil_align, stroke_width=stroke_w)
    text_w = max(1, int(math.ceil(bbox[2] - bbox[0])))
    text_h = max(1, int(math.ceil(bbox[3] - bbox[1])))

    # Keep consistent full-width option/question boxes when size[0] is provided
    content_w = int(max(max_text_w, text_w))
    pad_x = int(padding)
    pad_y = max(22, int(padding * 0.85))
    bg_w = int(content_w + pad_x + shadow_off)
    bg_h = int(text_h + pad_y + shadow_off)
    border_w = int(border_width)

    if radius == -1:
        radius = min(46, bg_h // 2)
    else:
        radius = int(radius)

    img = Image.new('RGBA', (bg_w, bg_h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    draw.rounded_rectangle(
        (0, 0, bg_w - shadow_off, bg_h - shadow_off),
        radius=radius, fill=bg_color, outline=border_color, width=border_w
    )

    if isinstance(txt_color, str):
        fill_rgba = ImageColor.getrgb(txt_color) + (255,)
    elif len(txt_color) == 3:
        fill_rgba = tuple(txt_color) + (255,)
    else:
        fill_rgba = tuple(txt_color)

    if pil_align == 'center':
        text_x = int(round((bg_w - shadow_off - text_w) / 2 - bbox[0]))
    elif pil_align == 'right':
        text_x = int(round((bg_w - shadow_off - pad_x / 2 - text_w) - bbox[0]))
    else:
        text_x = int(round((pad_x / 2) - bbox[0]))

    text_y = int(round((bg_h - shadow_off - text_h) / 2 - bbox[1]))

    # 1. Crisp drop shadow behind text
    draw.multiline_text(
        (text_x + shadow_off, text_y + shadow_off), wrapped, font=font,
        fill=(0, 0, 0, 220), spacing=line_spacing, align=pil_align,
        stroke_width=stroke_w, stroke_fill=(0, 0, 0, 220)
    )
    # 2. Main colored text with black outline (Pillow draws fill ON TOP of stroke_fill)
    draw.multiline_text(
        (text_x, text_y), wrapped, font=font,
        fill=fill_rgba, spacing=line_spacing, align=pil_align,
        stroke_width=stroke_w, stroke_fill=(0, 0, 0, 255)
    )

    img_array = np.array(img)
    rgb = img_array[:, :, :3]
    alpha = img_array[:, :, 3] / 255.0

    clip_out = ImageClip(rgb).set_mask(ImageClip(alpha, ismask=True))
    return clip_out

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
TEMP_FOLDER = os.path.join(BASE_DIR, "temp")
ASSETS_FOLDER = os.path.join(BASE_DIR, "assets")
BG_VIDEO_FOLDER = os.path.join(BASE_DIR, "backgrounds")

os.makedirs(TEMP_FOLDER, exist_ok=True)

# Define font directly
FONT_PATH = os.path.join(ASSETS_FOLDER, "fonts", "Milker.ttf")

def safe_print(msg):
    try:
        print(msg, flush=True)
    except Exception:
        try:
            print(msg.encode('ascii', errors='replace').decode('ascii'), flush=True)
        except Exception:
            pass
    try:
        log_file = os.path.join(BASE_DIR, "error_logs.txt")
        import datetime
        timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with open(log_file, "a", encoding="utf-8") as f:
            f.write(f"[{timestamp}] {msg}\n")
    except Exception:
        pass

import urllib.request
import urllib.parse
import json
import threading
import re

# =============================================================================
# IMAGE API KEYS — Pixabay & Pexels (3 keys each for rotation + rate-limit bypass)
# =============================================================================
_PIXABAY_KEYS = [
    "54314916-5f365780e5c27849c23bc950f",   # hamzaraeescarpet
    "56417685-c45a05a6f9a78c8d4170368f9",   # deshkikhabar
    "56417696-67f37932e14092cf9a67139f9",   # aajkikhabar34
]
_PEXELS_KEYS = [
    "NqX67bkvlFlTSnZmIFSFNIchLP0ARNW0X2OfaTWJvp7IJNXsIzOWQ1bH",  # hamzaraeescarpet
    "GT9G57i8szub34xyk134pm4BbdVwgKzYsvjCFTer1lyF7u9nhe1vxrBT",  # aajkikhabar34
]

# Thread-safe key rotation counters
_key_lock = threading.Lock()
_pixabay_idx = 0
_pexels_idx  = 0

def _next_pixabay_key():
    global _pixabay_idx
    with _key_lock:
        key = _PIXABAY_KEYS[_pixabay_idx % len(_PIXABAY_KEYS)]
        _pixabay_idx += 1
        return key

def _next_pexels_key():
    global _pexels_idx
    with _key_lock:
        key = _PEXELS_KEYS[_pexels_idx % len(_PEXELS_KEYS)]
        _pexels_idx += 1
        return key
# =============================================================================

# =============================================================================
# SMART VISUAL QUERY EXTRACTION & MULTI-SOURCE HD IMAGE FETCHING
# =============================================================================

# =============================================================================
# SMART VISUAL QUERY EXTRACTION & MULTI-SOURCE HD IMAGE FETCHING
# =============================================================================

QUESTION_PREFIXES = [
    r"^which of the following (?:is|are|was|were)\b",
    r"^which one of the (?:following|these)\b",
    r"^which of these\b",
    r"^which type of\b",
    r"^which kind of\b",
    r"^which major\b",
    r"^which famous\b",
    r"^which popular\b",
    r"^what is the name of the\b",
    r"^what is the name of\b",
    r"^what is the term for a\b",
    r"^what is the term for\b",
    r"^what is the\b",
    r"^what are the\b",
    r"^what does\b",
    r"^who was the first person to\b",
    r"^who was the first man to\b",
    r"^who was the first woman to\b",
    r"^who was the first\b",
    r"^who was the\b",
    r"^who is the founder of\b",
    r"^who is the\b",
    r"^who painted the\b",
    r"^who painted\b",
    r"^who directed\b",
    r"^who wrote\b",
    r"^who created\b",
    r"^who discovered\b",
    r"^in which year did the\b",
    r"^in which year did\b",
    r"^in which year was\b",
    r"^in which year\b",
    r"^in what year did\b",
    r"^in what year was\b",
    r"^in what year\b",
    r"^how many\b",
    r"^how much of the\b",
    r"^how much\b",
    r"^where is the\b",
    r"^where is\b",
    r"^where was\b",
    r"^according to\b",
]

TARGET_CATEGORIES = {
    "fruit": "fresh fruit",
    "vegetable": "vegetable",
    "animal": "wildlife animal",
    "mammal": "wildlife animal",
    "bird": "bird wildlife",
    "fish": "underwater fish",
    "reptile": "reptile wildlife",
    "insect": "insect macro",
    "planet": "planet space",
    "moon": "moon space",
    "star": "space astronomy",
    "galaxy": "galaxy space",
    "instrument": "musical instrument",
    "musical instrument": "musical instrument",
    "organ": "human anatomy",
    "flower": "flower nature",
    "tree": "tree nature",
    "food": "food dish",
    "drink": "beverage drink",
    "car": "car automobile",
    "vehicle": "vehicle automotive",
    "ship": "ship ocean",
    "airplane": "airplane flight",
    "plane": "airplane flight",
    "ocean": "ocean blue water",
    "sea": "sea ocean water",
    "river": "river nature landscape",
    "mountain": "mountain peak landscape",
    "city": "city skyline landmark",
    "country": "landmark landscape",
    "island": "tropical island ocean",
    "desert": "desert landscape",
    "gas": "science chemistry",
    "metal": "metal raw",
    "element": "science chemistry",
    "gemstone": "gemstone crystal jewelry",
    "dinosaur": "dinosaur prehistoric",
}

DISAMBIGUATION = {
    "apple": "Apple tech computer",
    "sap": "enterprise software technology",
    "fedex": "FedEx delivery truck cargo",
    "amazon": "Amazon delivery warehouse",
    "meta": "Meta technology virtual reality",
    "bnsf": "BNSF freight train railroad",
    "union pacific": "Union Pacific freight train",
    "cma cgm": "CMA CGM container ship ocean",
    "hapag-lloyd": "Hapag-Lloyd container ship cargo",
    "titanic": "Titanic ship ocean",
    "mona lisa": "Mona Lisa Leonardo da Vinci painting",
    "mitochondria": "mitochondria cell biology",
    "heart": "human heart anatomy medical",
    "skin": "human skin dermatology anatomy",
    "brain": "human brain anatomy neuroscience",
    "mars": "Mars red planet space",
    "venus": "Venus planet space",
    "jupiter": "Jupiter planet space",
    "saturn": "Saturn planet rings space",
    "mercury": "Mercury planet space",
    "neptune": "Neptune planet space",
    "uranus": "Uranus planet space",
    "pluto": "Pluto dwarf planet space",
    "eiffel tower": "Eiffel Tower Paris landmark",
    "statue of liberty": "Statue of Liberty New York landmark",
    "colosseum": "Colosseum Rome landmark",
    "taj mahal": "Taj Mahal India landmark",
    "machu picchu": "Machu Picchu Peru landmark",
    "mount everest": "Mount Everest mountain peak",
    "great wall of china": "Great Wall of China landmark",
    "pyramids of giza": "Pyramids of Giza Egypt",
    "cheetah": "Cheetah wildlife animal",
    "lion": "Lion wildlife animal",
    "tiger": "Tiger wildlife animal",
    "giant panda": "Giant Panda bamboo",
    "panda": "Giant Panda bamboo",
    "elephant": "Elephant wildlife safari",
    "snail": "garden snail animal macro",
    "strawberry": "Strawberry fresh fruit",
    "piano": "Grand Piano musical instrument",
    "guitar": "Acoustic Guitar musical instrument",
    "violin": "Violin musical instrument",
    "drums": "Drum set musical instrument",
    "flute": "Flute musical instrument",
    "neil armstrong": "Neil Armstrong Apollo moon landing",
    "albert einstein": "Albert Einstein physicist",
    "isaac newton": "Isaac Newton scientist",
    "marie curie": "Marie Curie scientist",
    "leonardo da vinci": "Leonardo da Vinci art",
    "william shakespeare": "William Shakespeare portrait",
    "george washington": "George Washington portrait",
    "abraham lincoln": "Abraham Lincoln portrait",
    "hedwig": "Snowy Owl bird",
    "pacific ocean": "Pacific Ocean blue waters",
    "atlantic ocean": "Atlantic Ocean waters",
    "nile river": "Nile River Egypt landscape",
    "amazon river": "Amazon River rainforest",
    "water": "water splash droplet blue",
    "gold": "gold bars bullion shiny",
    "diamond": "diamond gemstone sparkling",
    "iron": "iron metal element",
    "oxygen": "oxygen atmosphere nature sky",
    "nitrogen": "Earth atmosphere blue sky",
    "carbon dioxide": "plants green nature photosynthesis",
    "bones": "human skeleton anatomy bones",
    "skeleton": "human skeleton anatomy",
    "world war ii": "World War II historical",
    "world war 2": "World War II historical",
    "world war i": "World War I historical",
    "world war 1": "World War I historical",
}

def clean_text_for_query(t):
    t = re.sub(r'[\x27\x22\?\,\.\!\:\;\(\)\[\]]', ' ', t)
    return ' '.join(t.split())

def is_concrete_entity(ans):
    ans = str(ans).strip()
    if not ans or len(ans) < 2:
        return False
    ans_lower = ans.lower()
    if ans_lower in ['yes', 'no', 'true', 'false', 'none', 'all', 'both', 'neither', 'unknown', 'n/a']:
        return False
    cleaned = re.sub(r'[\$\%\,\.\s\-]', '', ans)
    if cleaned.isdigit():
        return False
    if len(ans.split()) > 4:
        return False
    if any(phrase in ans_lower for phrase in ['closer to', 'moving away', 'less than', 'more than', 'depends on', 'because', 'in order to']):
        return False
    return True

NON_VISUAL_WORDS = {
    'the', 'and', 'for', 'with', 'from', 'that', 'this', 'were', 'have', 'been',
    'some', 'most', 'over', 'around', 'used', 'make', 'such', 'into', 'also',
    'than', 'more', 'like', 'major', 'world', 'largest', 'standard', 'primary',
    'commonly', 'specifically', 'designed', 'term', 'name', 'type', 'heavily',
    'which', 'what', 'who', 'where', 'when', 'whose', 'does', 'question', 'answer',
    'are', 'did', 'was', 'many', 'much', 'adult', 'human', 'approximately', 'known',
    'opening', 'hook', 'gap', 'curiosity', 'interrupt', 'pattern', 'effective',
    'likely', 'create', 'creating', 'generally', 'best', 'worst', 'main', 'purpose',
    'first', 'second', 'third', 'following', 'reason', 'example', 'method',
    'strategy', 'technique', 'mistake', 'destroy', 'entire', 'simple', 'detailed',
    'surprising', 'fact', 'facts', 'correct', 'refers', 'means', 'called',
    'considered', 'according', 'explain', 'feature', 'kind', 'important', 'different',
    'similar', 'between', 'during', 'before', 'after', 'above', 'below', 'true',
    'false', 'usually', 'typically', 'mostly', 'always', 'never', 'often', 'your',
    'their', 'there', 'these', 'those', 'about', 'could', 'would', 'should', 'using',
    'capture', 'attention', 'encourage', 'keep', 'watching', 'immediately', 'immediate',
    'unexpected', 'change', 'breaks', 'expectation', 'completely', 'motionless',
    'directly', 'related', 'lengthy', 'introduce', 'display', 'please', 'begin'
}

VISUAL_DOMAINS = [
    ("youtube_creator", [
        "youtube", "youtube short", "shorts", "tiktok", "reels", "channel",
        "subscribe", "subscriber", "viewer", "viewers", "watch time", "retention",
        "curiosity gap", "pattern interrupt", "thumbnail", "creator", "vlog",
        "filming", "static shot", "title sequence", "video editing", "podcast"
    ], [
        "content creator filming studio camera",
        "video editing computer screen studio",
        "smartphone tripod filming neon studio",
        "podcast microphone recording studio",
        "camera lens cinema dark studio"
    ]),
    ("education", [
        "educational", "lesson", "classroom", "teacher", "student", "school",
        "university", "college", "textbook", "lecture", "learning", "exam", "study"
    ], [
        "online education laptop desk study",
        "teacher classroom whiteboard learning",
        "university library books studying"
    ]),
    ("gaming", [
        "video game", "gaming", "nintendo", "playstation", "xbox", "mario",
        "zelda", "minecraft", "roblox", "fortnite", "esports", "arcade", "console"
    ], [
        "gaming setup neon controller",
        "esports gamer computer monitor",
        "retro arcade video games"
    ]),
    ("movies_cinema", [
        "movie", "film", "cinema", "oscar", "hollywood", "disney", "pixar",
        "marvel", "avengers", "harry potter", "netflix", "director", "actor", "actress"
    ], [
        "cinema movie theater screen",
        "film production camera clapperboard",
        "movie projector dark cinema"
    ]),
    ("music", [
        "music", "song", "lyrics", "album", "singer", "band", "concert",
        "guitar", "piano", "violin", "grammy", "soundtrack", "melody"
    ], [
        "music recording studio microphone",
        "concert stage spotlight crowd",
        "grand piano musical instrument"
    ]),
    ("space", [
        "planet", "space", "galaxy", "mars", "moon", "star", "astronaut",
        "telescope", "nasa", "orbit", "solar system", "nebula", "rocket"
    ], [
        "galaxy nebula stars space",
        "astronaut spacewalk earth orbit",
        "solar system planets cosmos"
    ]),
    ("science_lab", [
        "chemistry", "chemical", "atom", "molecule", "physics", "biology",
        "dna", "cell", "microscope", "laboratory", "element", "scientist"
    ], [
        "science laboratory microscope experiment",
        "chemistry glass flasks lab",
        "dna biology medical research"
    ]),
    ("food", [
        "food", "dish", "cuisine", "recipe", "ingredient", "chef", "restaurant",
        "fruit", "vegetable", "coffee", "pizza", "dessert", "cooking"
    ], [
        "gourmet food dish photography",
        "chef cooking restaurant kitchen",
        "fresh fruits culinary ingredients"
    ]),
    ("sports", [
        "nba", "nfl", "fifa", "world cup", "olympics", "basketball", "football",
        "soccer", "cricket", "tennis", "baseball", "stadium", "athlete", "championship"
    ], [
        "sports stadium floodlights arena",
        "basketball court indoor arena",
        "soccer stadium night match"
    ]),
    ("business_finance", [
        "marketing", "revenue", "cpm", "rpm", "monetization", "affiliate",
        "business", "startup", "stock", "bitcoin", "crypto", "finance", "ecommerce"
    ], [
        "business analytics laptop chart",
        "modern office workspace technology",
        "financial stock chart screen"
    ]),
    ("animal", [
        "animal", "wildlife", "mammal", "bird", "fish", "lion", "tiger",
        "elephant", "whale", "panda", "shark", "reptile", "safari", "dinosaur"
    ], [
        "wildlife animal nature photography",
        "african safari wildlife nature"
    ]),
    ("history", [
        "ancient", "empire", "king", "queen", "pharaoh", "roman", "greek",
        "medieval", "civilization", "revolution", "monument", "museum"
    ], [
        "ancient ruins historic architecture",
        "museum history artifacts vintage",
        "antique globe map compass"
    ]),
    ("maritime", [
        "bulk carrier", "container ship", "cargo ship", "tanker", "shipping container",
        "freight ship", "ocean cargo", "vessel", "maritime", "seaport", "harbor", "ro-ro", "lcl"
    ], [
        "cargo ship ocean aerial",
        "shipping containers seaport"
    ]),
    ("train", [
        "railroad", "railway", "locomotive", "rail freight", "bnsf", "union pacific"
    ], [
        "freight train railroad tracks"
    ]),
    ("aviation", [
        "airplane", "aircraft", "cargo plane", "airline", "airport", "prime air", "jet"
    ], [
        "commercial airplane flying clouds"
    ]),
    ("tech_ai", [
        "semiconductor", "microchip", "software", "erp", "coding", "programming",
        "cyber", "database", "artificial intelligence", "robot", "iphone", "smartphone"
    ], [
        "modern technology circuit microchip",
        "software coding dark monitor"
    ]),
    ("logistics", [
        "supply chain", "warehouse", "barcode", "courier", "logistics", "nearshoring", "freight forwarder"
    ], [
        "logistics warehouse distribution boxes"
    ]),
]

def _try_llm_visual_queries(q, a, options_text=""):
    """
    Optional ultra-fast AI visual query helper if GROQ_API_KEY or GEMINI_API_KEY
    is set in the runtime environment. Falls back cleanly in <=3s if absent.
    """
    import ssl
    groq_key = os.environ.get("GROQ_API_KEY", "").strip()
    gemini_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not groq_key and not gemini_key:
        return []

    prompt = (
        "Given this trivia quiz question, return ONLY 2 short concrete stock-photo search queries "
        "(2 to 3 words each, comma-separated, NO quotes, NO explanation) depicting a real photograph "
        "that visually fits the topic (never literal abstract words like 'opening' or 'gap').\n"
        f"Question: {q}\nAnswer: {a}\nOptions: {options_text[:250]}"
    )

    ssl_ctx = ssl._create_unverified_context()
    if groq_key:
        try:
            body = json.dumps({
                "model": "llama-3.1-8b-instant",
                "messages": [{"role": "user", "content": prompt}],
                "max_tokens": 30,
                "temperature": 0.2
            }).encode("utf-8")
            req = urllib.request.Request(
                "https://api.groq.com/openai/v1/chat/completions",
                data=body,
                headers={"Authorization": f"Bearer {groq_key}", "Content-Type": "application/json"}
            )
            with urllib.request.urlopen(req, timeout=4, context=ssl_ctx) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                txt = data["choices"][0]["message"]["content"].strip()
                parts = [clean_text_for_query(p) for p in txt.split(",") if len(p.strip()) > 2]
                if parts:
                    return parts[:2]
        except Exception:
            pass

    if gemini_key:
        try:
            body = json.dumps({
                "contents": [{"parts": [{"text": prompt}]}],
                "generationConfig": {"maxOutputTokens": 30, "temperature": 0.2}
            }).encode("utf-8")
            req = urllib.request.Request(
                f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.0-flash:generateContent?key={gemini_key}",
                data=body,
                headers={"Content-Type": "application/json"}
            )
            with urllib.request.urlopen(req, timeout=4, context=ssl_ctx) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                txt = data["candidates"][0]["content"]["parts"][0]["text"].strip()
                parts = [clean_text_for_query(p) for p in txt.split(",") if len(p.strip()) > 2]
                if parts:
                    return parts[:2]
        except Exception:
            pass
    return []

def _detect_best_visual_domain(q, a, options_list):
    """Scores visual domains across question (w=3), answer (w=2), and options (w=1)."""
    q_l = q.lower()
    a_l = a.lower()
    opts_l = " ".join(str(o).lower() for o in options_list if o)

    best_dom = None
    best_score = 0
    best_queries = []

    for dom_name, keywords, dom_queries in VISUAL_DOMAINS:
        score = 0
        for kw in keywords:
            pat = r'\b' + re.escape(kw) + r's?\b'
            if re.search(pat, q_l):
                score += 3
            if re.search(pat, a_l):
                score += 2
            if re.search(pat, opts_l):
                score += 1
        if score > best_score:
            best_score = score
            best_dom = dom_name
            best_queries = list(dom_queries)

    return best_dom, best_score, best_queries

def extract_smart_visual_queries(row, category=""):
    """
    Intelligently analyzes the quiz question, answer, and all 4 options to generate
    a prioritized list of 3-5 clean, high-precision photographic search queries.
    """
    if isinstance(row, str):
        return [row]

    q = str(row.get('question', '')).strip()
    a = str(row.get('answer', '')).strip()
    options_list = [str(row.get(f'option{i}', '')).strip() for i in range(1, 5)]
    options_text = " | ".join(o for o in options_list if o)

    candidates = []
    q_lower = q.lower()
    a_lower = a.lower()

    # 0. Custom image query override in row if provided
    for custom_key in ['image_query', 'custom_query', 'search_query', 'subject']:
        val = str(row.get(custom_key, '')).strip()
        if val and len(val) > 2 and val not in candidates:
            candidates.append(val)

    # 0b. Optional fast LLM query extraction if API key is configured
    for lq in _try_llm_visual_queries(q, a, options_text):
        if lq and lq not in candidates:
            candidates.append(lq)

    # 1. Exact Disambiguation Table Lookup (High Priority)
    if a_lower in DISAMBIGUATION:
        candidates.append(DISAMBIGUATION[a_lower])
    for key, repl in DISAMBIGUATION.items():
        if re.search(r'\b' + re.escape(key) + r'\b', q_lower) and repl not in candidates:
            candidates.append(repl)

    # 2. Extract Quoted Terms ONLY if they aren't full conversational sentences
    quotes = re.findall(r'[\x27\x22]([^\x27\x22]+)[\x27\x22]', q)
    for quote in quotes:
        clean_q = clean_text_for_query(quote)
        if 2 < len(clean_q) and len(clean_q.split()) <= 3 and clean_q.lower() not in ['a', 'b', 'c', 'd', 'yes', 'no', 'true', 'false']:
            if clean_q.lower() in DISAMBIGUATION:
                candidates.append(DISAMBIGUATION[clean_q.lower()])
            else:
                # Only keep if it contains at least one concrete non-abstract word
                if any(w.lower() not in NON_VISUAL_WORDS for w in clean_q.split()):
                    candidates.append(clean_q)

    # 3. Detect Targeted Concrete Trivia Patterns:
    country_match = re.search(r'(?:capital|currency|national (?:animal|bird|flower|anthem|sport)|flag)\s+of\s+([A-Za-z\s]+)', q, re.IGNORECASE)
    if country_match:
        country_name = clean_text_for_query(country_match.group(1))
        country_name = re.sub(r'\b(?:is|was|are|in|the)\b', '', country_name, flags=re.IGNORECASE).strip()
        if is_concrete_entity(a):
            candidates.append(f"{a} {country_name} landmark")
            candidates.append(f"{a} {country_name}")
            candidates.append(a)
        if country_name:
            candidates.append(f"{country_name} landmark")

    verb_match = re.search(r'who\s+(?:was the\s+)?(?:painted|wrote|directed|composed|authored|invented|discovered|created|built|designed|founded)\s+(?:the\s+)?([A-Za-z0-9\s\'\-]+)', q, re.IGNORECASE)
    if verb_match:
        target_obj = clean_text_for_query(verb_match.group(1))
        target_obj = re.sub(r'\b(?:in|during|for|from|by|with)\b.*$', '', target_obj, flags=re.IGNORECASE).strip()
        if len(target_obj.split()) <= 4 and len(target_obj) > 2:
            candidates.append(f"{target_obj}")
        if is_concrete_entity(a):
            candidates.append(f"{a}")

    loc_match = re.search(r'(?:where|in which\s+(?:city|country|state|continent|ocean))\s+is\s+(?:the\s+)?([A-Za-z0-9\s\'\-]+?)\s+(?:located|situated|found)', q, re.IGNORECASE)
    if loc_match:
        landmark = clean_text_for_query(loc_match.group(1))
        if is_concrete_entity(a):
            candidates.append(f"{landmark} {a}")
        candidates.append(f"{landmark}")

    cat_match = re.search(r'\bwhich\s+([a-z\s]+?)\s+(?:has|is|was|can|are|were|do|does)\b', q_lower)
    if cat_match:
        matched_cat_word = cat_match.group(1).strip()
        for cat_key, cat_modifier in TARGET_CATEGORIES.items():
            if cat_key in matched_cat_word:
                if is_concrete_entity(a):
                    candidates.append(f"{a} {cat_key}")
                    candidates.append(f"{a}")
                break

    if re.search(r'first\s+(?:person|man|woman|human|astronaut)\s+(?:to\s+)?(?:walk\s+on\s+the\s+moon|step\s+on\s+the\s+moon|in\s+space)', q_lower):
        if is_concrete_entity(a):
            candidates.append(f"{a} Apollo moon landing")
            candidates.append(f"{a}")
        candidates.append("Apollo moon landing astronaut")
        candidates.append("astronaut on moon space")

    chem_match = re.search(r'(?:chemical formula|chemical symbol|symbol)\s+(?:for|of)\s+([A-Za-z\s]+)', q, re.IGNORECASE)
    if chem_match:
        substance = clean_text_for_query(chem_match.group(1)).strip()
        if substance:
            candidates.append(f"{substance} splash")
            candidates.append(f"{substance}")

    food_match = re.search(r'(?:primary food|main diet|food|diet)\s+of\s+(?:the\s+)?([A-Za-z\s]+)', q, re.IGNORECASE)
    if food_match:
        animal = clean_text_for_query(food_match.group(1)).strip()
        if is_concrete_entity(a):
            candidates.append(f"{animal} {a}")
            candidates.append(f"{animal}")
            candidates.append(f"{a}")
        else:
            candidates.append(f"{animal}")

    franchise_match = re.search(r'^(?:in|from)\s+([A-Z][A-Za-z0-9\s\:\']+?),\s+(?:what|who|which)', q)
    if franchise_match:
        franchise = clean_text_for_query(franchise_match.group(1)).strip()
        if is_concrete_entity(a):
            candidates.append(f"{franchise} {a}")
            candidates.append(f"{a}")
        candidates.append(f"{franchise}")

    how_many_match = re.search(r'how many\s+([A-Za-z\s]+?)\s+(?:are|is)\s+(?:in|on|there)\s+(?:the\s+)?([A-Za-z\s]+)', q, re.IGNORECASE)
    if how_many_match:
        noun_part = clean_text_for_query(how_many_match.group(1)).strip()
        domain_part = clean_text_for_query(how_many_match.group(2)).strip()
        domain_part = re.sub(r'\b(?:adult|total|approximately)\b', '', domain_part, flags=re.IGNORECASE).strip()
        if 'bone' in noun_part.lower():
            candidates.append("human skeleton anatomy")
            candidates.append("human bones anatomy")
        elif any(w.lower() not in NON_VISUAL_WORDS for w in noun_part.split()):
            candidates.append(f"{domain_part} {noun_part}".strip())
            candidates.append(noun_part)

    super_match = re.search(r'what\s+is\s+the\s+(?:largest|smallest|highest|tallest|fastest|slowest|deepest|longest|hottest|coldest|oldest|heaviest)\s+([A-Za-z\s]+?)(?:\s+(?:in|on|of)\s+|$)', q, re.IGNORECASE)
    if super_match:
        super_noun = clean_text_for_query(super_match.group(1)).strip()
        if is_concrete_entity(a):
            candidates.append(f"{a} {super_noun}")
            candidates.append(f"{a}")
        elif len(super_noun.split()) <= 2 and any(w.lower() not in NON_VISUAL_WORDS for w in super_noun.split()):
            candidates.append(f"{super_noun}")

    # 4. Score Dominant Visual Domain across Question + Answer + All Options
    best_dom, dom_score, dom_queries = _detect_best_visual_domain(q, a, options_list)

    # If question is conceptual (few/no concrete named entities matched yet) and a domain matched strongly,
    # prioritize the rich visual domain queries BEFORE generic word-stripping!
    if dom_score >= 3 and dom_queries:
        # Rotate query priority gently using vid_id/question hash so batch videos get varied HD scenes
        rot = abs(hash(q)) % len(dom_queries)
        rotated = dom_queries[rot:] + dom_queries[:rot]
        for dq in rotated[:3]:
            if dq.lower() not in [c.lower() for c in candidates]:
                candidates.append(dq)

    # 5. Extract Capitalized Named Entities from question (excluding generic capitalized words like Short/YouTube handled above)
    q_words = q.split()
    if len(q_words) > 1:
        cap_tokens = []
        for w in q_words[1:]:
            clean_w = re.sub(r'[^A-Za-z]', '', w)
            if clean_w and clean_w[0].isupper() and clean_w.lower() not in NON_VISUAL_WORDS and clean_w.lower() not in [
                'a', 'an', 'the', 'is', 'was', 'in', 'on', 'at', 'of', 'for', 'which', 'what', 'who', 'how', 'when', 'where', 'why'
            ]:
                cap_tokens.append(clean_w)
            else:
                if len(cap_tokens) >= 1:
                    ne = ' '.join(cap_tokens)
                    if len(ne) > 2 and ne.lower() not in [c.lower() for c in candidates]:
                        candidates.append(ne)
                cap_tokens = []
        if len(cap_tokens) >= 1:
            ne = ' '.join(cap_tokens)
            if len(ne) > 2 and ne.lower() not in [c.lower() for c in candidates]:
                candidates.append(ne)

    # 6. Concrete Answer fallback (only if it's not abstract words)
    if is_concrete_entity(a):
        clean_a = clean_text_for_query(a)
        a_words = [w for w in clean_a.split() if w.lower() not in NON_VISUAL_WORDS]
        if a_words and clean_a.lower() not in [c.lower() for c in candidates]:
            candidates.append(clean_a)

    # 7. Clean Content-Word Fallback (STRICTLY filtering out NON_VISUAL_WORDS like 'opening', 'pattern', 'hook')
    stripped_q = q
    for pat in QUESTION_PREFIXES:
        stripped_q = re.sub(pat, '', stripped_q, flags=re.IGNORECASE)
    stripped_q = clean_text_for_query(stripped_q)
    content_words = [
        w for w in stripped_q.split()
        if len(w) > 2 and w.lower() not in NON_VISUAL_WORDS
    ]
    if len(content_words) >= 2:
        meaningful_term = ' '.join(content_words[:3])
        if meaningful_term.lower() not in [c.lower() for c in candidates]:
            candidates.append(meaningful_term)
    elif len(content_words) == 1 and not candidates:
        candidates.append(content_words[0])

    # Include lower-score domain fallback at the end if still needed
    if dom_queries:
        for dq in dom_queries:
            if dq.lower() not in [c.lower() for c in candidates]:
                candidates.append(dq)

    # Deduplicate while preserving order and ensuring max 4 words for stock APIs
    seen = set()
    final_queries = []
    for c in candidates:
        words = c.split()
        clean_cand = ' '.join(words[:4]).strip()
        if clean_cand.lower() not in seen and len(clean_cand) > 1:
            seen.add(clean_cand.lower())
            final_queries.append(clean_cand)

    return final_queries if final_queries else ["abstract dark technology background"]

def extract_subject(row):
    """Backwards-compatibility helper for legacy callers."""
    queries = extract_smart_visual_queries(row)
    return queries[0] if queries else str(row.get('answer', ''))

# ---------------------------------------------------------------------------
# PRIMARY: Pixabay — HD/4K photos, 3 rotating API keys with relevance scoring
# ---------------------------------------------------------------------------
def fetch_pixabay_image(query_text, orientation="vertical", seed=0):
    """Search Pixabay for a relevant HD photo. Returns direct image URL or None."""
    import ssl
    ssl_ctx = ssl._create_unverified_context()
    query = urllib.parse.quote(query_text)
    q_tokens = [w.lower() for w in query_text.split() if len(w) > 2]

    bad_tags = {
        "flag", "coat of arms", "map", "vector", "illustration", "clipart",
        "icon", "isolated", "white background", "transparent", "silhouette", "cartoon"
    }

    for _ in range(len(_PIXABAY_KEYS)):
        api_key = _next_pixabay_key()
        try:
            ori_param = f"&orientation={orientation}" if orientation in ["vertical", "horizontal"] else ""
            url = (
                f"https://pixabay.com/api/?key={api_key}"
                f"&q={query}&image_type=photo&per_page=10"
                f"&safesearch=true&min_width=800&order=popular{ori_param}"
            )
            req = urllib.request.Request(url, headers={'User-Agent': 'QuizViralBot/2.0'})
            with urllib.request.urlopen(req, timeout=8, context=ssl_ctx) as resp:
                data = json.loads(resp.read().decode('utf-8'))
                hits = data.get("hits", [])
                scored = []
                for img in hits:
                    tags = img.get("tags", "").lower()
                    if any(bt in tags for bt in bad_tags):
                        continue
                    best_url = (
                        img.get("fullHDURL") or
                        img.get("largeImageURL") or
                        img.get("webformatURL")
                    )
                    if not best_url:
                        continue
                    # Score by how many query tokens match the image tags
                    score = sum(2 for tok in q_tokens if tok in tags)
                    # Slight bonus for portrait height >= width in vertical videos
                    if img.get("imageHeight", 0) >= img.get("imageWidth", 1):
                        score += 1
                    scored.append((score, best_url))

                if scored:
                    scored.sort(key=lambda x: x[0], reverse=True)
                    top_score = scored[0][0]
                    top_pool = [u for s, u in scored if s >= max(0, top_score - 1)][:4]
                    return top_pool[seed % len(top_pool)]
        except Exception as e:
            safe_print(f"Pixabay key attempt failed for '{query_text}': {e}")
    return None

# ---------------------------------------------------------------------------
# SECONDARY: Pexels — HD/4K photos, 3 rotating API keys with relevance scoring
# ---------------------------------------------------------------------------
def fetch_pexels_image(query_text, orientation="portrait", seed=0):
    """Search Pexels for a relevant HD photo. Returns direct image URL or None."""
    import ssl
    ssl_ctx = ssl._create_unverified_context()
    query = urllib.parse.quote(query_text)
    q_tokens = [w.lower() for w in query_text.split() if len(w) > 2]

    for _ in range(len(_PEXELS_KEYS)):
        api_key = _next_pexels_key()
        try:
            ori_param = f"&orientation={orientation}" if orientation in ["portrait", "landscape"] else ""
            url = (
                f"https://api.pexels.com/v1/search"
                f"?query={query}&per_page=8&size=large{ori_param}"
            )
            req = urllib.request.Request(
                url,
                headers={
                    'Authorization': api_key,
                    'User-Agent': 'QuizViralBot/2.0'
                }
            )
            with urllib.request.urlopen(req, timeout=8, context=ssl_ctx) as resp:
                data = json.loads(resp.read().decode('utf-8'))
                photos = data.get("photos", [])
                scored = []
                for ph in photos:
                    alt = (ph.get("alt") or "").lower()
                    src = ph.get("src", {})
                    best_url = (
                        src.get("portrait") or
                        src.get("large2x") or
                        src.get("original") or
                        src.get("large")
                    )
                    if not best_url:
                        continue
                    score = sum(2 for tok in q_tokens if tok in alt)
                    if ph.get("height", 0) >= ph.get("width", 1):
                        score += 1
                    scored.append((score, best_url))

                if scored:
                    scored.sort(key=lambda x: x[0], reverse=True)
                    top_score = scored[0][0]
                    top_pool = [u for s, u in scored if s >= max(0, top_score - 1)][:4]
                    return top_pool[seed % len(top_pool)]
        except Exception as e:
            safe_print(f"Pexels key attempt failed for '{query_text}': {e}")
    return None

# ---------------------------------------------------------------------------
# TERTIARY FALLBACK: Wikipedia (Strict filtering of SVG flags & maps)
# ---------------------------------------------------------------------------
def fetch_wikipedia_image(subject):
    """Search Wikipedia for a topic photograph, strictly filtering out flags, maps and SVGs."""
    import ssl
    try:
        context = ssl._create_unverified_context()
        search_url = (
            f"https://en.wikipedia.org/w/api.php?action=query&list=search"
            f"&srsearch={urllib.parse.quote(subject)}&utf8=&format=json&srlimit=3"
        )
        req = urllib.request.Request(
            search_url,
            headers={'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)'}
        )
        with urllib.request.urlopen(req, timeout=8, context=context) as response:
            search_data = json.loads(response.read().decode('utf-8'))
            search_results = search_data.get("query", {}).get("search", [])
            if not search_results:
                return None
            
        bad_patterns = ["flag", "coat_of_arms", "map", "location", "symbol", "icon", ".svg", "diagram", "insignia", "seal_of"]

        for item in search_results[:3]:
            title = item.get("title", "")
            image_url = (
                f"https://en.wikipedia.org/w/api.php?action=query&prop=pageimages"
                f"&format=json&piprop=thumbnail&pithumbsize=1280"
                f"&titles={urllib.parse.quote(title)}&redirects=1"
            )
            req2 = urllib.request.Request(
                image_url,
                headers={'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)'}
            )
            with urllib.request.urlopen(req2, timeout=8, context=context) as response2:
                img_data = json.loads(response2.read().decode('utf-8'))
                pages = img_data.get("query", {}).get("pages", {})
                for page_id, page_data in pages.items():
                    if "thumbnail" in page_data:
                        src = page_data["thumbnail"].get("source", "")
                        if src and not any(bp in src.lower() for bp in bad_patterns):
                            return src
    except Exception as e:
        safe_print(f"Wikipedia image fetch failed for '{subject}': {e}")
    return None

# ---------------------------------------------------------------------------
# MASTER CASCADE: Multi-Candidate Pixabay → Pexels → Wikipedia
# ---------------------------------------------------------------------------
def _download_valid_image(image_url, dest_path):
    """Downloads image_url to dest_path with proper headers and verifies integrity."""
    import ssl
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36',
        'Accept': 'image/jpeg,image/png,image/webp,*/*;q=0.8',
    }
    if 'pixabay.com' in image_url:
        headers['Referer'] = 'https://pixabay.com/'
    elif 'pexels.com' in image_url:
        headers['Referer'] = 'https://www.pexels.com/'

    req = urllib.request.Request(image_url, headers=headers)
    with urllib.request.urlopen(req, timeout=15, context=ssl._create_unverified_context()) as response:
        data = response.read()
        if not data or len(data) < 2048:
            raise ValueError("Downloaded image too small or empty")
        with open(dest_path, "wb") as f:
            f.write(data)

    with Image.open(dest_path) as img_check:
        img_check.verify()
    return True

def fetch_contextual_image(row_or_subject, category="", return_all=False):
    """
    Evaluates prioritized smart queries for the question across:
      1. Pexels (Portrait HD/4K) & Pixabay (Vertical HD/4K)
      2. Pexels (All orientations HD/4K) & Pixabay (All orientations HD/4K)
      3. Wikipedia (Photographic only, no SVG/flags)
    If return_all=True, yields candidate URLs in priority order so download can retry on HTTP 429/403.
    """
    if isinstance(row_or_subject, dict):
        queries = extract_smart_visual_queries(row_or_subject, category)
        seed_val = abs(hash(str(row_or_subject.get('id', '')) + str(row_or_subject.get('question', ''))))
    else:
        queries = [str(row_or_subject).strip()]
        seed_val = abs(hash(str(row_or_subject)))

    safe_print(f"[Image] Searching contextual image candidates: {queries}")
    candidates_urls = []

    # Pass 1: Vertical / Portrait orientation (Pexels CDN rarely 429s, Pixabay checked too)
    for q in queries:
        url = fetch_pexels_image(q, orientation="portrait", seed=seed_val)
        if url:
            safe_print(f"[Image] Pexels (Portrait) candidate for '{q}': {url[:80]}...")
            if not return_all:
                return url
            candidates_urls.append(url)
        url = fetch_pixabay_image(q, orientation="vertical", seed=seed_val)
        if url:
            safe_print(f"[Image] Pixabay (Vertical) candidate for '{q}': {url[:80]}...")
            if not return_all:
                return url
            candidates_urls.append(url)
        if return_all and len(candidates_urls) >= 3:
            return candidates_urls

    # Pass 2: Any orientation fallback
    for q in queries:
        url = fetch_pexels_image(q, orientation="all", seed=seed_val)
        if url and url not in candidates_urls:
            safe_print(f"[Image] Pexels (Any) candidate for '{q}': {url[:80]}...")
            if not return_all:
                return url
            candidates_urls.append(url)
        url = fetch_pixabay_image(q, orientation="all", seed=seed_val)
        if url and url not in candidates_urls:
            safe_print(f"[Image] Pixabay (Any) candidate for '{q}': {url[:80]}...")
            if not return_all:
                return url
            candidates_urls.append(url)
        if return_all and len(candidates_urls) >= 4:
            return candidates_urls

    # Pass 3: Wikipedia photo fallback
    for q in queries:
        url = fetch_wikipedia_image(q)
        if url and url not in candidates_urls:
            safe_print(f"[Image] Wikipedia candidate for '{q}': {url[:80]}...")
            if not return_all:
                return url
            candidates_urls.append(url)
            if len(candidates_urls) >= 5:
                return candidates_urls

    if return_all:
        return candidates_urls
    safe_print(f"[Image] All sources exhausted for candidates {queries}. Falling back to default video.")
    return None

def fetch_and_prepare_contextual_bg(row, category, temp_dir, vid_id):
    """Fetches candidate URLs, downloads with 429/403 fallback, and builds the 1296x2304 Ken Burns image."""
    urls = fetch_contextual_image(row, category, return_all=True) or []
    for image_url in urls:
        parsed_url = urllib.parse.urlparse(image_url)
        ext = os.path.splitext(parsed_url.path)[1]
        if not ext or ext.lower() not in [".png", ".jpg", ".jpeg", ".webp"]:
            ext = ".jpg"
        local_img_path = os.path.join(temp_dir, f"temp_raw_{vid_id}{ext}")
        try:
            _download_valid_image(image_url, local_img_path)
            bg_img_path = create_parallax_background_files(local_img_path, temp_dir, vid_id)
            safe_print(f"[Image] Downloaded & prepared HD background from: {image_url[:80]}...")
            return local_img_path, bg_img_path
        except Exception as dl_err:
            safe_print(f"[Image] Download failed ({dl_err}) for {image_url[:60]}... trying next candidate.")
            try:
                if os.path.exists(local_img_path):
                    os.remove(local_img_path)
            except Exception:
                pass
    return None, None


def create_parallax_background_files(image_path, temp_dir, vid_id):
    img = Image.open(image_path).convert("RGBA")

    # Render an oversized 1296x2304 (1.2x of 1080x1920) HD canvas for silky Ken Burns motion
    bg_w, bg_h = 1296, 2304
    scale = max(bg_w / img.width, bg_h / img.height)
    new_w = int(img.width * scale) + 1
    new_h = int(img.height * scale) + 1
    bg_resized = img.resize((new_w, new_h), Image.Resampling.LANCZOS)

    left = (new_w - bg_w) // 2
    top = (new_h - bg_h) // 2
    bg_cropped = bg_resized.crop((left, top, left + bg_w, top + bg_h))

    # Apply subtle 36% dark overlay so colorful quiz text pops cleanly
    overlay = Image.new("RGBA", bg_cropped.size, (0, 0, 0, 92))
    bg_final = Image.alpha_composite(bg_cropped, overlay).convert("RGB")

    bg_path = os.path.join(temp_dir, f"temp_full_bg_{vid_id}.png")
    bg_final.save(bg_path, "PNG")
    try:
        img.close()
    except Exception:
        pass
    return bg_path

def create_ken_burns_bg_clip(bg_img_path, total_duration):
    """
    Fast, smooth centered Ken Burns zoom + gentle pan directly via PIL crop+BILINEAR
    from an oversized 1296x2304 HD canvas onto a fixed 1080x1920 VideoClip.
    """
    base_img = Image.open(bg_img_path).convert("RGB")
    src_w, src_h = base_img.size
    dur = max(0.1, float(total_duration))

    def make_frame(t):
        prog = min(1.0, max(0.0, t / dur))
        # Smooth ease-in-out zoom (1.0 -> 1.15) + subtle diagonal drift
        ease = 0.5 - 0.5 * np.cos(np.pi * prog)
        zoom = 1.0 + 0.15 * ease
        crop_w = src_w / zoom
        crop_h = src_h / zoom

        pan_x = (ease - 0.5) * 44.0
        pan_y = (0.5 - ease) * 44.0

        cx = (src_w / 2.0) + pan_x
        cy = (src_h / 2.0) + pan_y

        x1 = max(0.0, min(src_w - crop_w, cx - crop_w / 2.0))
        y1 = max(0.0, min(src_h - crop_h, cy - crop_h / 2.0))
        x2 = x1 + crop_w
        y2 = y1 + crop_h

        frame_img = base_img.crop((int(x1), int(y1), int(x2), int(y2))).resize((1080, 1920), Image.Resampling.BILINEAR)
        return np.asarray(frame_img)

    kb_clip = VideoClip(make_frame, duration=total_duration)
    kb_clip._base_pil_img = base_img
    return kb_clip

async def generate_voice(text, filename):
    voice = "en-US-ChristopherNeural"
    communicate = edge_tts.Communicate(text, voice)
    await communicate.save(filename)

async def generate_both_audios(speech_1, audio_path_1, speech_2, audio_path_2):
    await asyncio.gather(
        generate_voice(speech_1, audio_path_1),
        generate_voice(speech_2, audio_path_2)
    )

def fetch_wikipedia_image_sync(subject):
    """Synchronous wrapper around fetch_wikipedia_image for use in ThreadPoolExecutor."""
    try:
        return fetch_wikipedia_image(subject)
    except Exception:
        return None

def hex_to_rgb(hex_str, default_rgb):
    if not hex_str:
        return default_rgb
    hex_str = hex_str.lstrip('#')
    try:
        if len(hex_str) == 6:
            return tuple(int(hex_str[i:i+2], 16) for i in (0, 2, 4))
        return default_rgb
    except Exception:
        return default_rgb

# safe_print was moved to the top of the file

def resolve_local_fallback_bg(category, tried_paths):
    category_path = os.path.join(BG_VIDEO_FOLDER, category)
    
    # Step A: Category direct files
    if os.path.exists(category_path) and os.path.isdir(category_path):
        bg_files = [os.path.join(category_path, f) for f in os.listdir(category_path) if f.lower().endswith((".mp4", ".mov", ".mkv", ".webm"))]
        available = [p for p in bg_files if p not in tried_paths]
        if available:
            return random.choice(available)
            
    # Step B: Recursive search in backgrounds/
    all_fallback_videos = []
    for root_dir, dirs, files in os.walk(BG_VIDEO_FOLDER):
        for file in files:
            if file.lower().endswith((".mp4", ".mov", ".mkv", ".webm")):
                path = os.path.join(root_dir, file)
                if path not in tried_paths:
                    all_fallback_videos.append(path)
    if all_fallback_videos:
        return random.choice(all_fallback_videos)
        
    # Step C: cache directory
    cache_dir = os.path.join(BASE_DIR, "backgrounds_cache")
    if os.path.exists(cache_dir) and os.path.isdir(cache_dir):
        cache_files = [os.path.join(cache_dir, f) for f in os.listdir(cache_dir) if f.lower().endswith((".mp4", ".mov", ".mkv", ".webm"))]
        available = [os.path.join(cache_dir, f) for f in cache_files if os.path.join(cache_dir, f) not in tried_paths]
        if available:
            return random.choice(available)
            
    # Step D: root directory
    root_files = [os.path.join(BASE_DIR, f) for f in os.listdir(BASE_DIR) if f.lower().endswith((".mp4", ".mov", ".mkv", ".webm"))]
    available = [p for p in root_files if p not in tried_paths]
    if available:
        return random.choice(available)
        
    return None

def load_bg_clip_safely(bg_video_path, category, custom_bg_paths=None):
    tried_paths = set()
    
    while True:
        if not bg_video_path or bg_video_path in tried_paths:
            # Pick from custom_bg_paths first (excluding tried ones)
            available_custom = [p for p in (custom_bg_paths or []) if p not in tried_paths]
            if available_custom:
                bg_video_path = random.choice(available_custom)
            else:
                bg_video_path = resolve_local_fallback_bg(category, tried_paths)
                
        if not bg_video_path:
            raise Exception("No valid background video files could be resolved.")
            
        safe_print(f"Attempting to load background video clip: {bg_video_path}")
        tried_paths.add(bg_video_path)
        
        try:
            # Load without target_resolution — lazy resize is much faster than pre-scaling the full decode
            clip = VideoFileClip(bg_video_path, audio=False)
            fps = clip.fps
            if not fps or fps <= 0:
                raise ValueError("Video file has invalid FPS metadata.")
            # Success!
            return clip, bg_video_path
        except Exception as e:
            safe_print(f"Error loading background clip {bg_video_path}: {e}. Deleting bad file and falling back...")
            # Delete corrupted file if it exists
            if os.path.exists(bg_video_path):
                try:
                    os.remove(bg_video_path)
                    safe_print(f"Deleted corrupted background file: {bg_video_path}")
                except Exception as del_err:
                    safe_print(f"Could not delete corrupted file {bg_video_path}: {del_err}")
            bg_video_path = None

def create_video_from_row(row, category, custom_logo_path, output_dir, box_color=None, custom_bg_paths=None):
    vid_id = str(row.get('id', random.randint(1000, 9999)))
    q_text = str(row.get('question', ''))
    opt1_val = str(row.get('option1', '')).strip()
    opt2_val = str(row.get('option2', '')).strip()
    opt3_val = str(row.get('option3', '')).strip()
    opt4_val = str(row.get('option4', '')).strip()
    ans_val = str(row.get('answer', '')).strip()

    correct_idx = None
    correct_label = "A"
    ans_norm = " ".join(ans_val.lower().split())
    opts_norm = [
        " ".join(opt1_val.lower().split()),
        " ".join(opt2_val.lower().split()),
        " ".join(opt3_val.lower().split()),
        " ".join(opt4_val.lower().split()),
    ]
    labels_list = ["A", "B", "C", "D"]
    for i, ov in enumerate(opts_norm, start=1):
        if ans_norm and ans_norm == ov:
            correct_idx = i
            correct_label = labels_list[i - 1]
            break

    if correct_idx is None and ans_norm:
        label_map = {
            "a": 1, "option a": 1, "1": 1, "option 1": 1,
            "b": 2, "option b": 2, "2": 2, "option 2": 2,
            "c": 3, "option c": 3, "3": 3, "option 3": 3,
            "d": 4, "option d": 4, "4": 4, "option 4": 4,
        }
        cleaned_key = ans_norm.rstrip(".)]:")
        if cleaned_key in label_map:
            correct_idx = label_map[cleaned_key]
            correct_label = labels_list[correct_idx - 1]
        else:
            for i, ov in enumerate(opts_norm, start=1):
                if ov and (ans_norm in ov or ov in ans_norm):
                    correct_idx = i
                    correct_label = labels_list[i - 1]
                    break

    # 1) Background pick dynamically
    if custom_bg_paths and len(custom_bg_paths) > 0:
        bg_video_path = random.choice(custom_bg_paths)
    else:
        bg_video_path = None
        category_path = os.path.join(BG_VIDEO_FOLDER, category)
        try:
            # Step A: Try to find video files directly in the specific category directory
            if os.path.exists(category_path) and os.path.isdir(category_path):
                bg_files = [f for f in os.listdir(category_path) if f.lower().endswith((".mp4", ".mov", ".mkv", ".webm"))]
                if bg_files:
                    bg_video_path = os.path.join(category_path, random.choice(bg_files))
            
            # Step B: If not found in the category directory, search recursively in BG_VIDEO_FOLDER
            if not bg_video_path:
                safe_print(f"Fallback: No videos directly in category '{category}' folder ({category_path}). Searching recursively in {BG_VIDEO_FOLDER}...")
                all_fallback_videos = []
                for root_dir, dirs, files in os.walk(BG_VIDEO_FOLDER):
                    for file in files:
                        if file.lower().endswith((".mp4", ".mov", ".mkv", ".webm")):
                            all_fallback_videos.append(os.path.join(root_dir, file))
                
                if all_fallback_videos:
                    bg_video_path = random.choice(all_fallback_videos)
                    safe_print(f"Fallback selected recursive video: {bg_video_path}")
            
            # Step C: If still not found, check in backgrounds_cache
            if not bg_video_path:
                cache_dir = os.path.join(BASE_DIR, "backgrounds_cache")
                safe_print(f"Fallback: Searching in cache directory {cache_dir}...")
                if os.path.exists(cache_dir) and os.path.isdir(cache_dir):
                    cache_files = [f for f in os.listdir(cache_dir) if f.lower().endswith((".mp4", ".mov", ".mkv", ".webm"))]
                    if cache_files:
                        bg_video_path = os.path.join(cache_dir, random.choice(cache_files))
                        safe_print(f"Fallback selected cache video: {bg_video_path}")
            
            # Step D: If still not found, look in BASE_DIR root for any mp4 files
            if not bg_video_path:
                safe_print(f"Fallback: Searching in root directory {BASE_DIR}...")
                root_files = [f for f in os.listdir(BASE_DIR) if f.lower().endswith((".mp4", ".mov", ".mkv", ".webm"))]
                if root_files:
                    bg_video_path = os.path.join(BASE_DIR, random.choice(root_files))
                    safe_print(f"Fallback selected root video: {bg_video_path}")
            
            if not bg_video_path:
                raise Exception(f"No background files found anywhere. Checked {category_path}, recursive {BG_VIDEO_FOLDER}, cache, and root.")
        except Exception as e:
            raise Exception(f"Error finding background: {e}")

    # 2) Audio generation + optional Wikipedia prefetch — run BOTH in parallel
    audio_path_1 = os.path.join(TEMP_FOLDER, f"temp_q_{vid_id}.mp3")
    speech_1 = f"Question... {q_text} ... Is it ... {opt1_val} ... {opt2_val} ... {opt3_val} ... or {opt4_val}"

    audio_path_2 = os.path.join(TEMP_FOLDER, f"temp_a_{vid_id}.mp3")
    speech_2 = f"The correct answer is ... {ans_val}"

    # Prefetch Wikipedia image URL concurrently while TTS audio is generating
    prefetched_image_url = None
    from concurrent.futures import ThreadPoolExecutor, as_completed

    def _run_tts():
        try:
            try:
                async_loop = asyncio.get_event_loop()
            except RuntimeError:
                async_loop = asyncio.new_event_loop()
                asyncio.set_event_loop(async_loop)
            if async_loop.is_running():
                with ThreadPoolExecutor(max_workers=1) as ex:
                    fut = ex.submit(lambda: asyncio.run(generate_both_audios(speech_1, audio_path_1, speech_2, audio_path_2)))
                    fut.result()
            else:
                async_loop.run_until_complete(generate_both_audios(speech_1, audio_path_1, speech_2, audio_path_2))
            return True
        except Exception as e:
            safe_print(f"edge-tts failed: {e}. Falling back to gTTS...")
            try:
                from gtts import gTTS
                gTTS(text=speech_1, lang='en', tld='us').save(audio_path_1)
                gTTS(text=speech_2, lang='en', tld='us').save(audio_path_2)
                return True
            except Exception as e2:
                raise Exception(f"Both edge-tts and gTTS failed. gTTS Error: {e2}")

    is_image_category = "image" in category.lower()
    prefetched_bg_paths = (None, None)
    with ThreadPoolExecutor(max_workers=2) as pool:
        tts_future = pool.submit(_run_tts)
        wiki_future = None
        if is_image_category:
            safe_print(f"[Image] Prefetching & preparing HD contextual image in parallel for: '{str(row.get('question', ''))[:60]}...'")
            wiki_future = pool.submit(fetch_and_prepare_contextual_bg, row, category, TEMP_FOLDER, vid_id)

        # Wait for TTS (mandatory)
        tts_future.result()

        # Collect image result if it was fetched
        if wiki_future is not None:
            try:
                prefetched_bg_paths = wiki_future.result(timeout=30)
            except Exception as wi_err:
                safe_print(f"[Image] Prefetch failed: {wi_err}")

    # Quick existence check — no artificial sleep needed
    if not (os.path.exists(audio_path_1) and os.path.exists(audio_path_2)):
        raise Exception("Audio files were not created on disk")

    voice_clip_1 = AudioFileClip(audio_path_1).volumex(1.4)
    voice_clip_2 = AudioFileClip(audio_path_2).volumex(1.4)

    reveal_time = voice_clip_1.duration
    total_duration = reveal_time + voice_clip_2.duration + 2.0

    # Pick random sounds dynamically
    sounds_folder = os.path.join(ASSETS_FOLDER, "sounds")
    tick_path = os.path.join(sounds_folder, "clock-ticking-down-376897.mp3")
    hurray_path = os.path.join(sounds_folder, "mixkit-fairy-arcade-sparkle-866.wav")

    tick_sfx = AudioFileClip(tick_path).fx(loop, duration=reveal_time).volumex(0.3)
    hurray_sfx = AudioFileClip(hurray_path).volumex(0.5).set_start(reveal_time)

    final_audio_list = [
        voice_clip_1.set_start(0),
        voice_clip_2.set_start(reveal_time),
        tick_sfx.set_start(0),
        hurray_sfx
    ]

    music_folder = os.path.join(ASSETS_FOLDER, "music")
    music_files = [f for f in os.listdir(music_folder) if f.lower().endswith('.mp3')]
    bg_music = None
    if music_files:
        random_music = os.path.join(music_folder, random.choice(music_files))
        bg_music = AudioFileClip(random_music).fx(loop, duration=total_duration).volumex(0.15).audio_fadeout(1.0)
        final_audio_list.append(bg_music)

    final_audio = CompositeAudioClip(final_audio_list).set_duration(total_duration)

    # 3) Video base
    is_image_bg = False
    temp_image_clips = []
    temp_image_paths = []
    
    if is_image_category:
        try:
            local_img_path, bg_img_path = prefetched_bg_paths
            if bg_img_path and os.path.exists(bg_img_path):
                if local_img_path:
                    temp_image_paths.append(local_img_path)
                temp_image_paths.append(bg_img_path)

                bg_layer = create_ken_burns_bg_clip(bg_img_path, total_duration)
                clip = bg_layer.set_audio(final_audio)
                temp_image_clips.append(bg_layer)
                is_image_bg = True
                safe_print("[Image] Successfully built animated Ken Burns contextual image background.")
            else:
                safe_print("[Image] Online image could not be prepared. Falling back to default video background.")
        except Exception as e:
            safe_print(f"[Image] Failed to create image background: {e}. Falling back to default video background.")

    if not is_image_bg:
        clip, resolved_path = load_bg_clip_safely(bg_video_path, category, custom_bg_paths)
        clip = clip.fx(loop, duration=total_duration)
        # Skip expensive CPU resize/crop operations if the video is already 1080x1920
        if clip.w != 1080 or clip.h != 1920:
            target_ratio = 1080 / 1920
            clip_ratio = clip.w / clip.h
            if clip_ratio > target_ratio:
                # Video is wider than target (landscape or less vertical)
                clip = clip.resize(height=1920)
                x1 = (clip.w - 1080) / 2
                clip = clip.crop(x1=x1, y1=0, width=1080, height=1920)
            else:
                # Video is narrower than target (more vertical)
                clip = clip.resize(width=1080)
                y1 = (clip.h - 1920) / 2
                clip = clip.crop(x1=0, y1=y1, width=1080, height=1920)
        clip = clip.set_audio(final_audio)

    # 4) Text setup — Dynamic collision-free layout for short AND long questions/options
    font_to_use = FONT_PATH if os.path.exists(FONT_PATH) else 'Arial'

    # Simple plain theme color (Vibrant stylish red "#E74C3C" by default, or user custom color)
    theme_color = box_color if box_color else "#E74C3C"
    theme_rgb = hex_to_rgb(theme_color, (231, 76, 60))

    # Dynamic Question Card: shrink font size gracefully if question is long so it never crowds options
    q_len = len(q_text)
    if q_len > 120:
        q_fontsize = 50
    elif q_len > 85:
        q_fontsize = 56
    elif q_len > 55:
        q_fontsize = 62
    else:
        q_fontsize = 68

    txt_q = None
    while q_fontsize >= 42:
        candidate_q = create_rounded_text(
            q_text, fontsize=q_fontsize, txt_color='white', bg_color=(15, 15, 15, 210), font_path=font_to_use,
            size=(860, None), align='center', padding=28, radius=35, border_color=theme_rgb + (255,), border_width=6
        )
        if candidate_q.h <= 420 or q_fontsize <= 42:
            txt_q = candidate_q
            break
        try:
            candidate_q.close()
        except Exception:
            pass
        q_fontsize -= 4

    q_y = 180 if txt_q.h > 340 else 210
    txt_q = txt_q.set_position(('center', q_y)).set_duration(total_duration).crossfadein(0.5)
    q_bottom = q_y + txt_q.h

    # Dynamic Option Cards (A, B, C, D): measure actual rendered heights and stack with guaranteed gap!
    opt_labels = ["A", "B", "C", "D"]
    opt_vals = [opt1_val, opt2_val, opt3_val, opt4_val]
    opt_colors = ["#FFD000", "#00E5FF", "#FF2A6D", "#00E676"] # Alternating colorful options: Yellow, Blue, Red, Green

    opts_start_y = max(560, q_bottom + 42)
    max_opts_bottom = 1480
    avail_opts_h = max(480, max_opts_bottom - opts_start_y)
    opt_gap = 26

    # Pick largest uniform font size (50 down to 28) where all 4 cards + gaps fit cleanly
    chosen_opt_fontsize = 28
    measured_normal_cards = None
    for try_fs in [50, 46, 42, 38, 34, 30, 28]:
        test_cards = []
        for idx, (label, val) in enumerate(zip(opt_labels, opt_vals), start=1):
            opt_text = f" {label})  {val}"
            c = create_rounded_text(
                opt_text, fontsize=try_fs, txt_color=opt_colors[idx - 1], bg_color=(15, 15, 15, 195),
                font_path=font_to_use, size=(860, None), align='West', padding=24, radius=-1,
                border_color=theme_rgb + (255,), border_width=4
            )
            test_cards.append(c)

        needed_h = sum(c.h for c in test_cards) + opt_gap * 3
        if needed_h <= avail_opts_h or try_fs == 28:
            chosen_opt_fontsize = try_fs
            measured_normal_cards = test_cards
            # Tighten gap slightly only if even at 28px the 4 options are super long
            if needed_h > avail_opts_h:
                opt_gap = 16
            break
        else:
            for c in test_cards:
                try:
                    c.close()
                except Exception:
                    pass

    option_clips = []
    curr_y = opts_start_y
    for idx, (label, val) in enumerate(zip(opt_labels, opt_vals), start=1):
        opt_text = f" {label})  {val}"
        opt_color = opt_colors[idx - 1]
        normal_before = measured_normal_cards[idx - 1].set_position(('center', curr_y)).set_start(0.5).set_duration(reveal_time - 0.5).crossfadein(0.3)

        if idx == correct_idx:
            after_card = create_rounded_text(
                opt_text, fontsize=chosen_opt_fontsize, txt_color='white', bg_color=(46, 204, 113, 255), font_path=font_to_use,
                size=(860, None), align='West', padding=24, radius=-1, border_color=(255, 255, 255, 255), border_width=5
            ).set_position(('center', curr_y)).set_start(reveal_time).set_duration(total_duration - reveal_time).crossfadein(0.2)
        else:
            after_card = create_rounded_text(
                opt_text, fontsize=chosen_opt_fontsize, txt_color='#808080', bg_color=(15, 15, 15, 85), font_path=font_to_use,
                size=(860, None), align='West', padding=24, radius=-1, border_color=(255, 255, 255, 80), border_width=4
            ).set_position(('center', curr_y)).set_start(reveal_time).set_duration(total_duration - reveal_time).crossfadein(0.2)

        option_clips.extend([normal_before, after_card])
        curr_y += normal_before.h + opt_gap

    # Beautiful Green Bottom Answer Banner placed dynamically below Option D with zero overlap
    txt_ans_raw = create_rounded_text(
        f"Correct Answer: {correct_label} 🎉", fontsize=68, txt_color='white', bg_color=(39, 174, 96, 255), font_path=font_to_use,
        size=(840, None), align='center', padding=24, radius=30, border_color=(255, 255, 255, 255), border_width=6
    )
    ans_y = min(1750 - txt_ans_raw.h, max(1360, curr_y + 24))
    txt_ans = txt_ans_raw.set_position(('center', ans_y)).set_start(reveal_time).set_duration(total_duration - reveal_time).crossfadein(0.3)

    # 5) Custom Logo Check
    logo_clip_final = None
    if custom_logo_path and os.path.exists(custom_logo_path):
        try:
            logo_size = 140
            logo_clip = ImageClip(custom_logo_path).resize((logo_size, logo_size))

            Y, X = np.ogrid[:logo_size, :logo_size]
            center = (logo_size / 2, logo_size / 2)
            dist_from_center = np.sqrt((X - center[0]) ** 2 + (Y - center[1]) ** 2)
            radius = logo_size / 2

            circular_mask_np = (dist_from_center <= radius) * 1.0
            mask_clip = ImageClip(circular_mask_np, ismask=True)

            logo_clip_final = logo_clip.set_mask(mask_clip).set_position((840, 40)).set_duration(total_duration).fadein(1.0)
        except Exception as e:
            print(f"Logo Processing Warning: {e}")

    final_elements = [clip, txt_q] + option_clips + [txt_ans]
    if logo_clip_final:
        final_elements.append(logo_clip_final)

    final = CompositeVideoClip(final_elements, size=(1080, 1920))
    output_path = os.path.join(output_dir, f"quiz_{vid_id}.mp4")

    # Use a specific temp_audiofile in the temp folder to avoid Windows permission/lock issues
    temp_audio_file_path = os.path.join(TEMP_FOLDER, f"temp_audio_merge_{vid_id}.m4a")

    final.write_videofile(
        output_path,
        fps=24,
        codec="libx264",
        audio_codec="aac",
        temp_audiofile=temp_audio_file_path,
        remove_temp=True,
        preset="ultrafast",
        threads=4,      # ← increased from 2 to 4 for faster encoding
        verbose=False,
        logger=None
    )

    # Memory Cleanup: Close all subclips and composite clips
    try:
        final.close()
    except Exception:
        pass

    try:
        clip.close()
        if hasattr(clip, "mask") and clip.mask:
            try:
                clip.mask.close()
            except Exception:
                pass
    except Exception:
        pass

    try:
        txt_q.close()
        if hasattr(txt_q, "txt_clip") and txt_q.txt_clip:
            try:
                txt_q.txt_clip.close()
            except Exception:
                pass
        if hasattr(txt_q, "shadow_clip") and txt_q.shadow_clip:
            try:
                txt_q.shadow_clip.close()
            except Exception:
                pass
        if hasattr(txt_q, "bg_clip") and txt_q.bg_clip:
            try:
                txt_q.bg_clip.close()
            except Exception:
                pass
    except Exception:
        pass

    try:
        for o_clip in option_clips:
            try:
                o_clip.close()
                if hasattr(o_clip, "txt_clip") and o_clip.txt_clip:
                    try:
                        o_clip.txt_clip.close()
                    except Exception:
                        pass
                if hasattr(o_clip, "shadow_clip") and o_clip.shadow_clip:
                    try:
                        o_clip.shadow_clip.close()
                    except Exception:
                        pass
                if hasattr(o_clip, "bg_clip") and o_clip.bg_clip:
                    try:
                        o_clip.bg_clip.close()
                    except Exception:
                        pass
            except Exception:
                pass
    except Exception:
        pass

    try:
        txt_ans.close()
        if hasattr(txt_ans, "txt_clip") and txt_ans.txt_clip:
            try:
                txt_ans.txt_clip.close()
            except Exception:
                pass
        if hasattr(txt_ans, "shadow_clip") and txt_ans.shadow_clip:
            try:
                txt_ans.shadow_clip.close()
            except Exception:
                pass
        if hasattr(txt_ans, "bg_clip") and txt_ans.bg_clip:
            try:
                txt_ans.bg_clip.close()
            except Exception:
                pass
    except Exception:
        pass

    try:
        voice_clip_1.close()
    except Exception:
        pass

    try:
        voice_clip_2.close()
    except Exception:
        pass

    try:
        tick_sfx.close()
    except Exception:
        pass

    try:
        hurray_sfx.close()
    except Exception:
        pass

    if bg_music:
        try:
            bg_music.close()
        except Exception:
            pass

    try:
        final_audio.close()
    except Exception:
        pass

    if logo_clip_final:
        try:
            logo_clip_final.close()
            if hasattr(logo_clip_final, "mask") and logo_clip_final.mask:
                try:
                    logo_clip_final.mask.close()
                except Exception:
                    pass
        except Exception:
            pass

    try:
        if os.path.exists(audio_path_1): os.remove(audio_path_1)
        if os.path.exists(audio_path_2): os.remove(audio_path_2)
        if os.path.exists(temp_audio_file_path):
            try:
                os.remove(temp_audio_file_path)
            except Exception:
                pass
    except Exception:
        pass

    if is_image_bg:
        for c in temp_image_clips:
            try:
                if hasattr(c, "_base_pil_img") and c._base_pil_img:
                    try:
                        c._base_pil_img.close()
                    except Exception:
                        pass
                c.close()
                if hasattr(c, "txt_clip") and c.txt_clip:
                    try:
                        c.txt_clip.close()
                    except Exception:
                        pass
                if hasattr(c, "bg_clip") and c.bg_clip:
                    try:
                        c.bg_clip.close()
                    except Exception:
                        pass
            except Exception:
                pass
        for p in temp_image_paths:
            try:
                if os.path.exists(p):
                    os.remove(p)
            except Exception:
                pass

    import gc
    gc.collect()

    return output_path
