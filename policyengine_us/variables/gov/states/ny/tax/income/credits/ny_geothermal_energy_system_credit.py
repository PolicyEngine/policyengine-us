from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ny.tax.income.credits.ny_geothermal_energy_system_refund import (
    is_geothermal_refund_elected,
)
from policyengine_us.variables.gov.states.tax.income.non_refundable_credit_cap import (
    applied_state_non_refundable_credit,
)


class ny_geothermal_energy_system_credit(Variable):
    value_type = float
    entity = TaxUnit
    label = "New York geothermal energy system equipment credit"
    documentation = (
        "The non-refundable portion of the New York geothermal credit applied "
        "against tax liability. When a tax unit elects the 2026+ refund under "
        "Tax Law § 606(g-4)(9), the full credit is claimed through "
        "ny_geothermal_energy_system_refund so non-refundable credits apply "
        "first under § 606(yy)."
    )
    unit = USD
    definition_period = YEAR
    reference = (
        "https://www.nysenate.gov/legislation/laws/TAX/606"  # § 606(g-4)(1), (9), (yy)
    )
    defined_for = StateCode.NY

    def formula(tax_unit, period, parameters):
        ordered_credits = parameters(
            period
        ).gov.states.ny.tax.income.credits.non_refundable
        return applied_state_non_refundable_credit(
            tax_unit,
            period,
            ordered_credits,
            "ny_income_tax_before_credits",
            "ny_geothermal_energy_system_credit",
            "ny_geothermal_energy_system_credit_potential",
        )

    def formula_2026(tax_unit, period, parameters):
        ordered_credits = parameters(
            period
        ).gov.states.ny.tax.income.credits.non_refundable
        applied = applied_state_non_refundable_credit(
            tax_unit,
            period,
            ordered_credits,
            "ny_income_tax_before_credits",
            "ny_geothermal_energy_system_credit",
            "ny_geothermal_energy_system_credit_potential",
        )
        # Section 606(yy) applies refundable credits after non-refundable ones.
        refund_elected = is_geothermal_refund_elected(tax_unit, period, parameters)
        return where(refund_elected, 0, applied)
