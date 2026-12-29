from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.income.medicaid_household_income_monthly import (
    current_medicaid_household_income,
)
from policyengine_us.variables.gov.hhs.medicaid.eligibility.categories.medically_needy.medicaid_family_medically_needy_budget_size import (
    medicaid_family_medically_needy_budget_size,
)
from policyengine_us.variables.gov.hhs.medicaid.eligibility.categories.medically_needy._family_spenddown import (
    budget_value,
    schedules,
    listed,
    family_total,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._apply_ssi_exclusions import (
    _apply_ssi_exclusions_monthly,
)


class medicaid_family_medically_needy_income(Variable):
    entity = Person
    value_type = float
    label = "Countable monthly income under family Medicaid spenddown rules"
    definition_period = MONTH
    unit = USD
    documentation = (
        "For complex AFDC units and state-specific income exclusions supply "
        "verified countable income. The default estimates employment and other "
        "income with the SSI source lists, applying the family rules separately "
        "from SSI eligibility. For Pennsylvania applicants aged 18 to 20, "
        "report actual parental contributions through existing support income "
        "or supply the verified countable amount."
    )
    reference = "https://www.law.cornell.edu/cfr/text/42/435.831"

    def formula(person, period, parameters):
        year = period.this_year
        state = person.household("state_code_str", year)
        magi = np.isin(state, ["DC", "IL", "KS", "KY", "LA", "ME", "VT", "WI"])
        # Active Schedule F and K-1 earnings are separate from self-employment income.
        earned = max_(
            add(
                person,
                period,
                [
                    "ssi_earned_income",
                    "farm_operations_income",
                    "partnership_self_employment_net_earnings",
                ],
            ),
            0,
        )
        other = max_(person("ssi_gross_unearned_income", period), 0)
        support = max_(person("child_support_received", period), 0)
        size = budget_value(
            person, period, parameters, medicaid_family_medically_needy_budget_size
        )
        age = person("age_in_month", period)
        pregnant = person("is_pregnant", year)
        work = np.zeros(person.count)
        rate = np.zeros(person.count)
        support_limit = np.zeros(person.count)
        for code, mask, p in schedules(person, period, parameters):
            if "earned_exclusion" in p:
                work = where(mask, p.earned_exclusion, work)
            if "earned_rate" in p:
                rate = where(mask, p.earned_rate, rate)
            if "support_exclusion" in p:
                support_limit = where(mask, p.support_exclusion, support_limit)

        groups = parameters(
            period
        ).gov.hhs.medicaid.eligibility.categories.medically_needy.categories
        child = age < groups.child.age_limit[state]
        family = parameters(
            period
        ).gov.hhs.medicaid.eligibility.categories.medically_needy.family
        student = (
            person("is_full_time_student", year)
            | person("is_part_time_college_student", year)
            | person("is_in_secondary_school", year)
        )
        # As in the Medicaid child test, secondary enrollment at 18
        # proxies expected graduation before 19.
        mn = family.MN
        school_age = (age < mn.student_age) | (
            (age < mn.student_age + 1) & person("is_in_secondary_school", year)
        )
        exempt_student = (
            ((state == "VA") & (age < family.VA.student_age))
            | (
                (state == "TN")
                & child
                & ~person("tn_medicaid_family_student_works_full_time", period)
            )
            | (
                (state == "MN")
                & school_age
                & (person("weekly_hours_worked", year) < mn.student_hours)
            )
        )
        exclude_child = ((state == "NE") & child) | (student & exempt_student)
        wages = where(exclude_child, 0, max_(earned - work, 0) * (1 - rate))
        values = family_total(person, period, parameters, wages + other)
        if (state == "MT").any():
            # CMA 602-1 tests the gross unit before allowing per-worker deductions.
            gross = family_total(person, period, parameters, earned + other)
            ceiling = listed(family.MT.gross_income_limits, size)
            values = where((state == "MT") & (gross > ceiling), gross, values)
        if (state == "WA").any():
            # WAC 182-509-0001 applies the work allowance once per household.
            gross = family_total(person, period, parameters, earned)
            unearned = family_total(person, period, parameters, other)
            values = where(
                state == "WA", max_(gross - work, 0) * (1 - rate) + unearned, values
            )
        if (state == "MN").any():
            p = parameters(
                period
            ).gov.hhs.medicaid.eligibility.categories.medically_needy.family.MN
            special = (state == "MN") & (pregnant | (age < p.infant_limit))
            # The applicant, rather than the earning relative, determines
            # the allowance on each earner's income in this budget.
            for n in np.unique(size[special]):
                deduction = listed(
                    p.pregnancy_exclusion, np.asarray(n), p.work_increment
                )
                net = family_total(
                    person,
                    period,
                    parameters,
                    where(exclude_child, 0, max_(earned - deduction, 0)) + other,
                )
                values = where(special & (size == n), net, values)
        received = family_total(person, period, parameters, support)
        values = values - min_(received, support_limit)
        if (state == "HI").any():
            values = where(
                state == "HI",
                values - parameters(period).gov.ssa.ssi.income.exclusions.general,
                values,
            )
        if (state == "RI").any():
            net = _apply_ssi_exclusions_monthly(
                family_total(person, period, parameters, earned),
                family_total(person, period, parameters, other),
                parameters,
                period,
            )
            values = where(state == "RI", net, values)
        if magi.any():
            values = where(
                magi, current_medicaid_household_income(person, period), values
            )
        return max_(
            0,
            values
            - max_(person("medicaid_family_medically_needy_deductions", period), 0),
        )
