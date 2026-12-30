from policyengine_us.model_api import *


class medicaid_child_buy_in_insurance_offset(Variable):
    value_type = float
    entity = Person
    definition_period = MONTH
    label = "Allowed insurance premium credit for child Medicaid buy-in"
    unit = USD
    documentation = (
        "Approved monthly offset for health coverage that includes the child in "
        "North Dakota or an approved private premium credit in Colorado. Do not "
        "include a Medicaid premium."
    )
    reference = (
        "https://ndlegis.gov/information/acdata/pdf/75-02-02.1.pdf#page=35",
        "https://www.law.cornell.edu/uscode/text/42/1396a#cc",
    )

    def formula(person, period, parameters):
        return 0
