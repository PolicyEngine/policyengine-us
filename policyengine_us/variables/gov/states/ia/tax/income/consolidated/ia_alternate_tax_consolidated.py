from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ia.tax.income._separate_filers import (
    older_spouse_age,
    separate_filer_spouse_income,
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
        "https://www.legis.iowa.gov/docs/iac/chapter/701.301.pdf",
    )
    defined_for = "ia_income_tax_base_applies"

    def formula(tax_unit, period, parameters):
        modified_income = tax_unit("ia_modified_income", period)
        separate, spouse = separate_filers(tax_unit, period)
        p = parameters(period).gov.states.ia.tax.income.alternate_tax
        senior = older_spouse_age(tax_unit, period, spouse) >= p.elderly_age
        deduction = where(senior, p.deduction.elderly, p.deduction.nonelderly)
        individual_tax = max_(0, modified_income - deduction) * p.rate

        # The instructions refuse a separate filer the alternate tax only when
        # the spouse's income is not given (2025 IA 1040, page 12).
        spouse_income = separate_filer_spouse_income(tax_unit, period, spouse)
        reported = np.isfinite(spouse_income)
        combined_income = modified_income + where(reported, spouse_income, 0)
        combined_tax = max_(0, combined_income - deduction) * p.rate
        # Iowa Admin. Code r. 701-301.9 and 701-301.15 split the tax by each
        # spouse's share of combined income. Combined income exceeds the
        # deduction whenever there is tax to split. A loss can give a spouse a
        # negative share.
        share = modified_income / max_(1, combined_income)
        return where(separate, where(reported, combined_tax * share, 0), individual_tax)
