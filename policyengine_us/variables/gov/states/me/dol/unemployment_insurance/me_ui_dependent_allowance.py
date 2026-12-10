from policyengine_us.model_api import *


class me_ui_dependent_allowance(Variable):
    value_type = float
    entity = Person
    label = "Maine UI weekly dependent allowance"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.ME
    reference = (
        "https://www.legislature.maine.gov/statutes/26/title26sec1191.html",
        "https://www.maine.gov/sos/sites/maine.gov.sos/files/inline-files/172c008-2024-045%20%28AMD%29.doc",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.me.dol.unemployment_insurance.dependents
        tax_unit = person.tax_unit
        ages = tax_unit.members("age", period)
        dependents = tax_unit.members("is_tax_unit_dependent", period)
        qualifying = dependents & (ages < p.student_age_limit)
        count = tax_unit.sum(qualifying)
        count = where(person("is_tax_unit_head", period), count, 0)
        wba = person("me_ui_weekly_benefit_amount", period)
        return min_(count * p.amount, wba * p.wba_cap)
