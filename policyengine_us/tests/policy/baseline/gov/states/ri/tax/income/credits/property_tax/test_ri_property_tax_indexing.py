from policyengine_us.tests.core._parameter_trees import (
    data_at,
    grown,
    metadata_in_file,
    tree_from_data,
    tree_of,
)


def test_ri_property_tax_relief_does_not_decrease_when_september_cpi_falls():
    # Simulate September 2025 prices falling back to their September 2023
    # level on a tree of the relief amounts and the CPI-U.
    tree = tree_of("gov.bls.cpi.cpi_u", "gov.states.ri.tax.income.credits.property_tax")
    cpi = tree.gov.bls.cpi.cpi_u
    cpi.update(period="month:2025-09-01:1", value=cpi("2023-09-01"))
    assert cpi("2025-09-01") < cpi("2024-09-01")

    grown(tree)

    # R.I. Gen. Laws § 44-33-9(2) protects both the cap and income ranges.
    relief = tree.gov.states.ri.tax.income.credits.property_tax
    assert relief.max_amount("2025-01-01") == relief.max_amount("2026-01-01") == 695
    for scale in (relief.rate.one_person, relief.rate.multiple_people):
        for bracket in scale.brackets[1:]:
            assert bracket.threshold("2026-01-01") == bracket.threshold("2025-01-01")


def _relief_with_max_amounts(max_amounts):
    """The relief amounts grown from ``max_amounts``, under a CPI-U that rises
    3.4% in the 12 months to September 2025 and not before."""
    max_amount = "gov.states.ri.tax.income.credits.property_tax.max_amount"
    tree = tree_from_data(
        data_at(
            {
                "gov.bls.cpi.cpi_u": {
                    "values": {
                        "2021-09-01": 100,
                        "2022-09-01": 100,
                        "2023-09-01": 100,
                        "2024-09-01": 100,
                        "2025-09-01": 103.4,
                        # The 2026 projection makes the series run to 2026.
                        "2026-02-01": 104,
                    }
                },
                max_amount: {
                    "values": max_amounts,
                    "metadata": metadata_in_file(
                        "gov/states/ri/tax/income/credits/property_tax/max_amount.yaml"
                    ),
                },
            }
        )
    )
    return grown(tree).gov.states.ri.tax.income.credits.property_tax


def test_ri_property_tax_relief_grows_from_a_later_law_value():
    """An amount published after 2022 is the one the next year increases:
    R.I. Gen. Laws 44-33-9(2) adjusts the year before's amount."""
    relief = _relief_with_max_amounts({"2022-01-01": 600, "2025-01-01": 700})
    assert relief.max_amount("2025-01-01") == 700
    # 700 x 1.034 = 723.80, rounded up to the next $5.
    assert relief.max_amount("2026-01-01") == 725


def test_ri_property_tax_relief_grows_from_a_law_value_dated_mid_year():
    """A last law value dated after 1 January is the amount the next year
    increases, as core grows from a last law value on its own date."""
    relief = _relief_with_max_amounts({"2022-01-01": 600, "2025-07-01": 700})
    assert relief.max_amount("2025-07-01") == 700
    # 700 x 1.034 = 723.80, rounded up to the next $5.
    assert relief.max_amount("2026-01-01") == 725
