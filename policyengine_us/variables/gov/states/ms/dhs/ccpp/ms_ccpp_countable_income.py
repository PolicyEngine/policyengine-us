from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ms.dhs.ccpp.ms_ccpp_countable_earned_income import (
    countable_earned_income,
    sum_monthly_income,
)
from policyengine_us.variables.gov.states.ms.dhs.ccpp.ms_ccpp_countable_military_retirement_income import (
    family_member,
)


def monthly_income(spm_unit, period):
    income = spm_unit("ms_ccpp_countable_income", period).astype(np.float64)
    if has_input_for_period(spm_unit.simulation, "ms_ccpp_countable_income", period):
        return np.rint(income * 100) / 100
    return income


class ms_ccpp_countable_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Mississippi CCPP countable income"
    definition_period = MONTH
    unit = USD
    defined_for = StateCode.MS
    reference = "https://www.mdhs.ms.gov/wp-content/uploads/2026/01/CCPP-Policy-Manual_Final_1142025.pdf#page=28"

    def __init__(self, baseline_variable=None):
        super().__init__(baseline_variable)
        # Keep annual cents through aggregation at the monthly period.
        self.dtype = np.dtype(np.float64)

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.ms.dhs.ccpp.income
        earned = add(spm_unit, period, ["ms_ccpp_countable_earned_income"])
        unearned = add(spm_unit, period, p.countable_income.unearned_sources)
        return (earned + unearned).astype(np.float32)

    def formula_2021_11_01(spm_unit, period, parameters):
        p = parameters(period).gov.states.ms.dhs.ccpp.income
        person = spm_unit.members
        # Before October the earned-income variable prorates in single
        # precision. Recover cents from its sources unless it was overridden.
        source = "ms_ccpp_countable_earned_income"
        earned = person(source, period)
        if not (
            has_input_for_period(person.simulation, source, period)
            or has_input_for_period(person.simulation, source, period.this_year)
            or reform_changed_variable(
                person.simulation.tax_benefit_system, source, period
            )
        ):
            earned = countable_earned_income(
                person, period, parameters, sum_monthly_income
            )
        personal = []
        unit_sources = []
        shared = []
        for name in p.countable_income.unearned_sources:
            population = spm_unit.simulation.get_variable_population(name)
            if population.entity.key == person.entity.key:
                personal.append(name)
            elif population.entity.key == spm_unit.entity.key:
                unit_sources.append(name)
            else:
                shared.append(name)
        unearned = sum_monthly_income(person, period, personal)
        member = family_member(person, period)
        cents = MONTHS_IN_YEAR * 100
        total = spm_unit.sum(where(member, np.rint((earned + unearned) * cents), 0))
        if unit_sources:
            total += np.rint(sum_monthly_income(spm_unit, period, unit_sources) * cents)
        if shared:
            total += np.rint(add(spm_unit, period, shared).astype(np.float64) * cents)
        return total / cents

    def formula_2026_10_01(spm_unit, period, parameters):
        p = parameters(period).gov.states.ms.dhs.ccpp.income
        system = spm_unit.simulation.tax_benefit_system
        person_key = spm_unit.members.entity.key
        unit_key = spm_unit.entity.key
        person_sources = []
        unit_sources = []
        other_sources = []
        for source in p.countable_income.unearned_sources:
            ent_key = system.variables[source].entity.key
            if ent_key == person_key:
                person_sources.append(source)
            elif ent_key == unit_key:
                unit_sources.append(source)
            else:
                other_sources.append(source)

        earned = spm_unit.members("ms_ccpp_countable_earned_income", period)
        person_unearned = (
            sum_monthly_income(spm_unit.members, period, person_sources)
            if person_sources
            else np.zeros(spm_unit.members.count, dtype=np.float64)
        )
        member = family_member(spm_unit.members, period)
        total = spm_unit.sum(where(member, earned + person_unearned, 0))
        if unit_sources:
            total = total + sum_monthly_income(spm_unit, period, unit_sources)
        if other_sources:
            total = total + add(spm_unit, period, other_sources).astype(np.float64)
        cents_per_monthly_dollar = MONTHS_IN_YEAR * 100
        return np.rint(total * cents_per_monthly_dollar) / cents_per_monthly_dollar
