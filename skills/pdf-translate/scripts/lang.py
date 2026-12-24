"""Per-language typesetting settings shared by the PDF and EPUB skills (keep both copies identical).
Language codes are BCP 47 (ko, ja, zh-Hans, zh-Hant, en, es, fr, de, ru, ar, he, hi, th …)."""
import re, subprocess, sys

CJK = {"ko": "KR", "ja": "JP", "zh-Hans": "SC", "zh-CN": "SC", "zh": "SC", "zh-Hant": "TC", "zh-TW": "TC", "zh-HK": "HK"}
RTL = {"ar", "he", "fa", "ur", "ps", "yi", "dv", "ckb", "sd", "ug"}
SCRIPT_FONTS = {   # 글리프가 있는 Noto 글꼴 이름 (설치되어 있으면 먼저 쓴다)
    "ar": ("Noto Naskh Arabic", "Noto Sans Arabic"), "fa": ("Noto Naskh Arabic", "Noto Sans Arabic"), "ur": ("Noto Nastaliq Urdu", "Noto Sans Arabic"),
    "he": ("Noto Serif Hebrew", "Noto Sans Hebrew"), "hi": ("Noto Serif Devanagari", "Noto Sans Devanagari"), "mr": ("Noto Serif Devanagari", "Noto Sans Devanagari"),
    "bn": ("Noto Serif Bengali", "Noto Sans Bengali"), "th": ("Noto Serif Thai", "Noto Sans Thai"), "ta": ("Noto Serif Tamil", "Noto Sans Tamil"),
    "el": ("Noto Serif", "Noto Sans"), "ru": ("Noto Serif", "Noto Sans"), "uk": ("Noto Serif", "Noto Sans"), "vi": ("Noto Serif", "Noto Sans")}
NAMES = {"ko": "한국어", "ja": "日本語", "zh-Hans": "简体中文", "zh-Hant": "繁體中文", "en": "English", "es": "Español", "fr": "Français",
         "de": "Deutsch", "it": "Italiano", "pt": "Português", "ru": "Русский", "ar": "العربية", "he": "עברית", "hi": "हिन्दी", "th": "ไทย", "vi": "Tiếng Việt"}

def base(lang): return lang.split("-")[0].lower()

def profile(lang):
    """글꼴, 원문 대비 글자 크기 비율, 줄 간격 범위, 줄바꿈 규칙, 쓰기 방향"""
    if not lang: sys.exit("번역할 언어가 정해지지 않았습니다. --lang(PDF는 layout.json의 \"lang\"도 가능)에 언어 코드(예: ko, ja, en, es)를 적으세요.")
    b = base(lang); key = lang if lang in CJK else b if b in CJK else None
    if key:
        r = CJK[key]
        return {"lang": lang, "serif": [f"Noto Serif CJK {r}"], "sans": [f"Noto Sans CJK {r}"], "scale": .92,
                "lh": (1.66, 1.46), "break": "keep-all" if b == "ko" else "normal", "dir": "ltr", "script": "cjk"}
    s = SCRIPT_FONTS.get(b, ("Noto Serif", "Noto Sans"))
    rtl = b in RTL
    return {"lang": lang, "serif": [s[0], "DejaVu Serif", "Liberation Serif"], "sans": [s[1], "DejaVu Sans", "Liberation Sans"],
            "scale": 1.0, "lh": (1.7, 1.5) if rtl or b in ("th", "hi", "mr", "bn", "ta") else (1.42, 1.26),
            "break": "normal", "dir": "rtl" if rtl else "ltr", "script": "other"}

def css_stack(fams, generic): return ",".join(f'"{f}"' for f in fams) + "," + generic

def font_check(lang):
    """그 언어 글자를 그릴 글꼴이 설치되어 있는지. 없으면 경고 문장을 돌려준다."""
    b = base(lang); code = {"zh": "zh-cn" if CJK.get(lang, "SC") == "SC" else "zh-tw"}.get(b, b)
    out = subprocess.run(["fc-list", f":lang={code}", "family"], capture_output=True, text=True).stdout.strip()
    if not out:
        return (f"'{lang}' 글자를 그릴 글꼴이 이 컴퓨터에 없습니다. 사용자에게 동의를 받아 Noto 글꼴(https://github.com/notofonts)을 ~/.fonts에 넣고 "
                f"fc-cache -f를 실행하세요. 그대로 두면 글자가 네모로 나옵니다.")
    return None

def script_of(text):
    """글에서 가장 많이 쓰인 문자 체계 (LATIN, HANGUL, CJK, HIRAGANA, ARABIC, CYRILLIC …)"""
    import unicodedata
    from collections import Counter
    c = Counter()
    for ch in text:
        if ch.isalpha():
            n = unicodedata.name(ch, "")
            w = n.split(" ")[0]
            c["CJK" if w in ("CJK", "HIRAGANA", "KATAKANA") else w] += 1
    return c.most_common(1)[0][0] if c else None

def leftover(text, src_script, min_words=6):
    """번역문에 원문 문자 체계로 된 긴 덩어리가 남았는지. 원문과 번역 언어가 같은 문자 체계면 None."""
    import unicodedata
    if not src_script: return None
    def sc(ch):
        if not ch.isalpha(): return None
        w = unicodedata.name(ch, "").split(" ")[0]; return "CJK" if w in ("CJK", "HIRAGANA", "KATAKANA") else w
    if src_script == "CJK" or src_script == "HANGUL":
        m = re.search(r"[^\x00-\x7f]{15,}", text)
        return m[0] if m and all(sc(ch) in (src_script, None) for ch in m[0]) else None
    for m in re.finditer(r"[^\W\d_]+(?:[ '’-]+[^\W\d_]+)*", text):   # 쉼표·마침표·숫자에서 끊긴 덩어리
        run = []
        for w in re.findall(r"[^\W\d_]+", m[0]):
            run = run + [w] if all(sc(ch) == src_script for ch in w) else []
            if len(run) >= min_words: return " ".join(run)
    return None
