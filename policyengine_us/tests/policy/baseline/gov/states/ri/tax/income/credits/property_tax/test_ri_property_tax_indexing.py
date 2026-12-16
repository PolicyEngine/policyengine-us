from policyengine_us.parameters.uprating_extensions import extend_ri_property_tax_relief
from policyengine_us.tests.core.test_state_uprating_rounding import (
    _raw_state_indexing_parameters,
)


def test_ri_property_tax_relief_does_not_decrease_when_september_cpi_falls():
    # Indexing runs before household inputs apply. Simulate September 2025
    # prices falling back to their September 2023 level on a private tree.
    parameters = _raw_state_indexing_parameters("ri")
    cpi = parameters.gov.bls.cpi.cpi_u
    cpi.update(period="month:2025-09-01:1", value=cpi("2023-09-01"))
    assert cpi("2025-09-01") < cpi("2024-09-01")

    extend_ri_property_tax_relief(parameters, end_year=2026)

    # R.I. Gen. Laws § 44-33-9(2) protects both the cap and income ranges.
    relief = parameters.gov.states.ri.tax.income.credits.property_tax
    assert relief.max_amount("2025-01-01") == relief.max_amount("2026-01-01") == 695
    for scale in (relief.rate.one_person, relief.rate.multiple_people):
        for bracket in scale.brackets[1:]:
            assert bracket.threshold("2026-01-01") == bracket.threshold("2025-01-01")
