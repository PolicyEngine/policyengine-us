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


def _entered(person, name, period, fallback):
    """Read the original row before Core fills other people's blanks."""
    simulation = person.simulation
    situation = (
        getattr(simulation, "situation_input", None)
        or getattr(simulation, "_ltss_builder_input", None)
        or {}
    )
    rows = situation.get("people", {})
    if not rows or person.count % len(rows):
        return fallback
    entries = []
    for row in rows.values():
        value = row.get(name)
        if isinstance(value, dict):
            entries.append(
                any(str(k) == str(period) and v is not None for k, v in value.items())
            )
        else:
            entries.append(value is not None)
    if not any(entries):
        return fallback
    return np.tile(entries, person.count // len(rows))


def _ak_ssp_cash_budgets(person, period, parameters, received=None):
    """Return available cash and the cash budget for the SSI payment cap."""
    claim_type = person("ak_ssp_claim_type", period)
    one_eligible = claim_type == claim_type.possible_values.COUPLE_ONE_ELIGIBLE
    couple_computation = person("ssi_couple_computation_applies", period)

    # 7 AAC 40.320 excludes in-kind support from the cash budget.
    # Keep cents from each annual source until the joint budget is rounded.
    year = period.this_year
    # The state exclusion schedule is documented here from 2026 only.
    state = parameters(period).gov.states.ak.dpa.ssp
    current = period.start.year >= 2026
    spouse = person("ssi_co_resident_spouse_index", year)
    partner = np.maximum(spouse, 0)

    def cents(amount):
        return np.rint(amount.astype(np.float64) * 100)

    def budget(values):
        return where(
            couple_computation, _ssi_couple_total(person, year, values), values
        )

    def yearly_average(source, unearned=False, when=period):
        annual = cents(person(source, year))
        average = (
            where(
                person("ssi_couple_computation_applies", when),
                _ssi_couple_total(person, year, annual),
                annual,
            )
            / 100
            / MONTHS_IN_YEAR
        )
        if unearned:
            average = average - person("ssi_child_support_exclusion", when)
        return average

    def monthly_income(name, source, unearned=False, when=period):
        annual = cents(person(source, year))
        joint = person("ssi_couple_computation_applies", when)
        total = where(joint, _ssi_couple_total(person, year, annual), annual)
        average = yearly_average(source, unearned, when)

        # 7 AAC 40.300(c)-(d) counts wages and pensions when received.
        amount = person(name, when)
        simulation = person.simulation
        inputs = person.get_holder(name).get_input_periods(simulation.branch_name)
        months = year.get_subperiods(MONTH)
        supplied = set(inputs).intersection(months)
        use_month = np.abs(amount - average) >= 0.01
        if not supplied:
            use_month &= person(name, year, options=[ADD]) != 0
            return where(use_month, amount, average)

        # Each joint entry is already a total, even if repeated on both rows.
        remaining = total.copy()
        if unearned:
            remaining -= cents(
                person("ssi_child_support_exclusion", year, options=[ADD])
            )
        missing = np.full(person.count, MONTHS_IN_YEAR)
        entered = person.filled_array(False)
        reported = cents(amount)
        zeros = np.zeros(person.count, dtype=int)
        for month in supplied:
            value = cents(person(name, month))
            present = value != 0
            if current:
                present |= _entered(person, name, month, False)
                together = (spouse >= 0) & person(
                    "ssi_couple_computation_applies", month
                )
                value = where(together & (value == 0), value[partner], value)
                present |= together & present[partner]
                zeros += present & (value == 0)
            if month == when:
                entered = present
                reported = value
            remaining -= value
            missing -= present

        # With no blank month and an inconsistent annual total, retain
        # the former allocation over zero months.
        conflict = (missing == 0) & (remaining != 0) & (zeros > 0)
        missing += where(conflict, zeros, 0)
        entered &= ~(conflict & (reported == 0))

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
            monthly = where(
                (total <= 0) | other | (joint & other[partner]), monthly, average
            )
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
    shelter = (
        (person("ssi_in_kind_support_and_maintenance_monthly", period) > 0)
        & person("is_ssi_eligible", period)
        & person("takes_up_ssi_if_eligible", year)
    )
    restore = one_eligible & shelter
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
                # Direct array overrides without row metadata retain priority.
                overridden |= _entered(person, name, when, True) if current else True
                if current:
                    # Core also filled the other households' awards with zero.
                    replaced |= ~overridden
        replaced &= budget(overridden) == 0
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

    cap = where(exclude, rate + (combined - own), 0)
    cash = where(exclude, own, combined) + where(restore, reduction, 0)
    if received is None:
        return cash, cap
    if not current:
        return cash + received, cap

    # 7 AAC 40.320(a)(19): use each student's actual exclusion, even
    # in SSI months. A new quarter resets only the quarterly allowance.
    eligible = (
        (person("age", year) < state.student_age_limit)
        & person("is_full_time_student", year)
        & (person("is_blind", year) | person("meets_ssi_disability_criteria", year))
    )
    allowance = np.zeros(person.count)
    if np.any(eligible):
        annual_left = state.student_annual_limit
        annual_wages = max_(0, cents(person("ssi_earned_income", year)))
        total_wages = _ssi_couple_total(person, year, annual_wages)
        for month in year.get_subperiods(MONTH)[: period.start.month]:
            if (month.start.month - 1) % 3 == 0:
                quarter_left = state.student_quarterly_limit
            wages = monthly_income(
                "ssi_marital_earned_income", "ssi_earned_income", when=month
            )
            # A combined report alone cannot identify the earner. Use
            # each spouse's share of the year's earnings in joint months.
            joint = person("ssi_couple_computation_applies", month)
            wages = where(
                joint & (total_wages > 0),
                wages * annual_wages / max_(1, total_wages),
                wages,
            )
            allowance = min_(
                where(eligible, max_(0, wages), 0), min_(annual_left, quarter_left)
            )
            annual_left = annual_left - allowance
            quarter_left = quarter_left - allowance

    # 7 AAC 40.320(a)(20), (23), (b): the unused general exclusion
    # comes off earnings after the half exclusion. Keep federal spouse
    # deeming and the 40.370(f) cap on their own SSI basis.
    state_earned = max_(0, budget_earned - budget(allowance) - state.earned_exclusion)
    state_cash = max_(
        0, unearned + state_earned * (1 - state.earned_share) - state.general_exclusion
    )
    spouse_cash = where(exclude, 0, combined - own)
    state_cash += spouse_cash
    # 40.300(e): the SSI standard already accounts for student earnings.
    # Only available spouse income omitted from SSI remains to be added.
    standard = where(
        one_eligible | deeming, rate, budget(person("ssi_amount_if_eligible", period))
    )
    student_cash = standard + where(deeming, 0, spouse_cash)
    working_student = (budget(eligible) > 0) & (budget_earned > 0)
    positive = where(working_student, student_cash, cash + received)
    # Shelter alone can reduce SSI to zero. Disregard that reduction
    # for APA, without overriding an explicit award or an abolition.
    if not parameters(period).gov.ssa.ssi.abolish_ssi:
        sheltered = shelter & (budget(overridden) == 0) & (received <= 0)
        cash_award = where(one_eligible, cash_ssi, standard - own)
        state_cash = where(
            sheltered & (cash_award > 0),
            where(working_student, student_cash, combined + cash_award),
            state_cash,
        )
    return where(received > 0, positive, state_cash), cap


class ak_ssp_countable_income(Variable):
    value_type = float
    entity = Person
    label = "Alaska Adult Public Assistance countable income"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.AK
    reference = (
        "https://www.akleg.gov/basis/aac.asp?media=print&secStart=7.40.240&secEnd=7.40.395",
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
