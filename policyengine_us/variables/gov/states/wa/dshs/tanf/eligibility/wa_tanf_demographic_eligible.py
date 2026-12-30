from policyengine_us.model_api import *


def get_wa_too_old_for_part_time_school(person, period, parameters):
    """Whether somebody is 18 or older and goes to school only part time.

    The federal test asks an 18-year-old only for secondary school. WAC
    388-404-0005(1)(b) asks for full-time attendance as well. A student with a
    disability can still get SFA under subsection (3)(a). By the department's
    manual, eligibility ends on the last day of the month of the 18th birthday. So
    the student has to be 18 in the month before, too.
    """
    year = period.this_year
    part_time = person("wa_tanf_attends_school_part_time", year)
    if not np.any(part_time):
        return part_time
    p = parameters(period).gov.hhs.tanf.cash.eligibility.age_limit
    return (
        (person("age_in_month", period) >= p.non_student)
        & (person("age_in_month", period.last_month) >= p.non_student)
        & part_time
        & ~person("is_disabled", year)
        & ~person("is_pregnant", period)
    )


class wa_tanf_demographic_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Has a child or a pregnant member for Washington TANF and SFA"
    documentation = (
        "An 18-year-old counts as a child while in secondary school full time. "
        "The model assumes full-time attendance. Enter "
        "wa_tanf_attends_school_part_time for a student who attends less. The month "
        "of the 18th birthday still counts. To show it, enter monthly_age for that "
        "month and for the month before. For a birthday in January that is December "
        "of the year before."
    )
    definition_period = MONTH
    defined_for = StateCode.WA
    reference = (
        "https://app.leg.wa.gov/wac/default.aspx?cite=388-400-0005",
        "https://app.leg.wa.gov/wac/default.aspx?cite=388-404-0005",
        # Eligibility lasts through the month in which the child turns 18.
        "https://www.dshs.wa.gov/age-requirements",
    )

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        too_old = get_wa_too_old_for_part_time_school(person, period, parameters)
        if not np.any(too_old):
            return spm_unit("is_demographic_tanf_eligible", period)
        qualifies = person("is_person_demographic_tanf_eligible", period)
        only_too_old = spm_unit.any(qualifies & too_old) & ~spm_unit.any(
            qualifies & ~too_old
        )
        return spm_unit("is_demographic_tanf_eligible", period) & ~only_too_old
