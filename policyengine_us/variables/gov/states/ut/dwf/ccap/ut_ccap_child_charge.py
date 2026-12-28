from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.vt.dcf.ccfap.vt_ccfap_child_bill import (
    itemizes_childcare_charges,
)


class ut_ccap_child_charge(Variable):
    value_type = float
    entity = Person
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.UT
    label = "Utah CCAP monthly child care charge per child"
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
        lists_hours = spm_unit.any(eligible & (hours > 0))
        bill = spm_unit("spm_unit_pre_subsidy_childcare_expenses", year)
        split = (bill > 0) & lists_hours & ~itemizes_childcare_charges(spm_unit, year)
        attends = person("is_child", year) & (hours > 0)
        share = bill / max_(spm_unit.sum(attends), 1)
        charge = person("pre_subsidy_childcare_expenses", year)
        return where(split, share * attends, charge) / MONTHS_IN_YEAR
