from policyengine_us.model_api import *


class mn_medicaid_ltss_rsdi_cola_disregard(Variable):
    value_type = float
    entity = Person
    label = "Minnesota Medicaid LTSS community MA-ABD RSDI COLA disregard"
    unit = USD
    definition_period = MONTH
    default_value = 0
    documentation = (
        "Monthly RSDI (Social Security) annual Cost-of-Living Adjustment "
        "(COLA) increase disregarded from January 1 through June 30 in "
        "Minnesota's community MA-ABD income calculation (used in non-"
        "community-spouse admission and discharge months per MN DHS EPM "
        "§§ 2.3.3.3.2.2 and 2.4.2.5) for applicants who received RSDI in the "
        "previous calendar year. Never applied July 1 through December 31 or "
        "in the ongoing LTC income calculation."
    )
    reference = (
        "https://hcopub.dhs.state.mn.us/epm/2_3_3_3_2_2.htm#rsdi_cola",
        "https://hcopub.dhs.state.mn.us/epm/2_4_2_5.htm",
    )

    def formula(person, period, parameters):
        return 0
