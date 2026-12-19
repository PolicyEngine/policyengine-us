from policyengine_us.model_api import *


def sum_monthly_income(person, period, sources):
    """Prorate annual sources after recovering cents from their stored values."""
    total = 0
    for source in sources:
        variable = person.entity.get_variable(source)
        if variable.definition_period == YEAR:
            annual = person(source, period.this_year).astype(np.float64)
            total += np.round(annual, 2) / MONTHS_IN_YEAR
        else:
            total += person(source, period).astype(np.float64)
    return total


def countable_earned_income(person, period, parameters, sum_income):
    p = parameters(period).gov.states.ms.dhs.ccpp.income
    # Rule 5.4 excludes earned income of students under 18.
    age = person("age", period.this_year)
    is_excluded_student = person("is_in_k12_school", period.this_year) & (
        age < p.student_earner_age_limit
    )
    # Rule 5.3 counts gross receipts, so net business losses cannot offset wages.
    self_employment = max_(
        sum_income(person, period, p.countable_income.self_employment_sources), 0
    )
    wages = sum_income(person, period, ["employment_income"])
    return where(is_excluded_student, 0, wages + self_employment)


class ms_ccpp_countable_earned_income(Variable):
    value_type = float
    entity = Person
    label = "Mississippi CCPP countable earned income"
    definition_period = MONTH
    unit = USD
    defined_for = StateCode.MS
    reference = "https://www.mdhs.ms.gov/wp-content/uploads/2026/01/CCPP-Policy-Manual_Final_1142025.pdf#page=28"

    def __init__(self, baseline_variable=None):
        super().__init__(baseline_variable)
        # Keep annual cents through monthly proration.
        self.dtype = np.dtype(np.float64)

    def formula(person, period, parameters):
        return countable_earned_income(person, period, parameters, add)

    def formula_2026_10_01(person, period, parameters):
        return countable_earned_income(person, period, parameters, sum_monthly_income)
