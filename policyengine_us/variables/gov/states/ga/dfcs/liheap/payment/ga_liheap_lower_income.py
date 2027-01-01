from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.hhs_smi import smi
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)


class ga_liheap_lower_income(Variable):
    value_type = bool
    entity = SPMUnit
    definition_period = YEAR
    label = "Georgia LIHEAP Level I income"
    defined_for = StateCode.GA
    reference = (
        "https://liheapch.acf.gov/docs/2027/benefits-matrices/GA_BenefitMatrix_2027.xlsx",
        "https://liheapch.acf.gov/docs/2026/benefits-matricies/GA_BenefitMatrix_Heat-Cool_2026.pdf",
        "https://liheapch.acf.gov/docs/2025/benefits-matricies/GA_BenefitMatrix_2025.pdf",
        "https://liheapch.acf.gov/docs/2023/benefits-matricies/GA_BenefitMatrix_2023.pdf",
    )

    def formula(spm_unit, period, parameters):
        return has_level_one_income(spm_unit, period, parameters)


def has_level_one_income(spm_unit, period, parameters):
    p = parameters(period).gov.states.ga.dfcs.liheap.payment
    # The published Level I limits end at size 16. Capping the size is
    # provisional for larger units, not verified policy coverage.
    size = clip(spm_unit("ga_liheap_household_size", period), 1, p.maximum_table_size)
    state = spm_unit.household("state_code_str", period)
    # Step 1 rounds each limit down to a whole dollar.
    limit = np.floor(
        smi(size, state, period, parameters) * p.lower_income_rate.calc(size)
    )
    return spm_unit("ga_liheap_income", period) <= limit


def level_one(spm_unit, period, parameters):
    """ga_liheap_lower_income, worked out for a unit beside one that enters it."""
    name = "ga_liheap_lower_income"
    return where(
        reported(spm_unit, name, period),
        spm_unit(name, period),
        has_level_one_income(spm_unit, period, parameters),
    )


def senior_amount(spm_unit, period, parameters):
    """The payment to a unit with a senior at home, zero from FY2024."""
    p = parameters(period).gov.states.ga.dfcs.liheap.payment
    senior = spm_unit.members("age", period) >= p.senior_age
    return spm_unit.any(senior) * p.senior_amount
