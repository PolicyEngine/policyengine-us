from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.income._couple_standard import (
    spouses_split_by_facility,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._apply_ssi_exclusions import (
    _apply_ssi_exclusions,
    _apply_ssi_exclusions_monthly,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income.deemed.from_ineligible_spouse._spouse_unearned_income_ssi_excludes import (
    spouse_unearned_income_ssi_excludes,
)
from policyengine_us.variables.gov.hhs.medicaid.income._medicaid_senior_or_disabled_in_kind_support import (
    change_in_ssi_deemed_income,
    medicaid_senior_or_disabled_in_kind_support,
    monthly_change,
    own_income_with_in_kind_support,
)


class medicaid_medically_needy_income_from_spouse(Variable):
    value_type = float
    entity = Person
    label = (
        "Adjustment to SSI countable income for a spouse's income in Medicaid's "
        "medically needy program"
    )
    unit = USD
    documentation = (
        "Amount added to the year's sum of "
        "medicaid_medically_needy_ssi_countable_income_monthly so that the "
        "medically needy test counts a spouse's income by the state's method. A "
        "state that budgets a couple together counts the spouse's income with no "
        "deeming threshold, after SSI's allocations for ineligible children (20 "
        "CFR 416.1163(b)), in place of SSI's deemed amount. A couple split by a "
        "facility counts no spouse income, so the amount removes SSI's deemed "
        "amount and can be negative. It is zero otherwise."
    )
    definition_period = YEAR
    reference = (
        "https://www.ecfr.gov/current/title-42/section-435.602",
        "https://www.ecfr.gov/current/title-20/section-416.1163",
        "https://secure.ssa.gov/poms.nsf/lnx/0501320150",
        "https://secure.ssa.gov/poms.nsf/lnx/0501320400",
        "https://uscode.house.gov/us/usc/t42/s1396r-5/",
    )

    def formula(person, period, parameters):
        state = person.household("state_code_str", period)
        p = parameters(
            period
        ).gov.hhs.medicaid.eligibility.categories.medically_needy.limit.income
        budgets_together = p.budgets_couple_together[state].astype(bool)
        earned = person("ssi_earned_income", period)
        # Holds the interest and dividends SSI excludes where the state counts
        # them.
        unearned = person("medicaid_senior_or_disabled_unearned_income", period)
        # What remains of the spouse's income after the allocations for
        # ineligible children (20 CFR 416.1163(b)), before SSI's threshold.
        # Arkansas MS O-531 deducts a living allowance for each ineligible child
        # from the spouse's income in the same way.
        spouse_earned = person(
            "ssi_earned_income_deemed_from_ineligible_spouse", period
        )
        # SSI's amount leaves out the spouse's interest and dividends that SSI
        # excludes. A state that counts them counts the spouse's too.
        spouse_unearned = person(
            "ssi_unearned_income_deemed_from_ineligible_spouse", period
        ) + spouse_unearned_income_ssi_excludes(person, period, unearned)
        alone = _apply_ssi_exclusions(earned, unearned, parameters, period)
        combined = _apply_ssi_exclusions(
            earned + spouse_earned, unearned + spouse_unearned, parameters, period
        )
        added_by_spouse = max_(combined - alone, 0)
        # In a month with in-kind support, the support counts in both budgets, so
        # their difference adds no second general exclusion. The spouse's income
        # stays the year's average, as above. The applicant's is that month's own,
        # after any student exclusion. Only the change from the cash budgets is
        # added, so an amount that the support leaves alone stays exactly the same.
        average_earned = spouse_earned.astype(float) / MONTHS_IN_YEAR
        average_unearned = spouse_unearned.astype(float) / MONTHS_IN_YEAR

        def spouse_adds(own_earned, own_unearned, month):
            month_alone = _apply_ssi_exclusions_monthly(
                own_earned, own_unearned, parameters, month
            )
            month_combined = _apply_ssi_exclusions_monthly(
                own_earned + average_earned,
                own_unearned + average_unearned,
                parameters,
                month,
            )
            return max_(month_combined - month_alone, 0)

        change = np.zeros(person.count)
        for month in period.get_subperiods(MONTH):
            support = medicaid_senior_or_disabled_in_kind_support(
                person, month, parameters
            )
            if not np.any(support):
                continue
            own_earned, own_unearned = own_income_with_in_kind_support(
                person, month, support
            )
            with_support = spouse_adds(
                own_earned.astype(float), own_unearned.astype(float), month
            )
            cash = spouse_adds(
                earned.astype(float) / MONTHS_IN_YEAR,
                unearned.astype(float) / MONTHS_IN_YEAR,
                month,
            )
            change += where(support > 0, monthly_change(with_support, cash), 0)
        added_by_spouse = (added_by_spouse + change).astype(added_by_spouse.dtype)
        split = spouses_split_by_facility(person, period)
        budgeted_together = budgets_together & person(
            "is_ssi_aged_blind_disabled", period
        )
        counted = where(budgeted_together & ~split, added_by_spouse, 0)
        # The person's own medically needy income already holds SSI's deemed amount,
        # which starts at SSI's threshold, under the state's rule on in-kind
        # support. Subtracting it leaves one method for the spouse's income
        # on both sides of that threshold. In-kind support can still change there,
        # because its maximum value falls once SSI deems income (POMS SI 01320.150
        # B.1).
        deemed = person("ssi_income_deemed_from_ineligible_spouse", period)
        deemed_change = sum(
            change_in_ssi_deemed_income(person, month, parameters)
            for month in period.get_subperiods(MONTH)
        )
        deemed = (deemed + deemed_change).astype(deemed.dtype)
        return where(budgeted_together | split, counted - deemed, 0)
