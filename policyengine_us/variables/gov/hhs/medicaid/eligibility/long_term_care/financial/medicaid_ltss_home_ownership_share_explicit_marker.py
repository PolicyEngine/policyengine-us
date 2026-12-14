from policyengine_us.model_api import *


class medicaid_ltss_home_ownership_share_explicit_marker(Variable):
    value_type = int
    entity = Person
    label = "Internal marker for explicit home ownership share inputs"
    definition_period = MONTH
    default_value = 0
    documentation = (
        "Internal marker populated by CountryTaxBenefitSystem.preprocess_situation "
        "when medicaid_ltss_home_ownership_share is supplied sparsely or on an "
        "axis, preserving explicit 0.0 / -0.0 inputs across Simulation and "
        "standalone SimulationBuilder without mutating public values."
    )
