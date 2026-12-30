from policyengine_us.model_api import *


class ma_commonhealth_child_medicaid_premium(Variable):
    value_type = float
    entity = TaxUnit
    definition_period = YEAR
    unit = USD
    defined_for = StateCode.MA
    label = "Annual CommonHealth child premiums billed through Medicaid"
    reference = "https://www.medicaid.gov/medicaid/section-1115-demonstrations/downloads/ma-masshealth-wftc-overlay-09252026.pdf#page=49"

    def formula_2026(tax_unit, period, parameters):
        person = tax_unit.members
        if not person("ma_commonhealth_child_eligible", period).any():
            return 0
        total = 0
        for month in period.get_subperiods(MONTH):
            category = person("medicaid_category_monthly", month)
            covered = category == category.possible_values.MA_COMMONHEALTH_CHILD
            premium = person("ma_commonhealth_child_premium", month)
            total = total + tax_unit.sum(covered * premium)
        return total
