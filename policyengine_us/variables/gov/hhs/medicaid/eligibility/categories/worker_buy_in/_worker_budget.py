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
from policyengine_us.variables.gov.hhs.medicaid.income.medicaid_in_parent_household import (
    household_spouse_indices,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_is_married,
)
from policyengine_us.variables.gov.hhs.medicaid.eligibility.categories.worker_buy_in._worker_relatives import (
    alaska_children,
    worker_relative_count,
)
from policyengine_us.variables.gov.hhs.medicaid.eligibility.categories.worker_buy_in._iowa_family import (
    iowa_family_members,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._apply_ssi_exclusions import (
    _apply_ssi_exclusions_monthly,
)


from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    has_parent_ids,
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
    west_virginia = states == "WV"
    if west_virginia.any():
        # M-WIN §26.6.4.B uses the SSI monthly and annual student limits.
        year = period.this_year
        applies |= (
            west_virginia
            & (age < p.age_limit)
            & ~_ssi_is_married(person, year)
            & ~person("is_household_head", year)
            & person("wv_medicaid_worker_student", period)
        )
    if not applies.any():
        return 0
    prior = 0
    for i in range(1, period.start.month):
        month = period.offset(-i)
        use = np.clip(
            worker_value(person, month, parameters, "medicaid_worker_buy_in_earnings"),
            0,
            p.amount,
        )
        if west_virginia.any():
            studying = person("wv_medicaid_worker_student", month)
            use = np.where(west_virginia & ~studying, 0, use)
        prior = prior + use
    remaining = np.clip(p.cap - prior, 0, p.amount)
    return np.where(applies, np.minimum(earned, remaining), 0)


def schedules(person, period, parameters):
    states = person.household("state_code_str", period.this_year)
    policies = parameters(period).gov.hhs.medicaid.eligibility.categories.worker_buy_in
    for code in np.unique(states).tolist():
        if code in policies:
            yield code, states == code, policies[code]


def spouse_info(person, period):
    spouse = household_spouse_indices(person, period.this_year)
    # PA ends spousal deeming in the month after a care-home separation.
    spouse = np.where(person("pa_ssp_spouse_is_individual", period), -1, spouse)
    return spouse, spouse >= 0


def spouse_value(values, spouse):
    return np.where(spouse >= 0, values[spouse], 0)


def unit_size(person, period, state, married):
    size = np.ones(person.count, dtype=int)
    if (state == "KS").any():
        # KEESM 7430(4) uses the same plan as 2664.5 for the income screen.
        plan = person("ks_medicaid_worker_premium_plan_size", period)
        size = np.where(state == "KS", plan, size)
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
    if (state == "IA").any():
        size = np.where(
            state == "IA", person("ia_medicaid_worker_family_size", period), size
        )
    if (state == "AK").any():
        spouse, _ = spouse_info(person, period)
        count = 1 + married
        for _, included in alaska_children(person, period, spouse):
            count += included
        size = np.where(state == "AK", count, size)
    if (state == "ND").any():
        elected = person("nd_medicaid_worker_unit_size", period)
        size = np.where(state == "ND", np.maximum(elected, 1 + married), size)
    household = np.isin(state, ["GA", "NE", "SC", "UT", "WI"])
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


def delaware_spouse_budget(person, period, parameters, spouse, p):
    # DSSM 17908 and 17910 substitute the MWD limits in 20 CFR 416.1163.
    # Allocate to ineligible children first, from unearned income then wages.
    applying = person("de_medicaid_worker_applying", period)
    partner = spouse_value(applying, spouse) > 0
    earned = np.maximum(
        worker_value(person, period, parameters, "medicaid_worker_buy_in_earnings"), 0
    )
    other = np.maximum(
        worker_value(
            person, period, parameters, "medicaid_worker_buy_in_unearned_income"
        ),
        0,
    )
    children = person("is_ssi_ineligible_child", period) & ~applying
    children &= ~person("ssi_receives_public_income_maintenance", period)
    individual, couple = p.income_dollars
    difference = couple - individual
    allocations = person.family.sum(
        children * np.maximum(difference - earned - other, 0)
    )
    wages = spouse_value(earned, spouse)
    unearned = spouse_value(other, spouse)
    net = np.maximum(wages - np.maximum(allocations - unearned, 0), 0)
    remaining = np.maximum(unearned - allocations, 0)
    deem = net + remaining > difference
    return (
        partner | deem,
        np.where(partner, wages, np.where(deem, net, 0)),
        np.where(~partner & deem, remaining, 0),
    )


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
    approved = person("medicaid_worker_buy_in_work_extension_applies", period)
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


def wisconsin_guideline(person, size, period, parameters):
    prior = person("wi_medicaid_worker_prior_fpl", period)
    current = fpg(size, "CONTIGUOUS_US", period, parameters)
    if prior.any():
        old = fpg(size, "CONTIGUOUS_US", period, parameters, year_lag=1)
        current = np.where(prior, old, current)
    return current / MONTHS_IN_YEAR


def wisconsin_cola(person, period, other):
    # MEH §§26.4.2 and 26.5.1 apply the same exclusion only after
    # Wisconsin has tested gross income for a premium.
    prior = person("wi_medicaid_worker_prior_fpl", period)
    cola = person("medicaid_worker_buy_in_social_security_cola", period)
    return np.where(prior, np.clip(cola, 0, other), 0)


def net_income(person, period, parameters, earned, unearned):
    blind = person("is_blind", period.this_year)
    irwe = person("medicaid_ltss_impairment_related_work_expenses", period)
    bwe = person("medicaid_ltss_blind_work_expenses", period)
    deduct_after = np.isin(
        person.household("state_code_str", period.this_year), ["NM", "NV", "OR"]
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


def michigan_ftw_unearned_income(person, period, unearned):
    # BEM 174 excludes unemployment compensation at entry and renewal.
    return np.maximum(unearned - person("total_unemployment_compensation", period), 0)


def kentucky_income(period, parameters, current, source, irregular):
    """KY-25-0001 §B.2. Average actual receipts including zero months."""
    if not irregular.any():
        return current
    p = parameters(period).gov.hhs.medicaid.eligibility.categories.worker_buy_in.KY
    months = p.irregular_income_months
    receipts = sum(
        np.maximum(source(period.offset(-i)), 0) for i in range(1, months + 1)
    )
    return np.where(irregular, receipts / months, current)


def kentucky_unearned(person, period, parameters, other):
    return kentucky_income(
        period,
        parameters,
        other,
        lambda month: worker_value(
            person, month, parameters, "medicaid_worker_buy_in_unearned_income"
        ),
        person("ky_medicaid_worker_irregular_unearned_income", period),
    )


def countable(person, period, parameters):
    year = period.this_year
    state = person.household("state_code_str", year)
    spouse, married = spouse_info(person, period)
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
        (
            (worker_income_size(person, period, parameters, state, spouse, married) > 1)
            | np.isin(state, ["WI", "UT"])
        )
        & married
        & ~np.isin(state, ["GA", "VA"])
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
    if (state == "AK").any():
        for member, included in alaska_children(person, period, spouse):
            wages = wages + np.where((state == "AK") & included, earned[member], 0)
            unearned = unearned + np.where((state == "AK") & included, other[member], 0)
    if (state == "IA").any():
        # 441 IAC 75.6(6)"a"(3). Apply the SSI exclusions once to family
        # totals. Premiums still use only the applicant's gross income.
        ia_wages = np.zeros(person.count)
        ia_other = np.zeros(person.count)
        for member, included in iowa_family_members(person, period, parameters, spouse):
            ia_wages += np.where(included, earned[member], 0)
            ia_other += np.where(included, other[member], 0)
        wages = np.where(state == "IA", ia_wages, wages)
        unearned = np.where(state == "IA", ia_other, unearned)
    if (state == "KY").any():
        # The employment check still uses this month's actual earnings.
        wages = kentucky_income(
            period,
            parameters,
            wages,
            lambda month: worker_value(
                person, month, parameters, "medicaid_worker_buy_in_earnings"
            ),
            person("ky_medicaid_worker_irregular_earnings", period),
        )
        unearned = kentucky_unearned(person, period, parameters, unearned)
    if (state == "UT").any():
        ut = parameters(period).gov.hhs.medicaid.eligibility.categories.worker_buy_in.UT
        minor = (state == "UT") & (person("age_in_month", period) < ut.minor_age)
        wages = wages + np.where(minor, parent_amount(person, year, earned), 0)
        unearned = unearned + np.where(minor, parent_amount(person, year, other), 0)
    unearned = np.where(np.isin(state, ["AZ", "OR", "NM"]), 0, unearned)
    if (state == "DE").any():
        p = parameters(period).gov.hhs.medicaid.eligibility.categories.worker_buy_in.DE
        _, partner_wages, partner_other = delaware_spouse_budget(
            person, period, parameters, spouse, p
        )
        parent_income = person("de_medicaid_worker_deemed_parent_income", period)
        wages = np.where(state == "DE", earned - disregard + partner_wages, wages)
        unearned = np.where(state == "DE", partner_other, unearned)
    if (state == "MI").any():
        unearned = np.where(
            state == "MI",
            michigan_ftw_unearned_income(person, period, unearned),
            unearned,
        )
    income = net_income(person, period, parameters, wages, unearned)
    if (state == "DE").any():
        # Parent income remains after the child's MWD unearned exclusion.
        income = np.where(state == "DE", income + parent_income, income)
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
            cola = wisconsin_cola(person, period, other)
            special = person("wi_medicaid_worker_special_disregard", period)
            deductions = (
                exclusions.general
                + additional
                + np.minimum(cola + np.maximum(special, 0), other)
            )
            income = np.where(mask, adjusted + unearned - deductions, income)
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


def eligible(person, period, parameters, candidates=None):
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
        np.isin(states, ["AZ", "IN", "MN", "MT", "UT", "VA", "WI"]),
        worker_value(person, period, parameters, "medicaid_worker_buy_in_working"),
        earned > 0,
    )
    # NMAC 8.243.400.9(B) and .10(C)(2) provide an alternative
    # attachment to the workforce while waiting for Medicare.
    medigap = (states == "NM") & person("nm_medicaid_worker_medigap", period)
    working = working | medigap
    extension = person("medicaid_worker_buy_in_work_extension_applies", period)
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
    spouse, married = spouse_info(person, period)
    size = worker_income_size(person, period, parameters, states, spouse, married)
    hours = worker_value(person, period, parameters, "medicaid_worker_buy_in_hours")
    relative_test = np.isin(states, ["UT", "WI"])
    if relative_test.any():
        size = np.where(
            relative_test,
            worker_relative_count(person, period, parameters, states, spouse),
            size,
        )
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
    # An approved Michigan interruption establishes prior FTW participation.
    ongoing = person("medicaid_worker_buy_in_continuing", period) | (
        (states == "MI") & extension
    )
    for code, mask, p in schedules(person, period, parameters):
        # Part B needs only the states with a qualifying worker group.
        # Unrelated programs (e.g. Massachusetts CommonHealth) can depend
        # on filing status, which can depend on net Part B payments.
        if candidates is not None and not (candidates & mask).any():
            continue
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
                if code == "WA":
                    # WAC 182-511-1200(3). A higher local hourly rate
                    # depends on the job, not the applicant's address.
                    local = person("wa_hwd_local_minimum_wage", period)
                    minimum = np.maximum(p.minimum_wage, local)
                    # A wage exactly at the floor passes, even with the
                    # floating-point approximation of a rate in cents.
                    required = np.round(hours * minimum, 2)
                else:
                    required = hours * wage
                meets_work = enough_hours & (earned >= required)
            improved_test = meets_work | extension
            if code in ("WA", "CT"):
                improved_test = improved_test & (age < p.improved_age_limit)
            qualifies = np.where(improved, mask & improved_test, qualifies)
        if code == "OH":
            qualifies = mask & ohio_eligible_except_income(
                person, period, parameters, earned
            )
        if code == "WV":
            # M-WIN §§26.2.4 and 26.11.2. Require competitive pay for
            # reported hours, except during an approved interruption.
            qualifies = qualifies & ((earned >= hours * wage) | extension)
            protected_income = person("wv_medicaid_worker_between_reviews", period)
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
        if code == "IN":
            # 405 IAC 2-9-5(a)-(c). Both groups must exceed the earned
            # income disregard. After medical improvement, the worker also
            # needs the earnings equivalent of 40 minimum-wage hours.
            basic_work = working & (earned > ssi.income.exclusions.earned)
            improved_minimum = earned >= wage * p.minimum_wage_multiplier
            meets_work = basic_work & (~improved | improved_minimum)
            qualifies = mask & (disabled | improved) & (meets_work | extension)
        if "min_age" in p:
            qualifies = qualifies & (age >= p.min_age)
        if "max_age" in p and p.max_age is not None:
            in_age = age < p.max_age + 1
            if code == "KS":
                birthday = person("ks_medicaid_worker_turns_65_while_enrolled", period)
                in_age = in_age | (birthday & (np.floor(age) == p.max_age + 1))
            qualifies = qualifies & in_age
        if code == "UT":
            # Utah Medicaid Policy Manual §314.A.2–3. Neither a low wage
            # nor the MWI-specific resource budget proves ordinary coverage.
            qualifies = qualifies & ~person(
                "ut_medicaid_worker_regular_coverage", period
            )
        if code in ("KS", "MD", "MT"):
            qualifies = qualifies & ~person("is_in_medicaid_facility", period)
        if code == "MD":
            # COMAR 10.09.41.03B(4)(b)(ii) also excludes inmates of
            # public institutions, even if the applicant receives wages.
            qualifies = qualifies & ~person("is_incarcerated", period)
        if not qualifies.any():
            continue
        poverty_line = (
            wisconsin_guideline(person, size, period, parameters)
            if code == "WI"
            else poverty(size, code, p, period, parameters)
        )
        if ("resources" in p and code != "OH") or code == "RI":
            one, two = p.senior_assets if code == "RI" else p.resources
            cap = np.where(married, two, one)
            if code in ("GA", "ND"):
                cap = np.where(
                    size > 1, two + p.assets_additional * np.maximum(size - 2, 0), one
                )
            if code == "ND":
                cap = (
                    np.where(size > 1, two, one)
                    + p.additional_member_assets * np.maximum(size - 2, 0)
                    + spouse_value(
                        person("medicaid_worker_buy_in_continuing", period), spouse
                    )
                    * p.asset_increment_other_worker
                )
            tested = assets
            if code == "VA":
                deemed = person("va_medicaid_worker_deemed_parent_resources", period)
                tested = np.where(ongoing, own_assets, assets + np.maximum(deemed, 0))
                cap = np.where(ongoing, one, cap)
            if code == "KY":
                assessed = person("ky_medicaid_worker_application_resources", period)
                tested = np.where(ongoing, np.minimum(tested, assessed), tested)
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
            if code in ("IN", "ND", "OH", "OR", "SC", "UT"):
                limit = np.ceil(np.round(limit, 6))
            test = (
                (income < limit)
                if "strict_income" in p and p.strict_income
                else (income <= limit)
            )
            if code == "WV":
                test = test | protected_income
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
                unearned = michigan_ftw_unearned_income(person, period, other)
                test = np.where(
                    ongoing,
                    np.maximum(unearned - general, 0)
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
            couple = size > 1
            if code == "DE":
                couple, _, _ = delaware_spouse_budget(
                    person, period, parameters, spouse, p
                )
            cap = np.where(couple, standards[1], standards[0])
            test = (
                income < cap
                if "strict_income" in p and p.strict_income
                else income <= cap
            )
            if code == "VA":
                # M0320.400 D.1 and D.3. At entry, compare both ABD
                # applicants' countable amounts to the couple standard.
                # The worker's own test applies at renewal.
                applicant = person("va_medicaid_worker_abd_applicant", period)
                joint = (spouse_value(applicant, spouse) > 0) | (size > 1)
                joint_income = income + spouse_value(income, spouse)
                test = np.where(joint, joint_income <= standards[1], test)
                renewal = (np.maximum(other - general, 0) <= cap) & (
                    np.maximum(income - np.maximum(other - general, 0), 0)
                    <= p.ongoing_earned_dollars
                )
                # M0320.400 G. No retroactive MEDICAID WORKS. A verified
                # prospective start on day one can qualify that same month.
                month_start = np.datetime64(period.start.date)
                ready = person("va_medicaid_worker_nonwork_conditions_date", period)
                job_start = person("va_medicaid_worker_job_start_date", period)
                entry = test & (month_start > ready) & (month_start >= job_start)
                test = np.where(ongoing, renewal, entry) & person(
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
            quarter = worker_value(
                person, period, parameters, "nm_medicaid_worker_quarter_earnings"
            )
            qualifies = qualifies & (medigap | (quarter >= p.min_earned_quarter))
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
            source = (
                kentucky_unearned(person, period, parameters, other)
                if code == "KY"
                else other
            )
            net = np.maximum(source - general, 0)
            passes = (
                (net < fbr * factor)
                if "strict_unearned" in p and p.strict_unearned
                else (net <= fbr * factor)
            )
            if code == "WV":
                passes = passes | protected_income
            qualifies = qualifies & passes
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
                - np.clip(
                    person("vt_medicaid_worker_converted_ssdi", period),
                    0,
                    np.maximum(person("social_security_retirement", period), 0),
                )
                - np.clip(
                    person("vt_medicaid_worker_veterans_disability", period),
                    0,
                    np.maximum(person("veterans_benefits", period), 0),
                )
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
