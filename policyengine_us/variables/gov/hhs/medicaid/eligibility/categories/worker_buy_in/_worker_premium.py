"""Monthly premium schedules. Enrollment charges are evaluated separately."""

import numpy as np
from policyengine_us.model_api import MONTHS_IN_YEAR
from policyengine_us.variables.gov.hhs.medicaid.eligibility.categories.worker_buy_in._worker_budget import (
    schedules,
    poverty,
    unit_size,
    spouse_info,
    spouse_value,
    net_income,
)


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


def quote(person, period, parameters, participants=None):
    can_join = person("medicaid_worker_buy_in_eligible", period)
    active = can_join if participants is None else participants & can_join
    if not active.any():
        return 0
    year = period.this_year
    state = person.household("state_code_str", year)
    spouse, married = spouse_info(person, year)
    size = unit_size(person, period, state, married)
    earned = np.maximum(person("medicaid_worker_buy_in_earnings", period), 0)
    other = np.maximum(person("medicaid_worker_buy_in_unearned_income", period), 0)
    gross = earned + other
    income = person("medicaid_worker_buy_in_countable_income", period)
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
                senior = person("monthly_age", period) >= p.senior_age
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
                adult = person("monthly_age", period) >= p.premium_min_age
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
                if code == "IN":
                    pair = spouse_value(active, spouse) > 0
                charge = np.where(pair, two, charge)
            if code in ("LA", "CO", "WV"):
                charge = np.where(initial, 0, charge)
        elif code == "MA":
            family = person("medicaid_household_income_monthly", period)
            n = person("medicaid_household_size", year)
            charge = masshealth(
                person, period, p, family / poverty(n, code, p, period, parameters)
            )
        elif code == "CT":
            family = person.family.sum(gross)
            floor = (
                poverty(person.family.nb_persons(), code, p, period, parameters)
                * p.premium_floor_fpl
            )
            charge = np.minimum(
                p.premium_cap_rate * income,
                p.premium_rate * np.maximum(family - floor, 0) - insurance,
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
            worker = net_income(person, period, parameters, earned, other)
            partner = spouse_value(active, spouse) > 0
            partner_income = spouse_value(worker, spouse)
            include = partner | (married & (partner_income > 0))
            net = worker + np.where(include, partner_income, 0)
            tier = net / poverty(1 + include.astype(int), code, p, period, parameters)
            deductions = insurance + np.where(
                partner, spouse_value(insurance, spouse), 0
            )
            amount = worker + np.where(partner, partner_income, 0)
            charge = np.maximum(amount - deductions, 0) * band(
                tier, p.premium_thresholds, p.premium_rates
            )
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
            adult = person("monthly_age", period) >= p.premium_min_age
            amount = np.maximum(gross - threshold - insurance, 0)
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
            dependent = person("is_tax_unit_dependent", year) & (
                person("monthly_age", period) < p.dependent_age
            )
            children = person.tax_unit.sum(dependent) - dependent.astype(int)
            included = married & ~(spouse_value(active, spouse) > 0)
            budget = 1 + children + included
            guideline = poverty(budget, code, p, period, parameters)
            dollars = np.floor(gross)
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
