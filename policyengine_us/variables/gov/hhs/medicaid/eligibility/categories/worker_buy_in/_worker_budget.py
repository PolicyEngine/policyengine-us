"""Financial units and monthly tests for state Medicaid Buy-In programs."""

import numpy as np
from policyengine_us.variables.gov.hhs.medicaid.eligibility.categories.worker_buy_in._worker_amounts import (
    worker_value,
)
from policyengine_us.model_api import MONTHS_IN_YEAR
from policyengine_us.variables.gov.hhs.tax_unit_fpg import fpg
from policyengine_us.variables.gov.hhs.medicaid.income.medicaid_household_income_monthly import (
    current_medicaid_household_income,
)
from policyengine_us.variables.gov.hhs.medicaid.income._medicaid_parents import (
    medicaid_parent_indices,
)
from policyengine_us.variables.gov.hhs.medicaid.income.medicaid_in_parent_household import (
    household_spouse_rule,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._apply_ssi_exclusions import (
    _apply_ssi_exclusions_monthly,
)


from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    has_parent_ids,
    household_member_indices,
    unlinked_parent,
)


def parent_amount(person, year, amount):
    first, second = co_resident_parent_indices(person, year)
    linked = spouse_value(amount, first) + spouse_value(amount, second)
    parent = unlinked_parent(person, year)
    fallback = person.family.sum(parent * amount) - parent * amount
    return np.where(has_parent_ids(person, year), linked, fallback)


def student_disregard(person, period, parameters, earned, states):
    p = parameters(
        period
    ).gov.ssa.ssi.income.exclusions.blind_or_disabled_working_student
    policies = parameters(period).gov.hhs.medicaid.eligibility.categories.worker_buy_in
    age = person("age_in_month", period)
    applies = (
        ((states == "AZ") & (age < p.age_limit))
        | ((states == "DE") & (age < policies.DE.minor_age))
        | ((states == "UT") & (age < policies.UT.minor_age))
    ) & person("is_full_time_student", period.this_year)
    if not applies.any():
        return 0
    prior = sum(
        np.clip(
            worker_value(
                person, period.offset(-i), parameters, "medicaid_worker_buy_in_earnings"
            ),
            0,
            p.amount,
        )
        for i in range(1, period.start.month)
    )
    remaining = np.clip(p.cap - prior, 0, p.amount)
    return np.where(applies, np.minimum(earned, remaining), 0)


def schedules(person, period, parameters):
    states = person.household("state_code_str", period.this_year)
    policies = parameters(period).gov.hhs.medicaid.eligibility.categories.worker_buy_in
    for code in np.unique(states).tolist():
        if code in policies:
            yield code, states == code, policies[code]


def spouse_info(person, year):
    match = household_spouse_rule(person, year, *medicaid_parent_indices(person, year))
    spouse = np.full(person.count, -1, dtype=int)
    for member in household_member_indices(person):
        spouse = np.where((member >= 0) & match(member), member, spouse)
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


def kansas_wages(person, period, parameters, earned, married):
    # KEESM 6410 exempts schoolchildren and qualifying disabled students.
    # Monthly regular attendance can cover part-time college or training.
    year = period.this_year
    p = parameters(period).gov.hhs.medicaid.eligibility.categories.worker_buy_in.KS
    age = person("age_in_month", period)
    school_child = (
        (age < p.minor_age)
        & ~married
        & (person("is_in_k12_school", year) | person("is_in_secondary_school", year))
    )
    regular = person("medicaid_ltss_is_ssi_regularly_attending_student", period)
    explicit = person(
        "medicaid_ltss_is_ssi_regularly_attending_student_explicit_marker", period
    )
    attends = regular | (~explicit & person("is_full_time_student", year))
    disabled = (
        person("meets_ssi_disability_criteria", year)
        | person("is_blind", year)
        | (person("social_security_disability", period) > 0)
    )
    student = disabled & attends & (age < p.student_age_limit)
    return np.where(school_child | student, 0, earned)


def kansas_plan(person, period, parameters, married):
    # KEESM 2664.1 and 4311. An unmarried minor ordinarily shares a
    # plan with resident parents. LTC and HCBS recipients have separate plans.
    year = period.this_year
    p = parameters(period).gov.hhs.medicaid.eligibility.categories.worker_buy_in.KS
    minor = (person("age_in_month", period) < p.minor_age) & ~married
    separate = person("receives_medicaid_long_term_care_services", year) | person(
        "is_in_medicaid_facility", period
    )
    return minor & ~separate, ~separate


