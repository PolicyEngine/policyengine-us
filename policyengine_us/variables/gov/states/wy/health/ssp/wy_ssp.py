from policyengine_us.model_api import *


class wy_ssp(Variable):
    value_type = float
    entity = Person
    label = "Wyoming State Supplemental Payment"
    definition_period = MONTH
    unit = USD
    defined_for = "wy_ssp_eligible"
    reference = (
        "https://ecom.wyo.gov/m1800-other-programs/m1804-state-supplemental-payments",
        "https://wyoleg.gov/statutes/compress/title42.pdf#page=7",
    )

    def formula_2015(person, period, parameters):
        # The model has no rate before 2015 and pays nothing then.
        return person.filled_array(parameters(period).gov.states.wy.health.ssp.amount)
