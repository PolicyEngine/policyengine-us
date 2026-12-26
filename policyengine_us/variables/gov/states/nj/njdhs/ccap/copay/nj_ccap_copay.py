from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.nj.njdhs.ccap.eligibility.nj_ccap_income_eligible import (
    before_new_schedule,
    representative_income_cents,
    schedule_guideline,
    supplied,
)
from policyengine_us.variables.gov.states.nj.njdhs.ccap.nj_ccap_countable_income import (
    entered_income_cents,
)
from policyengine_us.variables.gov.states.nj.njdhs.ccap.nj_ccap_time_category import (
    NJCCAPTimeCategory,
)


class nj_ccap_copay(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    label = "New Jersey CCAP family co-payment"
    definition_period = MONTH
    defined_for = StateCode.NJ
    reference = (
        "https://www.childcarenj.gov/ChildCareNJ/media/media_library/Copayment_Schedule.pdf#page=1",
        "https://ccrnj.org/wp-content/uploads/2025/03/DFDI-25-02-04-2025-Income-Eligibility-and-Copay-Schedules.pdf#page=2",
        "https://www.childcarenj.gov/ChildCareNJ/media/media_library/CCDF_State_Plan_for_New_Jersey_FFY25-27.pdf#page=40",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.nj.njdhs.ccap.copay
        countable_income = spm_unit("nj_ccap_representative_income", period)
        # Copayments follow the income schedule, which changes on March 1
        # (DFDI 25-02-04, p. 2). So January and February use its guideline too.
        guideline = schedule_guideline(spm_unit, period, parameters)
        fpg = spm_unit("spm_unit_fpg", period)
        monthly_ratio = where(fpg > 0, countable_income / fpg, 0)

        def yearly_ratio(cents):
            return where(guideline > 0, cents / (guideline * 100), 0)

        person = spm_unit.members
        is_eligible_child = person("nj_ccap_eligible_child", period)
        time_category = person("nj_ccap_time_category", period)
        is_ft = time_category == NJCCAPTimeCategory.FULL_TIME
        # Copay scales with children actually receiving care, not merely
        # those who would be eligible. Follows the VA CCSP (va_ccsp_copay)
        # and SC CCAP (sc_ccap_copay) pattern of gating the child count on
        # an "in care" flag.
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
        is_paying_child = is_eligible_child & in_care

        n_paying = spm_unit.sum(is_paying_child)
        n_ft = spm_unit.sum(is_paying_child & is_ft)
        has_second_child = n_paying >= 2

        def rate(fpl_ratio):
            # First child rate: use FT rate if any child is FT, else PT
            first_child_rate = where(
                n_ft > 0,
                p.first_child_ft_rate.calc(fpl_ratio),
                p.first_child_pt_rate.calc(fpl_ratio),
            )

            # Second child rate: FT only if 2+ FT children, otherwise PT
            second_child_rate = where(
                n_ft >= 2,
                p.second_child_ft_rate.calc(fpl_ratio),
                p.second_child_pt_rate.calc(fpl_ratio),
            )
            return first_child_rate + where(has_second_child, second_child_rate, 0)

        total_rate = rate(monthly_ratio)
        if before_new_schedule(period, parameters):
            total_rate = rate(yearly_ratio(entered_income_cents(countable_income)))
        if not (
            supplied(spm_unit, "nj_ccap_representative_income", period)
            or supplied(spm_unit, "nj_ccap_countable_income", period)
        ):
            # A monthly amount in 32 bits can miss the start of a bracket by a
            # cent a year. So choose the bracket from the yearly cents and the
            # yearly guideline in 64 bits, as the income test does.
            lowest, highest, use_monthly = representative_income_cents(
                spm_unit, period, parameters
            )
            annual_rate = rate(yearly_ratio(lowest))
            # If the stored amounts can stand for cents on both sides of the
            # start, the monthly amount decides, with this year's guideline.
            decided = annual_rate == rate(yearly_ratio(highest))
            annual_rate = where(decided, annual_rate, rate(monthly_ratio))
            total_rate = where(use_monthly, total_rate, annual_rate)

        # CPS children are copay-exempt (N.J.A.C. 10:15-9.1).
        has_cps_child = spm_unit.any(
            is_eligible_child & person("receives_or_needs_protective_services", period)
        )
        return where(has_cps_child | (n_paying == 0), 0, countable_income * total_rate)
