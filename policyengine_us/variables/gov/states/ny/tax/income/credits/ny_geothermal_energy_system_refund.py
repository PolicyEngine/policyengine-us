from policyengine_us.model_api import *


class ny_geothermal_energy_system_refund(Variable):
    value_type = float
    entity = TaxUnit
    label = "Refundable portion of the New York geothermal energy system credit"
    unit = USD
    definition_period = YEAR
    reference = "https://www.nysenate.gov/legislation/laws/TAX/606"  # § 606(g-4)(9)
    defined_for = StateCode.NY

    def formula_2026(tax_unit, period, parameters):
        available = tax_unit("ny_geothermal_energy_system_credit_potential", period)
        if not available.any():
            return available

        applied = tax_unit("ny_geothermal_energy_system_credit", period)
        p = parameters(period).gov.states.ny.tax.income.credits.geothermal_energy_system
        status = tax_unit("filing_status", period)
        federal_agi = tax_unit("adjusted_gross_income", period)
        elected = tax_unit("ny_geothermal_energy_system_refund_elected", period)

        # Section 606(g-4)(9) allows a refund of the excess over tax liability.
        eligible = elected & (federal_agi <= p.refundable_income_limit[status])
        return where(eligible, max_(available - applied, 0), 0)
