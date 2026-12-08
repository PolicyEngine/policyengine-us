from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.hi.dhs.tanf._income import (
    is_full_time_employed,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    group_member_indices,
)


class hi_tanf_adult_care_expense_by_payer(Variable):
    value_type = float
    entity = Person
    label = "Hawaii TANF allowable adult care expense by worker"
    definition_period = MONTH
    reference = (
        # PDF pages 5–6 and 36–37.
        "https://humanservices.hawaii.gov/wp-content/uploads/2019/03/HAR-17-676-INCOME.pdf#page=5",
        "https://humanservices.hawaii.gov/wp-content/uploads/2018/09/656.1.pdf#page=20",
    )
    defined_for = StateCode.HI

    unit = USD

    def formula(person, period, parameters):
        p = parameters(period).gov.states.hi.dhs.tanf
        year = period.this_year
        unit = person.spm_unit
        expense = np.floor(add(person, period, ["care_expenses"]))
        receives_assistance = person(
            "hi_tanf_adult_care_recipient_receives_assistance", period
        )
        if not np.any((expense > 0) & receives_assistance):
            return expense * 0

        age = person("age", year)
        member = person("hi_tanf_income_member", period)
        ssi = person("receives_ssi", period) | (person("ssi", period) > 0)
        care_recipient = (
            (age >= 18)
            & person("is_disabled", year)
            & receives_assistance
            & member
            & ~ssi
        )
        worker = (
            member
            & ~ssi
            & (
                (person("hi_tanf_gross_earned_income_person", period) > 0)
                | (person("weekly_hours_worked_before_lsr", year) > 0)
                | (person("monthly_hours_worked", year) > 0)
            )
        )
        full_time = is_full_time_employed(person, period, p.eligibility)
        care_cap = p.deductions.dependent_care.amount.calc(
            where(full_time, p.eligibility.full_time_weekly_hours, 0)
        )

        rows = np.arange(person.count)
        ids = person("person_id", year)
        payer_id = person("hi_tanf_adult_care_payer_id", period)
        sole_worker = unit.max(where(worker, rows, -1))
        payer = where((payer_id == -1) & (unit.sum(worker) == 1), sole_worker, -1)
        for candidate in group_member_indices(unit):
            names_worker = (
                (candidate >= 0) & worker[candidate] & (ids[candidate] == payer_id)
            )
            payer = where(names_worker, candidate, payer)

        payer = payer.astype(int)
        valid = care_recipient & (expense > 0) & (payer >= 0) & (payer != rows)
        return np.bincount(
            payer[valid],
            weights=min_(expense[valid], care_cap[payer[valid]]),
            minlength=person.count,
        )
