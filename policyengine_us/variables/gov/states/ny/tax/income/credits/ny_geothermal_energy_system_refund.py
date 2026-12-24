from policyengine_us.model_api import *


def is_geothermal_refund_elected(tax_unit, period, parameters):
    """Return whether each tax unit qualifies for and elects the 2026+ refund."""
    p = parameters(period).gov.states.ny.tax.income.credits.geothermal_energy_system
    status = tax_unit("filing_status", period)
    federal_agi = tax_unit("adjusted_gross_income", period)
    elected = tax_unit("ny_geothermal_energy_system_refund_elected", period)
    return elected & (federal_agi <= p.refundable_income_limit[status])


class ny_geothermal_energy_system_refund(Variable):
    value_type = float
    entity = TaxUnit
    label = "Refundable New York geothermal energy system credit"
    documentation = (
        "New York geothermal energy system credit claimed as a refundable "
        "credit under Tax Law § 606(g-4)(9) and ordered after non-refundable "
        "credits under § 606(yy)."
    )
    unit = USD
    definition_period = YEAR
    reference = (
        "https://www.nysenate.gov/legislation/laws/TAX/606"  # § 606(g-4)(9), (yy)
    )
    defined_for = StateCode.NY

    def formula_2026(tax_unit, period, parameters):
        available = tax_unit("ny_geothermal_energy_system_credit_potential", period)
        if not available.any():
            return available

        eligible = is_geothermal_refund_elected(tax_unit, period, parameters)
        return where(eligible, available, 0)
