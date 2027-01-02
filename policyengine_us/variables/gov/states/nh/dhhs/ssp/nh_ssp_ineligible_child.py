from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_is_married,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.status._ssi_parental_deeming_child import (
    entered_18_earlier,
)
from policyengine_us.variables.gov.states.nh.dhhs.ssp._nh_anb_child import (
    nh_anb_child,
)


class nh_ssp_ineligible_child(Variable):
    value_type = bool
    entity = Person
    label = "New Hampshire adult assistance ineligible child"
    definition_period = MONTH
    defined_for = StateCode.NH
    reference = "https://gc.nh.gov/rules/state_agencies/he-w600.html"
    documentation = (
        "An unmarried sibling outside ANB whom New Hampshire counts when it "
        "allocates parental income: under 18, or under 20 while a full-time "
        "student in a secondary school or equivalent training. An older "
        "college student gets no allocation."
    )

    # The sibling age limits first have values on April 4, 2012.
    def formula_2012_05_01(person, period, parameters):
        p = parameters(period).gov.states.nh.dhhs.ssp.ineligible_child
        year = period.this_year
        age = person("age_in_month", period)
        # He-W 652.03(h)(1): a sibling "under the age of 20 if a full-time
        # student in a secondary school", including equivalent vocational or
        # technical training. is_in_secondary_school covers that training.
        secondary_student = (
            person("is_full_time_student", year)
            & person("is_in_secondary_school", year)
            & (age < p.secondary_student_age_limit)
        )
        under_limit = age < p.age_limit
        under_limit = under_limit & ~entered_18_earlier(person, period, under_limit)
        in_scope = under_limit | secondary_student
        return in_scope & ~_ssi_is_married(person, year) & ~nh_anb_child(person, period)
