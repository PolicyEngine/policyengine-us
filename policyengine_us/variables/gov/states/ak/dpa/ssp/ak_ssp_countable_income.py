from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi._ssi_living_arrangement_amount import (
    ssi_living_arrangement_amount,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_couple_income,
    _ssi_couple_total,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._apply_ssi_exclusions import (
    _apply_ssi_exclusions_monthly,
)


def _ak_ssp_cash_budgets(person, period, parameters):
    """Return available cash and the cash budget for the SSI payment cap."""
    claim_type = person("ak_ssp_claim_type", period)
    one_eligible = claim_type == claim_type.possible_values.COUPLE_ONE_ELIGIBLE
    couple_computation = person("ssi_couple_computation_applies", period)

    # 7 AAC 40.320 excludes in-kind support from the cash budget.
    # Keep cents from each annual source until the joint budget is rounded.
    year = period.this_year
    sources = parameters(period).gov.ssa.ssi.income.sources

    def annual(name):
        return np.round(person(name, year).astype(np.float64), 2)

    def monthly(total):
        return (
            where(couple_computation, _ssi_couple_total(person, year, total), total)
            / MONTHS_IN_YEAR
        )

    wages = max_(0, annual("employment_income"))
    premiums = min_(wages, max_(0, annual("pre_tax_health_insurance_premiums")))
    earnings = sum(annual(name) for name in sources.earned) - premiums
    student = _ssi_couple_income(
        person, period, "ssi_blind_or_disabled_working_student_exclusion_monthly"
    )
    earned = max_(0, monthly(earnings) - student)
    unearned = monthly(sum(annual(name) for name in sources.unearned))
    unearned += person(
        "ssi_unearned_income_deemed_from_ineligible_parent_monthly", period
    )

    # 7 AAC 40.240(c)(3): a full month in long-term care separates
    # the spouses even when they share a household in the input.
    arrangement = person("ssi_federal_living_arrangement", period)
    medical = arrangement == arrangement.possible_values.MEDICAL_TREATMENT_FACILITY
    include_spouse = one_eligible & (_ssi_couple_total(person, year, medical) == 0)
    # Federal inputs already deduct support and child allocations.
    spouse_earned = person(
        "ssi_earned_income_deemed_from_ineligible_spouse_monthly", period
    )
    spouse_unearned = person(
        "ssi_unearned_income_deemed_from_ineligible_spouse_monthly", period
    )
    combined = _apply_ssi_exclusions_monthly(
        earned + where(include_spouse, spouse_earned, 0),
        unearned + where(include_spouse, spouse_unearned, 0),
        parameters,
        period,
    )
    own = _apply_ssi_exclusions_monthly(earned, unearned, parameters, period)
    rate = ssi_living_arrangement_amount(
        person, period, parameters, parameters(period).gov.ssa.ssi.amount.individual
    )
    # 7 AAC 40.060(a) and 40.330(b)(2) use 20 CFR 416.1163(d)(1)
    # outside SSI income standards. Compare before whole-dollar rounding.
    exclude = (
        include_spouse
        & ~person("is_ssi_spousal_deeming_applies_monthly", period)
        & (own >= rate)
    )
    return where(exclude, own, combined), where(exclude, rate + (combined - own), 0)


class ak_ssp_countable_income(Variable):
    value_type = float
    entity = Person
    label = "Alaska Adult Public Assistance countable income"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.AK
    reference = (
        "https://www.akleg.gov/statutesPDF/aac%20Title%207.pdf#page=823",
        "https://www.govinfo.gov/content/pkg/CFR-2025-title20-vol2/pdf/CFR-2025-title20-vol2-sec416-1163.pdf",
        "https://www.akleg.gov/statutesPDF/Title-47.pdf#page=203",
        "http://dpaweb.hss.state.ak.us/manuals/apa/452/452-1_payment_calculations.htm",
        "http://dpaweb.hss.state.ak.us/manuals/apa/460/460-6_income_exclusions_of_ineligible_spouse.htm",
    )

    def formula(person, period, parameters):
        cash, _ = _ak_ssp_cash_budgets(person, period, parameters)
        people_in_budget = where(person("ssi_couple_computation_applies", period), 2, 1)
        received = _ssi_couple_income(person, period, "ssi")
        budget = np.floor(max_(0, cash + received) + 0.5)
        return where(
            person("is_ssi_aged_blind_disabled", period), budget / people_in_budget, 0
        )
