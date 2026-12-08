from policyengine_us.model_api import *


class az_prior_year_charitable_credit_federal_reduction(Variable):
    value_type = float
    entity = TaxUnit
    label = "Federal charitable deduction reduction for Arizona credits elected onto the prior return"
    unit = USD
    definition_period = YEAR
    reference = "https://www.govinfo.gov/content/pkg/FR-2019-06-13/html/2019-12418.htm"
    documentation = (
        "Enter the total credit from prior-return elections that reduces the federal "
        "charitable deduction in the payment year. The default uses all credited "
        "dollars reported as paid after the prior year ended. Exclude any payments "
        "for which state and local credits total 15% or less of the payment. "
        "The 15% test applies separately to each payment."
    )

    def formula_2026(tax_unit, period):
        return max_(
            tax_unit(
                "az_charitable_credit_contributions_paid_after_year_end",
                period.last_year,
            ),
            0,
        )
