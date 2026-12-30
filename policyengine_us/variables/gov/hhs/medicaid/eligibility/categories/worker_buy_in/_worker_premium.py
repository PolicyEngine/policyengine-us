"""Monthly premium schedules. Enrollment charges are evaluated separately."""

from datetime import date

import numpy as np
from policyengine_us.model_api import MONTHS_IN_YEAR, has_input_for_period
from policyengine_us.variables.gov.hhs.medicaid.income.medicaid_household_income_monthly import (
    current_medicaid_household_income,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._apply_ssi_exclusions import (
    _apply_ssi_exclusions_monthly,
)
from policyengine_us.tools.social_security.cola import (
    apply_colas,
    read_parameter_events,
)
from policyengine_us.variables.gov.hhs.medicaid.eligibility.categories.worker_buy_in._worker_amounts import (
    worker_value,
)
from policyengine_us.variables.gov.hhs.medicaid.eligibility.categories.worker_buy_in._worker_budget import (
    schedules,
    poverty,
    worker_income_size,
    spouse_info,
    spouse_value,
    net_income,
    parent_amount,
    student_disregard,
    wisconsin_guideline,
    wisconsin_cola,
)


from policyengine_us.variables.gov.hhs.medicaid.income._non_filer_household import (
    _shares_parent_id,
    _shares_co_resident_parent,
)
from policyengine_us.variables.gov.hhs.medicaid.income._medicaid_parents import (
    medicaid_parent_indices,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    household_member_indices,
    has_parent_ids,
)


def minnesota_family(person, period, p, spouse, active):
    """EPM 2.3.5.1.2. Count each relative once even when two links identify them."""
    year = period.this_year
    age = person("age_in_month", period)
    young = age < p.dependent_age
    first, second = medicaid_parent_indices(person, year)
    parent_1 = person("parent_1_id", year)
    parent_2 = person("parent_2_id", year)
    ids = np.arange(person.count)
    linked = has_parent_ids(person, year)
    expected = person("current_pregnancies", year)
    partner = (spouse >= 0) & (spouse_value(active, spouse) == 0)
    size = 1 + partner + expected + spouse_value(expected, spouse)
    family = person.family.reference_entity.members_entity_id
    for member in household_member_indices(person):
        same_family = family == family[member]
        other = (member >= 0) & (member != ids) & (member != spouse)
        parent = (member == first) | (member == second)
        child = (first[member] == ids) | (second[member] == ids)
        stepchild = (spouse >= 0) & (
            (first[member] == spouse) | (second[member] == spouse)
        )
        # A shared parent can live elsewhere.
        sibling = _shares_parent_id(
            parent_1, parent_2, member
        ) | _shares_co_resident_parent(first, second, member)
        # Without parent links use the nuclear family as the relationship proxy.
        relative = np.where(
            young,
            parent | sibling | (same_family & ~linked),
            young[member] & (child | stepchild | (same_family & ~linked[member])),
        )
        size = (
            size
            + (other & relative)
            + np.where(young & other & parent, expected[member], 0)
        )
    return size


def minnesota_charge(p, gross, other, guideline):
    # DHS's estimator truncates intermediate rates to five decimals.
    dollars = np.floor(gross)
    position = np.maximum(dollars / guideline - p.sliding_floor, 0)
    slope = (p.premium_high_rate - p.sliding_base) / (
        p.premium_high_fpl - p.sliding_floor
    )
    rate = np.minimum(
        p.premium_high_rate,
        p.sliding_base + np.floor(np.round(position * slope * 1e5, 7)) / 1e5,
    )
    return np.maximum(p.premium_min, np.floor(np.round(dollars * rate, 6))) + np.floor(
        other * p.premium_unearned_rate
    )


def minnesota_update(person, previous, parameters, p, active):
    # Minn. Stat. 256B.057 subd. 9(d),(f). Reprice the previous income
    # for the new guideline and Title II adjustment only. A simultaneous
    # raise does not become billable until the next full review.
    upcoming = previous.offset(1)
    spouse, _ = spouse_info(person, previous)
    size = minnesota_family(person, previous, p, spouse, active)
    old = poverty(size, "MN", p, previous, parameters)
    new = poverty(size, "MN", p, upcoming, parameters)
    gross = gross_income(person, previous, parameters)
    other = worker_value(
        person, previous, parameters, "medicaid_worker_buy_in_unearned_income"
    )
    cola = np.maximum(
        person("medicaid_worker_buy_in_social_security_cola", upcoming), 0
    )
    minor = person("age_in_month", previous) < p.parent_income_age
    gross = gross + np.where(minor, parent_amount(person, previous.this_year, gross), 0)
    revised = minnesota_charge(p, gross + cola, other + cola, new)
    return revised - minnesota_charge(p, gross, other, old)


def band(value, levels, charges, strict=True):
    # A strict threshold means income equal to the threshold stays below.
    index = np.searchsorted(levels, value, side="left" if strict else "right")
    return np.asarray(charges, dtype=float)[index]


def masshealth(person, period, p, ratio):
    thresholds = np.asarray(p.premium_steps)
    start = np.maximum(np.searchsorted(thresholds, ratio, side="left") - 1, 0)
    fraction = (ratio - thresholds[start]) / p.premium_step_width
    # Compare the upper end of each step at the same precision as
    # the stored FPL ratio. For example float32(3.2) is just above
    # 3.2 but belongs in the tier ending at 320 percent.
    rung = np.floor(fraction)
    boundary = (thresholds[start] + rung * p.premium_step_width).astype(ratio.dtype)
    steps = np.maximum(rung - (ratio <= boundary), 0)
    charge = (
        np.asarray(p.premium_base)[start]
        + steps * np.asarray(p.premium_increment)[start]
    )
    supplement = band(ratio, p.supplemental_steps, [0, *p.supplemental_rates])
    # 130 CMR 506.011(B)(2)(c)-(d). An assistance award offsets
    # the full premium and precludes the supplemental rate.
    award = np.maximum(person("ma_commonhealth_premium_assistance", period), 0)
    reduced = person("ma_medicaid_worker_supplemental_premium", period) & (award == 0)
    net = charge * np.where(reduced, supplement, 1) - award
    return np.where(ratio > p.premium_floor_fpl, np.maximum(net, 0), 0)


def north_carolina(person, year, parameters, p, income, line, pair, charge):
    """Quote a level HCWD premium assuming the current net budget continues."""
    # G.S. 108A-66.1(d) includes both endpoints. Do not round the poverty
    # guideline before comparing it with the applicant's monthly income.
    first = np.where(pair, p.premium_amounts_couple[1], p.premium_amounts[1])
    full = np.where(pair, p.premium_amounts_couple[-1], p.premium_amounts[-1])
    ceiling = line * p.full_premium_fpl
    charge = np.where(
        income >= line * p.premium_floor_fpl, np.maximum(charge, first), 0
    )
    charge = np.where(income >= ceiling, full, charge)

    # Attachment 2.6-A, 12n caps the sliding scale below 450%. Section
    # 1916(g)(1)(B) includes equality. Round the level quote down to cents
    # so twelve payments cannot exceed the annual limit.
    cents_per_dollar = 100
    # Recover whole cents from the model's float32 dollar amounts first.
    income_cents = np.rint(income.astype(float) * cents_per_dollar)
    cap = np.floor(income_cents * p.premium_cap_rate) / cents_per_dollar
    charge = np.where(income <= ceiling, np.minimum(charge, cap), charge)

    # Section 1916(g)(2) separately mandates the full charge based on the
    # worker's own IRC 62 AGI. Section 215(i)(2)(A)(ii) indexes the cutoff.
    cutoff = apply_colas(
        p.full_premium_agi_base,
        p.full_premium_agi_base_year,
        str(year.first_month),
        read_parameter_events(parameters, year.start.year),
    )
    agi = person("medicaid_adjusted_gross_income_person", year)
    return np.where(agi > float(cutoff), full, charge)


def utah_couple_income(person, period, parameters, spouse, earned, other):
    # Utah §§431-2.B-C, 431-5 and 462-1.B.3. Each worker can deduct only
    # their own work costs. Apply the general and earned exclusions once.
    blind = person("is_blind", period.this_year)
    irwe = person("medicaid_ltss_impairment_related_work_expenses", period)
    bwe = person("medicaid_ltss_blind_work_expenses", period)
    wages = np.maximum(earned - np.where(blind, 0, np.maximum(irwe, 0)), 0)
    blind_costs = np.where(blind, np.clip(bwe, 0, wages), 0)
    return _apply_ssi_exclusions_monthly(
        wages + spouse_value(wages, spouse),
        other + spouse_value(other, spouse),
        parameters,
        period,
        blind_work_expense=blind_costs + spouse_value(blind_costs, spouse),
    )


def assessment(person, period, parameters, participants=None):
    can_join = person("medicaid_worker_buy_in_eligible", period)
    active = can_join if participants is None else participants & can_join
    if not active.any():
        return 0
    year = period.this_year
    state = person.household("state_code_str", year)
    spouse, married = spouse_info(person, period)
    size = worker_income_size(person, period, parameters, state, spouse, married)
    earned = np.maximum(
        worker_value(person, period, parameters, "medicaid_worker_buy_in_earnings"), 0
    )
    other = np.maximum(
        worker_value(
            person, period, parameters, "medicaid_worker_buy_in_unearned_income"
        ),
        0,
    )
    gross = earned + other
    income = worker_value(
        person, period, parameters, "medicaid_worker_buy_in_countable_income"
    )
    insurance = np.maximum(person("medicaid_worker_buy_in_health_premiums", period), 0)
    due = np.zeros(person.count)
    for code, mask, p in schedules(person, period, parameters):
        if not (mask & can_join).any():
            continue
        line = poverty(size, code, p, period, parameters)
        ratio = income / line
        charge = 0
        if code in (
            "GA",
            "AZ",
            "IA",
            "KS",
            "MO",
            "NC",
            "OR",
            "IN",
            "WV",
            "CO",
            "MT",
            "ME",
            "LA",
            "NJ",
            "RI",
            "MD",
        ):
            value = ratio
            if code in ("AZ", "KS", "MO", "NC"):
                value = income
            if code in ("IA", "OR", "WV"):
                value = gross
            if (
                code == "IA"
                and p.cola_count_month <= period.start.month < p.premium_update_month
            ):
                # 441 IAC 75.6(6)(b)(1) retains the exclusion until the
                # new premium schedule even after eligibility updates.
                cola = person("medicaid_worker_buy_in_social_security_cola", period)
                value = gross - np.clip(cola, 0, other)
            if code == "MT":
                both = spouse_value(active, spouse) > 0
                own = net_income(person, period, parameters, earned, other)
                value = np.where(
                    both, ratio, own / poverty(1, code, p, period, parameters)
                )
            if code == "IN":
                value = gross + spouse_value(gross, spouse)
            strict = code not in ("GA", "IN", "MO", "OR", "RI", "WV")
            charge = band(value, p.premium_thresholds, p.premium_amounts, strict)
            if code == "IA":
                charge = np.where(
                    value >= p.premium_thresholds[-1], p.premium_amounts[-1], charge
                )
            if code == "RI":
                senior = person("age_in_month", period) >= p.senior_age
                household = net_income(
                    person,
                    period,
                    parameters,
                    earned + spouse_value(earned, spouse),
                    other + spouse_value(other, spouse),
                )
                fee = band(
                    household / line, p.premium_thresholds, p.premium_amounts, False
                )
                charge = np.where(senior, np.minimum(fee, p.sherlock_maximum), charge)
            if code == "GA":
                adult = person("age_in_month", period) >= p.premium_min_age
                charge = np.where(
                    adult, np.minimum(charge, income * p.premium_cap_rate), 0
                )
            if code == "MD":
                pct = band(value, p.premium_thresholds, p.premium_rates)
                charge = np.where(pct > 0, income * pct, charge)
            if code == "CO":
                charge = np.minimum(charge, p.premium_cap_rate * income)
                charge = np.where(
                    (
                        person("is_pregnant_for_medicaid_nfc", year)
                        & ~person("is_pregnant", year)
                    ),
                    0,
                    charge,
                )
            if code in ("KS", "MO", "NC", "IN"):
                two = band(
                    value, p.premium_thresholds_couple, p.premium_amounts_couple, strict
                )
                pair = married
                if code == "KS":
                    pair = size > 1
                if code == "IN":
                    pair = spouse_value(active, spouse) > 0
                charge = np.where(pair, two, charge)
            if code == "KS" and (mask & (size > 2)).any():
                # KEESM 2664.5 sets a separate three-person threshold.
                # Apply the shared 2–3 person band unless the agency supplied
                # an F-8 amount. The exemption applies to either amount.
                floor = line * p.three_person_premium_floor
                amount = charge
                if has_input_for_period(
                    person.simulation, "medicaid_worker_buy_in_agency_charge", period
                ):
                    amount = person("medicaid_worker_buy_in_agency_charge", period)
                charge = np.where(size > 2, np.where(value > floor, amount, 0), charge)
            if code == "NC":
                charge = north_carolina(
                    person, year, parameters, p, income, line, pair, charge
                )
            if code == "IN":
                credit = insurance + np.where(pair, spouse_value(insurance, spouse), 0)
                charge = np.maximum(charge - credit, 0)
            if code == "LA":
                delayed = np.zeros(person.count, dtype=bool)
                for offset in range(p.premium_delay_months):
                    delayed = delayed | person(
                        "medicaid_worker_buy_in_initial_month", period.offset(-offset)
                    )
                charge = np.where(delayed, 0, charge)
        elif code == "MA":
            family = current_medicaid_household_income(person, period)
            n = person("medicaid_household_size", year)
            charge = masshealth(
                person, period, p, family / poverty(n, code, p, period, parameters)
            )
        elif code == "CT":
            # The eligibility AGI test is individual. The premium includes
            # only worker and spouse income but credits all family insurance.
            work_cost = np.maximum(
                person("medicaid_ltss_impairment_related_work_expenses", period), 0
            )
            own = np.maximum(gross - work_cost, 0)
            family = own + spouse_value(own, spouse)
            guideline = poverty(person.family.nb_persons(), code, p, period, parameters)
            excess = np.maximum(family - guideline * p.premium_floor_fpl, 0)
            amount = p.premium_rate * excess - person.family.sum(insurance)
            capped = (family >= guideline * p.premium_cap_min_fpl) & (
                family <= guideline * p.premium_cap_max_fpl
            )
            charge = np.where(
                capped, np.minimum(amount, p.premium_cap_rate * family), amount
            )
        elif code == "MI":
            magi = person("medicaid_magi_person", period)
            charge = np.where(magi >= line * p.premium_at_fpl, magi * p.premium_rate, 0)
            charge = np.where(
                magi * MONTHS_IN_YEAR > p.premium_reported_above_annual,
                person("medicaid_worker_buy_in_agency_charge", period),
                charge,
            )
        elif code == "NE":
            brackets = np.asarray(p.premium_thresholds)
            floor = band(ratio, brackets, [0, *brackets], False)
            rate = band(ratio, brackets, p.premium_rates, False)
            charge = np.floor(line * floor * rate + 0.5)
        elif code == "ND":
            charge = np.floor(gross * p.premium_rate + 0.5)
        elif code == "NV":
            charge = income * band(ratio, p.premium_thresholds, p.premium_rates, False)
        elif code == "UT":
            excluded = student_disregard(person, period, parameters, earned, state)
            worker = net_income(person, period, parameters, earned - excluded, other)
            partner = spouse_value(active, spouse) > 0
            partner_income = spouse_value(worker, spouse)
            # §462-1.B.1(c) uses two people for an ABD couple even
            # if only one works and the other spouse has no income.
            abd = (
                person("is_ssi_aged", year)
                | person("is_blind", year)
                | person("meets_ssi_disability_criteria", year)
                | (person("social_security_disability", period) > 0)
            )
            couple = partner | (spouse_value(abd, spouse) > 0)
            include = couple | (married & (partner_income > 0))
            joint = utah_couple_income(
                person, period, parameters, spouse, earned - excluded, other
            )
            net = np.where(couple, joint, worker + partner_income)
            minor = person("age_in_month", period) < p.minor_age
            deemed = np.maximum(
                person(
                    "ssi_unearned_income_deemed_from_ineligible_parent_monthly", period
                ),
                0,
            )
            net = net + np.where(minor, deemed, 0)
            guideline = poverty(1 + include.astype(int), code, p, period, parameters)
            tier_rate = np.zeros(person.count)
            for threshold, rate in zip(p.premium_thresholds, p.premium_rates[1:]):
                tier_rate = np.where(
                    net > np.ceil(np.round(guideline * threshold, 6)), rate, tier_rate
                )
            deductions = insurance + np.where(
                partner, spouse_value(insurance, spouse), 0
            )
            # The tier can reflect both spouses even if the invoice is
            # based only on the sole purchaser's income (§462-1.B.3).
            amount = np.where(partner, joint, worker)
            charge = np.maximum(amount - deductions, 0) * tier_rate
            # Keep the combined invoice exact when its cents are odd.
            cents_per_dollar = 100
            cents = np.rint(charge * cents_per_dollar)
            first = np.arange(person.count) < spouse
            share = np.where(first, np.ceil(cents / 2), np.floor(cents / 2))
            charge = np.where(partner, share / cents_per_dollar, charge)
        elif code == "WA":
            ssi = parameters(period).gov.ssa.ssi.amount.individual
            excess = np.maximum(other - ssi, 0) * p.premium_excess_mnil_rate
            basis = (
                excess
                + other * p.premium_unearned_rate
                + np.maximum(earned - p.premium_earned_disregard, 0)
                * p.premium_earned_rate
            )
            charge = np.minimum(gross * p.premium_cap_rate, np.floor(basis))
        elif code == "WI":
            threshold = (
                wisconsin_guideline(person, 1, period, parameters)
                * p.premium_excess_fpl
            )
            adult = person("age_in_month", period) >= p.premium_min_age
            work_cost = np.maximum(
                person("medicaid_ltss_impairment_related_work_expenses", period), 0
            )
            medical = np.maximum(person("wi_medicaid_worker_medical_costs", period), 0)
            cola = wisconsin_cola(person, period, other)
            amount = np.maximum(
                gross - threshold - insurance - work_cost - medical - cola, 0
            )
            # MEH §26.5.1.1 adds the overage after rounding the ordinary
            # premium and only for a member who owes one.
            assessment_due = person(
                "wi_medicaid_worker_independence_assessment", period
            )
            charge = np.where(
                adult & (gross > threshold),
                np.floor(p.premium_min + amount * p.premium_rate) + assessment_due,
                0,
            )
        elif code == "WY":
            charge = p.premium_rate * (
                earned + np.maximum(other - p.premium_unearned_disregard, 0)
            )
        elif code == "PA":
            own = net_income(person, period, parameters, earned, other)
            agi = person.tax_unit("adjusted_gross_income", year)
            full = (ratio > p.wjs_full_over_fpl) & (agi >= p.wjs_full_annual_agi_min)
            charge = np.where(
                full,
                p.wjs_full_premium,
                own * np.where(ratio > p.wjs_over_fpl, p.wjs_rate, p.premium_rate),
            )
            # PA DHS PUB 476.1 VI, p. 2. An approved good-cause
            # exception also excuses the premium for that month.
            leave = person("medicaid_worker_buy_in_work_extension_applies", period)
            charge = np.where(leave, 0, charge)
        elif code == "MN":
            budget = minnesota_family(person, period, p, spouse, active)
            guideline = poverty(budget, code, p, period, parameters)
            minor = person("age_in_month", period) < p.parent_income_age
            parents = np.where(minor, parent_amount(person, year, gross), 0)
            charge = minnesota_charge(p, gross + parents, other, guideline)
        elif code == "AK":
            rate = (
                ratio - p.premium_fpl_floor
            ) / p.premium_divisor - p.premium_family_adjustment * (size - 1)
            charge = income * np.clip(rate, 0, p.premium_cap_rate)
        elif code == "ID":
            excess = income - line * p.premium_high_fpl
            charge = np.where(
                excess > 0,
                p.premium_high_rate * excess,
                np.where(ratio >= p.premium_floor_fpl, p.premium_min, 0),
            )
        if code in ("ME", "IN"):
            # Allocate one combined invoice equally when both participate.
            both = spouse_value(active, spouse) > 0
            charge = np.where(both, charge / 2, charge)
        due = np.where(mask, charge, due)
    return np.where(can_join, np.maximum(np.round(due, 2), 0), 0)


def gross_income(person, month, parameters):
    return worker_value(
        person, month, parameters, "medicaid_worker_buy_in_earnings"
    ) + worker_value(
        person, month, parameters, "medicaid_worker_buy_in_unearned_income"
    )


def purchaser_basis(person, month, parameters, participants):
    # Maine bills once per purchasing couple. Minnesota counts a spouse
    # in family size unless the spouse also buys MA-EPD. Reprice the
    # projection for the purchasing group, preserving agency assessments.
    if participants is None:
        return person("medicaid_worker_buy_in_premium_basis", month)
    revised = assessment(person, month, parameters, participants)
    if has_input_for_period(
        person.simulation, "medicaid_worker_buy_in_premium_basis", month
    ):
        state = person.household("state_code_str", month.this_year)
        agency = person("medicaid_worker_buy_in_premium_basis", month)
        return np.where(np.isin(state, ["ME", "MN"]), agency, revised)
    return revised


def reviewed_charge(
    person, period, parameters, state, current, initial, active, participants
):
    # Use separate assessments to avoid recursively computing prior bills.
    # Stop at the first break or new determination for each person.
    previous = person("medicaid_worker_buy_in_continuing", period)
    review = person("medicaid_worker_buy_in_review_month", period)
    held = np.isin(state, ["IA", "KS", "ME", "MN", "WV"])
    lagged = np.isin(state, ["WA", "MA"])
    follow = active & previous & ~initial & ((held & ~review) | lagged)
    if not follow.any():
        return current

    history = []
    for i in range(1, period.start.month):
        month = period.offset(-i)
        follow = follow & person("medicaid_worker_buy_in_eligible", month)
        if not follow.any():
            break
        basis = person("medicaid_worker_buy_in_premium_basis", month)
        # Keep the projected incomes of the assessment month, but do not
        # restore a declined spouse while carrying the quote forward.
        joint = follow & np.isin(state, ["ME", "MN"])
        if participants is not None and joint.any():
            revised = purchaser_basis(person, month, parameters, participants)
            basis = np.where(joint, revised, basis)
        history.append((month, follow, basis))
        follow = (
            follow
            & held
            & person("medicaid_worker_buy_in_continuing", month)
            & ~person("medicaid_worker_buy_in_initial_month", month)
            & ~person("medicaid_worker_buy_in_review_month", month)
        )
    # A December assessment can also be supplied for a January renewal.
    if follow.any() and len(history) == period.start.month - 1:
        month = period.offset(-period.start.month)
        prior = person(
            "medicaid_worker_buy_in_prior_december_premium", period.this_year
        )
        known = follow & (prior >= 0)
        if known.any():
            history.append((month, known, prior))

    amount = current
    elapsed = np.zeros(person.count, dtype=int)
    for month, use, basis in reversed(history):
        upcoming = month.offset(1)
        next_basis = (
            current
            if upcoming == period
            else person("medicaid_worker_buy_in_premium_basis", upcoming)
        )
        carried = np.where(elapsed == 0, basis, amount)
        # Maine holds the projection fixed. Iowa does not reduce a premium
        # solely because the federal poverty guideline changes.
        fixed = state == "ME"
        if (use & (state == "IA")).any():
            fixed |= (state == "IA") & (
                gross_income(person, upcoming, parameters)
                >= gross_income(person, month, parameters)
            )
        adjusted = np.where(fixed, carried, np.minimum(carried, next_basis))
        # Treat the observed income change as reported that month.
        # Kansas and Minnesota lower the charge the following month.
        deferred = (state == "KS") | (state == "MN")
        adjusted = np.where(deferred, np.minimum(carried, basis), adjusted)
        if (use & (state == "MN")).any():
            mn = parameters(
                upcoming
            ).gov.hhs.medicaid.eligibility.categories.worker_buy_in.MN
            if upcoming.start.month == mn.fpl_month:
                delta = minnesota_update(person, month, parameters, mn, active)
                adjusted = np.where(
                    state == "MN", np.maximum(adjusted + delta, 0), adjusted
                )
        elapsed += use
        if (use & (state == "KS")).any():
            ks = parameters(
                period
            ).gov.hhs.medicaid.eligibility.categories.worker_buy_in.KS
            reset = (state == "KS") & (elapsed % ks.premium_review_months == 0)
            adjusted = np.where(reset, next_basis, adjusted)
        # Washington changes follow processing. Massachusetts delays increases.
        adjusted = np.where(state == "WA", basis, adjusted)
        amount = np.where(use, adjusted, amount)
    return amount


def quote(person, period, parameters, participants=None):
    active = person("medicaid_worker_buy_in_eligible", period)
    if participants is not None:
        active = active & participants
    if not active.any():
        return 0
    state = person.household("state_code_str", period.this_year)
    initial = person("medicaid_worker_buy_in_initial_month", period)
    amount = purchaser_basis(person, period, parameters, participants)
    amount = reviewed_charge(
        person, period, parameters, state, amount, initial, active, participants
    )
    waived = person("medicaid_worker_buy_in_premium_exempt", period)
    waived = waived | ((state == "WV") & initial)
    if (active & (state == "ME")).any():
        # 10-144 CMR ch.332 part 7 §6.4.II.B,D. A waived month does
        # not erase the projected charge for subsequent regular months.
        waived |= (state == "ME") & (
            person("me_medicaid_worker_pays_part_b", period)
            | person("me_medicaid_worker_temporary_or_retroactive", period)
        )
    if (active & (state == "AZ")).any():
        # AHCCCS MA1203.A(1)–(2). Both approval and a later tribal
        # exemption take effect for billing in the following month.
        proof = person("az_medicaid_worker_tribal_proof_date", period)
        current = np.datetime64(period.start.date, "M")
        waived |= (
            (state == "AZ")
            & (proof != np.datetime64(date.min))
            & (current > proof.astype("datetime64[M]"))
        )
    if np.isin(state, ["AZ", "CO", "MA"]).any():
        issued = person("medicaid_worker_buy_in_determination_date", period)
        pending = np.datetime64(period.start.date, "M") <= issued.astype(
            "datetime64[M]"
        )
        waived |= np.isin(state, ["AZ", "CO", "MA"]) & (initial | pending)
        waived |= (state == "MA") & person("is_pregnant", period.this_year)
    if (state == "WY").any():
        wy = parameters(period).gov.hhs.medicaid.eligibility.categories.worker_buy_in.WY
        for i in range(wy.premium_delay_months):
            waived |= (state == "WY") & person(
                "medicaid_worker_buy_in_initial_month", period.offset(-i)
            )
    return np.where(active & ~waived, amount, 0)
