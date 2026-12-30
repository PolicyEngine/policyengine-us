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
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    entered_values,
)


def _entered(person, name, period, otherwise):
    """Whether each person's own row has an entry for the period.

    Once one person enters a calculated variable, the engine stores a zero
    for everybody else. If no row shows an entry, all get ``otherwise``.
    """
    values = entered_values(person, name, period)
    if values is None or all(value is None for value in values):
        return person.filled_array(otherwise)
    return np.array([value is not None for value in values])


def _ak_ssp_cash_budgets(person, period, parameters, received=None):
    """Return available cash and the cash budget for the SSI payment cap."""
    claim_type = person("ak_ssp_claim_type", period)
    one_eligible = claim_type == claim_type.possible_values.COUPLE_ONE_ELIGIBLE
    couple_computation = person("ssi_couple_computation_applies", period)

    # 7 AAC 40.320 excludes in-kind support from the cash budget.
    # Keep cents from each annual source until the joint budget is rounded.
    year = period.this_year
    # Zeros and joint entries count from 2026 on.
    current = period.start.year >= 2026
    spouse = person("ssi_co_resident_spouse_index", year)
    partner = np.maximum(spouse, 0)

    def cents(amount):
        return np.rint(amount.astype(np.float64) * 100)

    def budget(values):
        return where(
            couple_computation, _ssi_couple_total(person, year, values), values
        )

    def yearly_average(source, unearned=False):
        average = budget(cents(person(source, year))) / 100 / MONTHS_IN_YEAR
        if unearned:
            average = average - person("ssi_child_support_exclusion", period)
        return average

    def monthly_income(name, source, unearned=False):
        annual = cents(person(source, year))
        total = budget(annual)
        average = yearly_average(source, unearned)

        # 7 AAC 40.300(c)-(d) counts wages and pensions when received.
        amount = person(name, period)
        simulation = person.simulation
        inputs = person.get_holder(name).get_input_periods(simulation.branch_name)
        months = year.get_subperiods(MONTH)
        supplied = set(inputs).intersection(months)
        use_month = np.abs(amount - average) >= 0.01
        if not supplied:
            use_month &= person(name, year, options=[ADD]) != 0
            return where(use_month, amount, average)

        # Each person's own entries decide which months are reported. A joint
        # entry is the couple's total, in either spouse's row or in both.
        remaining = total.copy()
        if unearned:
            remaining -= cents(
                person("ssi_child_support_exclusion", year, options=[ADD])
            )
        missing = np.full(person.count, MONTHS_IN_YEAR)
        zeros = np.zeros(person.count, dtype=int)
        entered, reported = person.filled_array(False), cents(amount)
        for month in supplied:
            value = cents(person(name, month))
            present = value != 0
            if current:
                present |= _entered(person, name, month, False)
                joint = (spouse >= 0) & person("ssi_couple_computation_applies", month)
                value = where(joint & (value == 0), value[partner], value)
                present |= joint & present[partner]
                zeros += present & (value == 0)
            if month == period:
                entered, reported = present, value
            remaining -= value
            missing -= present

        # If all twelve months are entered and don't add up to the year, the
        # zeros share the rest, as months left out do.
        conflict = (missing == 0) & (remaining != 0) & (zeros > 0)
        missing += where(conflict, zeros, 0)
        entered = entered & ~(conflict & (reported == 0))

        residual = max_(0, remaining) / 100 / max_(1, missing)
        monthly = where(entered, reported / 100, residual)
        monthly = where(missing == MONTHS_IN_YEAR, average, monthly)
        monthly = where(total <= 0, reported / 100 if current else amount, monthly)
        if not unearned:
            # 7 AAC 40.300(c) averages self-employment over the year.
            # Check each spouse before combining so offsets cannot hide wages.
            business = cents(person("self_employment_income", year)) + cents(
                person("sstb_self_employment_income", year)
            )
            wages = cents(person("employment_income", year))
            premiums = max_(0, cents(person("pre_tax_health_insurance_premiums", year)))
            other = (wages > premiums) | (annual != business)
            monthly = where((total <= 0) | (budget(other) > 0), monthly, average)
        # Compare in cents without treating a one-cent difference as
        # sub-cent because of binary floating point subtraction.
        difference = np.round((monthly - average) * 100, 8)
        return where(np.abs(difference) >= 1, monthly, average)

    earned = monthly_income("ssi_marital_earned_income", "ssi_earned_income")
    # 7 AAC 40.320(a)(18) excludes a third of absent-parent support.
    unearned = monthly_income(
        "ssi_marital_unearned_income", "ssi_unearned_income", unearned=True
    )
    # Keep the original budget amounts for SSI's own exclusions.
    budget_earned, budget_unearned = earned, unearned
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
    if received is not None:

        def differs(values, compared):
            return np.abs(values - compared) >= 0.01

        replaced = differs(
            budget_earned, person("ssi_marital_earned_income", period)
        ) | differs(budget_unearned, person("ssi_marital_unearned_income", period))
        # SSI's award beside a spouse's income takes a twelfth of the
        # claimant's year, also in a month that was entered.
        replaced |= deeming & (
            differs(budget_earned, yearly_average("ssi_earned_income"))
            | differs(budget_unearned, yearly_average("ssi_unearned_income", True))
        )
        # A couple's combined income can be entered for one spouse only.
        replaced = budget(replaced.astype(int)) > 0
        overridden = person.filled_array(False)
        for name, when in (
            ("ssi", period),
            ("ssi_if_takes_up", period),
            ("uncapped_ssi", period),
            ("ssi_countable_income_monthly", period),
            ("ssi_countable_income", year),
        ):
            if has_input_for_period(person.simulation, name, when):
                overridden |= _entered(person, name, when, True) if current else True
                if current:
                    # Everybody without an entry holds a stored zero here.
                    replaced |= ~overridden
        replaced &= budget(overridden.astype(int)) == 0
        if np.any(replaced):
            # 20 CFR 416.1163(e)(2) limits the deemed award to the
            # individual award. cash_ssi already excludes shelter support.
            countable = ssi_countable_income(
                person,
                period,
                parameters,
                earned_income=budget_earned,
                unearned_income=budget_unearned,
                spousal_deemed=0,
            )
            payment = where(
                one_eligible,
                cash_ssi,
                # The couple's rate goes with the spouse's income, which
                # doesn't count here during a spouse's stay in care.
                where(deeming, rate, person("ssi_amount_if_eligible", period))
                - countable,
            )
            participates = person("is_ssi_eligible", period) & person(
                "takes_up_ssi_if_eligible", year
            )
            award = budget(where(participates, max_(0, payment), 0))
            if parameters(period).gov.ssa.ssi.abolish_ssi:
                award = 0
            received = where(replaced, award, received)
            restore &= ~(replaced & one_eligible)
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
        "https://www.akleg.gov/basis/aac.asp?media=print&secStart=7.40.240&secEnd=7.40.395",
        "http://dpaweb.hss.state.ak.us/manuals/apa/442/442-2_earned_income_exclusions.htm",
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
