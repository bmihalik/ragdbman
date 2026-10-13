# SPDX-FileCopyrightText: 2026 Bela Istvan MIHALIK
# SPDX-License-Identifier: Apache-2.0

"""Utility functions for ragdbman."""

import re
from dateutil.parser import parse
from datetime import datetime
from typing import Optional


def safe_parse_date(date_str: str) -> Optional[datetime]:
    """Robust date parser that handles various date formats.
    
    Args:
        date_str: A date string in common formats.
    
    Returns:
        A datetime object or None if the date cannot be parsed.
    """
    try:
        return datetime.fromisoformat(parse(date_str, dayfirst=not (date_str[0].isdigit() if date_str else False)).strftime("%Y-%m-%dT00:00:00Z"))
    except (ValueError, TypeError):
        try:
            return datetime.strptime(date_str, "%Y-%m-%d")
        except ValueError:
            try:
                return datetime.strptime(date_str, "%m/%d/%Y")
            except ValueError:
                return None

# Additional currencies without symbols (code-only matching)
# Uses raw strings for regex special characters and actual Unicode symbols
CURRENCIES = {
    # US Dollar variants - use actual $ symbol
    "$": "USD",
    "U.S.$": "USD",
    "US$": "USD",
    "US Dllr": "USD",
    "U.S. Dollar": "USD",
    "Dollars": "USD",

    # Canadian Dollar - use text labels for disambiguation
    "CA\\$": "CAD",
    "Can\\$": "CAD",
    "Canadian Dollar": "CAD",

    # Eurozone - actual Unicode character
    "€": "EUR",
    "EUR €": "EUR",
    "Euros": "EUR",

    # British Pound
    "£": "GBP",
    "UK\\£": "GBP",
    "Great Britain \\£": "GBP",

    # Japanese Yen
    "¥": "JPY",
    r"\u00a5": "JPY",
    "Japanese Yen": "JPY",

    # Australian Dollar (uses A$ label for disambiguation)
    r"A\\$": "AUD",  # Must use raw string to avoid invalid escape warning

    # Norwegian, Danish, Swedish Krona
    "NOK kr": "NOK",
    "SEK kr": "SEK",
    "kr": "DKK",

    # Swiss Franc
    "CHF CHF": "CHF",

    # Additional major currencies with symbols
    r"\u20bd": "RUB",  # Russian Ruble (₽)
    r"\u20ac": "EUR",  # Euro (alternate)
    r"\u00a3": "GBP",  # Pound alternate

    # Indian Rupee
    r"\u20b9": "INR",

    # Chinese Yuan
    r"\u20b0": "CNY",  # CN¥
}

# Additional currencies without symbols (code-only matching)
ADDITIONAL_CURRENCIES = {
    "EUR": "EUR",
    "USD": "USD",
    "GBP": "GBP",
    "JPY": "JPY",
    "CHF": "CHF",
    "CAD": "CAD",
    "AUD": "AUD",
    "NZD": "NZD",
    "SEK": "SEK",
    "NOK": "NOK",
    "DKK": "DKK",
    "PLN": "PLN",
    "CZK": "CZK",
    "HUF": "HUF",
    "RON": "RON",
    "BGN": "BGN",
    "HRK": "HRK",
    "RSD": "RSD",
    "ISK": "ISK",
    "TRY": "TRY",
    "AED": "AED",
    "SAR": "SAR",
    "EGP": "EGP",
    "ILS": "ILS",
    "KRW": "KRW",
    "IDR": "IDR",
    "THB": "THB",
    "MYR": "MYR",
    "SGD": "SGD",
    "PHP": "PHP",
    "VND": "VND",
    "ZAR": "ZAR",
}

# Merge additional currencies into main dictionary
CURRENCIES.update(ADDITIONAL_CURRENCIES)


# Reverse mapping for common symbols (used in metadata.py)
COMMON_SYMBOLS = {
    r"\$": ["USD", "CAD", "MXN", "BRL", "AUD", "NZD"],
    "€": ["EUR"],
    "£": ["GBP", "SHP", "GGP", "IMR", "JEP"],
    "¥": ["JPY", "CNY", "HKD", "SGD", "KRW", "TWD"],
    r"\u20b9": ["INR"],  # Indian Rupee
}

