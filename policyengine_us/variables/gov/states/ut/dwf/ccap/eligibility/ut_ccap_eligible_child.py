from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.vt.dcf.ccfap.vt_ccfap_child_bill import (
    itemizes_childcare_charges,
    reports_childcare_charge,
)
from policyengine_us.variables.household.demographic.age.age_in_month import (
    each_age_in_month,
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
        year = period.this_year
        spm_unit = person.spm_unit
        reports_charge = reports_childcare_charge(person, year)
        own_charge = reports_charge & (
            person("pre_subsidy_childcare_expenses", year) > 0
        )
        # Where no one has a positive charge of their own, a child with an
        # entered charge of 0 is in free care. The hours of such a child don't
        # show which other child the family's bill is for.
        free_care = reports_charge & ~itemizes_childcare_charges(spm_unit, year)
        minor = each_age_in_month(person, period) < 18
        attends = minor & (hours > 0)
        lists_hours = spm_unit.any(eligible & (hours > 0) & ~free_care) | (
            spm_unit.any(eligible & free_care) & spm_unit.any(attends & ~free_care)
        )
        # A sibling with no hours doesn't start care on the scheduled
        # child's 18th birthday. The schedule covers the whole year.
        aged_out = ~minor & person(
            "ut_ccap_age_and_status_eligible_child", year.first_month
        )
        lists_hours |= spm_unit.any(aged_out & (hours > 0) & ~reports_charge)
        p = parameters(period).gov.states.ut.dwf.ccap.rates.participation_hours
        # Without any schedule, zero hours can also mean missing information.
        need = where(
            hours > 0,
            hours * p.weeks_per_month >= p.minimum_monthly_hours,
            ~lists_hours | own_charge,
        )
        # No subsidy is paid for free care, so the child doesn't count toward the
        # copayment. An approved special-needs child still sets the income limit.
        approved = person("ut_ccap_special_needs_approved", period)
        return eligible & need & (~free_care | approved)
