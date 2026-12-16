from policyengine_us.model_api import *


class medicaid_worker_buy_in_work_extension(Variable):
    entity = Person
    value_type = bool
    label = "Approved coverage month after a qualifying work interruption"
    definition_period = MONTH
    documentation = "Enter only months approved under the state job loss or leave rule, including required work connection and prior participation. This does not waive premiums or financial requirements."
    reference = "https://www.revisor.mn.gov/statutes/2026/cite/256B.057"

    def formula(person, period, parameters):
        return False
