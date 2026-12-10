from policyengine_us.model_api import *


class ia_ui_dependents(Variable):
    value_type = int
    entity = Person
    label = "Iowa UI qualifying dependents"
    definition_period = YEAR
    defined_for = StateCode.IA
    reference = (
        "https://www.legis.iowa.gov/docs/code/2026/96.3.pdf",
        "https://www.legis.iowa.gov/docs/code/2026/422.12.pdf",
    )

    def formula(person, period, parameters):
        tax_unit = person.tax_unit
        tax_dependents = tax_unit.sum(tax_unit.members("is_tax_unit_dependent", period))
        is_head = person("is_tax_unit_head", period)
        is_married = tax_unit("tax_unit_married", period)
        spouse_wages = person("ia_ui_spouse_gross_weekly_wages", period)
        p = parameters(period).gov.states.ia.iwd.unemployment_insurance.dependents
        spouse_qualifies = is_married & (spouse_wages <= p.spouse_weekly_wage_limit)
        return where(is_head, min_(tax_dependents + spouse_qualifies, p.cap), 0)
