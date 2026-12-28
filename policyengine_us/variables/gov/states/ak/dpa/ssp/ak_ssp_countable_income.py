from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._ssi_countable_income import (
    ssi_countable_income,
)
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


def _ak_ssp_cash_budgets(person, period, parameters, received=None):
    """Return available cash and the cash budget for the SSI payment cap."""
    claim_type = person("ak_ssp_claim_type", period)
    one_eligible = claim_type == claim_type.possible_values.COUPLE_ONE_ELIGIBLE
    couple_computation = person("ssi_couple_computation_applies", period)

    # 7 AAC 40.320 excludes in-kind support from the cash budget.
    # Keep cents from each annual source until the joint budget is rounded.
    year = period.this_year

    def cents(amount):
        return np.rint(amount.astype(np.float64) * 100)

    def budget(values):
        return where(
            couple_computation, _ssi_couple_total(person, year, values), values
        )

    def monthly_income(name, source, unearned=False):
        annual = cents(person(source, year))
        total = budget(annual)
        average = total / 100 / MONTHS_IN_YEAR
        if unearned:
            average = average - person("ssi_child_support_exclusion", period)

        # 7 AAC 40.350 uses available monthly income. A calculated twelfth
        # or a zero filled for another household is not a reported month.
        amount = person(name, period)
        simulation = person.simulation
        inputs = person.get_holder(name).get_input_periods(simulation.branch_name)
        months = year.get_subperiods(MONTH)
        supplied = set(inputs).intersection(months)
        use_month = np.abs(amount - average) >= 0.01
        if not supplied:
            use_month &= person(name, year, options=[ADD]) != 0
            return where(use_month, amount, average)

        complete = np.zeros(person.count, dtype=bool)
        if len(supplied) == MONTHS_IN_YEAR:
            situation = getattr(simulation, "situation_input", None) or getattr(
                simulation, "_ltss_builder_input", None
            )
            people = situation.get("people", {}) if situation else {}
            if people and person.count % len(people) == 0:
                keys = {str(month) for month in months}
                reported = []
                for row in people.values():
                    entries = row.get(name)
                    reported.append(
                        isinstance(entries, dict)
                        and all(entries.get(key) is not None for key in keys)
                    )
                # Axes repeat the original people in order.
                complete = np.tile(reported, person.count // len(people))
                # Preserve the existing annual fallback for an entirely
                # zero schedule that contradicts a positive annual amount.
                if np.any(complete & (total > 0)):
                    any_income = np.zeros(person.count, dtype=bool)
                    for month in months:
                        any_income |= person(name, month) != 0
                    complete &= any_income
            else:
                # Without row keys, accept ambiguous zeros only if the
                # twelve input periods reconcile to the annual source.
                entered = np.zeros(person.count, dtype=np.float64)
                nonzero = np.ones(person.count, dtype=bool)
                for month in months:
                    value = cents(person(name, month))
                    nonzero &= value != 0
                    entered += value
                    if unearned:
                        entered += cents(person("ssi_child_support_exclusion", month))
                complete = nonzero | (entered == total)

        use_month &= (total <= 0) | complete
        if not unearned:
            # 7 AAC 40.300(c) averages self-employment over the year.
            # Check each spouse before combining so offsets cannot hide wages.
            business = cents(person("self_employment_income", year)) + cents(
                person("sstb_self_employment_income", year)
            )
            wages = cents(person("employment_income", year))
            premiums = max_(0, cents(person("pre_tax_health_insurance_premiums", year)))
            other = (wages > premiums) | (annual != business)
            use_month &= (total <= 0) | (budget(other) > 0)
        return where(use_month, amount, average)

    earned = monthly_income("ssi_marital_earned_income", "ssi_earned_income")
    # 7 AAC 40.320(a)(18) excludes a third of absent-parent support.
    unearned = monthly_income(
        "ssi_marital_unearned_income", "ssi_unearned_income", unearned=True
    )
    if received is not None:
        # A zero filled for another household can also create calculated
        # SSI. Count that payment on the same income basis for APA only.
        replaced = (
            np.abs(earned - person("ssi_marital_earned_income", period)) >= 0.01
        ) | (np.abs(unearned - person("ssi_marital_unearned_income", period)) >= 0.01)
        if np.any(replaced & (received > 0)) and not any(
            has_input_for_period(person.simulation, name, when)
            for name, when in (
                ("ssi", period),
                ("ssi_if_takes_up", period),
                ("uncapped_ssi", period),
                ("ssi_countable_income_monthly", period),
                ("ssi_countable_income", year),
            )
        ):
            countable = ssi_countable_income(
                person,
                period,
                parameters,
                earned_income=earned,
                unearned_income=unearned,
            )
            shares = where(couple_computation, 2, 1)
            payment = max_(0, person("ssi_amount_if_eligible", period) - countable)
            received = where(replaced, min_(received, payment * shares), received)
    student = _ssi_couple_income(
        person, period, "ssi_blind_or_disabled_working_student_exclusion_monthly"
    )
    earned = max_(0, earned - student)
    unearned = unearned + person(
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
    deeming = person("is_ssi_spousal_deeming_applies_monthly", period)
    exclude = include_spouse & ~deeming & (own >= rate)

    # 7 AAC 40.320(a)(4) also disregards the SSI reduction due to shelter.
    # With deeming, SSI cannot exceed the award on the claimant's cash alone.
    restore = (
        one_eligible
        & (person("ssi_in_kind_support_and_maintenance_monthly", period) > 0)
        & person("is_ssi_eligible", period)
        & person("takes_up_ssi_if_eligible", year)
    )
    individual = rate - own
    cash_ssi = where(
        deeming,
        min_(individual, person("ssi_amount_if_eligible", period) - combined),
        individual,
    )
    reduction = max_(0, max_(0, cash_ssi) - max_(0, person("uncapped_ssi", period)))
    return (
        where(exclude, own, combined)
        + where(restore, reduction, 0)
        + (received if received is not None else 0),
        where(exclude, rate + (combined - own), 0),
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
        "https://www.govinfo.gov/content/pkg/CFR-2025-title20-vol2/pdf/CFR-2025-title20-vol2-sec416-1163.pdf",
        "https://www.akleg.gov/statutesPDF/Title-47.pdf#page=203",
        "http://dpaweb.hss.state.ak.us/manuals/apa/452/452-1_payment_calculations.htm",
        "http://dpaweb.hss.state.ak.us/manuals/apa/460/460-6_income_exclusions_of_ineligible_spouse.htm",
    )

    def formula(person, period, parameters):
        people_in_budget = where(person("ssi_couple_computation_applies", period), 2, 1)
        received = _ssi_couple_income(person, period, "ssi")
        cash, _ = _ak_ssp_cash_budgets(person, period, parameters, received)
        budget = np.floor(max_(0, cash) + 0.5)
        return where(
            person("is_ssi_aged_blind_disabled", period), budget / people_in_budget, 0
        )
