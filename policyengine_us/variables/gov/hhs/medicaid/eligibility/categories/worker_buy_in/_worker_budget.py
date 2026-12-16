"""Financial units and monthly tests for state Medicaid Buy-In programs."""

import numpy as np
from policyengine_us.model_api import MONTHS_IN_YEAR
from policyengine_us.variables.gov.hhs.tax_unit_fpg import fpg
from policyengine_us.variables.gov.hhs.medicaid.income._medicaid_parents import (
    medicaid_established_spouse_indices,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._apply_ssi_exclusions import (
    _apply_ssi_exclusions_monthly,
)


def schedules(person, period, parameters):
    states = person.household("state_code_str", period.this_year)
    policies = parameters(period).gov.hhs.medicaid.eligibility.categories.worker_buy_in
    for code in np.unique(states).tolist():
        if code in policies:
            yield code, states == code, policies[code]


def spouse_info(person, year):
    spouse = medicaid_established_spouse_indices(person, year)
    return spouse, spouse >= 0


def spouse_value(values, spouse):
    return np.where(spouse >= 0, values[spouse], 0)


def unit_size(person, period, state, married):
    size = np.ones(person.count, dtype=int)
    couple = np.isin(
        state,
        [
            "DE",
            "FL",
            "ID",
            "KS",
            "LA",
            "MD",
            "ME",
            "MO",
            "MT",
            "NC",
            "NH",
            "PA",
            "RI",
            "VT",
        ],
    )
    household = np.isin(state, ["AK", "GA", "IA", "ND", "NE", "SC", "UT", "WI"])
    return np.where(
        household, np.maximum(person.family.nb_persons(), 1), size + (couple & married)
    )


def poverty(size, code, p, period, parameters):
    group = code if code in ("AK", "HI") else "CONTIGUOUS_US"
    lag = "fpl_month" in p and period.start.month < p.fpl_month
    return fpg(size, group, period, parameters, year_lag=lag) / MONTHS_IN_YEAR


def net_income(person, period, parameters, earned, unearned):
    blind = person("is_blind", period.this_year)
    irwe = person("medicaid_ltss_impairment_related_work_expenses", period)
    bwe = person("medicaid_ltss_blind_work_expenses", period)
    deduct_after = np.isin(
        person.household("state_code_str", period.this_year), ["NM", "NV"]
    )
    return _apply_ssi_exclusions_monthly(
        earned,
        unearned,
        parameters,
        period,
        impairment_work_expense=np.where(blind | deduct_after, 0, np.maximum(irwe, 0)),
        blind_work_expense=np.where(
            blind, np.maximum(bwe, 0), np.where(deduct_after, np.maximum(irwe, 0), 0)
        ),
    )


def countable(person, period, parameters):
    year = period.this_year
    state = person.household("state_code_str", year)
    spouse, married = spouse_info(person, year)
    earned = np.maximum(person("medicaid_worker_buy_in_earnings", period), 0)
    other = np.maximum(person("medicaid_worker_buy_in_unearned_income", period), 0)
    spouse_wages = spouse_value(earned, spouse)
    spouse_other = spouse_value(other, spouse)
    combine = (
        (unit_size(person, period, state, married) > 1) & married & (state != "GA")
    )
    wages = earned + np.where(combine, spouse_wages, 0)
    unearned = other + np.where(combine, spouse_other, 0)
    unearned = np.where(np.isin(state, ["AZ", "OR", "NM"]), 0, unearned)
    unearned = np.where(state == "DE", spouse_other, unearned)
    if (state == "MI").any():
        unearned = np.where(
            state == "MI",
            np.maximum(unearned - person("total_unemployment_compensation", period), 0),
            unearned,
        )
    income = net_income(person, period, parameters, wages, unearned)
    for code, mask, p in schedules(person, period, parameters):
        if code in ("FL", "KY", "MN", "WA"):
            income = np.where(mask, wages + unearned, income)
        elif code == "WI":
            exclusions = parameters(period).gov.ssa.ssi.income.exclusions
            costs = person("wi_medicaid_worker_medical_costs", period)
            work_expense = person(
                "medicaid_ltss_impairment_related_work_expenses", period
            )
            adjusted = np.maximum(wages - exclusions.earned - work_expense, 0) * (
                1 - exclusions.earned_share
            )
            additional = np.where(costs > p.medical_threshold, costs, 0)
            income = np.where(
                mask, adjusted + unearned - exclusions.general - additional, income
            )
        elif code == "CT":
            income = np.where(
                mask, person("medicaid_adjusted_gross_income_person", period), income
            )
        elif code == "OH":
            income = np.where(
                mask,
                np.floor(income)
                - person("oh_medicaid_worker_earnings_exclusion", period),
                income,
            )
        elif code == "MO":
            general = parameters(period).gov.ssa.ssi.income.exclusions.general
            spouse_excess = np.maximum(
                spouse_wages - p.spouse_earned_exclusion / MONTHS_IN_YEAR, 0
            )
            disregard = np.minimum(
                person("social_security_disability", period), p.disability_exclusion
            )
            allocated = (
                earned * parameters(period).gov.ssa.ssi.income.exclusions.earned_share
                + spouse_excess
                + unearned
                - disregard
                - general
            )
            income = np.where(mask, allocated, income)
        elif code == "RI":
            senior = person("monthly_age", period) >= p.senior_age
            income = np.where(
                mask & senior,
                net_income(person, period, parameters, wages, 0 * unearned),
                income,
            )
    return np.maximum(
        income - np.maximum(person("medicaid_worker_buy_in_deductions", period), 0), 0
    )


def eligible(person, period, parameters):
    year = period.this_year
    states = person.household("state_code_str", year)
    result = np.zeros(person.count, dtype=bool)
    earned = np.maximum(person("medicaid_worker_buy_in_earnings", period), 0)
    age = person("monthly_age", period)
    disabled = (
        person("meets_ssi_disability_criteria", year)
        | person("is_blind", year)
        | (person("social_security_disability", period) > 0)
    )
    if (
        not ((earned > 0) | (states == "MA")).any()
        or not (disabled | (states == "MT")).any()
    ):
        return result
    other = np.maximum(person("medicaid_worker_buy_in_unearned_income", period), 0)
    spouse, married = spouse_info(person, year)
    size = unit_size(person, period, states, married)
    hours = person("medicaid_worker_buy_in_hours", period)
    wage = parameters(period).gov.dol.minimum_wage
    ssi = parameters(period).gov.ssa.ssi
    general = ssi.income.exclusions.general
    fbr = ssi.amount.individual
    income = person("medicaid_worker_buy_in_countable_income", period)
    own_assets = np.maximum(person("medicaid_worker_buy_in_resources", period), 0)
    if (states == "GA").any():
        account = person("ga_medicaid_worker_approved_account", period)
        exclusion = parameters(
            period
        ).gov.hhs.medicaid.eligibility.categories.worker_buy_in.GA.approved_account_exclusion
        own_assets = np.where(
            states == "GA",
            np.maximum(own_assets - np.clip(account, 0, exclusion), 0),
            own_assets,
        )
    shared = own_assets + spouse_value(own_assets, spouse)
    assets = np.where(
        np.isin(
            states,
            [
                "AZ",
                "CO",
                "HI",
                "MA",
                "MD",
                "MI",
                "NJ",
                "NV",
                "OH",
                "OR",
                "SC",
                "SD",
                "UT",
                "WA",
                "WI",
                "WY",
            ],
        ),
        own_assets,
        shared,
    )
    ongoing = person("medicaid_worker_buy_in_continuing", period)
    for code, mask, p in schedules(person, period, parameters):
        qualifies = mask & disabled & (earned > 0)
        if code == "MT":
            qualifies = (
                mask & (disabled | (age >= p.age_without_disability)) & (earned > 0)
            )
        if code == "MA":
            # EOMs 23-28 and 23-19 removed the work test for adults
            # under 65 and protected certain renewals after age 65.
            qualifies = mask & disabled & ~person("is_in_medicaid_facility", period)
        if code == "AK":
            qualifies = (
                mask & disabled & ((earned > 0) | (spouse_value(earned, spouse) > 0))
            )
        if "min_age" in p:
            qualifies = qualifies & (age >= p.min_age)
        if "max_age" in p:
            qualifies = qualifies & (age < p.max_age + 1)
        if code in ("KS", "MT"):
            qualifies = qualifies & ~person("is_in_medicaid_facility", period)
        if not qualifies.any():
            continue
        poverty_line = poverty(size, code, p, period, parameters)
        if "resources" in p or code == "RI":
            one, two = p.senior_assets if code == "RI" else p.resources
            cap = np.where(married, two, one)
            if code == "GA":
                cap = np.where(
                    size > 1, two + p.assets_additional * np.maximum(size - 2, 0), one
                )
            if code == "ND":
                cap = (
                    cap
                    + spouse_value(
                        person("medicaid_worker_buy_in_continuing", period), spouse
                    )
                    * p.asset_increment_other_worker
                )
            meets_assets = (assets < cap) if "strict_assets" in p else (assets <= cap)
            if code == "RI":
                meets_assets = meets_assets | (age < p.senior_age)
            if code == "PA":
                meets_assets = meets_assets | person(
                    "pa_medicaid_worker_already_in_wjs", period
                )
            if code == "VT":
                meets_assets = meets_assets | ongoing
            qualifies = qualifies & meets_assets
        if "income_fpl" in p:
            limit = poverty_line * p.income_fpl
            if code == "ND":
                limit = np.ceil(limit)
            test = (income < limit) if "strict_income" in p else (income <= limit)
            if code == "MO":
                # The additional exclusion is limited to the worker's earnings.
                gap = poverty_line * (p.pre_exclusion_fpl - p.income_fpl)
                test = income - np.minimum(gap, earned) <= limit
            if code == "PA":
                history = person("pa_medicaid_worker_prior_months", period)
                extension = (
                    (
                        (history >= p.wjs_months)
                        | person("pa_medicaid_worker_already_in_wjs", period)
                    )
                    & (income > limit)
                    & (income <= poverty_line * p.wjs_max_fpl)
                )
                test = test | extension
            if code == "MI":
                test = np.where(
                    ongoing,
                    np.maximum(other - general, 0)
                    <= poverty_line * p.ongoing_unearned_fpl,
                    test,
                )
            qualifies = qualifies & test
        if code == "RI":
            qualifies = qualifies & (
                (age < p.senior_age) | (income <= p.senior_income_fpl * poverty_line)
            )
        if code in ("DE", "VA", "FL"):
            standards = (
                np.asarray(p.income_fbr) * fbr if code == "FL" else p.income_dollars
            )
            cap = np.where(size > 1, standards[1], standards[0])
            test = income < cap if "strict_income" in p else income <= cap
            if code == "VA":
                renewal = (np.maximum(other - general, 0) <= cap) & (
                    np.maximum(income - np.maximum(other - general, 0), 0)
                    <= p.ongoing_earned_dollars
                )
                test = np.where(ongoing, renewal, test) & person(
                    "va_medicaid_worker_win_account", period
                )
            qualifies = qualifies & test
        if code == "CT":
            qualifies = qualifies & (income * MONTHS_IN_YEAR <= p.income_annual)
        if code == "FL":
            qualifies = qualifies & person(
                "fl_medicaid_worker_qualifying_waiver", period
            )
        if code == "NJ":
            qualifies = qualifies & (
                (age < p.disability_before)
                | person("nj_medicaid_worker_disability_before_65", period)
            )
        if code == "MA":
            senior = age >= p.senior_age
            history = person("ma_commonhealth_consecutive_years", period)
            working = (earned > 0) & (
                (hours >= p.hours)
                | (
                    person("ma_medicaid_worker_prior_hours", period)
                    >= p.hours_previous_six
                )
            )
            standard_rate = np.where(
                senior,
                p.senior_fpl,
                np.where(age >= p.adult_age, p.adult_fpl, p.young_adult_fpl),
            )
            n = person("medicaid_household_size", year)
            household = person("medicaid_household_income_monthly", period)
            above_standard = (
                household > poverty(n, code, p, period, parameters) * standard_rate
            )
            qualifies = (
                qualifies
                & above_standard
                & (~senior | working | (history >= p.continuation_years))
            )
        if code == "IN":
            qualifies = qualifies & (earned >= wage * p.minimum_wage_multiplier)
        if code == "NE":
            qualifies = qualifies & (income > poverty_line * p.min_income_fpl)
        if code == "ID":
            qualifies = qualifies & (earned >= p.min_earned_share * (earned + other))
        if code == "KS":
            costs = person("medicaid_ltss_impairment_related_work_expenses", period)
            qualifies = (
                qualifies & (earned - costs > p.min_earned) & (earned >= hours * wage)
            )
        if code == "MN":
            qualifies = qualifies & (
                person("mn_medicaid_worker_average_earnings", period) > p.min_earned
            )
        if code == "NM":
            qualifies = qualifies & (
                person("nm_medicaid_worker_quarter_earnings", period)
                >= p.min_earned_quarter
            )
        if code == "NV":
            qualifies = qualifies & (earned < poverty_line * p.gross_earned_fpl)
        if code == "KY":
            qualifies = qualifies & (
                spouse_value(earned + other, spouse) * MONTHS_IN_YEAR <= p.spouse_annual
            )
        if code in ("AK", "NM", "DE", "NV"):
            ceiling = p.unearned_dollars
            unearned = other
            if code == "NM":
                # NMAC 8.215.500.21. The couple standard applies only
                # when the spouse has deemed income after child allocations.
                allowance = p.deeming_share * fbr
                child = (age < p.child_age) | (
                    (age < p.student_age) & person("is_full_time_student", year)
                )
                child = child & person("is_tax_unit_dependent", year)
                allocated = person.tax_unit.sum(
                    child * np.maximum(allowance - earned - other, 0)
                )
                wages = spouse_value(earned, spouse)
                nonwork = spouse_value(other, spouse)
                spouse_net = _apply_ssi_exclusions_monthly(
                    wages, nonwork, parameters, period
                )
                needs_benefit = spouse_value(person("ssi", period), spouse) > 0
                deem = married & ~needs_benefit & (spouse_net - allocated >= allowance)
                combined = _apply_ssi_exclusions_monthly(
                    wages, other + nonwork, parameters, period
                )
                unearned = np.where(
                    deem, np.maximum(combined - allocated, 0) + general, other
                )
                ceiling = np.where(deem, p.unearned_couple, ceiling)
            if code == "AK":
                ceiling = np.where(married, p.unearned_couple, ceiling)
                unearned = other + spouse_value(other, spouse)
                both = spouse_value(ongoing, spouse) > 0
                ceiling = np.where(both, p.unearned_couple_both, ceiling)
                unearned = np.maximum(unearned - general, 0)
            qualifies = qualifies & (
                (unearned < ceiling)
                if "strict_unearned" in p
                else (unearned <= ceiling)
            )
        if code in ("AR", "WV", "SD", "WY", "KY", "GA"):
            factor = p.unearned_ssi_rate if code in ("SD", "WY") else p.unearned_fbr
            net = np.maximum(other - general, 0)
            qualifies = qualifies & (
                (net < fbr * factor)
                if "strict_unearned" in p
                else (net <= fbr * factor)
            )
        if code in ("ME", "NC", "SC"):
            unearned = other + spouse_value(other, spouse) if code == "ME" else other
            qualifies = qualifies & (
                np.maximum(unearned - general, 0) <= poverty_line * p.unearned_fpl
            )
        if code == "VT":
            unearned = np.maximum(
                other
                - person("social_security_disability", period)
                - person("veterans_benefits", period)
                - general,
                0,
            )
            pil = parameters(
                period
            ).gov.hhs.medicaid.eligibility.categories.medically_needy.family.VT.standard[
                0
            ]
            qualifies = qualifies & (unearned <= max(pil, ssi.amount.couple))
        result = result | qualifies
    return result
