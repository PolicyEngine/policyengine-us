from policyengine_us.model_api import *


class mo_medicaid_ltss_child_support_pna_increase(Variable):
    value_type = float
    entity = Person
    label = "Missouri Medicaid LTSS child support PNA increase"
    unit = USD
    definition_period = MONTH
    default_value = 0
    documentation = (
        "Verified monthly current child support payments and/or income "
        "withheld under a court or child support enforcement agency order "
        "for child support arrearages that increase the Missouri institutional "
        "personal needs allowance ($50 base) under MO DSS MHABD Manual "
        "§ 0815.030.10.05.05. Distinct from mo_medicaid_ltss_family_allowance."
    )
    reference = "https://dssmanuals.mo.gov/mo-healthnet-for-the-aged-blind-and-disabled/0815-000-00/0815-030-00/0815-030-10/0815-030-10-05/0815-030-10-05-05/"

    def formula(person, period, parameters):
        return 0