def worker_income_size(person, period, parameters, states, spouse, married):
    size = unit_size(person, period, states, married)
    if (states == "KS").any():
        minor, included = kansas_plan(person, period, parameters, married)
        parents = parent_amount(person, period.this_year, included.astype(int))
        partner = married & included[spouse]
        size = np.where(states == "KS", 1 + np.where(minor, parents, partner), size)
    if (states == "VA").any():
        # M0320.400 D. Only include an ABD spouse with evidence of
        # coverage or a concurrent application. Renewals use one person.
        year = period.this_year
        aged = parameters(period).gov.ssa.ssi.eligibility.aged_threshold
        abd = (
            (person("age_in_month", period) >= aged)
            | person("meets_ssi_disability_criteria", year)
            | person("is_blind", year)
            | (person("social_security_disability", period) > 0)
        )
        ongoing = person("medicaid_worker_buy_in_continuing", period)
        review = person("medicaid_community_engagement_review", period)
        participating = (
            person("receives_medicaid", year)
            | ongoing
            | (review == review.possible_values.APPLICATION)
        )
        couple = ~ongoing & married & (abd & participating)[spouse]
        size = np.where(states == "VA", 1 + couple, size)
    return size


def poverty(size, code, p, period, parameters):
    group = code if code in ("AK", "HI") else "CONTIGUOUS_US"
    lag = "fpl_month" in p and period.start.month < p.fpl_month
    return fpg(size, group, period, parameters, year_lag=lag) / MONTHS_IN_YEAR


