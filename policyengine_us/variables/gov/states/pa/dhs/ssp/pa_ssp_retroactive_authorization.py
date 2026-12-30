from policyengine_us.model_api import *


class pa_ssp_retroactive_authorization(Variable):
    value_type = bool
    entity = Person
    label = "Pennsylvania institutional SSP authorized retroactively after the cutoff"
    definition_period = MONTH
    defined_for = StateCode.PA
    reference = "http://services.dpw.state.pa.us/oimpolicymanuals/ltc/assets/docs/Personal%20Needs%20Allowance%20(PNA)%20Deduction%20Increase%20Affecting%20Long-Term%20Care%20(LTC)%20Budgets%20Effective%20January%201,%202025.docx"
    documentation = (
        "For a month before January 2025, enter true if the person received "
        "retroactive A/J/M 45 authorization after December 23, 2024. Leave "
        "false for ongoing payments or authorizations on or before that date."
    )
