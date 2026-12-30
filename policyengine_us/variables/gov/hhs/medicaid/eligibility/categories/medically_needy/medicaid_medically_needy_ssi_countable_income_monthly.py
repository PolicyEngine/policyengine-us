from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.eligibility.categories.medically_needy._income_disregards import (
    medically_needy_disregards,
)
from policyengine_us.variables.gov.hhs.medicaid.income._applies_ssi_support_rule import (
    applies_ssi_support_rule,
)
from policyengine_us.variables.gov.hhs.medicaid.income._medicaid_senior_or_disabled_marital_unearned_income import (
    medicaid_senior_or_disabled_marital_unearned_income,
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


class medicaid_medically_needy_ssi_countable_income_monthly(Variable):
    value_type = float
    entity = Person
    label = "SSI countable income under the state's Medicaid income rules"
    unit = USD
    definition_period = MONTH
    documentation = "SSI countable income for Medicaid's medically needy test. It equals ssi_countable_income_monthly, except that a state whose rules count the interest and dividends SSI excludes counts the person's own, and an eligible spouse's, here. A state whose deeming rule counts a parent's interest and dividends deems them to the child. A 209(b) state counts support payments in full, received or paid, unless its own rule names the exclusion. Virginia uses its own parental budget. A supplied ssi_countable_income, ssi_countable_income_monthly, ssi_marital_unearned_income or SSI parent deemed amount is used as given."
    reference = (
        "https://www.ecfr.gov/current/title-42/section-435.601",
        "https://www.ecfr.gov/current/title-42/section-435.602",
        "https://www.ecfr.gov/current/title-42/section-435.121",
        "https://www.ecfr.gov/current/title-42/section-435.831",
        "https://www.dhs.state.il.us/page.aspx?item=16387",
        "https://portal.ct.gov/dss/-/media/departments-and-agencies/dss/upms/upm5---treatment-of-income-income-eligibility/5030_15.doc",
        "https://portal.ct.gov/dss/-/media/departments-and-agencies/dss/upms/upm5---treatment-of-income-income-eligibility/5045_10.doc",
        "https://www.revisor.mn.gov/statutes/cite/256B.056#stat.256B.056.1b",
        # Virginia M0530.300 B.
        "https://www.dmas.virginia.gov/media/mghpujpo/m05-1-1-26.pdf#page=83",
        # Connecticut UPM 2015.05 A and C: separate assistance units.
        "https://portal.ct.gov/dss/-/media/departments-and-agencies/dss/upms/upm2---assistance-unit-composition-categorical-eligibility-requirements/2015_05.doc?rev=964cdf0a191e40a3b794f57a90f6f74f",
        # 89 Ill. Adm. Code 120.390(b): individual AABD assistance units.
        "https://www.law.cornell.edu/regulations/illinois/Ill-Admin-Code-tit-89-SS-120.390",
    )

    def formula(person, period, parameters):
        """Apply individual disregards in Connecticut, Illinois and Minnesota.

        Minnesota, Missouri and Virginia use their own parental budgets.
        """
        supplied = annual_input(person, period, "ssi_countable_income")
        if supplied is not None:
            return supplied / MONTHS_IN_YEAR
        # A month's supplied SSI budget is used as given, as SSI uses it.
        supplied_month = monthly_input(person, period, "ssi_countable_income_monthly")
        if supplied_month is not None:
            return supplied_month

        unearned_income = medicaid_senior_or_disabled_marital_unearned_income(
            person, period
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
            state_own_parental = np.isin(state, ["MN", "MO", "VA"])
            if np.any(state_own_parental):
                # MN 256B.056 subd. 1b removes the SSI general exclusion in
                # the parental budget too. VA M0530.300 B and MO MHABD
                # 0805.020.15 also apply their own parental budgets.
                parent_deemed = where(
                    state_own_parental,
                    person(
                        "medicaid_optional_senior_or_disabled_unearned_income_deemed_from_ineligible_parent_monthly",
                        period,
                    ),
                    parent_deemed,
                )
        earned, unearned_income, general = medically_needy_disregards(
            person,
            period,
            parameters,
            person("ssi_marital_earned_income", period),
            unearned_income,
            joint=person("ssi_couple_computation_applies", period),
        )
        return ssi_countable_income(
            person,
            period,
            parameters,
            earned_income=earned,
            general_exclusion=general,
            parent_deemed=parent_deemed,
            unearned_income=unearned_income,
        )
