from policyengine_us.model_api import *


class ok_tanf_work_expense_person(Variable):
    value_type = float
    entity = Person
    label = "Oklahoma TANF work expense deduction per person"
    unit = USD
    definition_period = MONTH
    documentation = (
        "The larger amount starts at 30 hours a week. From July 2020, it starts "
        "at 20 hours for a recipient who cares for a child under six. The "
        "Instructions to Staff give applicants the lower threshold too, but "
        "the model keeps 30 hours for them."
    )
    reference = (
        "https://www.law.cornell.edu/regulations/oklahoma/OAC-340-10-3-33",
        # Instructions to Staff 3
        "https://web.archive.org/web/20250804032420/https://oklahoma.gov/okdhs/library/policy/current/oac-340/chapter-10/subchapter-3/parts-3/individual-earned-income-exemptions.html",
        # PDF page 65, note 17
        "https://acf.gov/sites/default/files/documents/ofa/13th_tanf_report_to_congress_final.pdf#page=65",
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
        # Read reported receipt too: when another family in the run enters
        # is_tanf_enrolled for a month, this one's reads false.
        enrolled = person.spm_unit("is_tanf_enrolled", period) | person.spm_unit(
            "receives_tanf", period
        )
        age = person("age_in_month", period)
        has_young_child = person.spm_unit.any(age < p.full_work_expense.child_age_limit)
        # Tax-unit heads and spouses represent caretakers in the assistance unit.
        caretaker = person("is_tax_unit_head_or_spouse", period.this_year)
        qualifies_at_lower_hours = (
            enrolled
            & has_young_child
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
