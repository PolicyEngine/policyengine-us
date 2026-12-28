from policyengine_us.model_api import *


class is_medicaid_1115_mec_adult(Variable):
    value_type = bool
    entity = Person
    label = "Eligible under a Medicaid section 1115 MEC adult demonstration"
    definition_period = YEAR
    documentation = (
        "Calculated for Georgia Pathways to Coverage from its December rules. Enter it "
        "for a demonstration the model doesn't calculate. When entering it for one "
        "person, enter it for everyone in the simulation: anyone left out counts as "
        "false, even someone Pathways covers."
    )
    reference = (
        "https://www.congress.gov/bill/119th-congress/house-bill/1/text",
        "https://www.medicaid.gov/federal-policy-guidance/downloads/cib12082025.pdf",
    )

    def formula_2023(person, period, parameters):
        # Medicaid eligibility is annual. Use the year-end demonstration rules.
        return person("ga_pathways_eligible", period.get_subperiods(MONTH)[-1])
