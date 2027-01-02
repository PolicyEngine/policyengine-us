from policyengine_us.model_api import *
from policyengine_us.tools.own_entries import reported
from policyengine_us.variables.gov.states.ok.dhs.tanf.eligibility.ok_tanf_assistance_unit_size import (
    _pregnant_without_child_in_case,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    is_parent_of_child_in_spm_unit,
)


class ok_tanf_is_payable_adult(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Oklahoma TANF adult assistance unit member"
    documentation = (
        "A member of the case who is past the age limit for children. A "
        "parent under that age and a pregnant recipient without another "
        "child in the case count as adults too."
    )
    reference = (
        # State Plan, PDF pages 5, 26
        "https://oklahoma.gov/content/dam/ok/en/okdhs/documents/okdhs-pdf-library/adult-and-family-services/OklahomaTANFPlan.pdf#page=5",
        # OAC 340:10-3-56(a)(1)(C)(ii) and 340:10-3-59(d) and (e)
        "https://www.law.cornell.edu/regulations/oklahoma/OAC-340-10-3-56",
        "https://www.law.cornell.edu/regulations/oklahoma/OAC-340-10-3-59",
        "https://oklahoma.gov/content/dam/ok/en/okdhs/documents/okdhs-pdf-library/policy/proposed-policy/2024-perms/24-10%20tanf%20circulation.pdf#page=22",
    )
    defined_for = StateCode.OK

    def formula(person, period, parameters):
        year = period.this_year
        member = person("ok_tanf_is_assistance_unit_member", period)
        full_time_secondary = person("is_in_secondary_school", year) & (
            person("is_full_time_student", year)
            | ~reported(person, "is_full_time_student", year)
        )
        age_limit = parameters(period).gov.hhs.tanf.cash.eligibility.age_limit
        past_limit = person("age", year) >= where(
            full_time_secondary, age_limit.student, age_limit.non_student
        )
        # A birth month settles the month in which the child's years end.
        child = person("ok_tanf_is_dependent_child", period)
        birth_month = person("ok_tanf_birth_month", year)
        month_known = (birth_month >= 1) & (birth_month <= 12)
        is_adult = where(month_known, ~child, past_limit)
        minor_parent = is_parent_of_child_in_spm_unit(person, year, child)
        pregnant = _pregnant_without_child_in_case(person, period)
        return member & (is_adult | minor_parent | pregnant)
