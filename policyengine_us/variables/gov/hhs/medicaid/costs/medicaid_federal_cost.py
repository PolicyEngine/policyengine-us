from policyengine_us.model_api import *


class medicaid_federal_cost(Variable):
    value_type = float
    entity = Person
    label = "Medicaid federal cost"
    documentation = (
        "Portion of Medicaid expenditures borne by the federal government, "
        "equal to total Medicaid cost multiplied by the applicable FMAP."
    )
    unit = USD
    definition_period = YEAR
    reference = "https://uscode.house.gov/us/usc/t42/s1396b/"
    defined_for = "medicaid_enrolled_for_any_month"

    def formula(person, period, parameters):
        return person("medicaid_cost", period) * person(
            "medicaid_federal_share", period
        )