def ohio_eligible_except_income(person, period, parameters, earned):
    """Eligibility excluding income, shared with the annual earnings ledger."""
    p = parameters(period).gov.hhs.medicaid.eligibility.categories.worker_buy_in.OH
    year = period.this_year
    age = person("age_in_month", period)
    disabled = (
        person("meets_ssi_disability_criteria", year)
        | person("is_blind", year)
        | (person("social_security_disability", period) > 0)
    )
    approved = person("medicaid_worker_buy_in_work_extension", period)
    improved = person("medicaid_worker_buy_in_medically_improved", period)
    hours = worker_value(person, period, parameters, "medicaid_worker_buy_in_hours")
    wage = parameters(period).gov.dol.minimum_wage
    work = (hours >= p.improved_hours) & (earned >= hours * wage)
    group = np.where(
        improved,
        (age < p.senior_age) & (work | approved),
        disabled & ((earned > 0) | approved),
    )
    assets = worker_value(
        person, period, parameters, "medicaid_worker_buy_in_resources"
    )
    return group & (age >= p.min_age) & (assets <= p.resources[0])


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
    earned = np.maximum(
        worker_value(person, period, parameters, "medicaid_worker_buy_in_earnings"), 0
    )
    other = np.maximum(
        worker_value(
            person, period, parameters, "medicaid_worker_buy_in_unearned_income"
        ),
        0,
    )
    if (state == "KS").any():
        earned = np.where(
            state == "KS",
            kansas_wages(person, period, parameters, earned, married),
            earned,
        )
    spouse_wages = spouse_value(earned, spouse)
    spouse_other = spouse_value(other, spouse)
    combine = (
        (worker_income_size(person, period, parameters, state, spouse, married) > 1)
        & married
        & (state != "GA")
    )
    disregard = student_disregard(person, period, parameters, earned, state)
    wages = earned - disregard + np.where(combine, spouse_wages, 0)
    unearned = other + np.where(combine, spouse_other, 0)
    if (state == "KS").any():
        minor, included = kansas_plan(person, period, parameters, married)
        minor = minor & (state == "KS")
        # KEESM 6100, 6410 and 7241. Pool income before taking the plan's
        # exclusions. Do not deem a stepparent through a spouse link.
        parental = parent_amount(person, year, included * earned)
        wages = wages + np.where(minor, parental, 0)
        parental_other = parent_amount(person, year, included * other)
        unearned = unearned + np.where(minor, parental_other, 0)
    if (state == "UT").any():
        ut = parameters(period).gov.hhs.medicaid.eligibility.categories.worker_buy_in.UT
        minor = (state == "UT") & (person("age_in_month", period) < ut.minor_age)
        wages = wages + np.where(minor, parent_amount(person, year, earned), 0)
        unearned = unearned + np.where(minor, parent_amount(person, year, other), 0)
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
            costs = np.maximum(costs, 0)
            costs = costs + spouse_value(costs, spouse)
            work_expense = np.maximum(work_expense, 0)
            work_expense = work_expense + spouse_value(work_expense, spouse)
            adjusted = np.maximum(
                np.maximum(wages - exclusions.earned, 0) * (1 - exclusions.earned_share)
                - work_expense,
                0,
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
                - worker_value(
                    person, period, parameters, "oh_medicaid_worker_earnings_exclusion"
                ),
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
            insurance = np.maximum(
                person("medicaid_worker_buy_in_health_premiums", period), 0
            )
            optical = person("mo_medicaid_worker_dental_optical_premiums", period)
            allocated = (
                earned * parameters(period).gov.ssa.ssi.income.exclusions.earned_share
                + spouse_excess
                + unearned
                - disregard
                - general
                - insurance
                - np.maximum(optical, p.dental_optical_standard)
            )
            income = np.where(mask, allocated, income)
        elif code == "RI":
            senior = person("age_in_month", period) >= p.senior_age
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
    earned = np.maximum(
        worker_value(person, period, parameters, "medicaid_worker_buy_in_earnings"), 0
    )
    age = person("age_in_month", period)
    disabled = (
        person("meets_ssi_disability_criteria", year)
        | person("is_blind", year)
        | (person("social_security_disability", period) > 0)
    )
    improved = person("medicaid_worker_buy_in_medically_improved", period)
    working = np.where(
        np.isin(states, ["AZ", "MT", "UT"]),
        worker_value(person, period, parameters, "medicaid_worker_buy_in_working"),
        earned > 0,
    )
    extension = person("medicaid_worker_buy_in_work_extension", period) & np.isin(
        states, ["KS", "KY", "MD", "MN", "NC", "NV", "OH", "RI", "WA"]
    )
    if (
        not (working | extension | (states == "MA")).any()
        or not (disabled | improved | (states == "MT")).any()
    ):
        return result
    other = np.maximum(
        worker_value(
            person, period, parameters, "medicaid_worker_buy_in_unearned_income"
        ),
        0,
    )
    spouse, married = spouse_info(person, year)
    size = worker_income_size(person, period, parameters, states, spouse, married)
    hours = worker_value(person, period, parameters, "medicaid_worker_buy_in_hours")
    wage = parameters(period).gov.dol.minimum_wage
    ssi = parameters(period).gov.ssa.ssi
    general = ssi.income.exclusions.general
    fbr = ssi.amount.individual
    income = worker_value(
        person, period, parameters, "medicaid_worker_buy_in_countable_income"
    )
    own_assets = np.maximum(
        worker_value(person, period, parameters, "medicaid_worker_buy_in_resources"), 0
    )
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
        qualifies = mask & disabled & (working | extension)
        # Some states require an earnings equivalent. Others separately
        # test hours actually worked and the hourly wage.
        if code in ("AZ", "CT", "KS", "MO", "NC", "NE", "PA", "WA"):
            if code in ("AZ", "CT", "NC"):
                hours_required = (
                    p.improved_hours_at_min_wage
                    if code == "AZ"
                    else p.improved_min_wage_multiplier
                )
                meets_work = earned >= wage * hours_required
            else:
                enough_hours = (
                    hours > p.improved_hours
                    if code == "NE"
                    else hours >= p.improved_hours
                )
                minimum = p.minimum_wage if code == "WA" else wage
                meets_work = enough_hours & (earned >= hours * minimum)
            improved_test = meets_work | extension
            if code in ("WA", "CT"):
                improved_test = improved_test & (age < p.improved_age_limit)
            qualifies = np.where(improved, mask & improved_test, qualifies)
        if code == "OH":
            qualifies = mask & ohio_eligible_except_income(
                person, period, parameters, earned
            )
        if code == "IN":
            # MADI follows verified prior participation in MADW. Both
            # groups must still pass the minimum-earnings test below.
            qualifies = mask & (disabled | improved) & working
        if code == "MT":
            qualifies = mask & (disabled | (age >= p.age_without_disability)) & working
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
        if "max_age" in p and p.max_age is not None:
            in_age = age < p.max_age + 1
            if code == "KS":
                birthday = person("ks_medicaid_worker_turns_65_while_enrolled", period)
                in_age = in_age | (birthday & (np.floor(age) == p.max_age + 1))
            qualifies = qualifies & in_age
        if code in ("KS", "MD", "MT"):
            qualifies = qualifies & ~person("is_in_medicaid_facility", period)
        if not qualifies.any():
            continue
        poverty_line = poverty(size, code, p, period, parameters)
        if ("resources" in p and code != "OH") or code == "RI":
            one, two = p.senior_assets if code == "RI" else p.resources
            cap = np.where(married, two, one)
            if code in ("GA", "ND"):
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
            tested = assets
            if code == "VA":
                # Count co-resident parents at entry for a young worker.
                parental = parent_amount(person, year, own_assets)
                initial = np.where(
                    (age < p.parent_resource_age_limit) & ~married,
                    own_assets + parental,
                    assets,
                )
                tested = np.where(ongoing, own_assets, initial)
                cap = np.where(ongoing, one, cap)
            if code == "MI":
                cap = np.where(ongoing, p.continuing_resources, cap)
            meets_assets = (
                (tested < cap)
                if "strict_assets" in p and p.strict_assets
                else (tested <= cap)
            )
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
            if code in ("IN", "ND", "OH", "UT"):
                limit = np.ceil(np.round(limit, 6))
            test = (
                (income < limit)
                if "strict_income" in p and p.strict_income
                else (income <= limit)
            )
            if code == "MO":
                # The additional exclusion is limited to the worker's earnings.
                gap = poverty_line * (p.pre_exclusion_fpl - p.income_fpl)
                test = income - np.minimum(gap, earned) <= limit
            if code == "PA":
                history = person("pa_medicaid_worker_prior_months", period)
                # Act 77 section 1502 uses strict bounds for both groups.
                # Keep this test separate from states' approved work interruptions.
                wjs = (
                    (
                        (history >= p.wjs_months)
                        | person("pa_medicaid_worker_already_in_wjs", period)
                    )
                    & (income > limit)
                    & (income < poverty_line * p.wjs_max_fpl)
                    & (earned >= hours * wage)
                )
                test = test | wjs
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
            test = (
                income < cap
                if "strict_income" in p and p.strict_income
                else income <= cap
            )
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
            ma_working = (earned > 0) & (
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
            household = current_medicaid_household_income(person, period)
            above_standard = (
                household > poverty(n, code, p, period, parameters) * standard_rate
            )
            qualifies = (
                qualifies
                & above_standard
                & (~senior | ma_working | (history >= p.continuation_years))
            )
        if code == "IN":
            qualifies = qualifies & (earned >= wage * p.minimum_wage_multiplier)
        if code == "NC":
            # G.S. 108A-66.1(c)(4) requires more than the SSI earnings
            # disregard. With no reported hours, use verified wages.
            enough = (earned > ssi.income.exclusions.earned) & (earned >= wage * hours)
            qualifies = qualifies & (enough | extension)
        if code == "NE":
            qualifies = qualifies & (income > poverty_line * p.min_income_fpl)
        if code == "ID":
            qualifies = qualifies & (earned >= p.min_earned_share * (earned + other))
        if code == "KS":
            costs = person("medicaid_ltss_impairment_related_work_expenses", period)
            blind_costs = person("medicaid_ltss_blind_work_expenses", period)
            # KEESM 2664.3 allows exempt earnings only for the hourly test.
            nonexempt = kansas_wages(person, period, parameters, earned, married)
            net = nonexempt - np.maximum(costs, 0) - np.maximum(blind_costs, 0)
            enough = net > p.min_earned if p.strict_min_earned else net >= p.min_earned
            self_employed = person("is_self_employed", year) | (
                person("self_employment_income", period) > 0
            )
            qualifies = qualifies & (
                extension | (enough & (self_employed | (earned >= hours * wage)))
            )
        if code == "MN":
            average = worker_value(
                person, period, parameters, "mn_medicaid_worker_average_earnings"
            )
            enough = (
                average > p.min_earned
                if p.strict_min_earned
                else average >= p.min_earned
            )
            qualifies = qualifies & (enough | extension)
        if code == "NM":
            qualifies = qualifies & (
                worker_value(
                    person, period, parameters, "nm_medicaid_worker_quarter_earnings"
                )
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
                if "strict_unearned" in p and p.strict_unearned
                else (unearned <= ceiling)
            )
        if code in ("AR", "WV", "SD", "WY", "KY", "GA"):
            factor = p.unearned_ssi_rate if code in ("SD", "WY") else p.unearned_fbr
            net = np.maximum(other - general, 0)
            qualifies = qualifies & (
                (net < fbr * factor)
                if "strict_unearned" in p and p.strict_unearned
                else (net <= fbr * factor)
            )
        if code in ("ME", "NC", "SC"):
            unearned = other + spouse_value(other, spouse) if code == "ME" else other
            basis = (
                poverty(1, code, p, period, parameters)
                if code == "SC"
                else poverty_line
            )
            ceiling = basis * p.unearned_fpl
            if code == "NC":
                ceiling = np.ceil(np.round(ceiling, 6))
            qualifies = qualifies & (np.maximum(unearned - general, 0) <= ceiling)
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
