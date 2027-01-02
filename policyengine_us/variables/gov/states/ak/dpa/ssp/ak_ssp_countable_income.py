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
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._ssi_need_based_pension import (
    ssi_need_based_pension,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income.ssi_blind_or_disabled_working_student_exclusion_monthly import (
    state_student_exclusion,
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
            return where(use_month, amount, average), False

        # APA 460-2 A separates residents. The joint amount may be
        # entered on either spouse's row or repeated on both.
        spouse = np.maximum(_ssi_spouse_index(person, year), 0)
        sole_recipient = pooled & (total > 0) & (total[spouse] == 0)
        both = pooled & (total > 0) & (total[spouse] > 0)
        reported = np.zeros(person.count, dtype=np.float64)
        largest = np.zeros_like(reported)
        prior = np.zeros_like(reported)
        positive = np.zeros(person.count, dtype=int)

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
            receipt = max_(value, value[spouse])
            largest = max_(largest, receipt)
            reported += receipt
            positive += receipt > 0
            if month.start < period.start:
                prior += receipt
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
        # Without annual shares a repeated total identifies no individual
        # amounts. Retain the joint SSI calculation for that receipt.
        no_annual = (total == 0) & (total[spouse] == 0)
        repeated = pooled & no_annual & entered & (entry == entry[spouse])
        monthly = where(pooled & ~sole_recipient & ~no_annual, average, monthly)
        joint = where(period in supplied, max_(entry, entry[spouse]), 0)
        annual = total + total[spouse]
        # A receipt exceeding the only known annual share leaves the
        # excess for the other resident, spread over the receipt months.
        excess = (
            pooled & (sole_recipient | sole_recipient[spouse]) & (reported > annual)
        )
        share = where(excess & (total == 0), reported - annual, total)

        # Preserve receipt months using the annual proportions when the
        # split is unknown. Round cumulative cents for one spouse and give
        # the other the balance so both annual and monthly totals reconcile.
        first = np.arange(person.count) < spouse
        fraction = where(first, share, share[spouse]) / max_(1, share + share[spouse])

        def allocated(amount):
            part = np.rint(amount * fraction)
            return where(first, part, amount - part)

        split = allocated(prior + joint) - allocated(prior)
        # The annual sources may omit part of the reported cash, for
        # example Social Security beside two annual pension amounts.
        balance = max_(0, share - allocated(reported)) / max_(
            1, MONTHS_IN_YEAR - positive
        )
        scheduled = (both & (reported > 0)) | excess
        monthly = where(scheduled, where(joint > 0, split, balance) / 100, monthly)
        # Equal annual shares and identical recurring receipts cannot
        # distinguish alternating recipients from a steady split. Retain
        # the joint exclusion unless an individual schedule resolves it.
        repeated |= (
            both
            & (total == total[spouse])
            & (reported == annual)
            & (positive > 1)
            & (largest * positive == reported)
            & (joint > 0)
        )
        # Compare in cents without treating a one-cent difference as
        # sub-cent because of binary floating point subtraction.
        difference = np.round((monthly - average) * 100, 8)
        # Even a one-cent annual pension belongs entirely to its month.
        keep = scheduled | (np.abs(difference) >= 1)
        return where(keep, monthly, average), repeated

    earned, joint_pay = monthly_income("ssi_marital_earned_income", "ssi_earned_income")
    # A resident's own reconciled wages settle even an ambiguous joint
    # schedule. Leave other earned income on its annual average.
    name = "monthly_employment_income"
    months = year.get_subperiods(MONTH)
    settled = np.zeros(person.count, dtype=bool)
    if np.any(pooled) and all(
        has_input_for_period(person.simulation, name, month) for month in months
    ):
        pay = cents(np.array([person(name, month) for month in months]))
        wages = cents(person("employment_income", year))
        complete = (pay >= 0).all(axis=0) & (pay.sum(axis=0) == wages) & (wages > 0)
        settled = pooled & complete
        other = annual_cents("ssi_earned_income") - wages
        # POMS SI 00820.102 C.2 excludes salary reductions from wages.
        # Allocate premiums with pay and spread profit under 7 AAC 40.300(c).
        premiums = min_(
            wages, max_(0, cents(person("pre_tax_health_insurance_premiums", year)))
        )
        business = other + premiums
        net = np.rint(
            max_(0, pay - premiums * pay / max_(1, wages) + business / MONTHS_IN_YEAR)
        )
        # Each reported couple amount already includes the known wages.
        spouse = np.maximum(_ssi_spouse_index(person, year), 0)
        joint_pay = joint_pay & ~(complete | complete[spouse])
        joint_name = "ssi_marital_earned_income"
        if np.any(pooled & ~complete & complete[spouse]):
            receipts = np.array(
                [
                    cents(person(joint_name, month))
                    if has_input_for_period(person.simulation, joint_name, month)
                    else np.zeros(person.count)
                    for month in months
                ]
            )
            joint = max_(receipts, receipts[:, spouse])
            known = joint > 0
            rest = where(known, joint - net[:, spouse], 0)
            missing = (~known).sum(axis=0)
            balance = wages + other - rest.sum(axis=0)
            # A zero annual wage does not rule out other earned income.
            # Use the annual balance only for months without receipts.
            use_schedule = pooled & ~complete & complete[spouse]
            identified = use_schedule & (rest >= 0).all(axis=0) & known.any(axis=0)
            index = period.start.month - 1
            earned = where(identified & known[index], rest[index] / 100, earned)
            earned = where(
                identified & ~known[index] & (wages + other > 0) & (balance >= 0),
                balance / max_(1, missing) / 100,
                earned,
            )
            # Inconsistent receipts still cap the other spouse's pay.
            earned = where(
                use_schedule & ~identified & known[index],
                min_(earned, max_(0, rest[index]) / 100),
                earned,
            )
        earned = where(settled, net[period.start.month - 1] / 100, earned)
    # 7 AAC 40.320(a)(18) excludes a third of absent-parent support.
    unearned, joint_pension = monthly_income(
        "ssi_marital_unearned_income", "ssi_unearned_income", unearned=True
    )
    # Keep the original budget amounts for SSI's own exclusions.
    budget_earned, budget_unearned = earned, unearned
    student = budget(
        person("ssi_blind_or_disabled_working_student_exclusion_monthly", period)
    )
    if np.any(settled):
        # Use the same receipt months for both SSI student limits.
        student = where(
            settled,
            state_student_exclusion(
                person,
                period,
                parameters,
                lambda month: where(
                    settled,
                    net[month.start.month - 1] / 100,
                    person("ssi_earned_income", month),
                ),
            ),
            student,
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
    if np.any(pooled):
        # 7 AAC 40.320(a)(23) excludes need-based income from the $20 disregard.
        need = where(
            pooled, min_(ssi_need_based_pension(person, period), max_(unearned, 0)), 0
        )
        individual_cash = (
            _apply_ssi_exclusions_monthly(earned, unearned - need, parameters, period)
            + need
        )
        own = where(pooled, individual_cash, own)
        combined = where(pooled, individual_cash, combined)
    if np.any(joint_pay | joint_pension):
        shared = person("ssi_countable_income_monthly", period)
        # A recurring total may appear on only one row. Use that same
        # joint budget for both residents, just as for a repeated entry.
        spouse = np.maximum(_ssi_spouse_index(person, year), 0)
        shared = max_(shared, shared[spouse])
        combined = where(joint_pay | joint_pension, shared, combined)
        own = where(joint_pay | joint_pension, shared, own)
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
