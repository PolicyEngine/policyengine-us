from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.eligibility.categories.medically_needy._family_coverage import (
    family_coverage,
)


class medicaid_medically_needy_non_mec(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    label = "Medically needy Medicaid excluded from ACA minimum essential coverage"
    documentation = (
        "Medically needy family coverage requiring spenddown does not "
        "establish minimum essential coverage (MEC). In comprehensive "
        "states one directly eligible month is treated as MEC for the "
        "annual calculation. Alternative coverage is tested separately."
    )
    reference = (
        "https://www.law.cornell.edu/cfr/text/26/1.5000A-2#b_2_v",
        "https://www.medicaid.gov/medicaid/eligibility-policy/minimum-essential-coverage",
        # PDF pages 1-9
        "https://www.medicaid.gov/medicaid/benefits/downloads/state-mec-designations.pdf#page=1",
    )

    def formula(person, period, parameters):
        state = person.household("state_code_str", period)
        category = person("medicaid_category", period)
        selected = category == category.possible_values.MEDICALLY_NEEDY
        if not selected.any():
            return False
        limited = selected & np.isin(state, ["FL", "IA", "LA", "NJ", "VA"])
        if not (selected & ~limited).any():
            return limited
        # A spenddown month fails the federal MEC test even in states
        # with a comprehensive benefit package. Use the initial budget
        # for pregnancy continuations and leave existing ABD-only cases alone.
        months, direct = family_coverage(person, period, parameters)
        return limited | (selected & (months > 0) & ~direct)
