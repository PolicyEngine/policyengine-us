from policyengine_us.model_api import *


class mn_ccap_childcare_charge(Variable):
    value_type = float
    default_value = -1
    entity = Person
    definition_period = MONTH
    unit = USD
    label = "Actual monthly child care charge for a Minnesota CCAP child"
    documentation = (
        "Report each month separately. Include these charges in the annual gross child care expense for "
        "net expense calculations. Leave unset for unitemized charges."
    )
    defined_for = StateCode.MN
    reference = "https://www.revisor.mn.gov/statutes/cite/142E.17#stat.142E.17.1"

    def formula(person, period, parameters):
        return person.filled_array(mn_ccap_childcare_charge.default_value)
