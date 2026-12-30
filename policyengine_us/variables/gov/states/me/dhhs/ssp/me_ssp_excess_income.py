from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi._ssi_living_arrangement_amount import (
    ssi_living_arrangement_amount,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._apply_ssi_exclusions import (
    _apply_ssi_exclusions_monthly,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_couple_income,
)


def _separate_spouse_tests(person, period):
    # Chart 3.4 provides standards for A and C. Part 7 section 4.1(II)
    # first tests the claimant alone, then the household with deemed income.
    category = person("me_ssp_payment_category", period)
    categories = category.possible_values
    community = (category == categories.LIVING_ALONE_OR_WITH_OTHERS) | (
        category == categories.HOUSEHOLD_OF_ANOTHER
    )
    return community & person("is_ssi_spousal_deeming_applies_monthly", period)


def _cash_income(person, period, parameters, *, include_ineligible_spouse=False):
    # Part 11 excludes support in kind. Apply Part 7 section 3.1 to cash
    # income so unused general exclusion can still offset earnings.
    student_exclusion = _ssi_couple_income(
        person, period, "ssi_blind_or_disabled_working_student_exclusion_monthly"
    )
    earned = max_(0, person("ssi_marital_earned_income", period) - student_exclusion)
    unearned = person("ssi_marital_unearned_income", period) + person(
        "ssi_unearned_income_deemed_from_ineligible_parent_monthly", period
    )
    if include_ineligible_spouse:
        # Federal inputs already deduct support and child allocations.
        # Part 7 §§2.2.2(I)(D) and 4.1(II)(B) apply Chart 3.5 to the
        # ineligible spouse's unearned income first and then to earnings.
        standard = person("me_ssp_ineligible_spouse_standard", period)
        spouse_unearned = person(
            "ssi_unearned_income_deemed_from_ineligible_spouse_monthly", period
        )
        spouse_earned = person(
            "ssi_earned_income_deemed_from_ineligible_spouse_monthly", period
        )
        unearned = unearned + max_(0, spouse_unearned - standard)
        remainder = max_(0, standard - spouse_unearned)
        earned = earned + max_(0, spouse_earned - remainder)
    return _apply_ssi_exclusions_monthly(earned, unearned, parameters, period)


class me_ssp_excess_income(Variable):
    value_type = float
    entity = Person
    label = "Maine SSP income above the federal benefit rate before the state disregard"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.ME
    reference = (
        "https://web.archive.org/web/20170217194251id_/https://www1.maine.gov/sos/cec/rules/10/144/ch332/144c332-sans-extras.doc",
        "https://web.archive.org/web/20260708003622id_/https://www.maine.gov/sos/sites/maine.gov.sos/files/inline-files/144c332-2025-101%20NSC.docx",
    )

    def formula(person, period, parameters):
        federal_excess = max_(0, -person("uncapped_ssi", period))
        in_kind = person("ssi_in_kind_support_and_maintenance_monthly", period) > 0
        deeming = person("is_ssi_spousal_deeming_applies_monthly", period)
        recalculate = in_kind | deeming
        if not np.any(recalculate):
            return federal_excess

        countable = _cash_income(person, period, parameters)
        joint = person("ssi_couple_computation_applies", period)
        rate = person("ssi_amount_if_eligible", period)
        excess = where(joint, countable / 2, countable) - rate

        # For A and C with an ineligible spouse this is the individual
        # pretest. me_ssp_eligible separately tests the combined budget.
        if np.any(deeming):
            individual_rate = ssi_living_arrangement_amount(
                person,
                period,
                parameters,
                parameters(period).gov.ssa.ssi.amount.individual,
            )
            excess = where(deeming, countable - individual_rate, excess)
            other = deeming & ~_separate_spouse_tests(person, period)
            if np.any(other):
                combined = _cash_income(
                    person, period, parameters, include_ineligible_spouse=True
                )
                excess = where(other, max_(excess, combined - rate), excess)
        return where(recalculate, max_(0, excess), federal_excess)
