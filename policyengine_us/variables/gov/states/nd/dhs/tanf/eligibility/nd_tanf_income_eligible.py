from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.nd.dhs.tanf.eligibility.nd_tanf_resources_eligible import (
    entered_amount,
)
from policyengine_us.variables.gov.states.nd.dhs.tanf.income.nd_tanf_countable_earned_income import (
    earned_by_person,
)
from policyengine_us.variables.gov.states.nd.dhs.tanf.income.nd_tanf_countable_unearned_income import (
    unearned_by_person,
)
from policyengine_us.variables.gov.states.nd.dhs.tanf.nd_tanf_standard_of_need import (
    standard_for,
)


def family_budgets(person, period, parameters):
    """Annual equivalents for this month only, projected to each member."""
    tax = person.tax_unit.reference_entity
    standard = tax.project(standard_for(tax, period, parameters)) * MONTHS_IN_YEAR
    earned = entered_amount(earned_by_person(person, period)) * MONTHS_IN_YEAR
    # Twelve months of a stored yearly amount can miss its cent by a fraction, and
    # so can a sum of cents. At the limit that fraction would decide.
    unearned = unearned_by_person(person, period).astype(np.float64)
    unearned = np.round(unearned * MONTHS_IN_YEAR, 2)
    income = np.round(person.tax_unit.sum(earned + unearned), 6)
    head = person("nd_tanf_is_separate_family_head", period.this_year)
    excluded = person("nd_tanf_family_resources_ineligible", period)
    return standard, income, head & ~excluded & (income < standard)


class nd_tanf_income_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for North Dakota TANF due to income"
    definition_period = MONTH
    reference = "https://www.nd.gov/dhs/policymanuals/40019/400_19_110_15.htm"
    defined_for = StateCode.ND

    def formula(spm_unit, period, parameters):
        countable_income = spm_unit("nd_tanf_countable_income", period)
        standard_of_need = spm_unit("nd_tanf_standard_of_need", period)
        combined = countable_income < standard_of_need
        person = spm_unit.members
        split = (
            spm_unit.sum(person("nd_tanf_is_separate_family_head", period.this_year))
            > 1
        )
        if not np.any(split):
            return combined
        _, _, passes = family_budgets(person, period, parameters)
        return where(split, spm_unit.any(passes), combined)
