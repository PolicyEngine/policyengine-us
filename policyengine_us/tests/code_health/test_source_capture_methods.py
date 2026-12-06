"""Check source capture headers, excerpts and extraction limits."""

import hashlib
import html
import re
import unicodedata
from pathlib import Path

import pytest


SOURCES = Path(__file__).resolve().parents[3] / "source_conflicts/sources"
OR_17 = "us-or/or-17-2025-p71-72.txt"
N_364 = "us-hi/n364-2025-p1-1.txt"
AR1000ADJ = "us-ar/ar1000adj-2025-p1.txt"
FETCHED = "2026-11-29"
OR_17_LINE_9 = "Line 9: Add lines 6, 7, and 8."

# Each row holds the requested URL, the PDF pages, the retrieval date, a
# SHA-256 and the excerpts. A text capture's SHA-256 covers the extraction
# below its header, so a header note can change without moving it. A raw HTML
# capture has no header, so its row ties the URL and date to the SHA-256 of
# the whole page.
CAPTURES = {
    OR_17: (
        "https://www.oregon.gov/dor/forms/FormsPubs/publication-or-17_101-431_2025.pdf",
        (71, 72),
        FETCHED,
        "1d7899b759e4d64d5d28d686e85ba6a8fc833b01cbe78b00e91dc540e66efd28",
        (OR_17_LINE_9,),
    ),
    "us-in/it40-instructions-2025-p23.txt": (
        "https://forms.in.gov/Download.aspx?id=16915",
        (23, 23),
        FETCHED,
        "6dc95bd3baf770dd2fda3021053983ad7f39174fd109b527af96cff424ace957",
        ("he is still eligible to claim the deduction on his state tax return.",),
    ),
    "us-ma/dor-differences-personal-income-2026.html": (
        "https://www.mass.gov/info-details/differences-between-ma-and-federal-tax-law-for-personal-income",
        None,
        FETCHED,
        "a0f66e9614cd8d0185b4b8c42fa083b1e231203b3ff130ff233d1e906353c8a5",
        ("Massachusetts allows the deduction without regard to the amount paid",),
    ),
    "us-wv/it140-instructions-2025-p29.txt": (
        "https://tax.wv.gov/Documents/PIT/2025/it140.PersonalIncomeTaxFormsAndInstructions.2025.pdf",
        (29, 29),
        FETCHED,
        "ee56f97a7dc7fc14dfc253943924b4349449b68279eba3a1bcb3c1186667b22c",
        (
            "Enter the amount of money paid back under IRC 1341.",
            "The amount of income repaid MUST be more than $3,000.00 to qualify.",
        ),
    ),
    N_364: (
        "https://files.hawaii.gov/tax/forms/2025/n364_i.pdf",
        (1, 1),
        FETCHED,
        "523205e2f24d2165f0e8ec4999919dfef0b29cdee41f37c55b124f4b4ecb29f5",
        (
            "Did you take a deduction instead of a credit for the claim of right "
            "on your federal income tax return?",
        ),
    ),
    AR1000ADJ: (
        "https://www.dfa.arkansas.gov/wp-content/uploads/2025_AR1000ADJ_AdjustmentsSchedule.pdf",
        (1, 1),
        FETCHED,
        "ad890abb2381d030efefc5591652317df36c291ab9e1ea636215616726798b1a",
        ("Do not enter amounts from categories that are not printed on this form.",),
    ),
    "us-ar/hb1866-dfa1-2013.txt": (
        "https://www.arkleg.state.ar.us/Home/FTPDocument?path=%2FAssembly%2F2013%2F2013R%2FFiscal+Impacts%2FHB1866-DFA1.pdf",
        (1, 2),
        FETCHED,
        "c5dfb6aeebfec42489ee96078c8115dd61c611826dac00c42bc20b61959ffff6",
        (
            "will be entitled to take a deduction for the applicable amount "
            "in the tax year of the return.",
        ),
    ),
    "us-ar/hb1866-dfa2-2013.txt": (
        "https://www.arkleg.state.ar.us/Home/FTPDocument?path=%2FAssembly%2F2013%2F2013R%2FFiscal+Impacts%2FHB1866-DFA2.pdf",
        (1, 2),
        FETCHED,
        "7f6a450c20d5aa4264512ded61a96268c633fa0964804686d4e0cf28b1ce2af7",
        (
            "the taxpayer may file an amended tax return for the tax year "
            "in which income tax was paid on the item.",
        ),
    ),
    "us-nj/tam-2011-7.txt": (
        "https://www.nj.gov/treasury/taxation/pdf/pubs/tams/tam7.pdf",
        (1, 1),
        FETCHED,
        "5f87b300943068ae1f24d2620da7c99a92533242262c46f00541bbd5dc9440e8",
        (
            "any repayment or deduction may be applied against other income "
            "earned in the same category",
        ),
    ),
    "us-mn/minn-stat-268b01.html": (
        "https://www.revisor.mn.gov/statutes/cite/268B.01",
        None,
        FETCHED,
        "9ef9044c952e206b4feba8dfa61023910fe248f44cf4f04220d2ff92cfa5d5a7",
        (
            "maximum earnings in that year subject to the FICA Old-Age, "
            "Survivors, and Disability Insurance tax rounded to the nearest $1,000.",
        ),
    ),
}