# =============================================================================
# DATE FORMATS PATTERN DEFINITIONS FOR VALIDATION AND EXTRACTION
# =============================================================================

DATE_FORMATS = [
    "%Y-%m-%d",           # 2026-10-13 (ISO format)
    "%m/%d/%Y",           # 10/13/2026 (US format)
    "%d/%m/%Y",           # 13/10/2026 (European format)
    "%Y/%m/%d",           # 2026/10/13 (Slash separator)
    "%B %d, %Y",          # October 13, 2026 (Full month name)
    "%b %d, %Y",          # Oct 13, 2026 (Abbreviated month)
    "%d %B %Y",           # 13 October 2026 (Month in word order)
    "%A, %B %d, %Y",      # Saturday, October 13, 2026
]


def validate_date_format(date_str: str) -> Optional[str]:
    """Validate and normalize a date string against known formats.
    
    Args:
        date_str: A string that might contain a date.
    
    Returns:
        The normalized ISO format (YYYY-MM-DDTHH:MM:SSZ) if valid,
        otherwise None.
    """
    try:
        # First attempt with the robust parser
        from dateutil.parser import parse as du_parse
        dt = du_parse(date_str, dayfirst=False)
        return dt.strftime("%Y-%m-%dT%H:%M:%SZ")
    except (ValueError, TypeError):
        try:
            # Try each format pattern explicitly for better validation
            from datetime import datetime as dt_type
            for fmt in DATE_FORMATS:
                try:
                    # Clean the string for parsing
                    clean_date = date_str.replace(',', '').strip()
                    dt = dt_type.strptime(clean_date, fmt)
                    return dt.strftime("%Y-%m-%dT%H:%M:%SZ")
                except ValueError:
                    continue
        except (ValueError, TypeError):
            pass
    return None


def extract_standalone_dates(text: str) -> list[dict]:
    """Extract standalone dates from text with format validation.
    
    Args:
        text: Input text to search for date patterns.
    
    Returns:
        List of dictionaries containing extracted date information
        with validation confidence scores.
    """
    import re as regex_module
    results = []
    
    # Pattern 1: ISO format YYYY-MM-DD
    pattern_iso = r'\b(\d{4}-\d{2}-\d{2})\b'
    for m in regex_module.finditer(pattern_iso, text):
        validated_date = validate_date_format(m.group(1))
        if validated_date:
            results.append({
                'raw': m.group(1),
                'normalized': validated_date,
                'confidence': 0.95,
                'matched_at': m.start(),
                'matched_to': m.end()
            })
    
    # Pattern 2: US/UK date formats
    pattern_us = r'\b(\d{1,2}/\d{1,2}/\d{4})\b'
    for m in regex_module.finditer(pattern_us, text):
        validated_date = validate_date_format(m.group(1))
        if validated_date:
            results.append({
                'raw': m.group(1),
                'normalized': validated_date,
                'confidence': 0.85,
                'matched_at': m.start(),
                'matched_to': m.end()
            })
    
    # Pattern 3: Month name formats
    pattern_month = r'\b([A-Z][a-z]+(?:\s+[A-Z][a-z]+)?,?\s+\d{1,2},?\s+\d{4})\b'
    for m in regex_module.finditer(pattern_month, text):
        validated_date = validate_date_format(m.group(1))
        if validated_date:
            results.append({
                'raw': m.group(1),
                'normalized': validated_date,
                'confidence': 0.90,
                'matched_at': m.start(),
                'matched_to': m.end()
            })
    
    return results


# =============================================================================
# BRAND NAME RECOGNITION PATTERNS (using stopwords infrastructure)
# =============================================================================

