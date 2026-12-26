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
        "https://www.legislature.maine.gov/statutes/26/title26sec1043.html",
        "https://www.legislature.maine.gov/statutes/39-A/title39-Asec102.html",
        "https://www.maine.gov/sos/sites/maine.gov.sos/files/inline-files/172c008-2024-045%20%28AMD%29.doc",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.me.dol.unemployment_insurance
        tax_unit = person.tax_unit
        # A parent claims benefits when monetarily eligible, unemployed past
        # the waiting week, and earning less than the WBA plus the excess
        # earnings cap. The test reads inputs, not me_ui_weekly_payable,
        # which depends on this variable.
        wba = person("me_ui_weekly_benefit_amount", period)
        eligible = person("me_ui_monetarily_eligible", period)
        weeks = person("weeks_unemployed", period)
        earnings = person("me_ui_gross_weekly_earnings", period)
        claiming = (
            eligible
            & (weeks > p.waiting_weeks)
            & (earnings < wba + p.partial.excess_earnings_cap)
        )
        # Only one parent may claim a child for a week. The head gets the
        # allowance when claiming; otherwise a claiming spouse does. When both
        # claim, the rule picks the parent who filed first, which the model
        # cannot see, so the head gets it.
        head = person("is_tax_unit_head", period)
        spouse = person("is_tax_unit_spouse", period)
        head_claiming = tax_unit.any(head & claiming)
        claimant = where(head_claiming, head, spouse & claiming)
        return where(
            claimant,
            child_allowance(person, period, p),
            0,
        )


def child_allowance(person, period, p):
    tax_unit = person.tax_unit
    wba = person("me_ui_weekly_benefit_amount", period)
    age = person("age", period)
    dependent = person("is_tax_unit_dependent", period)
    student = person("is_full_time_student", period)
    qualifying = dependent & (
        (age < p.dependents.child_age_limit)
        | (student & (age < p.dependents.student_age_limit))
    )
    count = tax_unit.sum(qualifying)
    return min_(count * p.dependents.amount, wba * p.dependents.wba_cap)
