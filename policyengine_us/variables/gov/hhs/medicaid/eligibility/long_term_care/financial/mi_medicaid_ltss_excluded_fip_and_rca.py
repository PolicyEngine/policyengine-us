from policyengine_us.model_api import *


class mi_medicaid_ltss_excluded_fip_and_rca(Variable):
    value_type = float
    entity = Person
    label = "Michigan Medicaid LTSS excluded FIP (TANF) and Refugee Cash Assistance"
    unit = USD
    definition_period = MONTH
    default_value = 0
    documentation = (
        "Monthly Michigan Family Independence Program (FIP / federally funded "
        "TANF cash assistance) and Refugee Cash Assistance (RCA) receipts "
        "included within reported gross unearned income and excluded from "
        "Michigan Medicaid countable unearned income under MDHHS Bridges "
        "Eligibility Manual BEM 503 (BPB 2026-025, p. 17). Kept distinct "
        "from medicaid_ltss_state_local_needs_based_assistance, which covers "
        "wholly state- or locally-funded needs-based assistance (such as "
        "Michigan SDA) under 20 CFR § 416.1124(c)(2). A monthly formula "
        "resets this input to 0 in unspecified months."
    )
    reference = (
        "https://mdhhs-pres-prod.michigan.gov/olmweb/EX/BP/Public/BEM/503.pdf#page=17"
    )

    def formula(person, period, parameters):
        return 0
