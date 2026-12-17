from policyengine_us.model_api import *


class pa_taxable_income_attributed(Variable):
    value_type = float
    entity = Person
    label = "Pennsylvania taxable income attributed to each spouse"
    unit = USD
    documentation = (
        "The head's or spouse's own Pennsylvania taxable income, plus a share "
        "of any line 9 income the model records only for the tax unit, such "
        "as pa_other_additions or a line 9 amount entered directly. That share "
        "follows each spouse's own income, or goes to the head when neither "
        "spouse has any. The inputs don't record who owns that income, so the "
        "split is a model allocation."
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
        line_9 = person.tax_unit("pa_total_taxable_income", period)
        unattributed = max_(0, line_9 - total_own)
        is_head = person("is_tax_unit_head", period)
        has_own = total_own > 0
        share = where(has_own, own / where(has_own, total_own, 1), is_head)
        return own + unattributed * share
