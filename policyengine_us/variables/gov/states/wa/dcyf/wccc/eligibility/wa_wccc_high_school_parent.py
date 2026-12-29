from policyengine_us.model_api import *
from policyengine_us.tools.parameters import FIRST_MODELED_YEAR


class wa_wccc_high_school_parent(Variable):
    value_type = bool
    entity = Person
    label = "Parent attending high school or qualifying equivalency training for Washington WCCC"
    definition_period = MONTH
    defined_for = StateCode.WA
    reference = "https://app.leg.wa.gov/RCW/default.aspx?cite=43.216.814"

    def formula(person, period, parameters):
        year = period.this_year
        p = parameters(period).gov.states.wa.dcyf.wccc.eligibility.income
        parent = person("is_parent", year)
        # When no family links are available, retain the model's caregiver proxy.
        known_parent = person.spm_unit.any(parent)
        caregiver = parent | (
            ~known_parent & person("is_tax_unit_head_or_spouse", year)
        )
        age = person("age", year)
        # Impute high school from K-12 attendance starting at typical ninth
        # grade age. This is not a statutory minimum. Callers can supply
        # wa_wccc_high_school_parent directly when actual status is known.
        typical_ninth_grade_age = 14
        k12 = person("is_in_k12_school", year)
        secondary = person("is_in_secondary_school", year)
        high_school = k12 & ((age >= typical_ninth_grade_age) | secondary)
        if period.start.year < FIRST_MODELED_YEAR:
            # The age limit for equivalency training has no value before then.
            return caregiver & high_school
        equivalency = ~k12 & secondary & (age <= p.equivalency_age_limit)
        return caregiver & (high_school | equivalency)
