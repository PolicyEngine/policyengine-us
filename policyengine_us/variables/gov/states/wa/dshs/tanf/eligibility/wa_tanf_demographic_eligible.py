from policyengine_us.model_api import *


class wa_tanf_demographic_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Has a child or a pregnant member for Washington TANF and SFA"
    documentation = (
        "An 18-year-old counts as a child while in secondary school full time. "
        "The model assumes full-time attendance until is_full_time_student is "
        "entered. Once it is entered for one person, enter it for every student "
        "in the run."
    )
    definition_period = MONTH
    defined_for = StateCode.WA
    reference = (
        "https://app.leg.wa.gov/wac/default.aspx?cite=388-400-0005",
        "https://app.leg.wa.gov/wac/default.aspx?cite=388-404-0005",
    )

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        year = period.this_year
        p = parameters(period).gov.hhs.tanf.cash.eligibility.age_limit
        # The federal test asks an 18-year-old only for secondary school.
        # WAC 388-404-0005(1)(b) asks for full-time attendance as well. A student
        # with a disability can still get SFA under subsection (3)(a).
        part_time = has_input_for_period(
            person.simulation, "is_full_time_student", year
        ) & ~person("is_full_time_student", year)
        too_old = (
            (person("age_in_month", period) >= p.non_student)
            & part_time
            & ~person("is_disabled", year)
            & ~person("is_pregnant", period)
        )
        qualifies = person("is_person_demographic_tanf_eligible", period)
        only_too_old = spm_unit.any(qualifies & too_old) & ~spm_unit.any(
            qualifies & ~too_old
        )
        return spm_unit("is_demographic_tanf_eligible", period) & ~only_too_old
