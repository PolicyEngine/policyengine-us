from policyengine_us.model_api import *


class ga_caps_countable_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Georgia CAPS countable income"
    definition_period = MONTH
    unit = USD
    defined_for = StateCode.GA
    reference = "https://caps.decal.ga.gov/assets/downloads/CAPS/0-CAPS_Policy-Manual.pdf#page=49"

    def __init__(self, baseline_variable=None):
        super().__init__(baseline_variable=baseline_variable)
        # Keep annual cents distinguishable when stored as a monthly amount.
        self.dtype = np.float64

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.ga.decal.caps.income.countable_income
        person = spm_unit.members
        is_adult = person("is_adult", period.this_year)
        person_income = add(person, period, p.sources)
        return spm_unit.sum(person_income * is_adult).astype(np.float32)

    def formula_2026(spm_unit, period, parameters):
        p = parameters(period).gov
        person = spm_unit.members
        is_adult = person("is_adult", period.this_year)
        person_income_cents = sum(
            annualized_income_cents(person, period, source, p.abolitions)
            for source in p.states.ga.decal.caps.income.countable_income.sources
        )
        return spm_unit.sum(person_income_cents * is_adult) / (100 * MONTHS_IN_YEAR)


def annualized_income_cents(person, period, source, abolitions):
    # Read the monthly amount so a supplied monthly value remains a dependency.
    monthly_income = person(source, period)
    variable = person.entity.get_variable(source)
    if (
        variable.definition_period == YEAR
        and variable.quantity_type == FLOW
        and not getattr(abolitions, source, False)
        and not has_input_for_period(person.simulation, source, period)
    ):
        # Recover cents from the annual amount before Core divides it by 12.
        annual_income = person(source, period.this_year).astype(np.float64)
        return np.rint(annual_income * 100)
    return np.rint(monthly_income.astype(np.float64) * 100) * MONTHS_IN_YEAR
