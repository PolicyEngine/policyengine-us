from policyengine_us.model_api import *


class pa_529_plan_deduction_allowed(Variable):
    value_type = float
    entity = Person
    label = "Pennsylvania 529 plan deduction each taxpayer can take against income"
    unit = USD
    documentation = (
        "Each taxpayer's part of pa_529_plan_deduction, limited to the income "
        "that taxpayer would report on a separate return. The tax unit's "
        "deduction is shared out as each taxpayer's own capped contributions "
        "are, or as pa_taxable_income_share sets out when neither has any, "
        "so a value entered directly for the tax unit still counts."
    )
    definition_period = YEAR
    reference = (
        # 2025 PA-40 IN, Line 10: a joint return's deduction for each spouse
        # can't exceed that spouse's separately calculated income.
        "https://www.pa.gov/content/dam/copapwp-pagov/en/revenue/documents/formsandpublications/formsforindividuals/pit/documents/2025/2025_pa-40in.pdf#page=21",
    )
    defined_for = StateCode.PA

    def formula(person, period, parameters):
        own = person("pa_529_plan_deduction_person", period)
        total_own = person.tax_unit.project(person.tax_unit.sum(own))
        unit_deduction = person.tax_unit("pa_529_plan_deduction", period)
        income_share = person("pa_taxable_income_share", period)
        has_own = total_own > 0
        share = where(has_own, own / where(has_own, total_own, 1), income_share)
        income = person("pa_taxable_income_attributed", period)
        return min_(unit_deduction * share, max_(income, 0))
