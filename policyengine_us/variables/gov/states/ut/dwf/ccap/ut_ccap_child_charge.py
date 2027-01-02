from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.vt.dcf.ccfap.vt_ccfap_child_bill import (
    itemizes_childcare_charges,
    reports_childcare_charge,
)
from policyengine_us.variables.household.demographic.age.age_in_month import (
    each_age_in_month,
)


class ut_ccap_child_charge(Variable):
    value_type = float
    entity = Person
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.UT
    label = "Utah CCAP monthly child care charge per child"
    documentation = (
        "The child's own charge or, when no one in the SPM unit has a positive "
        "charge of their own, an equal share of the unit's bill. All children "
        "share it unless a covered child has hours, in which case only children "
        "with hours share it. A child in free care (entered charge of 0) takes "
        "no share and their hours don't count for this test. With a covered "
        "child in free care, an uncovered child's hours also trigger the test. "
        "If charges differ, enter each child's own charge and 0 for free care."
    )
    reference = (
        "https://jobs.utah.gov/Infosource/eligibilitymanual/Tables,_Appendicies,_and_Charts/Tables,_Appendicies,_and_Charts/Table_5_Monthly_Tiered_Participation_Maximum.htm",
        "https://jobs.utah.gov/Infosource/eligibilitymanual/300_Participation_Requirements/330-3_Determining_Need_for_Child_Care.htm",
        "https://jobs.utah.gov/occ/provider/table1026.pdf#page=1",
    )

    def formula(person, period, parameters):
        year = period.this_year
        spm_unit = person.spm_unit
        hours = person("ut_ccap_weekly_care_hours", period)
        eligible = person("ut_ccap_age_and_status_eligible_child", period)
        # A child whose own charge is entered, 0 for free care included, takes
        # no share of the bill. The hours of such a child don't show which
        # other child the bill pays for.
        reports_charge = reports_childcare_charge(person, year)
        minor = each_age_in_month(person, period) < 18
        attends = minor & (hours > 0)
        # The annual schedule still identifies whose bill this is after
        # the scheduled child turns 18. Don't reassign it to a sibling. This
        # holds only for a child who met the age and status rules in January.
        aged_out = ~minor & person(
            "ut_ccap_age_and_status_eligible_child", year.first_month
        )
        lists_hours = spm_unit.any(eligible & (hours > 0) & ~reports_charge) | (
            spm_unit.any(eligible & reports_charge)
            & spm_unit.any(attends & ~reports_charge)
        )
        lists_hours |= spm_unit.any(aged_out & (hours > 0) & ~reports_charge)
        shares_bill = (
            where(lists_hours, attends, person("shares_childcare_bill", year))
            & ~reports_charge
        )
        bill = spm_unit("spm_unit_pre_subsidy_childcare_expenses", year)
        split = (bill > 0) & ~itemizes_childcare_charges(spm_unit, year)
        share = bill / max_(spm_unit.sum(shares_bill), 1)
        charge = person("pre_subsidy_childcare_expenses", year)
        return where(split, share * shares_bill, charge) / MONTHS_IN_YEAR
