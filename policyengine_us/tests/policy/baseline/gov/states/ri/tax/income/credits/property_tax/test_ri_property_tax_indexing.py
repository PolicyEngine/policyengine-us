from policyengine_us.tests.core._parameter_trees import grown, tree_of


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