# Known major brand categories with common keywords for recognition
BRAND_CATEGORIES = {
    'tech': ['apple', 'samsung', 'google', 'microsoft', 'intel', 'amd', 'nvidia', 'hp', 'dell',
             'lenovo', 'acer', 'asus', 'toshiba', 'panasonic', 'sony', 'lg', 'xiaomi',
             'huawei', 'oneplus', 'oppo', 'realme', 'zte'],
    'clothing': ['nike', 'adidas', 'puma', 'under armour', 'reebok', 'new balance',
                 'fila', 'champion', 'columbia', 'north face', 'patagonia', 'levis',
                 'gap', 'h&m', 'zara', 'uniqlo', 'gucci', 'prada'],
    'automotive': ['toyota', 'honda', 'ford', 'gm', 'chevrolet', 'fiat', 'ferrari',
                   'bmw', 'mercedes', 'audi', 'volkswagen', 'mazda', 'hyundai',
                   'kia', 'nissan', 'lexus', 'infiniti'],
    'food_beverage': ['coca cola', 'pepsi', 'nestle', 'kelloggs', 'general mills'],
    'beauty_care': ['l\'oreal', 'eucerin', "estée lauder", 'clinique', 'neutrogena',
                    'avon', 'the body shop'],
}

BRAND_PATTERNS = [
    # Pattern for brand mentions with emphasis markers
    r'(?:\bregistered.?brand.?name|\brt["\']?|®)',
    # Pattern for "Brand X model Y" or "Product by Brand"
    r'\bby\s+([A-Z][a-z]+(?:\s+[A-Z][a-z]+)*)\b',
]


def identify_brand(text: str, language: Optional[str] = None) -> list[dict]:
    """Identify brand names in text using pattern matching.
    
    Args:
        text: Input text to search for brands.
        language: Language context (optional, currently not used).
    
    Returns:
        List of identified brands with category and confidence scores.
    """
    import re as regex_module
    results = []
    lower_text = text.lower()
    
    # Check for known brand keywords in each category
    for category, brands in BRAND_CATEGORIES.items():
        for brand in brands:
            try:
                if regex_module.search(rf'\b{brand}\b', lower_text):
                    results.append({
                        'brand': brand,
                        'category': category,
                        'confidence': 0.75,
                        'matched_at': lower_text.find(brand)
                    })
            except re.error:
                continue
    
    return results


# =============================================================================
# MATERIAL/COMPOSITION FIELD PATTERNS
# =============================================================================

# Material and composition keywords by category
MATERIAL_CATEGORIES = {
    'fabric_textile': [
        'cotton', 'polyester', 'rayon', 'spandex', 'elastane', 'nylon',
        'acrylic', 'wool', 'angora', 'cashmere', 'silk', 'linen',
        'hemp', 'bamboo', 'viscose'
    ],
    'leather_types': [
        'genuine leather', 'full grain leather', 'top grain leather',
        'vegan leather', 'faux leather', 'suede', 'nubuck'
    ],
    'metals': [
        'stainless steel', 'aluminum', 'brass', 'copper', 'bronze',
        'zinc', 'chrome', 'titanium', 'steel', 'iron', 'gold', 'silver',
        'platinum', 'palladium'
    ],
    'ceramics_glass': [
        'ceramic', 'porcelain', 'glass', 'tempered glass', 'opalite',
        'polycarbonate', 'acrylic', 'plexiglass'
    ],
    'plastics_resins': [
        'abs', 'acetal', 'nylon 6/6', 'pvc', 'polypropylene', 'pc',
        'polycarbonate', 'hda', 'epoxy', 'resin', 'thermoplastic'
    ],
    'composites': ['carbon fiber', 'glass fiber', 'kevlar'],
    'natural_stones': [
        'granite', 'marble', 'quartz', 'slate', 'limestone', 'soapstone',
        'travertine', 'sandstone'
    ],
    'paper_cardstock': ['cardstock', 'recycled paper', 'kraft'],
}

MATERIAL_PATTERNS = [
    # Pattern: "Material: cotton" or "made from 80% polyester"
    (r'\b(?:material|composition|fabric|made.?of)\s*[:=]\s*(?:(\d+)%\s*)?([A-Za-z\\.]+)', 'material'),
    # Pattern: percentage-based composition
    (r'(\d+)\s*%\s+(cotton|polyester|leather|steel|wood)\b', 'percentage_material'),
]


