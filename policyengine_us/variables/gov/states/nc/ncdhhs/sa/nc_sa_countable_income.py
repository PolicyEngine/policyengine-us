from datetime import date

from policyengine_us.model_api import *
from policyengine_us.tools.own_entries import reported
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._apply_ssi_exclusions import (
    _apply_ssi_exclusions_monthly,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._ssi_need_based_pension import (
    ssi_need_based_pension,
)
from policyengine_us.variables.household.demographic.age.age_in_month import (
    each_age_in_month,
)


def has_monthly_age(person, period):
    return reported(person, "age_in_month", period) | reported(
        person, "monthly_age", period
    )


def sa_birthday(person, period, threshold, age):
    """Birth month and first-day flag for the year of the age threshold."""
    year = period.this_year
    turning = np.floor(person("age", year)) == threshold
    month = person("social_security_birth_month", year).copy()
    day = person("social_security_birth_day", year).copy()
    dates = person("ss_calculator_birth_date", year)
    for i in np.flatnonzero(turning & (dates != "") & ((month == 0) | (day == 0))):
        try:
            birth = date.fromisoformat(str(dates[i]))
        except ValueError:
            continue
        if birth.year + threshold == year.start.year and month[i] in (0, birth.month):
            month[i] = birth.month
            day[i] = day[i] or birth.day

    # Only consecutive reported ages establish the birthday. A fallback
    # to yearly age next month does not establish a transition.
    first = day == 1
    infer = turning & first & (month == 0) & (np.floor(age) == threshold - 1)
    if period.start.month < 12 and np.any(infer):
        following = period.offset(1)
        transition = (
            infer
            & has_monthly_age(person, period)
            & has_monthly_age(person, following)
            & (np.floor(each_age_in_month(person, following)) == threshold)
        )
        month = where(transition, following.start.month, month)
    return where(turning & (month <= 12), month, 0), first


class nc_sa_countable_income(Variable):
    value_type = float
    entity = Person
    label = "North Carolina SA countable income"
    definition_period = MONTH
    unit = USD
    defined_for = StateCode.NC
    reference = (
        # 10A NCAC 71P .0905
        "http://reports.oah.state.nc.us/ncac/title%2010a%20-%20health%20and%20human%20services/chapter%2071%20-%20adult%20and%20family%20support/subchapter%20p/subchapter%20p%20rules.pdf#page=16",
        # PDF pages 168, 185-196, 204
        "https://policies.ncdhhs.gov/wp-content/uploads/Special-Assistance-Manual-Rev-June-2026.pdf#page=168",
        # Work expenses: subparagraph (A) for blind and (B) for other disabled workers
        "https://www.law.cornell.edu/uscode/text/42/1382a#b_4",
    )

    def formula(person, period, parameters):
        # SA is always a one-person budget: no spousal or parental deeming.
        # SA-3210 IV prints the $20, $65 and one-half exclusions as SA's own
        # rules; they match SSI's, so the SSI exclusion helper applies them.
        # 10A NCAC 71P .0905 incorporates 42 U.S.C. 1382a(b)(2)(A), so the
        # $20 exclusion does not apply to a VA pension based on need.
        earned = max_(
            person("ssi_earned_income", period)
            - person("ssi_blind_or_disabled_working_student_exclusion", period),
            0,
        )
        # SA-3210 IV.B.4 allows qualifying impairment-related costs required for work.
        # From age 65, 42 U.S.C. 1382a(b)(4) asks for SSI, or aid under an earlier
        # state plan, in the month before the worker turned 65. SA-3210 IV.B.4.b(3)
        # accepts RSDI as a disabled person too.
        # Candidate: us-nc:special-assistance-work-expenses-at-65 until registered.
        aged_threshold = parameters(period).gov.ssa.ssi.eligibility.aged_threshold
        age = each_age_in_month(person, period)
        birth_month, first = sa_birthday(person, period, aged_threshold, age)
        # 20 CFR 416.120(c)(4): a first-day birthday advances attainment
        # one month, even if the reported age still reflects the birthday.
        month = period.start.month
        early = first & (birth_month == month + 1)
        under_age_limit = where(
            (birth_month > 0) & ~has_monthly_age(person, period),
            month < birth_month - first,
            (age < aged_threshold) & ~early,
        )
        blind = person("is_blind", period.this_year)
        disabled = person("meets_ssi_disability_criteria", period.this_year) | blind
        age_65_continuation = person("nc_sa_irwe_age_65_continuation", period)
        age_disability_eligible = where(under_age_limit, disabled, age_65_continuation)
        working = person("medicaid_ltss_irwe_working_when_paid", period)
        monthly_expenses = max_(
            min_(
                person("medicaid_ltss_irwe_monthly_payments", period),
                person("nc_sa_irwe_monthly_basic_cost", period),
            )
            - max_(person("medicaid_ltss_irwe_monthly_reimbursements", period), 0)
            - max_(person("medicaid_ltss_irwe_monthly_business_expenses", period), 0),
            0,
        )
        # A one-time expense is deducted in its payment month.
        nonrecurring_expense = max_(
            min_(
                person("medicaid_ltss_irwe_nonrecurring_payment", period),
                person("nc_sa_irwe_nonrecurring_basic_cost", period),
            )
            - max_(person("medicaid_ltss_irwe_nonrecurring_reimbursement", period), 0)
            - max_(
                person("medicaid_ltss_irwe_nonrecurring_business_expenses", period), 0
            ),
            0,
        )
        # Pooled offsets cannot identify which item was reimbursed.
        verified_net = person("nc_sa_irwe_verified_net_cost", period)
        # SA-3210 V.C has SSI recipients keep the wages SSA budgeted, which callers supply.
        federal = person("ssi", period)
        receives_ssi = (federal > 0) | person("receives_ssi", period)
        work_expense = where(
            age_disability_eligible & working & ~receives_ssi,
            where(
                verified_net >= 0, verified_net, monthly_expenses + nonrecurring_expense
            ),
            0,
        )
        # 10A NCAC 71P .0905 determines eligibility "using the income rules
        # governing the SSI Program found in ... 42 U.S.C. 1382a", so SSI's
        # interest and dividend exclusion (42 U.S.C. 1382a(b)(23)) applies
        # and ssi_unearned_income leaves them out. SA-3210 III.A lists them
        # as countable unearned income for people not on SSI.
        # Candidate: us-nc:special-assistance-interest-and-dividends until registered.
        unearned = max_(person("ssi_unearned_income", period), 0)
        pension = ssi_need_based_pension(person, period)
        # The expenses of blind workers come off after the one-half exclusion, under
        # 42 U.S.C. 1382a(b)(4)(A). SA-3210 IV.B.4-5 takes every worker's off before it.
        # Candidate: us-nc:special-assistance-blind-work-expenses until registered.
        other_income = pension + _apply_ssi_exclusions_monthly(
            earned,
            unearned - pension,
            parameters,
            period,
            impairment_work_expense=where(blind, 0, work_expense),
            blind_work_expense=where(blind, work_expense, 0),
        )
        setting = person("nc_sa_care_setting", period)
        settings = setting.possible_values
        facility = (setting == settings.ADULT_CARE_HOME) | (
            setting == settings.SPECIAL_CARE_UNIT
        )
        # Ongoing facility budgets assume the appropriate full federal rate
        # while SSA restores a prior institutional or household reduction.
        # SSA couple computations remain an express exception to this rule
        # (SA-3210 V.D.1.e). A one-third-reduced SSI may be budgeted for at
        # most two months after admission (SA-3210 V.B.1.b); those first two
        # months are not modeled, so every facility month is an ongoing month.
        # The joint-claim test follows the marital unit: spouses who no longer
        # live together belong in separate marital units (see
        # nc_sa_care_setting), which also gives each the individual SSI amount.
        individual_claim = ~person("ssi_claim_is_joint", period.this_year)
        individual_fbr = parameters(period).gov.ssa.ssi.amount.individual
        federal = where(
            facility & individual_claim,
            max_(federal, max_(individual_fbr - other_income, 0)),
            federal,
        )
        return other_income + federal
