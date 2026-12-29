from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ms.dhs.ccpp.ms_ccpp_countable_earned_income import (
    sum_monthly_income,
)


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
        total = spm_unit.sum(earned + person_unearned)
        if unit_sources:
            total = total + sum_monthly_income(spm_unit, period, unit_sources)
        if other_sources:
            total = total + add(spm_unit, period, other_sources).astype(np.float64)
        cents_per_monthly_dollar = MONTHS_IN_YEAR * 100
        return np.rint(total * cents_per_monthly_dollar) / cents_per_monthly_dollar