def identify_material(text: str) -> list[dict]:
    """Identify materials and composition from text.
    
    Args:
        text: Input text containing material information.
    
    Returns:
        List of identified materials with category and percentage info.
    """
    import re as regex_module
    results = []
    lower_text = text.lower()
    
    # Check for all materials across categories
    for category, materials in MATERIAL_CATEGORIES.items():
        for material in materials:
            try:
                if regex_module.search(rf'\b{material}\b', lower_text):
                    results.append({
                        'material': material,
                        'category': category,
                        'confidence': 0.70
                    })
            except re.error:
                continue
    
    # Apply pattern matching for more specific extraction
    for pattern, field_type in MATERIAL_PATTERNS:
        try:
            for m in regex_module.finditer(pattern, text, re.I):
                material = None
                percentage = None
                if len(m.groups()) >= 2:
                    percentage_str = m.group(1).strip() if m.group(1) else ''
                    material = m.group(2).strip() if m.lastindex and len(m.groups()) > 1 else None
                    
                    if percentage_str:
                        try:
                            percentage = float(percentage_str.replace('%', ''))
                        except ValueError:
                            pass
                
                if material:
                    results.append({
                        'field_type': field_type,
                        'material': material,
                        'percentage': percentage,
                        'confidence': 0.85 if percentage else 0.65
                    })
        except re.error:
            continue
    
    return results
# MULTI-LANGUAGE STOPWORDS FOR TERM EXTRACTION
# =============================================================================

