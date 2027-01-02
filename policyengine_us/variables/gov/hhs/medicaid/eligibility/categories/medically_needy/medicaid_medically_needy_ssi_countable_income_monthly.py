from policyengine_us.model_api import *
from policyengine_us.tools.parameters import FIRST_MODELED_YEAR
from policyengine_us.variables.gov.hhs.medicaid.income._applies_ssi_support_rule import (
    applies_ssi_support_rule,
)
from policyengine_us.variables.gov.hhs.medicaid.income._medicaid_senior_or_disabled_marital_unearned_income import (
    medicaid_senior_or_disabled_marital_unearned_income,
    medicaid_marital_earned_income,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    ssi_abd_couple,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._annual_input import (
    annual_input,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._monthly_input import (
    monthly_input,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._ssi_countable_income import (
    ssi_countable_income,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income.deemed.from_ineligible_parent._ssi_parental_deemed_income import (
    ssi_parental_deemed_income,
    ssi_parental_deeming_recipients,
)
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)
from policyengine_us.variables.gov.hhs.medicaid.income._medicaid_senior_or_disabled_in_kind_support import (
    medicaid_senior_or_disabled_in_kind_support,
    ssi_deemed_income_with_counted_support,
)


class medicaid_medically_needy_ssi_countable_income_monthly(Variable):
    value_type = float
    entity = Person
    label = "SSI countable income under the state's Medicaid income rules"
    unit = USD
    definition_period = MONTH
    documentation = "SSI countable income for Medicaid's medically needy test. Two aged, blind or disabled spouses share a budget regardless of SSI immigration status unless a facility separates them. States may count the person's and spouse's interest and dividends that SSI excludes. A state whose deeming rule counts a parent's interest and dividends deems them to the child. A state whose rules leave out in-kind support and maintenance doesn't count it, and Colorado and Indiana count it up to one-third of the federal benefit rate. SSI's deemed amount from an ineligible spouse follows the same rule. A 209(b) state counts support payments in full, received or paid, unless its own rule names the exclusion. Virginia and Missouri use their own parental budgets. A supplied ssi_countable_income, ssi_countable_income_monthly, ssi_marital_unearned_income or SSI parent deemed amount is used as given."
    reference = (
        "https://www.ecfr.gov/current/title-42/section-435.601",
        "https://www.ecfr.gov/current/title-42/section-435.602",
        "https://www.ecfr.gov/current/title-42/section-435.121",
        "https://www.ecfr.gov/current/title-42/section-435.831",
        # Virginia M0530.300 B.
        "https://www.dmas.virginia.gov/media/mghpujpo/m05-1-1-26.pdf#page=83",
        # Connecticut UPM 2015.05 A and C: separate assistance units.
        "https://portal.ct.gov/dss/-/media/departments-and-agencies/dss/upms/upm2---assistance-unit-composition-categorical-eligibility-requirements/2015_05.doc?rev=964cdf0a191e40a3b794f57a90f6f74f",
        # 89 Ill. Adm. Code 120.390(b): individual AABD assistance units.
        "https://www.law.cornell.edu/regulations/illinois/Ill-Admin-Code-tit-89-SS-120.390",
    )

    def formula(person, period, parameters):
        name, when = "ssi_countable_income", period.this_year
        supplied = annual_input(person, period, name)
        if supplied is not None:
            supplied = supplied / MONTHS_IN_YEAR
        else:
            # A month's supplied SSI budget is used as given, as SSI uses it.
            name, when = "ssi_countable_income_monthly", period
            supplied = monthly_input(person, period, name)
        if supplied is not None:
            # Core stores zero for everyone else once one person's budget is
            # supplied. A couple's budget can stand on one spouse's row.
            entered = person.marital_unit.any(reported(person, name, when))
            # Before the first modeled year, the parameters needed to
            # calculate missing budgets are unavailable. Keep supplied values.
            if (
                np.all(entered)
                or not np.any(entered)
                or period.start.year < FIRST_MODELED_YEAR
            ):
                return supplied
            if name == "ssi_countable_income":
                # Other marital units may have supplied this month's budget,
                # including an explicit zero. Keep yearly entries first.
                month_name = "ssi_countable_income_monthly"
                monthly = monthly_input(person, period, month_name)
                if monthly is not None:
                    supplied = where(entered, supplied, monthly)
                    entered = entered | person.marital_unit.any(
                        reported(person, month_name, period)
                    )
                    if np.all(entered):
                        return supplied

        couple = ssi_abd_couple(person, period)
        unearned_income = medicaid_senior_or_disabled_marital_unearned_income(
            person, period, couple
        )
        # SSI's parent amount leaves out the parent's interest and dividends
        # (20 CFR 416.1161(a)(26)). A supplied amount is used as given, and
        # so is the amount's neutralization or abolition.
        parent_deemed = person(
            "ssi_unearned_income_deemed_from_ineligible_parent_monthly", period
        )
        supplied_parent = annual_input(
            person, period, "ssi_unearned_income_deemed_from_ineligible_parent"
        )
        supplied_parent_month = monthly_input(
            person, period, "ssi_unearned_income_deemed_from_ineligible_parent_monthly"
        )
        if supplied_parent is None and supplied_parent_month is None:
            # SSI takes the support a parent pays off first (20 CFR
            # 416.1161(a)(10)), and divides a parent's income between two
            # children after it leaves out one-third of a child's support
            # (416.1165(e)(3)). The 209(b) states have their own methods, so
            # both amounts stay in there.
            support_deducted = applies_ssi_support_rule(person, period, ["VA"])
            child_support_excluded = applies_ssi_support_rule(
                person, period, ["MN", "VA"]
            )
            paid, received = [
                person.household.sum(person(name, period)) > 0
                for name in ("child_support_expense", "child_support_received")
            ]
            keeps_support = (~support_deducted & paid) | (
                ~child_support_excluded & received
            )
            if np.any(keeps_support):
                parent_deemed = parent_deemed + where(
                    keeps_support,
                    ssi_parental_deemed_income(
                        person,
                        period,
                        parameters,
                        support_deducted=support_deducted,
                        child_support_excluded=child_support_excluded,
                    )
                    - ssi_parental_deemed_income(person, period, parameters),
                    0,
                )
            # A state whose own rule counts a parent's interest and dividends
            # deems them too (42 CFR 435.602(b)(2)).
            state = person.household("state_code_str", period)
            p = parameters(
                period
            ).gov.hhs.medicaid.eligibility.categories.medically_needy.limit.income.counts_parent_interest_and_dividends
            counts_parent_interest_and_dividends = where(
                person("is_blind", period.this_year),
                p.blind_child[state],
                p.disabled_child[state],
            ).astype(bool)
            recipients = (
                ssi_parental_deeming_recipients(person, period)
                & counts_parent_interest_and_dividends
            )
            if np.any(recipients):
                # Connecticut and Illinois budget each eligible child in a
                # separate assistance unit, so each gets the full increment.
                split_between_children = (state != "CT") & (state != "IL")
                with_interest_and_dividends = ssi_parental_deemed_income(
                    person,
                    period,
                    parameters,
                    recipients=recipients,
                    unearned=person(
                        "medicaid_senior_or_disabled_unearned_income", period
                    ),
                    split_between_children=split_between_children,
                    support_deducted=support_deducted,
                )
                without_interest_and_dividends = ssi_parental_deemed_income(
                    person,
                    period,
                    parameters,
                    recipients=recipients,
                    split_between_children=split_between_children,
                    support_deducted=support_deducted,
                )
                parent_deemed = (
                    parent_deemed
                    + with_interest_and_dividends
                    - without_interest_and_dividends
                )
            else:
                # Preserve the float64 promotion previously introduced by adding
                # the two zero-valued float64 parental deeming arrays.
                parent_deemed = parent_deemed.astype(np.float64, copy=False)
            state_own_parental = (state == "VA") | (state == "MO")
            if np.any(state_own_parental):
                # M0530.300 B (VA) and MHABD 0805.020.15 (MO) use each state's
                # own parental budget. Apply it before the child's exclusions,
                # only in unsupplied months.
                parent_deemed = where(
                    state_own_parental,
                    person(
                        "medicaid_optional_senior_or_disabled_unearned_income_deemed_from_ineligible_parent_monthly",
                        period,
                    ),
                    parent_deemed,
                )
        countable_income = ssi_countable_income(
            person,
            period,
            parameters,
            parent_deemed=parent_deemed,
            unearned_income=unearned_income,
            earned_income=medicaid_marital_earned_income(
                person, period, parameters, couple
            ),
            student_exclusion=0,  # Already deducted from Medicaid earnings.
            spousal_deemed=ssi_deemed_income_with_counted_support(
                person, period, parameters
            ),
            in_kind_support=medicaid_senior_or_disabled_in_kind_support(
                person, period, parameters
            ),
            couple_computation=couple,
        )
        if supplied is None:
            return countable_income
        return where(entered, supplied, countable_income)
