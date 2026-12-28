"""
Vermont Medicaid Spending Breakdown by Enrollment Category

This script calculates Vermont's Medicaid spending breakdown by category using
national per capita spending averages and Vermont's enrollment data, scaled to
Vermont's published MACPAC Exhibit 21 total (MACPAC suppresses Vermont's
eligibility-group shares due to CMS-64 vs. T-MSIS reporting differences;
Exhibit 21 Footnote 11).

Data Sources:
- EXHIBIT 14. Medicaid Enrollment by State, Eligibility Group, and Dually Eligible Status | MACPAC
  https://www.macpac.gov/publication/medicaid-enrollment-by-state-eligibility-group-and-dually-eligible-status/
- EXHIBIT 21. Medicaid Spending by State, Eligibility Group, and Dually Eligible Status | MACPAC
  https://www.macpac.gov/publication/medicaid-benefit-spending-by-state-eligibility-group-and-dually-eligible-status/
"""

# Vermont's total Medicaid benefit spending and enrollment by fiscal year.
VERMONT_INPUTS_BY_FY = {
    2022: {
        "total_spending_billions": 1.7221,
        # Exhibit 14 FY 2022 enrollment (thousands)
        "enrollment_thousands": {
            "children": 71.0,
            "new_adult_group": 79.0,
            "other_adults": 15.0,
            "disabled": 20.0,
            "aged": 22.0,
        },
        # Exhibit 21 / Exhibit 14 FY 2022 national per-enrollee spending ($ thousands)
        "national_per_capita_thousands": {
            "children": 3.53851,
            "new_adult_group": 7.05447,
            "other_adults": 5.00694,
            "disabled": 24.73929,
            "aged": 17.69886,
        },
    },
    2023: {
        "total_spending_billions": 1.894305242,
        # Exhibit 14 FY 2023 enrollment (thousands, unrounded Excel values)
        "enrollment_thousands": {
            "children": 71.884,
            "new_adult_group": 83.508,
            "other_adults": 15.302,
            "disabled": 21.812,
            "aged": 22.888,
        },
        # Exhibit 21 / Exhibit 14 FY 2023 national per-enrollee spending ($ thousands)
        "national_per_capita_thousands": {
            "children": (850_130.42426412 * 0.1560) / 35_822.451597,
            "new_adult_group": (850_130.42426412 * 0.2253) / 25_957.007,
            "other_adults": (850_130.42426412 * 0.1170) / 19_245.876,
            "disabled": (850_130.42426412 * 0.2891) / 9_289.351,
            "aged": (850_130.42426412 * 0.2126) / 9_651.609,
        },
    },
    2024: {
        "total_spending_billions": 2.015073283,
        # Exhibit 14 FY 2024 enrollment (thousands, unrounded Excel values)
        "enrollment_thousands": {
            "children": 66.192,
            "new_adult_group": 77.411,
            "other_adults": 12.506,
            "disabled": 21.447,
            "aged": 23.68,
        },
        # Exhibit 21 / Exhibit 14 FY 2024 national per-enrollee spending ($ thousands)
        "national_per_capita_thousands": {
            "children": (888_616.55499410 * 0.1520) / 34_170.197595,
            "new_adult_group": (888_616.55499410 * 0.2104) / 26_641.416,
            "other_adults": (888_616.55499410 * 0.1097) / 18_460.281,
            "disabled": (888_616.55499410 * 0.2985) / 9_169.566,
            "aged": (888_616.55499410 * 0.2294) / 10_214.5,
        },
    },
}


def calculate_vermont_spending_breakdown(fiscal_year: int = 2023):
    """Calculate Vermont's Medicaid spending by category using national rates.

    Methodology:
    1. Calculate hypothetical spending using national per capita rates
    2. Determine adjustment factor to match Vermont's actual Exhibit 21 total
    3. Apply adjustment factor proportionally to each category

    Returns:
        tuple[dict[str, float], float]: Spending by category ($ billions) and
        the scaling adjustment factor.
    """
    inputs = VERMONT_INPUTS_BY_FY[fiscal_year]
    total_spending_billions = inputs["total_spending_billions"]
    vermont_enrollment = inputs["enrollment_thousands"]
    national_per_capita = inputs["national_per_capita_thousands"]

    hypothetical_spending = {}
    total_hypothetical = 0.0

    for category, enrollment_thousands in vermont_enrollment.items():
        enrollment = enrollment_thousands * 1_000
        per_capita = national_per_capita[category] * 1_000
        spending_billions = (enrollment * per_capita) / 1_000_000_000
        hypothetical_spending[category] = spending_billions
        total_hypothetical += spending_billions

    adjustment_factor = total_spending_billions / total_hypothetical
    vermont_spending = {
        category: hypothetical * adjustment_factor
        for category, hypothetical in hypothetical_spending.items()
    }

    return vermont_spending, adjustment_factor


def get_spending_breakdown_with_metadata(fiscal_year: int = 2023):
    """Get Vermont's spending breakdown with additional metadata."""
    total_spending_billions = VERMONT_INPUTS_BY_FY[fiscal_year][
        "total_spending_billions"
    ]
    spending_by_category, adjustment_factor = calculate_vermont_spending_breakdown(
        fiscal_year
    )

    breakdown = {
        "fiscal_year": fiscal_year,
        "total_billions": total_spending_billions,
        "adjustment_factor": adjustment_factor,
        "methodology": (
            "Spending breakdown scaled from national per capita averages to "
            f"match Vermont's FY {fiscal_year} Exhibit 21 total of "
            f"${total_spending_billions:.6f}B (factor {adjustment_factor:.6f})."
        ),
        "categories": {},
    }

    for category, spending_billions in spending_by_category.items():
        breakdown["categories"][category] = {
            "spending_billions": round(spending_billions, 5),
            "spending_millions": round(spending_billions * 1_000, 2),
            "percentage": round((spending_billions / total_spending_billions) * 100, 1),
        }

    return breakdown


if __name__ == "__main__":
    for fy in (2022, 2023, 2024):
        vermont_breakdown = get_spending_breakdown_with_metadata(fy)
        print(f"FY {fy}: {vermont_breakdown}")
