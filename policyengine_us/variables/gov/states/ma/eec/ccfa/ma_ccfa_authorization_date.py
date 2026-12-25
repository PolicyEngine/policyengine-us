from policyengine_us.model_api import *


class ma_ccfa_authorization_date(Variable):
    value_type = date
    entity = SPMUnit
    label = "Massachusetts CCFA authorization or reauthorization date"
    definition_period = MONTH
    default_value = date.min
    documentation = (
        "Date of the authorization or reauthorization used to assess lottery "
        "income for the month. Supply the same date in later months covered "
        "by that assessment. Use the provisional authorization date when "
        "carrying its lottery assessment into the full authorization."
    )
    reference = (
        "https://www.mass.gov/doc/eec-2021-procedures-manual-9-2021/download#page=42"
    )

    def formula(spm_unit, period, parameters):
        return date.min
