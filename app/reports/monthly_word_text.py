"""Versioned report-only Thai typography; imported source text is never modified."""
import re
import unicodedata
from functools import lru_cache

import emoji
from pythainlp.corpus import thai_words
from pythainlp.tokenize import word_tokenize
from pythainlp.util import Trie

TEXT_POLICY_VERSION = "thai-report-2"
WJ, ZWSP = "\u2060", "\u200b"
# Only unambiguous common misspellings. Never fuzzy-correct names, codes or numbers.
SPELLING = {"อนุญาติ": "อนุญาต", "สังเกตุ": "สังเกต", "กระทันหัน": "กะทันหัน",
            "ปฎิบัติ": "ปฏิบัติ", "สัญญาน": "สัญญาณ", "กีดขว้าง": "กีดขวาง"}


@lru_cache(maxsize=1)
def report_dictionary():
    words = set(thai_words()) | {"ขบวนรถ", "ขบวนรถไฟ", "รถจักร", "กรุงเทพอภิวัฒน์",
        "ตะวันออก", "เฉียงเหนือ", "คาดการณ์", "ล่าช้า", "แจ้งเหตุ", "ขัดข้อง",
        "เนื่องจาก", "สภาพราง", "กซข", "กซม", "พขร", "พตร", "สทล", "สบร"}
    # Existing reviewed railway glossary protects proper-name word boundaries.
    from app.validation.station_glossary import station_names
    words.update(station.thai for station in station_names())
    return Trie(words)


def display_text(value):
    text = str(value).replace("\r\n", "\n").replace("\r", "\n")
    text = emoji.replace_emoji(text, replace="")
    # Non-emoji arrows, dingbats, geometric icons and residual sequence controls.
    text = re.sub(r"[\u2190-\u21ff\u2300-\u23ff\u25a0-\u27bf\ufe0e\ufe0f\u200b-\u200d\u2060\ufeff]", "", text)
    text = "".join(c for c in text if unicodedata.category(c) != "So")
    text = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "�", text)
    for wrong, correct in SPELLING.items():
        text = text.replace(wrong, correct)
    text = re.sub(r"[\t\u00a0 ]+", " ", text)
    text = "\n".join(line.strip() for line in text.split("\n"))
    text = re.sub(r"\n{3,}", "\n\n", text).strip()
    text = re.sub(r"([\[(]) +", r"\1", text)
    text = re.sub(r" +([\])])", r"\1", text)
    text = re.sub(r"(?<=\d)([.:]\d{2})\s*น\.?", r"\1 น.", text)
    text = re.sub(r"(?<=\S)เนื่องจาก\s*", " เนื่องจาก", text)
    text = re.sub(r"เนื่องจาก +", "เนื่องจาก", text)
    text = re.sub(r"เนื่องจาก(?=กซ[ขม]\.)", "เนื่องจาก ", text)
    text = re.sub(r" +([,;!?])", r"\1", text)
    text = re.sub(r"(?<=[A-Za-z]) +\.", ".", text)
    return text


@lru_cache(maxsize=8192)
def text_tokens(text):
    """No inserted visible spaces; whitespace/newlines and Latin tokens survive."""
    result = []
    protected = {"เนื่องจาก", "สภาพราง", "สุไหงโก-ลก", "คำสะหวาด"}
    for chunk in re.split(r"(เนื่องจาก|สภาพราง|สุไหงโก-ลก|คำสะหวาด)", text):
        if chunk in protected:
            result.append(chunk)
            continue
        for part in re.split(r"([\u0e00-\u0e7f]+)", chunk):
            if part and re.fullmatch(r"[\u0e00-\u0e7f]+", part):
                result.extend(word_tokenize(part, custom_dict=report_dictionary(), engine="newmm"))
            elif part:
                result.extend(re.findall(r"\s+|[^\s]+", part))
    joined = []
    for token in result:
        if joined and (re.match(r"^[.,:;!?\])ฯๆ]", token) or joined[-1] in {"(", "["}):
            joined[-1] += token
        else:
            joined.append(token)
    return tuple(joined)


def word_layout_text(text):
    # WJ protects each dictionary word, without separating Thai combining clusters.
    # ZWSP offers a legal wrap between words; both are invisible and report-only.
    result = []
    for token in text_tokens(text):
        if re.fullmatch(r"[\u0e00-\u0e7f]+", token):
            clusters = []
            for char in token:
                if clusters and unicodedata.category(char).startswith("M"):
                    clusters[-1] += char
                else:
                    clusters.append(char)
            result.append(WJ.join(clusters))
        else:
            result.append(token)
    return ZWSP.join(result)


def plain_layout_text(text):
    return text.replace(WJ, "").replace(ZWSP, "").replace("\u00a0", " ")
