"""Monthly premium schedules. Enrollment charges are evaluated separately."""

import numpy as np
from policyengine_us.model_api import MONTHS_IN_YEAR
from policyengine_us.variables.gov.hhs.medicaid.income.medicaid_household_income_monthly import (
    current_medicaid_household_income,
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


def band(value, levels, charges, strict=True):
    # A strict threshold means income equal to the threshold stays below.
    index = np.searchsorted(levels, value, side="left" if strict else "right")
    return np.asarray(charges, dtype=float)[index]


def masshealth(person, period, p, ratio):
    thresholds = np.asarray(p.premium_steps)
    start = np.maximum(np.searchsorted(thresholds, ratio, side="left") - 1, 0)
    fraction = (ratio - thresholds[start]) / p.premium_step_width
    steps = np.maximum(np.ceil(np.round(fraction, 7)) - 1, 0)
    charge = (
        np.asarray(p.premium_base)[start]
        + steps * np.asarray(p.premium_increment)[start]
    )
    supplement = band(ratio, p.supplemental_steps, [0, *p.supplemental_rates])
    reduced = person("ma_medicaid_worker_supplemental_premium", period)
    return np.where(
        ratio > p.premium_floor_fpl, charge * np.where(reduced, supplement, 1), 0
    )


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


def quote(person, period, parameters, participants=None):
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
    initial = person("medicaid_worker_buy_in_initial_month", period)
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
                pair = size > 1 if code == "KS" else married
                if code == "IN":
                    pair = spouse_value(active, spouse) > 0
                charge = np.where(pair, two, charge)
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
            if code in ("CO", "WV"):
                charge = np.where(initial, 0, charge)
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
            include = partner | (married & (partner_income > 0))
            net = worker + np.where(include, partner_income, 0)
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
            amount = worker + np.where(partner, partner_income, 0)
            charge = np.maximum(amount - deductions, 0) * tier_rate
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
            threshold = poverty(1, code, p, period, parameters) * p.premium_excess_fpl
            adult = person("age_in_month", period) >= p.premium_min_age
            work_cost = np.maximum(
                person("medicaid_ltss_impairment_related_work_expenses", period), 0
            )
            medical = np.maximum(person("wi_medicaid_worker_medical_costs", period), 0)
            amount = np.maximum(gross - threshold - insurance - work_cost - medical, 0)
            charge = np.where(
                adult & (gross > threshold),
                np.floor(p.premium_min + amount * p.premium_rate),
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
        elif code == "MN":
            # DHS's estimator truncates intermediate rates to five decimals.
            budget = minnesota_family(person, period, p, spouse, active)
            guideline = poverty(budget, code, p, period, parameters)
            minor = person("age_in_month", period) < p.parent_income_age
            parents = np.where(minor, parent_amount(person, year, gross), 0)
            dollars = np.floor(gross + parents)
            position = np.maximum(dollars / guideline - p.sliding_floor, 0)
            slope = (p.premium_high_rate - p.sliding_base) / (
                p.premium_high_fpl - p.sliding_floor
            )
            rate = np.minimum(
                p.premium_high_rate,
                p.sliding_base + np.floor(np.round(position * slope * 1e5, 7)) / 1e5,
            )
            charge = np.maximum(
                p.premium_min, np.floor(np.round(dollars * rate, 6))
            ) + np.floor(other * p.premium_unearned_rate)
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
        if code in ("ME", "IN", "UT"):
            # Allocate one combined invoice equally when both participate.
            both = spouse_value(active, spouse) > 0
            charge = np.where(both, charge / 2, charge)
        due = np.where(mask, charge, due)
    exempt = person("medicaid_worker_buy_in_premium_exempt", period)
    return np.where(can_join & ~exempt, np.maximum(np.round(due, 2), 0), 0)
