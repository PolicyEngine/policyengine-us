from policyengine_us.model_api import *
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
        maximum_monthly_benefit = spm_unit.sum(
            person("nj_ccap_maximum_monthly_benefit", period) * in_care
        )
        family_bill = spm_unit(
            "spm_unit_pre_subsidy_childcare_expenses", period
        )
        # An automatic split of the family bill is not a reported charge.
        reported = reports_childcare_charge(person, period.this_year)
        charges = person("pre_subsidy_childcare_expenses", period.this_year) / MONTHS_IN_YEAR
        receiving_care = in_care & person("nj_ccap_eligible_child", period)
        itemized = spm_unit.any(reported & receiving_care)
        # Keep the pooled estimate if a larger bill covers unpriced care.
        incomplete = spm_unit.any(receiving_care & ~reported) & (
            family_bill > spm_unit.sum(charges)
        )
        pre_subsidy_childcare_expenses = where(
            itemized & ~incomplete, spm_unit.sum(charges * receiving_care), family_bill
        )
        # N.J.A.C. 10:15-9.1(k): the remaining balance of the cost of care, up to
        # the maximum rates. The bill stands for the cost of care.
        capped_expenses = min_(pre_subsidy_childcare_expenses, maximum_monthly_benefit)
        return max_(capped_expenses - copay, 0)
