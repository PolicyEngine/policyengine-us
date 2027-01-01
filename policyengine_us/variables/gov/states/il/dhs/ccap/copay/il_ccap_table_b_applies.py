from policyengine_us.model_api import *
from policyengine_us.tools.ltss_inputs import monthly_age_entered_in_month
from policyengine_us.variables.gov.states.il.dhs.ccap.rates.il_ccap_care_duration import (
    ILCCAPCareDuration,
)


class il_ccap_table_b_applies(Variable):
    value_type = bool
    entity = SPMUnit
    definition_period = MONTH
    label = "Illinois CCAP Table B copayment applies"
    documentation = (
        "Table B applies from September through May when every child in care "
        "is school age and approved for part-day care. The minimum age "
        "uses September of that school year when that age is entered. "
        "Without it, the age in the month of care decides, so a child who is "
        "still younger than 5 in that month keeps Table A."
    )
    defined_for = StateCode.IL
    reference = (
        "https://www.dhs.state.il.us/page.aspx?item=54862",
        "https://www.dhs.state.il.us/OneNetLibrary/27897/documents/Forms/443455B%20CCAP%20Income%20and%20Copay%20Chart%20Eff%207.1.25.pdf#page=5",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.il.dhs.ccap.copay.table_b
        # The school-year window wraps the calendar year end, running from
        # September through May.
        month = period.start.month
        in_school_year = (month >= p.start_month) | (month <= p.end_month)
        person = spm_unit.members
        eligible_child = person("il_ccap_eligible_child", period)
        duration = person("il_ccap_care_duration", period)
        role = person("il_ccap_resolved_family_role", period.this_year)
        in_care = (
            eligible_child
            & (duration != ILCCAPCareDuration.NONE)
            & (role != role.possible_values.OUTSIDE)
        )
        service_age = person("age_in_month", period)
        # IDHS 04.02.01 I.F anchors the minimum age to September.
        months_since_september = (month - int(p.start_month)) % MONTHS_IN_YEAR
        september = period.offset(-months_since_september, MONTH)
        # Without an entered September age, use the age in the month of care. A
        # child who is still younger than 5 then was younger in September too.
        # For one who has turned 5 by then, the entries don't say when.
        reported = monthly_age_entered_in_month(person, september)
        cutoff_age = where(reported, person("age_in_month", september), service_age)
        enrolled_in_school = person("is_in_k12_school", period.this_year)
        school_age = (
            (cutoff_age >= p.school_age.minimum)
            & (service_age <= p.school_age.maximum)
            & enrolled_in_school
        )
        part_day = duration == ILCCAPCareDuration.PART_DAY
        non_qualifying_care = in_care & ~(school_age & part_day)
        any_child_in_care = spm_unit.any(in_care)
        all_school_age_part_day = spm_unit.sum(non_qualifying_care) == 0
        return in_school_year & any_child_in_care & all_school_age_part_day
