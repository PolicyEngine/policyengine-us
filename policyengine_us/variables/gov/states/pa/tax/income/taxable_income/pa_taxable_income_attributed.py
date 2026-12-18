from policyengine_us.model_api import *


class pa_taxable_income_attributed(Variable):
    value_type = float
    entity = Person
    label = "Pennsylvania taxable income attributed to each spouse"
    unit = USD
    documentation = (
        "The head's or spouse's part of line 9, total Pennsylvania taxable "
        "income, split as pa_taxable_income_share sets out. When line 9 is "
        "the sum of the spouses' own incomes, each spouse gets their own "
        "income. Line 9 income the model records only for the tax unit, such "
        "as pa_other_additions, and a line 9 amount entered directly are "
        "shared in proportion to own income."
    )
    definition_period = YEAR
    reference = (
        # 2025 PA-40 IN, Line 10: the income "that would be calculated had
        # the taxpayer or spouse filed separately"
        "https://www.pa.gov/content/dam/copapwp-pagov/en/revenue/documents/formsandpublications/formsforindividuals/pit/documents/2025/2025_pa-40in.pdf#page=21",
    )
    defined_for = StateCode.PA

    def formula(person, period, parameters):
        line_9 = person.tax_unit("pa_total_taxable_income", period)
        return line_9 * person("pa_taxable_income_share", period)
