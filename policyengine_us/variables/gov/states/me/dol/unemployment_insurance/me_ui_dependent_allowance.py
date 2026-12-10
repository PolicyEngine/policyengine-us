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
        "https://www.legislature.maine.gov/statutes/39-A/title39-Asec102.html",
        "https://www.maine.gov/sos/sites/maine.gov.sos/files/inline-files/172c008-2024-045%20%28AMD%29.doc",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.me.dol.unemployment_insurance.dependents
        tax_unit = person.tax_unit
        age = person("age", period)
        dependent = person("is_tax_unit_dependent", period)
        student = person("is_full_time_student", period)
        qualifying = dependent & (
            (age < p.child_age_limit) | (student & (age < p.student_age_limit))
        )
        count = tax_unit.sum(qualifying)
        # Only one parent may claim a child for a week. The head claims when
        # monetarily eligible; otherwise an eligible spouse claims. When both
        # qualify, the rule picks the parent who filed first, which the model
        # cannot see, so the head claims.
        eligible = person("me_ui_monetarily_eligible", period)
        head = person("is_tax_unit_head", period)
        spouse = person("is_tax_unit_spouse", period)
        head_eligible = tax_unit.any(head & eligible)
        claimant = where(head_eligible, head, spouse & eligible)
        wba = person("me_ui_weekly_benefit_amount", period)
        return where(claimant, min_(count * p.amount, wba * p.wba_cap), 0)
