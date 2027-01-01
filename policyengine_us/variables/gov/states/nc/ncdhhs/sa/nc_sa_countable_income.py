from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._apply_ssi_exclusions import (
    _apply_ssi_exclusions_monthly,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._ssi_need_based_pension import (
    ssi_need_based_pension,
)


class nc_sa_countable_income(Variable):
    value_type = float
    entity = Person
    label = "North Carolina SA countable income"
    definition_period = MONTH
    unit = USD
    defined_for = StateCode.NC
    reference = (
        "https://policies.ncdhhs.gov/wp-content/uploads/daas-17-03.pdf#page=1",
        "https://policies.ncdhhs.gov/wp-content/uploads/2020-cola-_daas-administrative-letter_.pdf#page=1",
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
        under_age_limit = person("age_in_month", period) < aged_threshold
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
        income = other_income + federal
        if parameters(period).gov.states.nc.ncdhhs.sa.in_home.cola_deferred:
            # DAAS leaves the new year's benefit increase out of in-home budgets
            # through March. When SSI fills income up to the federal rate, that
            # increase is the change in the rate. Without SSI the model counts
            # the current benefit, because last year's amount is unknown.
            at_home = (setting == settings.IN_HOME) | (
                setting == settings.IN_HOME_ENHANCED
            )
            last_year = period.this_year.last_year
            previous_fbr = parameters(last_year).gov.ssa.ssi.amount.individual
            at_federal_rate = (federal > 0) & (np.round(income, 2) == individual_fbr)
            return where(at_home & at_federal_rate, previous_fbr, income)
        return income
