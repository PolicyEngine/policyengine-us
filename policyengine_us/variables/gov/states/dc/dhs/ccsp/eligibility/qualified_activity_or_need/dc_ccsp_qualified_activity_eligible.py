from policyengine_us.model_api import *


def _continuing_job_search(person, period, parameters, pending):
    # DC CCDF plan §2.5.3(a). Each approved month connects to the
    # previous one, including the initial determination. Check earlier
    # determinations first so overlapping searches reuse cached eligibility.
    candidates = []
    while pending.any():
        pending = pending & person.spm_unit.any(
            person("dc_ccsp_child_in_approved_period", period)
        )
        if not pending.any():
            break
        period = period.offset(-1)
        eligibility = parameters(period).gov.states.dc.dhs.ccsp.eligibility
        if not eligibility.unemployment_compensation_qualifies:
            break
        search = pending & person("dc_ccsp_unemployment_job_search_eligible", period)
        if search.any():
            candidates.append((period, search))

    continuing = np.zeros(person.count, dtype=bool)
    for month, search in reversed(candidates):
        continuing |= search & person.spm_unit("dc_ccsp_eligible", month)
    return continuing


class dc_ccsp_qualified_activity_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = (
        "Eligible for DC Child Care Subsidy Program (CCSP) due to qualified activity"
    )
    definition_period = MONTH
    defined_for = StateCode.DC
    reference = (
        "https://osse.dc.gov/sites/default/files/dc/sites/osse/publication/attachments/DC%20Child%20Care%20Subsidy%20Program%20Policy%20Manual.pdf#page=9",
        "https://osse.dc.gov/sites/default/files/dc/sites/osse/publication/attachments/DC%20Child%20Care%20Subsidy%20Program%20Policy%20Manual.pdf#page=10",
        "https://osse.dc.gov/sites/default/files/dc/sites/osse/publication/attachments/CCDF%20FFY%202025-2027%20For%20District%20of%20Columbia.pdf#page=44",
    )

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        caregiver = person("dc_ccsp_caregiver", period)
        is_working = (
            (person("employment_income", period) > 0)
            | (person("self_employment_income", period) > 0)
            | (person("sstb_self_employment_income", period) > 0)
        )
        studying = person("is_full_time_student", period) | person(
            "is_part_time_college_student", period.this_year
        )
        qualified_job_search = person(
            "dc_ccsp_unemployment_job_search_eligible", period
        )
        # Manual §2.4.1.4. Use enrollment because the benefit amount
        # depends on child care costs after this subsidy.
        enrolled = person.spm_unit("is_tanf_enrolled", period)
        pending = caregiver & ~(is_working | studying | enrolled | qualified_job_search)
        continuing = _continuing_job_search(person, period, parameters, pending)
        return ~spm_unit.any(pending & ~continuing)
