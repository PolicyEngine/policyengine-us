from policyengine_us.model_api import *
from policyengine_us.tools.own_entries import reported
from policyengine_us.variables.household.demographic.person._parent_links import (
    linked_child_count,
)


class ok_tanf_work_expense_person(Variable):
    value_type = float
    entity = Person
    label = "Oklahoma TANF work expense deduction per person"
    unit = USD
    definition_period = MONTH
    documentation = (
        "The larger amount starts at 30 hours a week. From July 2020, it starts "
        "at 20 hours for applicants and recipients caring for a child under six "
        "who is in the assistance unit."
    )
    reference = (
        "https://www.law.cornell.edu/regulations/oklahoma/OAC-340-10-3-33",
        # Instructions to Staff 3
        "https://web.archive.org/web/20250804032420/https://oklahoma.gov/okdhs/library/policy/current/oac-340/chapter-10/subchapter-3/parts-3/individual-earned-income-exemptions.html",
        # PDF page 65, note 17
        "https://acf.gov/sites/default/files/documents/ofa/13th_tanf_report_to_congress_final.pdf#page=65",
        # "the age of the child(ren) included in the assistance unit"
        "https://oklahoma.gov/content/dam/ok/en/okdhs/documents/okdhs-pdf-library/adult-and-family-services/OklahomaTANFPlan.pdf#page=8",
    )
    defined_for = StateCode.OK

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ok.dhs.tanf.income.deductions
        weekly_hours = person("weekly_hours_worked", period.this_year)
        has_earnings = person("tanf_gross_earned_income", period) > 0
        return where(has_earnings, p.work_expense.calc(weekly_hours), 0)

    def formula_2020_07_01(person, period, parameters):
        p = parameters(period).gov.states.ok.dhs.tanf.income.deductions
        weekly_hours = person("weekly_hours_worked", period.this_year)
        has_earnings = person("tanf_gross_earned_income", period) > 0
        age = person("age_in_month", period)
        member = person("ok_tanf_is_assistance_unit_member", period)
        has_young_child = person.spm_unit.any(
            member & (age < p.full_work_expense.child_age_limit)
        )
        # A minor filing separately can be a sibling. Keep the tax role
        # proxy when the household supplied no answer about parenthood.
        year = period.this_year
        caretaker = person("is_tax_unit_head_or_spouse", year)
        minor = (
            age < parameters(period).gov.hhs.tanf.cash.eligibility.age_limit.non_student
        )
        answered = reported(person, "own_children_in_household", year) | reported(
            person, "is_parent", year
        )
        parent = (
            person("is_parent", year)
            | (person("own_children_in_household", year) > 0)
            | (linked_child_count(person, year) > 0)
        )
        caretaker = caretaker & ~(minor & answered & ~parent)
        qualifies_at_lower_hours = (
            has_young_child
            & caretaker
            & (age >= p.full_work_expense.child_age_limit)
            & (weekly_hours >= p.full_work_expense.caretaker_hours)
        )
        work_expense = where(
            qualifies_at_lower_hours,
            p.work_expense.amounts[-1],
            p.work_expense.calc(weekly_hours),
        )
        return where(has_earnings, work_expense, 0)
