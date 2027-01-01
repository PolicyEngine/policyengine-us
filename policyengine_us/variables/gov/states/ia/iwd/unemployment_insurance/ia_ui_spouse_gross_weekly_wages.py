from policyengine_us.model_api import *


class ia_ui_spouse_gross_weekly_wages(Variable):
    value_type = float
    entity = Person
    label = "Iowa UI claimant spouse gross weekly wages before the claim"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.IA
    documentation = (
        "Defaults to the other head or spouse's annual employment income "
        "divided by 52. Iowa tests the spouse's gross wages in the calendar "
        "week before the claim's effective date; supply that amount to "
        "override the default."
    )
    reference = (
        "https://www.legis.iowa.gov/docs/code/2026/96.3.pdf",
        "https://www.legis.iowa.gov/docs/iac/chapter/871.24.pdf#page=5",
    )

    def formula(person, period, parameters):
        is_filer = person("is_tax_unit_head_or_spouse", period)
        filer_income = person("employment_income", period) * is_filer
        other_filer_income = person.tax_unit.sum(filer_income) - filer_income
        return where(is_filer, other_filer_income, 0) / WEEKS_IN_YEAR
