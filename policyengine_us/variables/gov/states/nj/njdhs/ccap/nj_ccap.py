from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.nj.njdhs.ccap.eligibility.nj_ccap_activity_eligible import (
    meets_activity_requirements,
)
from policyengine_us.variables.gov.states.vt.dcf.ccfap.vt_ccfap_child_bill import (
    reports_childcare_charge,
)


class nj_ccap(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    label = "New Jersey CCAP benefit amount"
    definition_period = MONTH
    defined_for = "nj_ccap_eligible"
    reference = (
        "https://www.childcarenj.gov/ChildCareNJ/media/media_library/Max_CC_Payment_Rates.pdf#page=1",
        "https://www.law.cornell.edu/regulations/new-jersey/N-J-A-C-10-15-5-2",
        "https://www.nj.gov/humanservices/notices/documents/rules-and-regulations/NJAC%2010_15%20CHILD%20CARE%20SERVICES.PDF#page=85",
        "https://www.childcarenj.gov/ChildCareNJ/media/media_library/CCDF_State_Plan_for_New_Jersey_FFY25-27.pdf#page=14",
    )

    def formula(spm_unit, period, parameters):
        copay = spm_unit("nj_ccap_copay", period)
        person = spm_unit.members
        # Reported care days or hours establish participation independently
        # of the missing-hours pricing fallback.
        weekly_hours = person("childcare_hours_per_week", period.this_year)
        daily_hours = person("childcare_hours_per_day", period.this_year)
        monthly_days = person("childcare_attending_days_per_month", period.this_year)
        weekly_days = person("childcare_days_per_week", period.this_year)
        in_care = (
            (weekly_hours > 0)
            | (daily_hours > 0)
            | (monthly_days > 0)
            | (weekly_days > 0)
        )
        maximum = person("nj_ccap_maximum_monthly_benefit", period) * in_care
        family_bill = spm_unit(
            "spm_unit_pre_subsidy_childcare_expenses", period.this_year
        )
        # An automatic split of the family bill is not a reported charge.
        reported = reports_childcare_charge(person, period.this_year)
        charges = person("pre_subsidy_childcare_expenses", period.this_year)
        receiving_care = maximum > 0
        active = person("nj_ccap_child_in_active_authorization", period)
        protected_only = spm_unit.any(active) & ~meets_activity_requirements(
            spm_unit, period, parameters
        )
        # A shared bill cannot price the protected place when neither
        # the authorized child nor the new sibling has a reported charge.
        ambiguous_pooled = (
            protected_only
            & spm_unit.any(receiving_care & ~reported)
            & spm_unit.any(in_care & ~active & ~reported)
        )
        itemized = spm_unit.any(reported & in_care)
        eligible_child = person("nj_ccap_eligible_child", period)
        # Keep the pooled estimate if a larger bill covers unpriced care.
        incomplete = (
            spm_unit.any(receiving_care & ~reported)
            & (family_bill > spm_unit.sum(charges))
        ) | (
            spm_unit.any(eligible_child & reported & (charges > 0) & ~in_care)
            & (family_bill > spm_unit.sum(where(in_care, max_(charges, 0), 0)))
        )
        uncovered_charges = spm_unit.sum(
            where(reported & in_care & ~receiving_care, max_(charges, 0), 0)
        )
        remaining_bill = max_(family_bill - uncovered_charges, 0)
        # CC-230 leaves each provider's excess with the parent. Apply the
        # family copayment once after capping each child's monthly charge.
        capped_expenses = where(
            itemized & ~incomplete,
            spm_unit.sum(min_(max_(charges, 0) / MONTHS_IN_YEAR, maximum)),
            min_(remaining_bill / MONTHS_IN_YEAR, spm_unit.sum(maximum)),
        )
        capped_expenses = where(ambiguous_pooled, 0, capped_expenses)
        return max_(capped_expenses - copay, 0)