# The Massachusetts page names its URL in its canonical link and Open Graph
# tag. The Revisor serves neither, so check its PDF link and the subdivision 43
# anchor instead.
HTML_URL_MARKERS = {
    "us-ma/dor-differences-personal-income-2026.html": (
        '<link rel="canonical" href="{url}" />',
        '<meta property="og:url" content="{url}" />',
    ),
    "us-mn/minn-stat-268b01.html": ('href="{url}/pdf"', 'id="stat.268B.01.43"'),
}

# Match the inline tags that rulespec-us strips without inserting a space.
INLINE_TAG_RE = re.compile(
    r"(?i)</?(?:a|abbr|b|bdi|bdo|cite|code|data|dfn|e|em|font|fr|i|kbd|mark|q|s|samp"
    r"|small|span|strong|su|sub|sup|time|u|var|wbr)\b[^>]*>"
)


def is_sign(character):
    name = unicodedata.name(character, "").split()
    return (
        character in "\N{PLUS-MINUS SIGN}\N{FIGURE DASH}\N{MINUS-OR-PLUS SIGN}"
        or unicodedata.normalize("NFKC", character) in ("+", "-")
        or not {"HYPHEN", "MINUS", "PLUS"}.isdisjoint(name)
    )


def contains_bounded(text, excerpt):
    """Whether the pinned matcher finds the excerpt in whitespace-collapsed text.

    This copies the edge rules of `_source_evidence_span_is_bounded` in
    axiom-encode src/axiom_encode/harness/proof_validator.py at
    2bdc3b421c76299a37839c09ee525f51e2e4e613, which rulespec-us
    tools/source_conflicts.py uses at 475bff3308d583be03062c924f75e1f0bae01281.
    It leaves out the fused-footnote exception, so it refuses a few spans the
    matcher accepts and accepts none that it refuses. It also leaves out the
    numeric rules, so it raises on an excerpt that starts or ends with a number.
    """
    if not excerpt:
        return False
    if excerpt != " ".join(excerpt.split()):
        raise ValueError("write the excerpt with single spaces")
    lead = excerpt
    while lead and unicodedata.category(lead[0]) == "Sc":
        lead = lead[1:].lstrip()
    if lead[:1].isdecimal() or excerpt[-1:].isdecimal():
        raise ValueError("add the matcher's numeric rules for this excerpt")
    for match in re.finditer(re.escape(excerpt), text):
        before, after = text[: match.start()], text[match.end() :]
        if before[-1:].isalnum() or before[-1:] == "_":
            continue
        if after[:1].isalnum() or after[:1] == "_":
            continue
        rest = after
        while rest and unicodedata.category(rest[0]) == "Cf":
            rest = rest[1:]
        if rest[:1] and is_sign(rest[0]):
            continue
        return True
    return False


BOUNDED_SAMPLE = "Massachusetts allows the deduction without regard to the amount paid"


@pytest.mark.parametrize(
    "text, expected",
    [
        (f"({BOUNDED_SAMPLE}).", True),
        (f"{BOUNDED_SAMPLE} + more", True),
        (f"x{BOUNDED_SAMPLE} and {BOUNDED_SAMPLE}.", True),
        (f"x{BOUNDED_SAMPLE} today", False),
        (f"_{BOUNDED_SAMPLE}", False),
        (f"{BOUNDED_SAMPLE}s in full", False),
        (f"{BOUNDED_SAMPLE}_", False),
        (f"{BOUNDED_SAMPLE}+", False),
        (f"{BOUNDED_SAMPLE}-", False),
        (BOUNDED_SAMPLE + "\N{MINUS SIGN}", False),
        (BOUNDED_SAMPLE + "\N{PLUS-MINUS SIGN}", False),
        (BOUNDED_SAMPLE + "\u200b-", False),
    ],
)
def test_bounded_match_follows_pinned_matcher(text, expected):
    assert contains_bounded(text, BOUNDED_SAMPLE) is expected


