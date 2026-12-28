from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.income.ssi_earned_income import (
    ssi_nese_deduction_rate,
)


def ssi_payable(person, period, parameters, spouse_index, monthly_payable):
    """Check ordinary SSI budgets in annual cents before take-up.

    Keep the federal calculation for supplied monthly budgets and special
    exclusions or deeming. Those amounts cannot be inferred from annual
    earnings and unearned income alone.
    """
    year = period.this_year
    for variable, when in (
        ("uncapped_ssi", period),
        ("ssi_countable_income_monthly", period),
        ("ssi_countable_income", year),
        ("ssi_marital_earned_income", period),
        ("ssi_marital_unearned_income", period),
    ):
        if has_input_for_period(person.simulation, variable, when):
            return monthly_payable

    p = parameters(period).gov.ssa.ssi.income
    couple = person("ssi_couple_computation_applies", period)

    def cents(source):
        stored = person(source, year).astype(np.float64)
        nearest = np.rint(stored * 100)
        # Restore whole cents only when they reproduce the stored dollars.
        whole = (nearest / 100).astype(np.float32) == stored
        return where(whole, nearest, stored * 100)

    def combined(amount):
        return amount + where(couple, amount[spouse_index], 0)

    if has_input_for_period(person.simulation, "ssi_earned_income", year):
        earned = cents("ssi_earned_income")
    else:
        earned = sum(cents(source) for source in p.sources.earned)
        # Net profit counts after the section 411(a)(11) deduction.
        business = sum(
            cents(source)
            for source in p.sources.self_employment
            if source in p.sources.earned
        )
        earned -= max_(business, 0) * ssi_nese_deduction_rate(year, parameters)
        if "employment_income" in p.sources.earned:
            earned -= min_(
                max_(cents("employment_income"), 0),
                max_(cents("pre_tax_health_insurance_premiums"), 0),
            )
    if has_input_for_period(person.simulation, "ssi_unearned_income", year):
        unearned = cents("ssi_unearned_income")
    else:
        unearned = sum(cents(source) for source in p.sources.unearned)

    # 20 CFR 416.1124 and 416.1112. Apply the general exclusion only
    # once, with any remainder available against wages.
    annual = MONTHS_IN_YEAR * 100
    net = combined(unearned) - p.exclusions.general * annual
    wages = max_(combined(earned) - p.exclusions.earned * annual + min_(net, 0), 0)
    # Each spouse needs at least half a monthly cent before rounding.
    # Keep the fractional wage limit when income includes fractions of a cent.
    rate = person("ssi_amount_if_eligible", period).astype(np.float64)
    limit = (rate * annual - MONTHS_IN_YEAR / 2) * where(couple, 2, 1)
    wage_limit = (limit - max_(net, 0)) / (1 - p.exclusions.earned_share)
    payable = wages <= wage_limit

    own_earned = person("ssi_earned_income", year)
    special = (
        person("is_ssi_spousal_deeming_applies_monthly", period)
        | (
            person("ssi_earned_income_after_spousal_loss", year)
            != max_(own_earned, 0)
        )
        | (
            person("ssi_unearned_income_deemed_from_ineligible_parent_monthly", period)
            != 0
        )
        | (person("ssi_in_kind_support_and_maintenance_monthly", period) != 0)
        | (
            combined(
                person(
                    "ssi_blind_or_disabled_working_student_exclusion_monthly", period
                )
            )
            != 0
        )
    )
    return where(special, monthly_payable, payable)
