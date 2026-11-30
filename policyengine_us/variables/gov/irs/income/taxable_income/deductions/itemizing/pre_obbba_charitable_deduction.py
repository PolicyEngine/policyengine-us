from policyengine_us.model_api import *
from policyengine_us.variables.gov.irs.income.taxable_income.deductions.itemizing.charitable_deduction import (
    charitable_deduction_before_floor_given_contribution_base,
)


class pre_obbba_charitable_deduction(Variable):
    value_type = float
    entity = TaxUnit
    label = "Charitable deduction under section 170 before P.L. 119-21"
    unit = USD
    documentation = (
        "The charitable deduction under section 170 as it read before P.L. "
        "119-21: the 60 percent ceiling on cash gifts ends after 2025, and "
        "there is no 0.5 percent floor and no add-back in the 30 percent "
        "limit. States whose income tax adopts an earlier section 170 read "
        "this from 2026. Before 2026 it equals the federal deduction before "
        "the floor."
    )
    definition_period = YEAR
    reference = (
        "https://www.govinfo.gov/content/pkg/USCODE-2022-title26/html/USCODE-2022-title26-subtitleA-chap1-subchapB-partVI-sec170.htm",
        "https://www.govinfo.gov/content/pkg/PLAW-119publ21/html/PLAW-119publ21.htm",
    )

    def formula(tax_unit, period, parameters):
        return tax_unit("charitable_deduction_before_floor", period)

    def formula_2026(tax_unit, period, parameters):
        p = parameters(period).gov.irs.deductions.itemized.charity.ceiling.pre_obbba
        return charitable_deduction_before_floor_given_contribution_base(
            tax_unit,
            period,
            parameters,
            tax_unit("positive_agi", period),
            ceiling_all=p.all,
            non_50_pct_cash_add_back=p.non_50_pct_cash_add_back,
        )
