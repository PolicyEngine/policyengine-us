from policyengine_us.model_api import *


class ar_tefra_approval_month(Variable):
    entity = Person
    value_type = int
    definition_period = YEAR
    defined_for = StateCode.AR
    label = "Initial Arkansas TEFRA approval month this year"
    documentation = (
        "Report the month number when Arkansas first approved the application, "
        "including approvals with retroactive coverage. Zero assumes an ongoing "
        "award. Renewals do not restart the initial billing exemption."
    )
    reference = "https://www.medicaid.gov/medicaid/section-1115-demonstrations/downloads/ark-tefra-ext-appvl-07232025.pdf#page=17"

    def formula(person, period, parameters):
        return 0
