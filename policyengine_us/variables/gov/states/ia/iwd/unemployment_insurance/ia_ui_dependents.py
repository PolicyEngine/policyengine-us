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
        # PDF pages 4-5
        "https://www.legis.iowa.gov/docs/iac/chapter/871.24.pdf#page=4",
    )

    # NOTE: Iowa bars claiming the same dependent on two concurrent benefit
    # years, and a spouse who lists the claimant as a dependent. When both
    # spouses claim at once, the model counts the dependents for each.

    def formula(person, period, parameters):
        tax_unit = person.tax_unit
        tax_dependents = tax_unit.sum(tax_unit.members("is_tax_unit_dependent", period))
        # Both spouses claim the dependents on a joint return, so either
        # filer counts them.
        is_filer = person("is_tax_unit_head_or_spouse", period)
        is_married = tax_unit("tax_unit_married", period)
        spouse_wages = person("ia_ui_spouse_gross_weekly_wages", period)
        p = parameters(period).gov.states.ia.iwd.unemployment_insurance.dependents
        spouse_qualifies = is_married & (spouse_wages <= p.spouse_weekly_wage_limit)
        return where(is_filer, min_(tax_dependents + spouse_qualifies, p.cap), 0)
