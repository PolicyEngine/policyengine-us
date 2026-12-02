from policyengine_us.model_api import *


class ny_tanf_has_recent_assistance(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Received New York public assistance this month or in the lookback months"
    definition_period = MONTH
    defined_for = StateCode.NY
    reference = (
        "https://dos.ny.gov/system/files/documents/2023/02/020123.pdf#page=22",
        "https://dos.ny.gov/system/files/documents/2023/05/051023.pdf#page=28",
        "https://www.nyc.gov/assets/hra/downloads/pdf/about/procedures/PD%2015-15-ELI.pdf#page=4",
    )
    documentation = (
        "Whether the family receives Family Assistance or Safety Net "
        "Assistance this month or received either in any of the preceding "
        "months New York looks back to. An input to receives_tanf or "
        "ny_safety_net_assistance_received carries forward until a later "
        "input, and without one there is no receipt."
    )

    def formula_2015_06_01(spm_unit, period, parameters):
        p = parameters(period).gov.states.ny.otda.tanf.income.earned_income_deduction
        received = False
        for months_ago in range(int(p.prior_receipt_months) + 1):
            month = period.offset(-months_ago, MONTH)
            received = (
                received
                | spm_unit("is_tanf_enrolled", month)
                | spm_unit("ny_safety_net_assistance_received", month)
            )
        return received
