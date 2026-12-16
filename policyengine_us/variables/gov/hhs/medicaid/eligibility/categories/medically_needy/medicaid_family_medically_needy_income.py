from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.eligibility.categories.medically_needy._family_spenddown import (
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
        "from SSI eligibility."
    )
    reference = "https://www.law.cornell.edu/cfr/text/42/435.831"

    def formula(person, period, parameters):
        year = period.this_year
        state = person.household("state_code_str", year)
        magi = np.isin(state, ["DC", "IL", "KY", "LA", "ME", "VT", "WI"])
        earned = max_(person("ssi_earned_income", period), 0)
        other = max_(person("ssi_gross_unearned_income", period), 0)
        support = max_(person("child_support_received", period), 0)
        size = person("medicaid_family_medically_needy_budget_size", period)
        age = person("monthly_age", period)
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
        exclude_child = child & np.isin(state, ["KS", "NE"])
        wages = where(exclude_child, 0, max_(earned - work, 0) * (1 - rate))
        values = family_total(person, period, parameters, wages + other)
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
                    person, period, parameters, max_(earned - deduction, 0) + other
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
                magi, person("medicaid_household_income_monthly", period), values
            )
        return max_(
            0,
            values
            - max_(person("medicaid_family_medically_needy_deductions", period), 0),
        )
