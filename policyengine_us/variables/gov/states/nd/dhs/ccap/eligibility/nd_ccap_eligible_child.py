from datetime import date

from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person.immigration_status import (
    ImmigrationStatus,
)


class nd_ccap_eligible_child(Variable):
    value_type = bool
    entity = Person
    label = "North Dakota CCAP eligible child"
    definition_period = MONTH
    defined_for = StateCode.ND
    reference = (
        "https://www.nd.gov/dhs/policymanuals/40028/40028.htm",
        "https://www.nd.gov/dhs/policymanuals/40028/Content/ML/2025/CCAP%20ML%203909%20Effective%20May.1.2025.pdf#page=3",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.nd.dhs.ccap.eligibility
        age = person("age", period.this_year)
        # 400-28-35-02 (ML 3909 p.3): a child 13 to under 19 is eligible if
        # physically or mentally incapable of self-care (the incapacity and
        # disability inputs proxy medical verification) or "in need of
        # supervised care as specified in a court order". We treat the order's
        # content as a verification detail and use the single court-supervision
        # input, so the model may overstate eligibility for a supervised child
        # whose order does not specify supervised care. "Under age 19" runs
        # through the month of the 19th birthday, which annual age cannot
        # resolve.
        is_disabled = person("is_disabled", period.this_year)
        court_supervision = person("is_under_court_supervision", period.this_year)
        age_limit = where(
            is_disabled | court_supervision,
            p.disabled_child_age_limit,
            p.child_age_limit,
        )
        age_eligible = age < age_limit
        if period.start.date >= date(2025, 5, 1):
            # ML 3909 p. 3. Annual age cannot establish age at review or
            # the birthday month. Only a confirmation for this month counts.
            extension = person("nd_ccap_age_extension", period)
            status = extension.possible_values
            years_past_limit = np.floor(age) - p.child_age_limit
            continuing = (years_past_limit == 0) & (
                extension == status.CONTINUING_AT_13
            )
            birthday = (years_past_limit == 1) & (extension == status.BIRTHDAY_MONTH_14)
            incapable = person("is_incapable_of_self_care", period.this_year)
            age_eligible = (
                age_eligible
                | continuing
                | birthday
                | (incapable & (age < p.disabled_child_age_limit))
            )
        # The child (not the caretaker) must be a United States citizen or an
        # alien lawfully admitted for permanent residence (400-28-50-25). This
        # is narrower than the federal CCDF immigration test, so we do not
        # reuse is_ccdf_immigration_eligible_child.
        immigration_status = person("immigration_status", period.this_year)
        immigration_eligible = (immigration_status == ImmigrationStatus.CITIZEN) | (
            immigration_status == ImmigrationStatus.LEGAL_PERMANENT_RESIDENT
        )
        return age_eligible & immigration_eligible
