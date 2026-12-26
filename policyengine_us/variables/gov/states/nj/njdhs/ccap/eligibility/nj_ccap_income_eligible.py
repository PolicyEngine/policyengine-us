from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.tax_unit_fpg import fpg
from policyengine_us.variables.gov.states.nj.njdhs.ccap.nj_ccap_countable_income import (
    annual_income,
)
from policyengine_us.variables.gov.states.nj.njdhs.ccap.nj_ccap_smi import (
    annual_exit_limit,
)


def supplied(spm_unit, name, period):
    simulation = spm_unit.simulation
    return period in simulation.get_holder(name).get_input_periods(
        simulation.branch_name
    )


def before_new_schedule(period, parameters):
    # The state's schedules for income limits and copayments change on March 1.
    p = parameters(period).gov.states.nj.njdhs.ccap.income
    return period.start.month < p.entry_schedule_start_month


def schedule_guideline(spm_unit, period, parameters):
    # Until the new schedule starts, the guideline of the year before applies.
    year = period.this_year
    if before_new_schedule(period, parameters):
        size = spm_unit("spm_unit_size", year)
        state_group = spm_unit.household("state_group_str", year)
        guideline = fpg(size, state_group, year, parameters, year_lag=1)
    else:
        guideline = spm_unit("spm_unit_fpg", year)
    return guideline.astype(np.float64)


def representative_income_cents(spm_unit, period, parameters):
    # In the month of a temporary increase, the representative income is that of
    # the month before. So take the yearly cents of that month. A report has
    # none, and neither has a month before that someone entered.
    reported = spm_unit("nj_ccap_reported_representative_income", period)
    countable = spm_unit("nj_ccap_countable_income", period)
    representative = spm_unit("nj_ccap_representative_income", period)
    use_monthly = reported >= 0
    lowest, highest, _ = annual_income(spm_unit, period, parameters)
    increase = ~use_monthly & (representative != countable)
    if increase.any():
        before = period.offset(-1)
        if supplied(spm_unit, "nj_ccap_countable_income", before):
            use_monthly = use_monthly | increase
        else:
            usual_lowest, usual_highest, _ = annual_income(spm_unit, before, parameters)
            lowest = where(increase, usual_lowest, lowest)
            highest = where(increase, usual_highest, highest)
    return lowest, highest, use_monthly


class nj_ccap_income_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for New Jersey CCAP based on income"
    definition_period = MONTH
    defined_for = StateCode.NJ
    reference = (
        "https://www.childcarenj.gov/ChildCareNJ/media/media_library/Income_Eligibility_Schedule.pdf#page=1",
        "https://ccrnj.org/wp-content/uploads/2025/03/DFDI-25-02-04-2025-Income-Eligibility-and-Copay-Schedules.pdf#page=2",
        "https://www.ecfr.gov/current/title-45/subtitle-A/subchapter-A/part-98/subpart-C/section-98.21#p-98.21(a)(1)(i)",
        "https://uscode.house.gov/us/usc/t42/s9858n/#4-B",
        "https://www.childcarenj.gov/ChildCareNJ/media/media_library/CCDF_State_Plan_for_New_Jersey_FFY25-27.pdf#page=24",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.nj.njdhs.ccap.income
        guideline = schedule_guideline(spm_unit, period, parameters)
        initial_limit = guideline * p.fpl_rate.initial_eligibility
        enrolled = spm_unit("nj_ccap_enrolled", period)
        limit_entered = supplied(spm_unit, "nj_ccap_smi", period)
        if limit_entered:
            entered_limit = spm_unit("nj_ccap_smi", period).astype(np.float64)
            exit_limit = entered_limit * MONTHS_IN_YEAR
        else:
            exit_limit = annual_exit_limit(spm_unit, period, parameters)
        # The federal ceiling also binds applicants. Without a state table the
        # exit limit is an estimate, which can fall below the entry limit.
        if p.exit_limit.amount.thresholds:
            initial_limit = min_(initial_limit, exit_limit)
        income_limit = where(enrolled, exit_limit, initial_limit)
        # Truncate fractional cents on the yearly ceiling.
        limit_cents = np.floor(np.round(income_limit * 100, 8))
        # The representative income and an entered exit limit are monthly amounts
        # in 32 bits. Twelve times one can miss the yearly amount by a cent:
        # $201,991 / 12 is stored as $16,832.583984, and 12 times that rounds to
        # $201,991.01. So compare monthly amounts, both stored in 32 bits.
        monthly_limit = (income_limit / MONTHS_IN_YEAR).astype(np.float32)
        representative = spm_unit("nj_ccap_representative_income", period)
        monthly_eligible = representative <= monthly_limit
        if (
            limit_entered
            or supplied(spm_unit, "nj_ccap_representative_income", period)
            or supplied(spm_unit, "nj_ccap_countable_income", period)
        ):
            return monthly_eligible

        lowest, highest, use_monthly = representative_income_cents(
            spm_unit, period, parameters
        )
        # If the stored amounts can stand for a cent at the limit and for a cent
        # above it, the yearly cents don't decide. Then the monthly amounts do.
        eligible = lowest <= limit_cents
        undecided = eligible & (highest > limit_cents)
        return where(use_monthly | undecided, monthly_eligible, eligible)
