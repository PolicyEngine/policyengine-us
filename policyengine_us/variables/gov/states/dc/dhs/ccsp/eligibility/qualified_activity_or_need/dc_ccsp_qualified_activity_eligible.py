from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.dc.dhs.ccsp.eligibility.qualified_activity_or_need.dc_ccsp_caregiver import (
    caregiver_matches,
    children_in_care,
    FIRST_MODELED_YEAR,
)


def _continues_after_job_search(person, period, parameters):
    """Whether an earlier job search still counts in the same approval.

    A caregiver who met the test through DC unemployment benefits meets it in
    the following months of the approval, from month to month. The months are
    worked out from the earliest to the latest, so each one finds the results
    of the months before it.
    """
    unit = person.spm_unit
    search = "dc_ccsp_unemployment_job_search_eligible"
    child_approved = "dc_ccsp_child_in_approved_period"
    month = period
    approved = {month: person(child_approved, month)}
    while approved[month].any():
        previous = month.offset(-1)
        p = parameters(previous).gov.states.dc.dhs.ccsp.eligibility
        if not p.unemployment_compensation_qualifies:
            break
        month = previous
        approved[month] = person(child_approved, month)
    continues = np.zeros(person.count, dtype=bool)
    while month != period:
        searched = person(search, month)
        if searched.any():
            continues |= searched & unit("dc_ccsp_eligible", month)
        month = month.offset(1)
        continues &= unit.any(approved[month])
    return continues


class dc_ccsp_qualified_activity_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = (
        "Eligible for DC Child Care Subsidy Program (CCSP) due to qualified activity"
    )
    definition_period = MONTH
    defined_for = StateCode.DC
    reference = (
        # PDF pages 9, 10 and 30
        "https://osse.dc.gov/sites/default/files/dc/sites/osse/publication/attachments/DC%20Child%20Care%20Subsidy%20Program%20Policy%20Manual.pdf#page=9",
        "https://osse.dc.gov/sites/default/files/dc/sites/osse/publication/attachments/CCDF%20FFY%202025-2027%20For%20District%20of%20Columbia.pdf#page=44",
    )

    def formula(spm_unit, period, parameters):
        return spm_unit.any(spm_unit.members("dc_ccsp_child_activity", period))


class dc_ccsp_child_activity(Variable):
    value_type = bool
    entity = Person
    label = "Caregivers meet the activity test for DC child care subsidies"
    definition_period = MONTH
    defined_for = StateCode.DC

    def formula(person, period, parameters):
        caregiver = person("dc_ccsp_caregiver", period)
        # Each kind of work counts by itself, so a business loss doesn't cancel
        # a job. A loss alone doesn't show work.
        is_working = (
            (person("employment_income", period) > 0)
            | (person("self_employment_income", period) > 0)
            | (person("sstb_self_employment_income", period) > 0)
        )
        # Manual 2.4.1.2 lists postsecondary programs without a number of hours.
        is_student = person("is_full_time_student", period) | person(
            "is_part_time_college_student", period.this_year
        )
        # Manual 2.4.1.4: TANF recipients meet the qualifying activity by
        # receiving TANF. The calculated TANF amount depends on child care costs
        # after this subsidy, so read only enrollment.
        receives_tanf = person.spm_unit("is_tanf_enrolled", period)
        qualified_job_search = person(
            "dc_ccsp_unemployment_job_search_eligible", period
        ) | _continues_after_job_search(person, period, parameters)
        ineligible_parent = caregiver & ~(
            is_working | is_student | receives_tanf | qualified_job_search
        )
        family_passes = ~person.spm_unit.any(ineligible_parent)
        if period.start.year < FIRST_MODELED_YEAR:
            return family_passes
        settled, blocked = caregiver_matches(person, period, ineligible_parent)
        return where(
            settled, children_in_care(person, period) & ~blocked, family_passes
        )
