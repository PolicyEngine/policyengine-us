from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.vt.dcf.ccfap.vt_ccfap_child_bill import (
    reports_childcare_charge,
)


class ut_ccap_eligible_child(Variable):
    value_type = bool
    entity = Person
    label = "Utah CCAP eligible child"
    definition_period = MONTH
    defined_for = StateCode.UT
    reference = (
        "https://rules.utah.gov/wp-content/uploads/b20260515.pdf#page=282",
        "https://rules.utah.gov/wp-content/uploads/uac20_01.pdf#page=277",
        "https://jobs.utah.gov/Infosource/eligibilitymanual/300_Participation_Requirements/330-3_Determining_Need_for_Child_Care.htm",
    )

    def formula(person, period, parameters):
        eligible = person("ut_ccap_age_and_status_eligible_child", period)
        hours = person("ut_ccap_weekly_care_hours", period)
        lists_hours = person.spm_unit.any(eligible & (hours > 0))
        year = period.this_year
        own_charge = reports_childcare_charge(person, year) & (
            person("pre_subsidy_childcare_expenses", year) > 0
        )
        p = parameters(period).gov.states.ut.dwf.ccap.rates.participation_hours
        # Without any schedule, zero hours can also mean missing information.
        need = where(
            hours > 0,
            hours * p.weeks_per_month >= p.minimum_monthly_hours,
            ~lists_hours | own_charge,
        )
        return eligible & need