def test_bounded_match_rejects_empty_excerpt():
    assert contains_bounded(f"{BOUNDED_SAMPLE}.", "") is False


@pytest.mark.parametrize(
    "text, excerpt",
    [
        ("Enter $3,000.00 here.", "$3,000.00 here."),
        ("more than 3,000", "more than 3,000"),
        ("the amount paid", "the  amount paid"),
    ],
)
def test_bounded_match_refuses_excerpts_it_cannot_judge(text, excerpt):
    with pytest.raises(ValueError):
        contains_bounded(text, excerpt)


@pytest.mark.parametrize("path", CAPTURES)
def test_capture_has_source_and_excerpt(path):
    url, pages, fetched, digest, excerpts = CAPTURES[path]
    data = (SOURCES / path).read_bytes()
    if path.endswith(".html"):
        body = data
        text = data.decode("utf-8")
        for marker in HTML_URL_MARKERS[path]:
            assert marker.format(url=url) in text
        text = re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>", " ", text)
        text = INLINE_TAG_RE.sub("", text)
        text = html.unescape(re.sub(r"<[^>]+>", " ", text))
    else:
        header, body = data.split(b"\n\n", 1)
        source, extraction = header.decode("utf-8").splitlines()
        first, last = pages
        assert source == f"Source: {url}#page={first}"
        expected = (
            f"Pages {first}-{last}, fetched {fetched}, "
            "text extracted with pdftotext (poppler), reading order."
        )
        assert re.fullmatch(re.escape(expected) + r"(?: Note: .+)?", extraction)
        text = body.decode("utf-8")

    text = " ".join(text.split())
    for excerpt in excerpts:
        assert contains_bounded(text, excerpt)
    assert hashlib.sha256(body).hexdigest() == digest


def test_or_17_preserves_both_worksheet_pages():
    _, body = (SOURCES / OR_17).read_text(encoding="utf-8").split("\n\n", 1)
    instructions, worksheet, end = body.split("\f")
    assert not end.strip()
    instructions = " ".join(instructions.split())
    assert contains_bounded(instructions, OR_17_LINE_9)
    # The NIIT entry rests on the line 4 instruction and its Schedule 2 line
    # numbers, which precede line 9 on this page.
    before_line_9 = instructions[: instructions.index(OR_17_LINE_9)]
    assert contains_bounded(before_line_9, "lines 8, 16, and 17.")
    worksheet = " ".join(worksheet.split())
    assert "6. American Opportunity credit" in worksheet
    assert "7. Refundable adoption credit" in worksheet
    assert "8. Premium tax credit" in worksheet


def test_n364_discloses_split_line_2_instruction():
    header, body = (SOURCES / N_364).read_bytes().split(b"\n\n", 1)
    _, extraction = header.decode("utf-8").splitlines()
    # Compare the whole note, so added wording cannot contradict it.
    assert extraction == (
        f"Pages 1-1, fetched {FETCHED}, text extracted with pdftotext (poppler), "
        "reading order. Note: pdftotext keeps the form's line 2 question and "
        "add-back direction in order, but places the continuation of the detailed "
        "line 2 instruction before its start."
    )
    # On the form, the add-back direction follows the line 2 question. In the
    # capture, the detailed instruction's last sentence comes before its start.
    text = " ".join(body.decode("utf-8").split())
    question = text.index(CAPTURES[N_364][4][0])
    assert question < text.index("answered") < text.index("add-back")
    assert text.index("add-back") < text.index("applicable") < text.index("Line 2 -")
    assert hashlib.sha256(body).hexdigest() == CAPTURES[N_364][3]


def test_ar1000adj_discloses_garbled_fields_and_labels():
    header, body = (SOURCES / AR1000ADJ).read_bytes().split(b"\n\n", 1)
    _, extraction = header.decode("utf-8").splitlines()
    assert extraction == (
        f"Pages 1-1, fetched {FETCHED}, text extracted with pdftotext (poppler), "
        "reading order. Note: pdftotext garbles much of the form's field and "
        "adjustment text, so readers need the PDF to identify the printed "
        "categories. pdftotext extracts the note below the adjustment list intact."
    )
    text = body.decode("utf-8")
    assert "\x03VRFLDO\x03VHFXULW" in text
    assert contains_bounded(" ".join(text.split()), CAPTURES[AR1000ADJ][4][0])
    # No excerpt can check the garbled body, so compare its SHA-256 to catch a cut.
    assert hashlib.sha256(body).hexdigest() == CAPTURES[AR1000ADJ][3]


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
