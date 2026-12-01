from policyengine_us.model_api import *


class vt_ccfap_in_care(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    defined_for = StateCode.VT
    label = "In child care for the Vermont CCFAP payment"
    reference = (
        "https://outside.vermont.gov/dept/DCF/Shared%20Documents/CDD/CCFAP/CCFAP-Regulations.pdf#page=13",
        "https://outside.vermont.gov/dept/DCF/Shared%20Documents/CDD/Act76/Memo-Act-76-CCFAP-Rule-Revision.pdf#page=11",
    )

    def formula(person, period, parameters):
        # Section V pays only for care a child attends: days of attendance in
        # the 2009 text, and weeks of attendance as the division revised it
        # effective June 30, 2024. A child who attends no provider draws
        # nothing. With no attendance record, a child's care hours stand in for
        # attendance. An adult's hours say nothing about which child attends.
        # A positive itemized charge is evidence of care for that child.
        # Use imputed shares as evidence only when no child reports hours.
        p = parameters(period).gov.states.vt.dcf.ccfap.age_threshold
        eligible_child = person("vt_ccfap_eligible_child", period)
        is_child = person("is_child", period.this_year)
        bill_share = person("pre_subsidy_childcare_expenses", period.this_year)
        hours = person("childcare_hours_per_week", period.this_year)
        child_has_hours = (hours > 0) & (is_child | eligible_child)
        unit_has_hours = person.spm_unit.any(child_has_hours)
        age = person("age", period.this_year)
        has_special_needs = person("is_disabled", period.this_year)
        court_supervision = person("is_under_court_supervision", period.this_year)
        age_limit = where(
            has_special_needs | court_supervision, p.special_needs, p.base
        )
        of_care_age = age < age_limit
        itemized = has_input_for_period(
            person.simulation, "pre_subsidy_childcare_expenses", period.this_year
        )
        bill_indicates_care = (bill_share > 0) & of_care_age
        return child_has_hours | (bill_indicates_care & (itemized | ~unit_has_hours))
