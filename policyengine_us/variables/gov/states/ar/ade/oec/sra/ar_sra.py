from policyengine_us.model_api import *
from policyengine_us.tools.own_entries import reported


def sra_attending_days(person, period, parameters):
    """Use the same attendance for family size and payment."""
    year = period.this_year
    monthly = person("childcare_attending_days_per_month", year)
    # Only the input default (-0.0) means missing. Reported zero wins.
    missing = (monthly == 0) & np.signbit(monthly)
    if not missing.any():
        return monthly
    weekly = person("childcare_days_per_week", year)
    hours = person("childcare_hours_per_week", year)
    daily = person("childcare_hours_per_day", year)
    from_hours = np.divide(hours, daily, out=np.zeros_like(hours), where=daily > 0)
    days = where(weekly > 0, weekly, from_hours)
    zero_week = ((weekly == 0) & reported(person, "childcare_days_per_week", year)) | (
        (hours == 0) & reported(person, "childcare_hours_per_week", year)
    )
    paid = person("pre_subsidy_childcare_expenses", period) > 0
    # FSU §5.4.6 defines a full day. Estimate equivalent days only when
    # weekly hours are the only positive schedule entry.
    rates = parameters(period).gov.states.ar.ade.oec.sra.rates
    full_days = hours / rates.full_time_hours_threshold * WEEKS_IN_YEAR / MONTHS_IN_YEAR
    inferred = where(
        days > 0,
        days * WEEKS_IN_YEAR / MONTHS_IN_YEAR,
        where(hours > 0, min_(22, full_days), where(paid & ~zero_week, 22, 0)),
    )
    return where(missing, inferred, monthly)


class ar_sra(Variable):
    value_type = float
    entity = SPMUnit
    label = "Arkansas School Readiness Assistance benefit amount"
    unit = USD
    definition_period = MONTH
    defined_for = "is_ar_sra_eligible"
    reference = (
        "https://dese.ade.arkansas.gov/Files/SRA_Sliding_Fee_Scale_with_Rates_&_Copays--Statewide_Full_Time_20251101_OEC.pdf",
        "https://dese.ade.arkansas.gov/Files/SRA_Sliding_Fee_Scale_with_Rates_&_Copays--Statewide_Part_Time_20251101_OEC.pdf",
        "https://dese.ade.arkansas.gov/Files/SRA_Sliding_Fee_Scale_with_Rates_&_Copays--Benton-Washington_Co_Full_Time_20251101_OEC.pdf",
        "https://dese.ade.arkansas.gov/Files/SRA_Sliding_Fee_Scale_with_Rates_&_Copays--Benton-Washington_Co_Part_Time_20251101_OEC.pdf",
        "https://dese.ade.arkansas.gov/Files/2025-2027_CCDF_State_Plan_Final_4.26.24.1REV_OEC.pdf#page=39",
        "https://dese.ade.arkansas.gov/Files/FSU-Procedural-Manual-June-2023_UPDATED_20230629075344.pdf#page=20",
    )

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        is_eligible_child = person("is_ar_sra_child_eligible", period)
        daily_state_payment = person("ar_sra_daily_state_payment", period)
        daily_copay = person("ar_sra_daily_copay", period)
        attending_days = sra_attending_days(person, period, parameters)
        monthly_max_state_payment = daily_state_payment * attending_days
        monthly_copay = daily_copay * attending_days
        monthly_expense = person("pre_subsidy_childcare_expenses", period)
        uncapped_subsidy = min_(
            max_(monthly_expense - monthly_copay, 0),
            monthly_max_state_payment,
        )
        total_uncapped_subsidy = spm_unit.sum(uncapped_subsidy * is_eligible_child)
        # CCDF State Plan §3.1.1 caps family copay at 4% of monthly income.
        # FSU §4.3.3 (file p.20) excludes children's SSI and Social Security
        # from the budget, so the cap base is countable (adult) income — not
        # the literal "gross income" wording.
        p = parameters(period).gov.states.ar.ade.oec.sra.rates
        # Each child's payable copay is the lesser of the rate-sheet copay and
        # the child's actual provider charge — a child whose expense is below
        # the scheduled copay does not owe the full scheduled amount.
        payable_copay = min_(monthly_copay, monthly_expense)
        total_payable_copay = spm_unit.sum(payable_copay * is_eligible_child)
        # Clamp at 0 so a self-employment loss doesn't inflate cap_savings.
        countable_income = max_(spm_unit("ar_sra_countable_income", period), 0)
        copay_ceiling = p.max_copay_share_of_gross_income * countable_income
        cap_savings = max_(total_payable_copay - copay_ceiling, 0)
        total_expense = spm_unit.sum(monthly_expense * is_eligible_child)
        return min_(total_uncapped_subsidy + cap_savings, total_expense)
