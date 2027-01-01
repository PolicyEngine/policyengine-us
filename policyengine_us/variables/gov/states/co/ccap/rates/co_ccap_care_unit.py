from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.co.ccap.rates.co_ccap_adams_after_school_authorization import (
    AdamsAfterSchoolAuthorization,
)
from policyengine_us.variables.gov.states.co.ccap.rates.co_ccap_daily_rate import (
    adams_after_school,
)

# The full-time unit pays the full-time daily rate itself.
FULL_TIME_UNIT = 1


class co_ccap_care_unit(Variable):
    value_type = float
    entity = Person
    unit = "/1"
    definition_period = MONTH
    label = "Colorado Child Care Assistance Program share of the full-time daily rate for the child's hours"
    defined_for = StateCode.CO
    reference = (
        # 8 CCR 1403-1 3.130(C), PDF page 119.
        "https://www.sos.state.co.us/CCR/GenerateRulePdf.do?ruleVersionId=12658&fileName=8%20CCR%201403-1#page=119",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.co.ccap.rates
        hours = person("co_ccap_care_hours_per_day", period)
        # Without hours of care, read the full-time unit: the schedule that
        # the daily rate prices. A user who knows the hours enters them. A
        # child in grade 1 or above with no reported days whose only care
        # comes after school reads the part-time unit instead, as the parent
        # fee does.
        part_time_unit = p.care_unit.amounts[0]
        unit_without_hours = where(
            person("co_ccap_after_school_care_only", period),
            part_time_unit,
            FULL_TIME_UNIT,
        )
        rates = p.after_school.TIER_1_2
        if "ADAMS_COUNTY_CO" in rates and rates.ADAMS_COUNTY_CO > 0:
            approval = person("co_ccap_adams_after_school_authorization", period)
            short_day = (approval == AdamsAfterSchoolAuthorization.PART_TIME) | (
                approval == AdamsAfterSchoolAuthorization.DISABILITY_PART_TIME
            )
            if short_day.any():
                unit_without_hours = where(
                    short_day & adams_after_school(person, period),
                    part_time_unit,
                    unit_without_hours,
                )
        return where(
            hours > 0,
            p.care_unit.calc(hours, right=True),
            unit_without_hours,
        )
