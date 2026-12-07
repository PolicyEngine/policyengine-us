from policyengine_us.model_api import *


class mo_medicaid_ltss_family_allowance(Variable):
    value_type = float
    entity = Person
    unit = USD
    definition_period = MONTH
    label = "Missouri Medicaid LTSS dependent family allotment"
    documentation = (
        "Monthly dependent family member allotment deducted in Missouri "
        "institutional vendor surplus computation under MO DSS MHABD Manual "
        "§ 0815.030.10.15."
    )
    reference = (
        "https://dssmanuals.mo.gov/mo-healthnet-for-the-aged-blind-and-disabled/0815-000-00/0815-030-00/0815-030-10/0815-030-10-15/",
    )
    default_value = 0

    def formula(person, period, parameters):
        return np.zeros(person.count, dtype=np.float32)
