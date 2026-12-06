from policyengine_us.model_api import *


class mo_medicaid_ltss_sheltered_workshop_earnings(Variable):
    value_type = float
    entity = Person
    label = "Missouri Medicaid LTSS certified sheltered-workshop earnings"
    unit = USD
    definition_period = MONTH
    default_value = 0
    documentation = (
        "Monthly gross wages earned in a certified extended-employment "
        "sheltered workshop included in earned income, excluded from "
        "Missouri institutional vendor surplus under Mo. Rev. Stat. "
        "§ 208.152.11 and MO DSS MHABD Manual § 0815.030.05."
    )
    reference = (
        "https://revisor.mo.gov/main/OneSection.aspx?section=208.152",
        "https://dssmanuals.mo.gov/mo-healthnet-for-the-aged-blind-and-disabled/0815-000-00/0815-030-00/0815-030-05/",
    )
