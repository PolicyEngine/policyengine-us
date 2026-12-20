from policyengine_us.model_api import *
from policyengine_us.tools.general import reform_changed_variable


def _sum_annual_cents(person, period, sources):
    """Sum income sources in exact annual cents, expanding additive aggregates."""
    system = person.simulation.tax_benefit_system
    total_cents = np.zeros(person.count, dtype=np.float64)
    for source in sources:
        variable = person.entity.get_variable(source)
        target_period = (
            period.this_year if variable.definition_period == YEAR else period
        )
        # Always evaluate source unconditionally so Core tracks branch
        # dependencies and honors abolitions/neutralization/reforms.
        raw_val = person(source, target_period)
        if (
            variable.adds
            and not variable.subtracts
            and not variable.formulas
            and not has_input_for_period(person.simulation, source, target_period)
            and not reform_changed_variable(system, source, target_period)
        ):
            if isinstance(variable.adds, str):
                sub_sources = system.parameters(target_period).get_child(variable.adds)
            else:
                sub_sources = variable.adds
            if all(
                person.entity.get_variable(s).entity.key == person.entity.key
                for s in sub_sources
            ):
                total_cents = total_cents + _sum_annual_cents(
                    person, period, sub_sources
                )
                continue
        if variable.definition_period == YEAR:
            total_cents = total_cents + np.rint(raw_val.astype(np.float64) * 100)
        else:
            total_cents = total_cents + np.rint(
                raw_val.astype(np.float64) * MONTHS_IN_YEAR * 100
            )
    return total_cents


def sum_monthly_income(person, period, sources):
    """Prorate annual sources after recovering exact integer annual cents."""
    return _sum_annual_cents(person, period, sources) / (MONTHS_IN_YEAR * 100)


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