def _get_stopwords(language: Optional[str] = None, include_universal: bool = True) -> set:
    """Get stopwords for a specific language or all languages combined.
    
    Args:
        language: Two-letter ISO 639-1 code (e.g., 'en', 'de', 'fr') or None for all.
        include_universal: Whether to include universal stopwords.
    
    Returns:
        Set of stopwords for the specified language(s).
    """
    # Universal stopwords that appear across many languages
    UNIVERSAL = {
        "the", "and", "or", "but", "in", "on", "at", "to", "for", "of",
        "with", "is", "are", "was", "were", "not", "no", "nor", "do",
        "does", "did", "will", "would", "could", "should", "can", "may", "might",
        "have", "has", "had", "what", "when", "where", "why", "how",
        "who", "which", "whose", "this", "that", "these", "those",
        "i", "you", "he", "she", "it", "we", "they", "me", "him", "her",
        "us", "them", "my", "your", "his", "its", "our", "their"
    }

    # Base English stopwords
    ENGLISH = set(
        "the and for with that this from have has are was were will would "
        "could should into your you our their its me my it not no nor "
        "such as same but not about over under between".split()
    )

    # German stopwords
    GERMAN = set(
        "der die das den dem des sich ihm ihr ihn sie es mir Ihnen ihren ihre ihr ihren "
        "ihres ihm diesem jener jenem dessen diese dieses jenes einen einem einer eine "
        "und oder aber noch doch sondern weil wenn dann dass denn als ob damit wie "
        "was wer was wo welche welches welcher wem woher wohin womit worum worüber "
        "von zu nach durch bei aus seit unter über gegen zwischen".split()
    )

    # French stopwords
    FRENCH = set(
        "le la les un une des dans sur pour avec sous contre entre sans par de "
        "est ce que est était et ou mais ou ni car sinon aussi tant bien que "
        "que qui quelle que quoi comment quand où lequel lesquels laquelle lesquelles "
        "dont lequel dont du des une des le les la une un au aux vers depuis jusqu",
    )

    # Italian stopwords
    ITALIAN = set(
        "il lo la i le gli una delle il lei l agli alle di in su per da sotto tra "
        "perché come quale quanto che chi dove quando cui contro fra senza non ho "
        "hai ha avere siamo sono siete state siano stato erano".split()
    )

    # Portuguese stopwords
    PORTUGUESE = set(
        "o a os as um uma uns umas do da dos das pelo pela pelos pelas sobre para "
        "por em não há no na nos nas tem teve são foram sou sei ele ela eles elas "
        "quem que qual quando onde como mas ou porque então ainda também muito pouco "
        "bem melhor bom boa bons boas certo certeza".split()
    )

    # Hindi stopwords (transliterated Latin script)
    HINDI = set(
        "mein tum aap woh ye wo kinhe kitne konsa koi kis ki kinha "
        "kahan kaun kon kiska kiske is us ise use aur lekin nahi ya "
        "kya hum hamara unka aapka main samay".split()
    )

    # Spanish stopwords
    SPANISH = set(
        "el la los las un una unos unas de del al en no es son fue será fue "
        "pero o y si que el cual quienes cuyo cuya cuy hacia contra entre sin desde "
        "hacia para por sobre bajo debajo encima durante alrededor antes después "
        "mientras cuándo dónde porque cómo cuál cuáles quien quién".split()
    )

    # Thai stopwords (Latin transliteration for compatibility)
    THAI = set(
        "ni dai mai kon kha khong phua pai paen naa nuan nai ngaang nai "
        "laew rueai maa thii thung thi laeng thuuk krap ka khrap khaaw".split()
    )

    # Dutch stopwords
    DUTCH = set(
        "de het een en in naar van door tot zonder op onder tussen bij uit voor "
        "kan moet mag zal had heeft is zijn was zijn zij ze hem haar hij zij "
        "haar hij het ik jij je zijn zij wat wanneer waar welke wij jullie wij "
        "hoe waarom wel nee ja".split()
    )

    # Russian stopwords (Cyrillic - converted to Latin for internal use)
    RUSSIAN = set(
        "v na s iz a o za do k dlya ot posle mezhu pri i ili no est tak zhe "
        "chto to kto kakoy kakaya kakoe kaki gde kogda kotory kak potomu choby "
        "da net eto byl byt byl yavyayet ony byli est".split()
    )

    # Chinese stopwords (pinyin/romanization for compatibility)
    CHINESE = set(
        "de shi ba de zhao shuo bu yong ye yi er zai jiu xiang hui can "
        "gen kan liu cheng dang jian shou tiao".split()
    )

    # Japanese stopwords (romaji/latin script for compatibility)
    JAPANESE = set(
        "wa de o ga ni se ka yo ya e mo no kono so dore dono doko nani nanimo "
        "nanado ikaga dou hodo iko aru nai".split()
    )

    # Korean stopwords (romanization/latin script)
    KOREAN = set(
        "nun an geurayo isseumnida hamyoseo haeul hanin heul eotda malhae ttae "
        "kkeydahae keunmal manin".split()
    )

    # Arabic stopwords (Arabic script - converted to Latin for compatibility)
    ARABIC = set(
        "al wa min fi ala l ma ma'a zaid bayn tahta la hatta amma ila aw lakun "
        "ghayr lam bala wa la ayy".split()
    )

    # Vietnamese stopwords
    VIETNAMESE = set(
        "cuã tại trong ngoài lên về với của từ ở giữa vì qua sau khi cho "
        "không nên đã được là làm có thể hơn mà những gì để hoặc cả hay "
        "nhưng nào vậy cũng".split()
    )

    # Turkish stopwords
    TURKISH = set(
        "ve ya ve veya ama fakat çünkü için hangi kaç kim kimseyi neden ne neye "
        "nereden nereden nereye nasıl niçin bu o şu her hiçbir hemdi hem mi "
        "sizin benim bizim onun onların kendi".split()
    )

    # Polish stopwords
    POLISH = set(
        "a dla nad przez od pod przy w ze czy że co kto która jaki jakie gdzie "
        "kiedy jak i ani ale bo nie lub tylko również więc".split()
    )

    # Ukrainian stopwords (Cyrillic - converted to Latin for internal use)
    UKRAINIAN = set(
        "ya i v z a na pro do vid pishli mizh yak shcho chy yakyyi yakyia yakoe "
        "yaki shchob kolyi de kolyi tamu ale chy to y ni bez taksh noch".split()
    )

    # Romanian stopwords
    ROMANIAN = set(
        "de la in din cu spre catre peste sub dintre prin intre fara nu este fi "
        "este fost s-au sunt ati aveti au ar fi fost".split()
    )

    # Czech stopwords
    CZECH = set(
        "z na se do v od nad pod mezi pri jako pro bez kteriaky jaky ktere "
        "proc kde jak kdyby aby jest ne ano nebo take".split()
    )

    # Greek stopwords (Greek script - converted to Latin for compatibility)
    GREEK = set(
        "o la kai i pou otin ston sto gia enanti se apó meša metaxý ton "
        "me alla eínai den epipléon".split()
    )

    # Hungarian stopwords
    HUNGARIAN = set(
        "az a az egy meg és de vagy mivel mert hanem mi nem hogy már "
        "csak mintha mint mintsem sem csak annyi".split()
    )

    # Danish stopwords
    DANISH = set(
        "de den det til med om fra efter uden ved ind ud over mellem for "
        "hvis hvad hvor hvem hvordan hvem ikke jo ja også endelig".split()
    )

    # Finnish stopwords
    FINNISH = set(
        "mikä kuka kenelle keneltä jonnekin mistä mihin miksi miten missä milloin "
        "olla on olla oleet ei ja mutta kuitenkin".split()
    )

    # Norwegian stopwords
    NORWEGIAN = set(
        "de han hun den til med av fra etter uten ved i ut over mellom for "
        "hvis hva hvor hvem hvordan hvem ikke nei også".split()
    )

    # Swedish stopwords
    SWEDISH = set(
        "och eller men för utan på in ut över mellan genom att inte har ägnat "
        "varen varit är blev vilken vilket vad vem var när hur även".split()
    )

    # Indonesian stopwords
    INDONESIAN = set(
        "di dalam dari untuk ke oleh dengan atas tanpa melalui bawah antara karena "
        "jika bagaimana siapa apa di mana mana kapan maupun serta juga namun atau "
        "tidak boleh bisa telah sudah sangat cukup baik".split()
    )

    # Malay stopwords
    MALAY = set(
        "di dalam dari untuk ke oleh dengan atas tanpa melalui bawah antara kerana "
        "jika bagaimana siapa apa di mana mana bila pun serta juga namun atau "
        "tidak boleh bisa telah sudah baik".split()
    )

    # Tagalog (Filipino) stopwords
    TAGALOG = set(
        "sa ibang paraan sa ang ng si ito noong hanggang kung ikaw "
        "niya naman ako nila kay ano paanong bakit sino gaano".split()
    )

    # Hebrew stopwords (Hebrew script - converted to Latin for compatibility)
    HEBREW = set(
        "v shl al l m y a hu et zeh kah maeizh aeize kama maeimti "
        "aipe veham ki".split()
    )

    # Build the complete STOPWORDS dictionary
    stopwords_dict = {
        "en": UNIVERSAL | ENGLISH,
        "de": UNIVERSAL | GERMAN,
        "fr": UNIVERSAL | FRENCH,
        "it": UNIVERSAL | ITALIAN,
        "pt": UNIVERSAL | PORTUGUESE,
        "hi": UNIVERSAL | HINDI,
        "es": UNIVERSAL | SPANISH,
        "th": UNIVERSAL | THAI,
        "nl": UNIVERSAL | DUTCH,
        "ru": UNIVERSAL | RUSSIAN,
        "zh": UNIVERSAL | CHINESE,
        "ja": UNIVERSAL | JAPANESE,
        "ko": UNIVERSAL | KOREAN,
        "ar": UNIVERSAL | ARABIC,
        "vi": UNIVERSAL | VIETNAMESE,
        "tr": UNIVERSAL | TURKISH,
        "pl": UNIVERSAL | POLISH,
        "uk": UNIVERSAL | UKRAINIAN,
        "ro": UNIVERSAL | ROMANIAN,
        "cs": UNIVERSAL | CZECH,
        "el": UNIVERSAL | GREEK,
        "hu": UNIVERSAL | HUNGARIAN,
        "da": UNIVERSAL | DANISH,
        "fi": UNIVERSAL | FINNISH,
        "no": UNIVERSAL | NORWEGIAN,
        "sv": UNIVERSAL | SWEDISH,
        "id": UNIVERSAL | INDONESIAN,
        "ms": UNIVERSAL | MALAY,
        "tl": UNIVERSAL | TAGALOG,
        "he": UNIVERSAL | HEBREW,
    }

    # If no specific language requested, return the union of all stopwords
    if language is None:
        all_stopwords = set()
        for sw in [UNIVERSAL] + list(stopwords_dict.values()):
            all_stopwords |= sw
        return all_stopwords
    
    return stopwords_dict.get(language.lower(), UNIVERSAL)


# Common English stopwords (deprecated - use _get_stopwords() instead)
STOPWORDS = _get_stopwords()
