from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.eligibility.categories.medically_needy.medicaid_family_medically_needy_coverage_months import (
    family_coverage,
)
from policyengine_us.variables.gov.hhs.medicaid.eligibility.categories.medically_needy.meets_medicaid_medically_needy_limits import (
    meets_limits,
)


class medicaid_medically_needy_non_mec(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    label = "Medically needy Medicaid excluded from ACA minimum essential coverage"
    documentation = (
        "Medically needy coverage that needs medical bills to qualify is not "
        "minimum essential coverage (MEC). Without bills it counts, except in "
        "states with limited benefits. For the annual ACA test, any Texas "
        "month that qualifies without bills counts as MEC, and protected "
        "pregnancy coverage keeps the initial determination."
    )
    reference = (
        "https://www.law.cornell.edu/cfr/text/26/1.5000A-2#b_2_v",
        "https://www.medicaid.gov/medicaid/eligibility-policy/minimum-essential-coverage",
        # PDF pages 1-9
        "https://www.medicaid.gov/medicaid/benefits/downloads/state-mec-designations.pdf#page=1",
    )

    def formula(person, period, parameters):
        category = person("medicaid_category", period)
        medically_needy = category == category.possible_values.MEDICALLY_NEEDY
        if not medically_needy.any():
            return False
        state = person.household("state_code_str", period)
        limited = np.isin(
            state, parameters(period).gov.aca.medically_needy_non_mec_states
        )
        _, family_without_bills = family_coverage(person, period, parameters)
        # Texas has no spenddown for aged, blind or disabled people.
        without_bills = family_without_bills | (
            (state != "TX")
            & meets_limits(person, period, parameters, 0, before_bills=True)
        )
        return medically_needy & (limited | ~without_bills)
