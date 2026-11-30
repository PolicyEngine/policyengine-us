from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ia.tax.income._separate_filers import (
    separate_filers,
)


class ia_alternate_tax_consolidated(Variable):
    value_type = float
    entity = TaxUnit
    label = "Iowa alternate tax for years on or after 2023"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://revenue.iowa.gov/media/2754/download?inline",
        "https://www.legis.iowa.gov/docs/code/422.5.pdf#page=2",
        "https://revenue.iowa.gov/media/4435/download?inline#page=12",
    )
    defined_for = StateCode.IA

    def formula(tax_unit, period, parameters):
        modified_income = tax_unit("ia_modified_income", period)
        separate, spouse = separate_filers(tax_unit, period)
        paired = spouse != np.arange(tax_unit.count)
        p = parameters(period).gov.states.ia.tax.income.alternate_tax
        ages = tax_unit("greater_age_head_spouse", period)
        senior = max_(ages, ages[spouse]) >= p.elderly_age
        deduction = where(senior, p.deduction.elderly, p.deduction.nonelderly)
        individual_tax = max_(0, modified_income - deduction) * p.rate

        spouse_income = modified_income[spouse]
        combined_income = modified_income + spouse_income
        combined_tax = max_(0, combined_income - deduction) * p.rate
        # Round the larger share to a tenth of a percent and use the remainder
        # for the other return. A loss cannot give a filer negative tax.
        larger_share = np.clip(
            max_(modified_income, spouse_income) / max_(1, combined_income), 0, 1
        )
        rounded_share = np.floor(larger_share * 1_000 + 0.5) / 1_000
        share = where(
            modified_income >= spouse_income, rounded_share, 1 - rounded_share
        )
        return where(separate, where(paired, combined_tax * share, 0), individual_tax)
