from policyengine_us.model_api import *


class ga_wic_foster_child(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Georgia WIC foster child in a separate economic unit"
    defined_for = StateCode.GA
    reference = (
        "https://dph.georgia.gov/document/document/c/download#page=1",
        "https://dph.georgia.gov/document/document/ct-84005-foster-carepdf/download#page=1",
    )

    def formula_2016_10_01(person, period, parameters):
        # Use the reported formal placement, as in school meals and Georgia
        # CAPS. A child living informally with relatives remains in their unit.
        return person("is_in_foster_care", period)
