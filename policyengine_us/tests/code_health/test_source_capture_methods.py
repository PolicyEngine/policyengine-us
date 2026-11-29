"""Check source capture headers, excerpts and extraction limits."""

import html
import re
from pathlib import Path
from urllib.parse import urlsplit

import pytest


SOURCES = Path(__file__).resolve().parents[3] / "source_conflicts/sources"
OR_17 = "us-or/or-17-2025-p71-72.txt"
N_364 = "us-hi/n364-2025-p1-1.txt"
AR1000ADJ = "us-ar/ar1000adj-2025-p1.txt"
OR_17_LINE_9 = "Line 9: Add lines 6, 7, and 8."

CAPTURES = {
    OR_17: ("www.oregon.gov", (71, 72), (OR_17_LINE_9,)),
    "us-in/it40-instructions-2025-p23.txt": (
        "forms.in.gov",
        (23, 23),
        ("he is still eligible to claim the deduction on his state tax return.",),
    ),
    "us-ma/dor-differences-personal-income-2026.html": (
        None,
        None,
        ("Massachusetts allows the deduction without regard to the amount paid",),
    ),
    "us-wv/it140-instructions-2025-p29.txt": (
        "tax.wv.gov",
        (29, 29),
        (
            "Enter the amount of money paid back under IRC 1341.",
            "The amount of income repaid MUST be more than $3,000.00 to qualify.",
        ),
    ),
    N_364: (
        "files.hawaii.gov",
        (1, 1),
        (
            "Did you take a deduction instead of a credit for the claim of right "
            "on your federal income tax return?",
        ),
    ),
    AR1000ADJ: (
        "www.dfa.arkansas.gov",
        (1, 1),
        ("Do not enter amounts from categories that are not printed on this form.",),
    ),
    "us-ar/hb1866-dfa1-2013.txt": (
        "www.arkleg.state.ar.us",
        (1, 2),
        (
            "will be entitled to take a deduction for the applicable amount "
            "in the tax year of the return.",
        ),
    ),
    "us-ar/hb1866-dfa2-2013.txt": (
        "www.arkleg.state.ar.us",
        (1, 2),
        (
            "the taxpayer may file an amended tax return for the tax year "
            "in which income tax was paid on the item.",
        ),
    ),
    "us-nj/tam-2011-7.txt": (
        "www.nj.gov",
        (1, 1),
        (
            "any repayment or deduction may be applied against other income "
            "earned in the same category",
        ),
    ),
    "us-mn/minn-stat-268b01.html": (
        None,
        None,
        (
            "maximum earnings in that year subject to the FICA Old-Age, "
            "Survivors, and Disability Insurance tax rounded to the nearest $1,000.",
        ),
    ),
}

# Match the inline tags that rulespec-us strips without inserting a space.
INLINE_TAG_RE = re.compile(
    r"(?i)</?(?:a|abbr|b|bdi|bdo|cite|code|data|dfn|e|em|font|fr|i|kbd|mark|q|s|samp"
    r"|small|span|strong|su|sub|sup|time|u|var|wbr)\b[^>]*>"
)


@pytest.mark.parametrize("path", CAPTURES)
def test_capture_has_source_and_excerpt(path):
    host, pages, excerpts = CAPTURES[path]
    body = (SOURCES / path).read_text(encoding="utf-8")
    if path.endswith(".html"):
        body = re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>", " ", body)
        body = INLINE_TAG_RE.sub("", body)
        body = html.unescape(re.sub(r"<[^>]+>", " ", body))
    else:
        header, body = body.split("\n\n", 1)
        source, extraction = header.splitlines()
        assert source.startswith("Source: https://")
        url = urlsplit(source.removeprefix("Source: "))
        assert url.hostname == host
        first, last = pages
        assert url.fragment == f"page={first}"
        assert re.fullmatch(
            rf"Pages {first}-{last}, fetched \d{{4}}-\d{{2}}-\d{{2}}, "
            r"text extracted with pdftotext \(poppler\), reading order\.(?: Note: .+)?",
            extraction,
        )

    text = " ".join(body.split())
    for excerpt in excerpts:
        assert excerpt in text


def test_or_17_preserves_both_worksheet_pages():
    _, body = (SOURCES / OR_17).read_text(encoding="utf-8").split("\n\n", 1)
    instructions, worksheet, end = body.split("\f")
    assert not end.strip()
    assert OR_17_LINE_9 in " ".join(instructions.split())
    worksheet = " ".join(worksheet.split())
    assert "6. American Opportunity credit" in worksheet
    assert "7. Refundable adoption credit" in worksheet
    assert "8. Premium tax credit" in worksheet


def test_n364_discloses_split_line_2_instruction():
    header, body = (SOURCES / N_364).read_text(encoding="utf-8").split("\n\n", 1)
    assert (
        "pdftotext places the continuation of the line 2 instruction before its start"
        in header
    )
    assert body.index("add-back") < body.index("Line 2 -")


def test_ar1000adj_discloses_garbled_fields_and_labels():
    header, body = (SOURCES / AR1000ADJ).read_text(encoding="utf-8").split("\n\n", 1)
    assert "pdftotext garbles some form fields and adjustment labels" in header
    assert "The note below the adjustment list remains readable" in header
    assert "\x03VRFLDO\x03VHFXULW" in body
    assert CAPTURES[AR1000ADJ][2][0] in " ".join(body.split())


def test_act_155_discloses_lost_amendment_marks():
    capture = (
        Path(__file__).resolve().parents[3]
        / "source_conflicts/sources/us-ar/act-155-2017-p9-10.txt"
    )
    header, body = capture.read_text().split("\n\n", 1)

    # A verbatim match alone accepts this year even though the PDF strikes it.
    assert "as in effect on January 1, 2015" in " ".join(body.split())
    assert "pdftotext drops strike-through and underline marks" in header
    assert "the PDF strikes 2015 and underlines 2017" in header
    assert (
        "On PDF page 9, section 21 underlines text from "
        '"including without limitation gambling losses" through '
        '"itemized deductions".'
    ) in header
