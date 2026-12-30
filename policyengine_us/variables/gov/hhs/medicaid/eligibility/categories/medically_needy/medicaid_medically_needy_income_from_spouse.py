from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.income._couple_standard import (
    spouses_split_by_facility,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._apply_ssi_exclusions import (
    _apply_ssi_exclusions_monthly,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income.deemed.from_ineligible_spouse._spouse_unearned_income_ssi_excludes import (
    spouse_unearned_income_ssi_excludes,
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
        "Amount added to ssi_countable_income so that the medically needy test "
        "counts a spouse's income by the state's method. A state that budgets a "
        "couple together counts the spouse's income with no deeming threshold, "
        "after SSI's allocations for ineligible children (20 CFR 416.1163(b)), in "
        "place of SSI's deemed amount. Each month combines the couple's income, "
        "counts the applicant's in-kind support where the state does, and applies "
        "one general exclusion. A couple split by a facility counts no "
        "spouse income, so the amount removes SSI's deemed amount and can be "
        "negative. It is zero otherwise."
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
        added_by_spouse = np.zeros(person.count)
        for month in period.get_subperiods(MONTH):
            # Both budgets leave out the applicant's own student wages, as the
            # starting budget does (SI 00820.510).
            own_earned = max_(
                0,
                person("ssi_earned_income", month)
                - person(
                    "ssi_blind_or_disabled_working_student_exclusion_monthly", month
                ),
            )
            # Holds the interest and dividends SSI excludes where the state
            # counts them.
            own_cash_unearned = person(
                "medicaid_senior_or_disabled_unearned_income", month
            )
            # What remains of the spouse's income after the allocations for
            # ineligible children (20 CFR 416.1163(b)), before SSI's threshold.
            # Arkansas MS O-531 deducts a living allowance for each ineligible
            # child from the spouse's income in the same way.
            spouse_earned = person(
                "ssi_earned_income_deemed_from_ineligible_spouse_monthly", month
            )
            # SSI's amount leaves out the spouse's interest and dividends that
            # SSI excludes. A state that counts them counts the spouse's too.
            spouse_unearned = person(
                "ssi_unearned_income_deemed_from_ineligible_spouse_monthly", month
            ) + spouse_unearned_income_ssi_excludes(person, month, own_cash_unearned)
            # The applicant's in-kind support counts in both budgets, so their
            # difference adds no second general exclusion (POMS SI 01320.150
            # B.1.a and SI 01320.400 B.1.e).
            own_unearned = own_cash_unearned + person(
                "medicaid_senior_or_disabled_in_kind_support", month
            )
            alone = _apply_ssi_exclusions_monthly(
                own_earned, own_unearned, parameters, month
            )
            combined = _apply_ssi_exclusions_monthly(
                own_earned + spouse_earned,
                own_unearned + spouse_unearned,
                parameters,
                month,
            )
            added_by_spouse = added_by_spouse + max_(combined - alone, 0)
        # NOTE: A facility stay for part of the year follows December's status
        # here, as the income limit and the medical expenses do.
        split = spouses_split_by_facility(person, period)
        budgeted_together = budgets_together & person(
            "is_ssi_aged_blind_disabled", period
        )
        counted = where(budgeted_together & ~split, added_by_spouse, 0)
        # ssi_countable_income already holds SSI's deemed amount, which starts at
        # SSI's threshold. Subtracting it leaves one method for the spouse's
        # income on both sides of that threshold. The in-kind support still
        # changes there, because SSI values it at less once it deems income
        # (POMS SI 01320.150 B.1).
        deemed = person("ssi_income_deemed_from_ineligible_spouse", period)
        return where(budgeted_together | split, counted - deemed, 0)
