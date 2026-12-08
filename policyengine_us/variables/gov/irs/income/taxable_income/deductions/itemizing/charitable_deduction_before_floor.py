from policyengine_us.model_api import *
from policyengine_us.variables.gov.irs.income.taxable_income.deductions.itemizing.charitable_deduction import (
    charitable_deduction_before_floor_given_contribution_base,
)


class charitable_deduction_before_floor(Variable):
    value_type = float
    entity = TaxUnit
    label = "Charitable deduction before the federal floor"
    unit = USD
    documentation = "Charitable contributions after federal percentage ceilings and before the federal contribution-base floor."
    definition_period = YEAR
    reference = "https://www.govinfo.gov/content/pkg/USCODE-2024-title26/html/USCODE-2024-title26-subtitleA-chap1-subchapB-partVI-sec170.htm"

    def formula(tax_unit, period, parameters):
        positive_agi = tax_unit("positive_agi", period)
        return charitable_deduction_before_floor_given_contribution_base(
            tax_unit,
            period,
            parameters,
            positive_agi,
            cash_exclusion=tax_unit(
                "charitable_deduction_state_credit_reduction", period
            ),
            cash_exclusion_non_50_pct=tax_unit(
                "charitable_deduction_state_credit_reduction_non_50_pct",
                period,
            ),
        )
