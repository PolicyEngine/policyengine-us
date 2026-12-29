from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.me.dhhs.tanf.me_tanf_is_assistance_unit_member import (
    counts_income,
)


class me_tanf_earned_income_after_disregard_person(Variable):
    value_type = float
    entity = Person
    label = "Maine TANF earned income after disregard per person"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://www.mainelegislature.org/legis/statutes/22/title22sec3762.html",
        "https://www.law.cornell.edu/regulations/maine/10-144-C-M-R-ch-331",
        # 10-144 C.M.R. Ch. 331, Ch. IV, Section E(4)
        "https://www1.maine.gov/dhhs/sites/maine.gov.dhhs/files/rule-2024-10/TANF%20120A%20Rule%20Pages%20%28TC%29.pdf#page=9",
    )
    defined_for = StateCode.ME

    def formula(person, period, parameters):
        # Per 22 M.R.S. Section 3762(3)(B)(7-D)(c):
        # Each individual who is employed is eligible for:
        # i. $108 flat deduction; and
        # ii. 50% disregard of remaining earnings
        p = parameters(period).gov.states.me.dhhs.tanf.earned_income

        gross_earned = person("tanf_gross_earned_income", period)

        # Apply flat deduction first
        after_flat = max_(gross_earned - p.flat_deduction, 0)

        # Apply percentage disregard (50% excluded = 50% counted)
        counted = after_flat * (1 - p.percentage_disregard)
        return where(counts_income(person, period), counted, 0)
