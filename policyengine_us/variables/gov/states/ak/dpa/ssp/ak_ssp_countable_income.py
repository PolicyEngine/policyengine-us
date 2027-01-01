from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.income.ssi_earned_income import (
    ssi_earned_income_before_nese_deduction,
    ssi_self_employment_net,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._ssi_countable_income import (
    ssi_countable_income,
)
from policyengine_us.variables.gov.ssa.ssi._ssi_living_arrangement_amount import (
    ssi_living_arrangement_amount,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_couple_total,
    _ssi_separate_budgets,
    _ssi_spouse_index,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._apply_ssi_exclusions import (
    _apply_ssi_exclusions_monthly,
)


def _ak_ssp_joint_budget(person, period):
    # Federal SSI still combines two facility residents under 416.414(b)(2).
    # APA 460-2 A requires an individual budget for each resident.
    arrangement = person("ssi_federal_living_arrangement", period)
    medical = arrangement == arrangement.possible_values.MEDICAL_TREATMENT_FACILITY
    return person("ssi_couple_computation_applies", period) & ~medical


def _ak_ssp_cash_budgets(person, period, parameters, received=None):
    """Return available cash and the cash budget for the SSI payment cap."""
    claim_type = person("ak_ssp_claim_type", period)
    one_eligible = claim_type == claim_type.possible_values.COUPLE_ONE_ELIGIBLE
    couple_computation = _ak_ssp_joint_budget(person, period)
    pooled = person("ssi_couple_computation_applies", period) & ~couple_computation

    # 7 AAC 40.320 excludes in-kind support from the cash budget.
    # Keep cents from each annual source until the joint budget is rounded.
    year = period.this_year

    def cents(amount):
        return np.rint(amount.astype(np.float64) * 100)

    def budget(values):
        return where(
            couple_computation, _ssi_couple_total(person, year, values), values
        )

    separate = _ssi_separate_budgets(person, period) | pooled

    def annual_cents(source):
        amount = person(source, year)
        if source == "ssi_earned_income":
            # A spouse's excess business loss comes off only in a shared
            # budget. APA also separates two residents whom SSI pools.
            after_loss = person("ssi_earned_income_after_spousal_loss", year)
            amount = where(separate, max_(amount, 0), after_loss)
        return cents(amount)

    def yearly_average(source, unearned=False):
        average = budget(annual_cents(source)) / 100 / MONTHS_IN_YEAR
        if unearned:
            average = average - person("ssi_child_support_exclusion", period)
        return average

    def monthly_income(name, source, unearned=False):
        total = budget(annual_cents(source))
        average = yearly_average(source, unearned)

        # 7 AAC 40.300(c)-(d) counts wages and pensions when received.
        amount = person(name, period)
        simulation = person.simulation
        inputs = person.get_holder(name).get_input_periods(simulation.branch_name)
        months = year.get_subperiods(MONTH)
        supplied = set(inputs).intersection(months)
        use_month = np.abs(amount - average) >= 0.01
        if not supplied:
            use_month &= ~pooled & (person(name, year, options=[ADD]) != 0)
            return where(use_month, amount, average)

        # APA 460-2 A separates residents. The joint amount may be
        # entered on either spouse's row or repeated on both.
        spouse = np.maximum(_ssi_spouse_index(person, year), 0)
        sole_recipient = pooled & (total > 0) & (total[spouse] == 0)
        both = pooled & (total > 0) & (total[spouse] > 0)
        reported = np.zeros(person.count, dtype=np.float64)

        def monthly_cents(month):
            value = cents(person(name, month))
            return where(sole_recipient & (value == 0), value[spouse], value)

        # Input periods are shared across households. Only a nonzero
        # entry identifies a reported month for this person and source.
        if unearned:
            remaining = total - cents(
                person("ssi_child_support_exclusion", year, options=[ADD])
            )
        else:
            gross = cents(
                ssi_earned_income_before_nese_deduction(person, year, parameters)
            )
            gross_total = budget(gross)
            remaining = gross_total.copy()
            # 7 AAC 40.300(c) spreads gross profit over all twelve months.
            sources = parameters(year).gov.ssa.ssi.income.sources
            business = cents(ssi_self_employment_net(person, year, sources))
            monthly_profit = budget(business) / MONTHS_IN_YEAR
            net_average = np.rint(total / MONTHS_IN_YEAR)
            net_entry = np.zeros(person.count, dtype=bool)
        missing = np.full(person.count, MONTHS_IN_YEAR)
        for month in supplied:
            value = monthly_cents(month)
            reported += max_(value, value[spouse])
            remaining -= value
            missing -= value != 0
            if not unearned:
                # Allow a dollar for gross amounts entered in whole dollars.
                net_entry |= (value != 0) & (
                    (value < monthly_profit - 100) | (value == net_average)
                )

        if not unearned:
            deduction = gross_total - total
            net_remaining = remaining - deduction
            use_net = (
                (missing > 0)
                & (missing < MONTHS_IN_YEAR)
                & net_entry
                & (net_remaining >= -MONTHS_IN_YEAR)
            )
            remaining = where(use_net, net_remaining, remaining)

        residual = max_(0, remaining) / 100 / max_(1, missing)
        entry = monthly_cents(period)
        entered = (period in supplied) & (entry != 0)
        monthly = where(entered, entry / 100, residual)
        monthly = where(missing == MONTHS_IN_YEAR, average, monthly)
        monthly = where(total <= 0, amount, monthly)
        if not unearned:
            # Check each spouse before combining so offsets cannot hide wages.
            wages = cents(person("employment_income", year))
            premiums = max_(0, cents(person("pre_tax_health_insurance_premiums", year)))
            tolerance = max_(1, np.abs(business) * 1e-6)
            other = (wages > premiums) | (np.abs(gross - business) > tolerance)

            # Missing months absorb any positive remainder. Deduct only
            # from schedules matching gross earnings within a cent per month.
            unmatched = where(missing > 0, min_(0, remaining), remaining)
            use_gross = (
                (missing < MONTHS_IN_YEAR)
                & ~use_net
                & (np.abs(unmatched) <= MONTHS_IN_YEAR)
                & (deduction > 0)
                & (total > 0)
            )
            monthly = where(
                use_gross, max_(0, monthly - deduction / 100 / MONTHS_IN_YEAR), monthly
            )
            monthly = where((total <= 0) | (budget(other) > 0), monthly, average)
        # Without annual amounts keep each row's monthly receipts.
        # Otherwise the spouse without this income has a zero budget.
        no_annual = (total == 0) & (total[spouse] == 0)
        monthly = where(pooled & ~sole_recipient & ~no_annual, average, monthly)
        # With two recipients a zero or the entire year's income fixes
        # both shares. Other joint amounts leave the split unknown.
        joint = max_(entry, entry[spouse])
        annual = total + total[spouse]
        empty = ((period in supplied) & (joint == 0) & (reported > 0)) | (
            (period not in supplied) & (reported == annual)
        )
        full = (period in supplied) & (joint == annual)
        monthly = where(both & empty, 0, monthly)
        monthly = where(both & full, total / 100, monthly)
        # Compare in cents without treating a one-cent difference as
        # sub-cent because of binary floating point subtraction.
        difference = np.round((monthly - average) * 100, 8)
        # Even a one-cent annual pension belongs entirely to its month.
        known_share = both & (empty | full)
        return where(known_share | (np.abs(difference) >= 1), monthly, average)

    earned = monthly_income("ssi_marital_earned_income", "ssi_earned_income")
    # A resident's own reconciled wages settle even an ambiguous joint
    # schedule. Leave other earned income on its annual average.
    name = "monthly_employment_income"
    months = year.get_subperiods(MONTH)
    if np.any(pooled) and all(
        has_input_for_period(person.simulation, name, month) for month in months
    ):
        pay = np.array([person(name, month) for month in months], dtype=np.float64)
        wages = cents(person("employment_income", year))
        complete = (pay >= 0).all(axis=0) & (cents(pay.sum(axis=0)) == wages)
        other = annual_cents("ssi_earned_income") - wages
        earned = where(
            pooled & complete & (wages > 0),
            max_(0, cents(person(name, period)) + other / MONTHS_IN_YEAR) / 100,
            earned,
        )
    # 7 AAC 40.320(a)(18) excludes a third of absent-parent support.
    unearned = monthly_income(
        "ssi_marital_unearned_income", "ssi_unearned_income", unearned=True
    )
    # Keep the original budget amounts for SSI's own exclusions.
    budget_earned, budget_unearned = earned, unearned
    student = budget(
        person("ssi_blind_or_disabled_working_student_exclusion_monthly", period)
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
        # APA 452-5 C uses the comparable individual SSI benefit. Compute
        # it independently of federal overrides entered for other families.
        separate = pooled | (medical & deeming & ~one_eligible)
        if np.any(separate):
            participates = person("is_ssi_eligible", period) & person(
                "takes_up_ssi_if_eligible", year
            )
            award = where(participates, max_(0, individual), 0)
            if parameters(period).gov.ssa.ssi.abolish_ssi:
                award = 0
            received = where(separate, award, received)
            replaced &= ~separate
        # A couple's combined income can be entered for one spouse only.
        replaced = budget(replaced.astype(int)) > 0
        if np.any(replaced) and not any(
            has_input_for_period(person.simulation, name, when)
            for name, when in (
                ("ssi", period),
                ("ssi_if_takes_up", period),
                ("uncapped_ssi", period),
                ("ssi_countable_income_monthly", period),
                ("ssi_countable_income", year),
            )
        ):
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
        "https://www.akleg.gov/statutesPDF/aac%20Title%207.pdf#page=823",
        "https://www.govinfo.gov/content/pkg/CFR-2025-title20-vol2/pdf/CFR-2025-title20-vol2-sec416-1163.pdf",
        "https://www.akleg.gov/statutesPDF/Title-47.pdf#page=203",
        "http://dpaweb.hss.state.ak.us/manuals/apa/452/452-1_payment_calculations.htm",
        "http://dpaweb.hss.state.ak.us/manuals/apa/460/460-6_income_exclusions_of_ineligible_spouse.htm",
    )

    def formula(person, period, parameters):
        joint = _ak_ssp_joint_budget(person, period)
        people_in_budget = where(joint, 2, 1)
        ssi = person("ssi", period)
        received = where(joint, _ssi_couple_total(person, period.this_year, ssi), ssi)
        cash, _ = _ak_ssp_cash_budgets(person, period, parameters, received)
        budget = np.floor(max_(0, cash) + 0.5)
        return where(
            person("is_ssi_aged_blind_disabled", period), budget / people_in_budget, 0
        )
