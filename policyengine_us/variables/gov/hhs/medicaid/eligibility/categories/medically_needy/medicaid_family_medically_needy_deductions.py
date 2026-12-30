from policyengine_us.model_api import *


class medicaid_family_medically_needy_deductions(Variable):
    entity = Person
    value_type = float
    label = "Additional allowable family spenddown income deductions"
    definition_period = MONTH
    unit = USD
    documentation = (
        "Monthly approved deductions after the routine work and support "
        "exclusions. Include allowable dependent care and documented temporary "
        "work incentives. Do not repeat expenses used for spenddown, "
        "Pennsylvania work expenses, or support payments already reported "
        "in Iowa, Michigan, Minnesota and Washington. Include Minnesota support arrears here. "
        "Washington already deducts current and past-due ordered support from earnings."
    )
    reference = "https://www.law.cornell.edu/cfr/text/42/435.831"

    def formula(person, period, parameters):
        return 0
