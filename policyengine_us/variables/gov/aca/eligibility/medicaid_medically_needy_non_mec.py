from policyengine_us.model_api import *


class medicaid_medically_needy_non_mec(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    label = "Medically needy Medicaid excluded from ACA minimum essential coverage"
    documentation = (
        "Florida medically needy coverage never counts as minimum essential "
        "coverage (MEC). Texas coverage counts if no spenddown was required. "
        "For the annual ACA test, any qualifying Texas budget without a "
        "required spenddown counts as MEC. Protected pregnancy coverage keeps "
        "the initial determination. Other states retain the existing ACA test."
    )
    reference = (
        "https://www.law.cornell.edu/cfr/text/26/1.5000A-2#b_2_v",
        "https://www.medicaid.gov/medicaid/eligibility-policy/minimum-essential-coverage",
        # PDF pages 1,3,8
        "https://www.medicaid.gov/medicaid/benefits/downloads/state-mec-designations.pdf#page=1",
    )

    def formula(person, period, parameters):
        state = person.household("state_code_str", period)
        if not ((state == "FL") | (state == "TX")).any():
            return False

        category = person("medicaid_category", period)
        medically_needy = category == category.possible_values.MEDICALLY_NEEDY
        florida = medically_needy & (state == "FL")
        texas = medically_needy & (state == "TX")
        if not texas.any():
            return florida

        # CMS tests the amount required to qualify, before deducting bills.
        # A later protected month does not create a new no-spenddown budget.
        pregnant = person("is_pregnant", period)
        qualified = np.zeros(state.shape, dtype=bool)
        no_spenddown = np.zeros(state.shape, dtype=bool)
        for month in period.get_subperiods(MONTH):
            eligible = person("tx_medicaid_family_medically_needy_eligible", month)
            spenddown = person("tx_medicaid_family_medically_needy_spend_down", month)
            new_budget = eligible & ~(pregnant & qualified)
            no_spenddown = no_spenddown | (new_budget & (spenddown == 0))
            qualified = qualified | eligible
        return florida | (texas & qualified & ~no_spenddown)
