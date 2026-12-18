from policyengine_us.model_api import *


class pa_taxable_income_share(Variable):
    value_type = float
    entity = Person
    label = "Each spouse's share of Pennsylvania taxable income"
    unit = "/1"
    documentation = (
        "The head's or spouse's own Pennsylvania taxable income over both "
        "spouses' own income, or all of it for the head when neither spouse "
        "has any. Line 9 income and 529 plan amounts that the model records "
        "only for the tax unit are shared out this way. The inputs don't "
        "record who owns them, so the split is a model allocation."
    )
    definition_period = YEAR
    reference = (
        # 2025 PA-40 IN, Line 10: the income "that would be calculated had
        # the taxpayer or spouse filed separately"
        "https://www.pa.gov/content/dam/copapwp-pagov/en/revenue/documents/formsandpublications/formsforindividuals/pit/documents/2025/2025_pa-40in.pdf#page=21",
    )
    defined_for = StateCode.PA

    def formula(person, period, parameters):
        own = person("pa_taxable_income_filed_separately", period)
        total_own = person.tax_unit.project(person.tax_unit.sum(own))
        is_head = person("is_tax_unit_head", period)
        has_own = total_own > 0
        return where(has_own, own / where(has_own, total_own, 1), is_head)
