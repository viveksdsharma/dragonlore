import os
import re

import cv2
import pandas as pd
import pytesseract

from .ingredient_db import load_ingredient_db


def normalize_text(text):
    """Light OCR/text normalization."""
    text = str(text)

    text = text.replace("£", "E")
    text = text.replace("€", "E")
    text = text.replace("ｅ", "E")

    text = re.sub(r"\s+", " ", text)

    return text.strip()


def normalize_for_search(text):
    """Normalize text for exact ingredient-name searching."""
    text = normalize_text(text).lower()
    text = re.sub(r"[^a-z0-9]+", " ", text)

    return re.sub(r"\s+", " ", text).strip()


def normalize_ins(value):
    """
    Normalize INS values.

    Examples:
    621  -> 621
    E621 -> 621
    307b -> 307b
    E307b -> 307b
    """
    value = str(value).strip().lower()
    value = value.replace(" ", "")

    if value.startswith("e"):
        value = value[1:]

    return value


def prepare_ocr_variants(image_path):
    """
    Create OCR-friendly image variants.
    """

    image = cv2.imread(image_path)

    if image is None:
        raise FileNotFoundError(
            f"Could not read image: {image_path}"
        )

    gray = cv2.cvtColor(
        image,
        cv2.COLOR_BGR2GRAY
    )

    h, w = gray.shape

    # Upscale smaller images
    if w < 1800:

        scale = 1800 / w

        gray = cv2.resize(
            gray,
            None,
            fx=scale,
            fy=scale,
            interpolation=cv2.INTER_CUBIC
        )

    # Contrast enhancement
    clahe = cv2.createCLAHE(
        clipLimit=2.0,
        tileGridSize=(8, 8)
    )

    enhanced = clahe.apply(gray)

    # Otsu threshold
    otsu = cv2.threshold(
        enhanced,
        0,
        255,
        cv2.THRESH_BINARY + cv2.THRESH_OTSU
    )[1]

    # Adaptive threshold
    adaptive = cv2.adaptiveThreshold(
        enhanced,
        255,
        cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
        cv2.THRESH_BINARY,
        31,
        11
    )

    return [
        ("grayscale", enhanced),
        ("otsu", otsu),
        ("adaptive", adaptive),
    ]


def score_ocr_text(text):
    """
    Score OCR outputs based on evidence that the text
    contains food-additive information.
    """

    if not text:
        return -999

    normalized = normalize_text(text)

    codes = re.findall(
        r"\b(?:E|INS)\s*[-:]?\s*\d{3,4}[a-z]?(?:\([ivx]+\))?\b",
        normalized,
        flags=re.IGNORECASE
    )

    additive_terms = re.findall(
        r"\b(?:flavour enhancer|flavour enhancers|"
        r"antioxidant|antioxidants|preservative|preservatives|"
        r"emulsifier|emulsifiers|stabilizer|stabilizers|"
        r"thickener|thickeners|colour|colours|"
        r"acidity regulator|sweetener|raising agent)\b",
        normalized,
        flags=re.IGNORECASE
    )

    score = len(codes) * 20
    score += len(additive_terms) * 5

    if len(normalized) < 30:
        score -= 20

    return score


def run_ocr(image_path):
    """
    Run Tesseract with multiple preprocessing variants
    and return the strongest OCR result.
    """

    variants = prepare_ocr_variants(image_path)

    best_text = ""
    best_score = -999
    best_variant = ""

    for variant_name, image in variants:

        text_6 = pytesseract.image_to_string(
            image,
            config="--psm 6"
        )

        text_11 = pytesseract.image_to_string(
            image,
            config="--psm 11"
        )

        for text in [text_6, text_11]:

            score = score_ocr_text(text)

            if score > best_score:

                best_score = score
                best_text = text
                best_variant = variant_name

    return best_text, best_variant


def build_ins_lookup(database):
    """Create normalized INS → database row lookup."""

    lookup = {}

    for _, row in database.iterrows():

        key = normalize_ins(row["INS"])

        lookup[key] = row

    return lookup


def extract_ins_codes(text):
    """
    Extract explicit E-numbers / INS numbers.

    Examples:
    E621
    E 635
    E307b
    INS 621
    """

    text = normalize_text(text)

    pattern = re.compile(
        r"\b(?:E|INS)\s*[-:]?\s*"
        r"(\d{3,4}[a-z]?(?:\([ivx]+\))?)\b",
        flags=re.IGNORECASE
    )

    codes = []

    for match in pattern.findall(text):

        code = normalize_ins(match)

        if code not in codes:
            codes.append(code)

    return codes


def exact_name_matches(text, database):
    """
    Find database ingredient names that appear exactly
    in the input text.

    We deliberately avoid broad fuzzy matching here.
    """

    normalized_text = normalize_for_search(text)

    matches = []

    rows = database.copy()

    rows["_name_len"] = (
        rows["Ingredient"]
        .astype(str)
        .str.len()
    )

    rows = rows.sort_values(
        "_name_len",
        ascending=False
    )

    for _, row in rows.iterrows():

        ingredient = str(
            row["Ingredient"]
        ).strip()

        if len(ingredient) < 5:
            continue

        normalized_name = normalize_for_search(
            ingredient
        )

        if not normalized_name:
            continue

        pattern = (
            rf"\b{re.escape(normalized_name)}\b"
        )

        if re.search(
            pattern,
            normalized_text
        ):

            matches.append(row)

    return matches


def analyze_additives(text):
    """
    Analyze a food ingredient/additive text input.

    Priority:
    1. Explicit E/INS number
    2. Exact additive name
    """

    db = load_ingredient_db()

    ins_lookup = build_ins_lookup(db)

    text = normalize_text(text)

    results = []
    seen_ins = set()

    # ------------------------------------------
    # Explicit E / INS numbers
    # ------------------------------------------

    codes = extract_ins_codes(text)

    for code in codes:

        row = ins_lookup.get(code)

        if row is None:
            continue

        ins = str(row["INS"])

        if ins in seen_ins:
            continue

        seen_ins.add(ins)

        results.append({
            "Input Evidence": f"E{code}",
            "Additive": row["Ingredient"],
            "INS": row["INS"],
            "Function": row["Function"],
            "EU (EFSA)": row["EU (EFSA)"],
            "India (FSSAI)": row["India (FSSAI)"],
            "US (FDA)": row["US (FDA)"],
            "Safety Status": row["Safety Status"],
            "Description": row["Description"],
            "Detection": "Explicit E/INS number",
        })

    # ------------------------------------------
    # Exact additive names
    # ------------------------------------------

    name_matches = exact_name_matches(
        text,
        db
    )

    for row in name_matches:

        ins = str(row["INS"])

        if ins in seen_ins:
            continue

        seen_ins.add(ins)

        results.append({
            "Input Evidence": row["Ingredient"],
            "Additive": row["Ingredient"],
            "INS": row["INS"],
            "Function": row["Function"],
            "EU (EFSA)": row["EU (EFSA)"],
            "India (FSSAI)": row["India (FSSAI)"],
            "US (FDA)": row["US (FDA)"],
            "Safety Status": row["Safety Status"],
            "Description": row["Description"],
            "Detection": "Exact additive name",
        })

    return pd.DataFrame(results)


def process_food_image(image_path):
    """
    Image -> OCR -> food additive analysis.
    """

    ocr_text, ocr_variant = run_ocr(
        image_path
    )

    result = analyze_additives(
        ocr_text
    )

    return result, ocr_text, ocr_variant


def process_food_text(text):
    """
    Text -> food additive analysis.
    """

    text = normalize_text(text)

    result = analyze_additives(
        text
    )

    return result