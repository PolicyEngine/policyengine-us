from policyengine_us.model_api import *
from policyengine_us.variables.household.expense.childcare.shares_childcare_bill import (
    older_child_shares_bill,
)


class tn_ccap_eligible_child(Variable):
    value_type = bool
    entity = Person
    label = "Eligible child for Tennessee CCAP"
    definition_period = MONTH
    defined_for = StateCode.TN
    reference = (
        "https://www.ecfr.gov/current/title-45/section-98.20",
        "https://www.ecfr.gov/current/title-45/section-98.2",
        "https://www.tn.gov/content/dam/tn/human-services/documents/CCDF%20State%20Plan%20FFY%202025-2027%20Tennessee.pdf#page=23",
        "https://www.tn.gov/content/dam/tn/human-services/documents/CCDF%20State%20Plan%20FFY%202025-2027%20Tennessee.pdf#page=24",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.tn.dhs.ccap.eligibility
        age = person("age", period.this_year)
        is_disabled = person("is_disabled", period.this_year)
        # State Plan 2.2.1(b)-(c) sets the upper age at 18 for both
        # incapacity and court supervision: children qualify through age 18.
        under_court_supervision = person("is_under_court_supervision", period.this_year)
        age_eligible = where(
            is_disabled | under_court_supervision,
            age <= p.special_needs_age_limit,
            age < p.child_age_limit,
        )
        # A spouse or partner alone cannot act as the parent. Preserve cases
        # with no older adult or a possible guardian who is also eighteen.
        at_eighteen = age == 18
        if at_eighteen.any():
            has_caretaker = older_child_shares_bill(
                person, period.this_year, parameters
            )
            spouse_only = (
                at_eighteen
                & ~has_caretaker
                & person.spm_unit.any(age >= 19)
                & (person.spm_unit.sum(at_eighteen) == 1)
            )
            age_eligible = age_eligible & ~spouse_only
        immigration_eligible = person(
            "is_ccdf_immigration_eligible_child", period.this_year
        )
        return age_eligible & immigration_eligible
