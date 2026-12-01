from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi._ssi_living_arrangement_amount import (
    ssi_living_arrangement_amount,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._apply_ssi_exclusions import (
    _apply_ssi_exclusions_monthly,
)


class ak_ssp_countable_income(Variable):
    value_type = float
    entity = Person
    label = "Alaska Adult Public Assistance countable income"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.AK
    reference = (
        "https://www.akleg.gov/statutesPDF/aac%20Title%207.pdf#page=823",
        "https://www.akleg.gov/statutesPDF/aac%20Title%207.pdf#page=825",
        "https://www.akleg.gov/statutesPDF/aac%20Title%207.pdf#page=827",
        "https://www.akleg.gov/statutesPDF/aac%20Title%207.pdf#page=828",
    )

    def formula(person, period, parameters):
        claim_type = person("ak_ssp_claim_type", period)
        one_eligible = claim_type == claim_type.possible_values.COUPLE_ONE_ELIGIBLE
        couple_computation = person("ssi_couple_computation_applies", period)
        people_in_budget = where(couple_computation, 2, 1)

        # 7 AAC 40.320 excludes in-kind support from the cash budget.
        earned = max_(
            person("ssi_marital_earned_income", period)
            - person("ssi_blind_or_disabled_working_student_exclusion", period),
            0,
        )
        unearned = person("ssi_marital_unearned_income", period) + person(
            "ssi_unearned_income_deemed_from_ineligible_parent_monthly", period
        )
        cash_without_spouse = _apply_ssi_exclusions_monthly(
            earned, unearned, parameters, period
        )

        spouse_earned = person(
            "ssi_earned_income_deemed_from_ineligible_spouse_monthly", period
        )
        spouse_unearned = person(
            "ssi_unearned_income_deemed_from_ineligible_spouse_monthly", period
        )
        deeming = one_eligible & person(
            "is_ssi_spousal_deeming_applies_monthly", period
        )
        cash_with_spouse = _apply_ssi_exclusions_monthly(
            earned + spouse_earned, unearned + spouse_unearned, parameters, period
        )
        cash = where(deeming, cash_with_spouse, cash_without_spouse)

        # 7 AAC 40.300(e) budgets the applicable SSI rate in months with SSI.
        # Evaluate the SSI income conditions on the cash budget for APA.
        ssi_rate = person("ssi_amount_if_eligible", period) * people_in_budget
        individual_rate = ssi_living_arrangement_amount(
            person, period, parameters, parameters(period).gov.ssa.ssi.amount.individual
        )
        within_ssi_standard = (~deeming | (cash_without_spouse < individual_rate)) & (
            cash < ssi_rate
        )
        budget = where(within_ssi_standard, ssi_rate, cash)

        # 7 AAC 40.330(b)(1) includes the spouse's income remaining after
        # child allocations when it falls within the federal disregard.
        disregarded_spouse_income = where(
            one_eligible & ~deeming & within_ssi_standard,
            spouse_earned + spouse_unearned,
            0,
        )
        budget = np.floor(max_(0, budget + disregarded_spouse_income) + 0.5)
        return where(
            person("is_ssi_aged_blind_disabled", period), budget / people_in_budget, 0
        )
