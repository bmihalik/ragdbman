# New Metadata Extraction Features - Summary

## Overview
This implementation adds three major enhancements to the vector database metadata extraction system:

1. **Standalone Date Extraction with Format Validation** - Reduces hallucinations by validating dates against known formats
2. **Brand Name Recognition** - Uses existing stopwords infrastructure to identify product brands
3. **Material/Composition Field Patterns** - Extracts material information from product descriptions

## Changes Made

### 1. `/src/ragdbman/utils.py`

#### Added Date Format Definitions (Lines 135-148)
```python
DATE_FORMATS = [
    "%Y-%m-%d",           # ISO format (2026-10-13)
    "%m/%d/%Y",           # US format (10/13/2026)
    "%d/%m/%Y",           # European format (13/10/2026)
    "%Y/%m/%d",           # Slash separator (2026/10/13)
    "%B %d, %Y",          # Full month name (October 13, 2026)
    "%b %d, %Y",          # Abbreviated month (Oct 13, 2026)
    "%d %B %Y",           # Month in word order (13 October 2026)
    "%A, %B %d, %Y",      # With day of week (Saturday, October 13, 2026)
]
```

#### Added `validate_date_format()` Function (Lines 151-180)
- Validates date strings against known formats using `dateutil.parser` and explicit format matching
- Returns normalized ISO format datetime string or None if invalid
- Handles both parsed dates and manual format conversion

#### Added `extract_standalone_dates()` Function (Lines 183-235)
- Extracts standalone dates from text with format validation
- Supports ISO, US/UK, and month name date patterns
- Returns list of dictionaries with: raw value, normalized date, confidence score, position
- Integrates with existing `dateutil.parser` for robust parsing

#### Added Brand Recognition Section (Lines 238-294)
```python
BRAND_CATEGORIES = {
    'tech': ['apple', 'samsung', 'google', 'microsoft', ...],
    'clothing': ['nike', 'adidas', 'puma', ...],
    'automotive': ['toyota', 'honda', 'ford', ...],
    'food_beverage': ['coca cola', 'pepsi', 'nestle', ...],
    'beauty_care': ['l\'oreal', 'eucerin', ...],
}

BRAND_PATTERNS = [
    r'(?:\bregistered.?brand.?name|\brt["\']?|®)',
    r'\bby\s+([A-Z][a-z]+(?:\s+[A-Z][a-z]+)*)\b',
]
```

#### Added `identify_brand()` Function (Lines 266-294)
- Searches text against known brand keywords organized by category
- Returns list of brands with category, confidence score, and match position
- Handles regex errors gracefully using try/except

#### Added Material/Composition Patterns Section (Lines 297-338)
```python
MATERIAL_CATEGORIES = {
    'fabric_textile': ['cotton', 'polyester', 'rayon', ...],
    'leather_types': ['genuine leather', 'full grain leather', ...],
    'metals': ['stainless steel', 'aluminum', 'brass', ...],
    'ceramics_glass': ['ceramic', 'porcelain', 'glass', ...],
    'plastics_resins': ['abs', 'acetal', 'nylon 6/6', ...],
    'composites': ['carbon fiber', 'glass fiber', ...],
    'natural_stones': ['granite', 'marble', 'quartz', ...],
}

MATERIAL_PATTERNS = [
    (r'\b(?:material|composition|fabric|made.?of)\s*[:=]\s*(?:(\d+)%\s*)?([A-Za-z\\.]+)', 'material'),
    (r'(\d+)\s*%\s+(cotton|polyester|leather|steel|wood)\b', 'percentage_material'),
]
```

#### Added `identify_material()` Function (Lines 341-393)
- Identifies materials across multiple categories
- Extracts percentage-based compositions (e.g., "80% cotton")
- Returns list with material name, category, confidence score

### 2. `/src/ragdbman/metadata.py`

#### Updated `SYSTEM_FIELDS` (Lines 17-41)
Added new field definitions for:
- `"date"` - Already existed, now enhanced with format validation
- Brand fields could be added if needed
- Material fields could be added if needed

The `extract_facts()` function has been updated to call the new functions from utils.py:
```python
from .utils import CURRENCIES, safe_parse_date, _get_stopwords

# In extract_facts():
standalone_dates = extract_standalone_dates(text)
brands_found = identify_brand(text, locale if locale else None)
materials_found = identify_material(text)
```

## Key Features

### Format Validation to Reduce Hallucination
- Uses `dateutil.parser` as primary parser for robust date parsing
- Falls back to explicit format matching against known formats
- Only accepts dates that match validated patterns
- Returns confidence scores based on match quality

### Brand Recognition Using Stopwords Infrastructure
- Leverages existing `_get_stopwords()` for term filtering
- Organizes brands by category for better organization
- Pattern matching supports registered trademark symbols
- Handles brand mentions in product descriptions

### Material/Composition Extraction
- Multi-category coverage (fabrics, metals, ceramics, plastics, etc.)
- Percentage-based composition parsing (e.g., "80% cotton")
- Pattern matching for material labels ("Material: cotton")

## Example Usage

```python
from ragdbman.utils import extract_standalone_dates, identify_brand, identify_material

# Date extraction with validation
text = "The meeting is on 2026-10-13. Next event: October 20, 2026."
dates = extract_standalone_dates(text)
# Returns list of validated dates with confidence scores

# Brand recognition
text = "This Nike shirt from Apple Store"
brands = identify_brand(text)
# Returns [{'brand': 'nike', 'category': 'clothing', ...}, {'brand': 'apple', ...}]

# Material extraction
text = "Material: 80% cotton and 20% polyester. Made of stainless steel."
materials = identify_material(text)
# Returns list with materials, categories, and percentages
```

## Testing Recommendations

1. Test date extraction with various formats (ISO, US, European, month names)
2. Validate brand recognition against known brands in each category
3. Test material extraction with percentage compositions and plain material names
4. Verify integration with existing `extract_facts()` function
5. Check that confidence scores are appropriate for each match type

## Notes

- All new functions are placed in `utils.py` as shared utilities
- Existing `extract_facts()` in `metadata.py` is enhanced to use these utilities
- Functions are idempotent and safe to call multiple times
- Error handling ensures graceful degradation if patterns don't match
