from policyengine_us.model_api import *
from policyengine_us.tools.parameters import FIRST_MODELED_YEAR
from policyengine_us.variables.gov.states.nd.dhs.tanf.eligibility.nd_tanf_is_stepparent import (
    second_parent_is_open,
    spouse_index,
)
from policyengine_us.variables.gov.states.nd.dhs.tanf.eligibility.nd_tanf_meets_deprivation_requirement import (
    _is_able,
)


class nd_tanf_countable_earned_income_person(Variable):
    value_type = float
    entity = Person
    label = "North Dakota TANF countable earned income per person"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://www.nd.gov/dhs/policymanuals/40019/400_19_105_25.htm",
        # PDF pages 33-34 and 36-37
        "https://ndlegis.gov/information/acdata/pdf/75-02-01.2.pdf#page=33",
        "https://www.nd.gov/dhs/policymanuals/40019/400_19_55_15_30.htm",
    )
    defined_for = StateCode.ND

    def formula(person, period, parameters):
        p = parameters(period).gov.states.nd.dhs.tanf.income.deductions
        gross_earned = person("tanf_gross_earned_income", period)

        # Students' earnings are excluded, except those of minor parents
        # (N.D.A.C. 75-02-01.2-45). The manual reads a minor parent as one who
        # has never married. At 18 the student must be due to finish before 19.
        age = person("age_in_month", period)
        is_minor = age < p.student_earned_income_exclusion_age_limit - 1
        minor_parent = person("nd_tanf_is_minor_parent", period)
        finishes_in_time = person("nd_tanf_expected_to_finish_school_before_19", period)
        excluded = (
            person("nd_tanf_is_full_time_student", period)
            & (age < p.student_earned_income_exclusion_age_limit)
            & (is_minor | finishes_in_time)
            & ~minor_parent
        )
        gross_earned = where(excluded, 0, gross_earned)

        # Standard Employment Expense: max(27%, $180) per person with earnings
        has_earnings = gross_earned > 0
        percentage_amount = gross_earned * p.standard_employment_expense.rate
        standard_expense = where(
            has_earnings,
            max_(percentage_amount, p.standard_employment_expense.minimum),
            0,
        )

        earned_after_expense = max_(gross_earned - standard_expense, 0)
        used = person("nd_tanf_disregard_months_used", period)
        # The percentage is not a stepparent disregard. A stepparent who stays in
        # an unresolved budget keeps the calendar month. The spouse of a child's
        # parent is one if the ids say so or both are able: a child of two able
        # parents has no grant. The ages of _is_able have no value before 2015.
        if np.any(used >= 0) and period.start.year >= FIRST_MODELED_YEAR:
            parent = person("nd_tanf_is_known_parent", period)
            spouse = spouse_index(person, period)
            child = person("is_person_demographic_tanf_eligible", period) & ~person(
                "nd_tanf_is_caretaker", period
            )
            is_open = person.spm_unit.any(second_parent_is_open(person, period, child))
            able = _is_able(person, period, parameters)
            step = ~parent & (spouse >= 0) & parent[spouse]
            used = where(step & (~is_open | (able & able[spouse])), -1, used)
        month = where(used >= 0, used + 1, period.start.month)
        tlp_rate = p.time_limited_percentage.rate.calc(month)
        tlp_deduction = earned_after_expense * tlp_rate

        return max_(earned_after_expense - tlp_deduction, 0)
