from policyengine_us.model_api import *


class snap_has_qualifying_phone_expense(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Has phone costs that qualify for a SNAP utility allowance"
    definition_period = YEAR
    reference = (
        "https://oig.wv.gov/media/5446/download?inline=#page=12",
        "https://oig.wv.gov/media/39420/download?inline=#page=7",
    )

    def formula(spm_unit, period, parameters):
        west_virginia = spm_unit.household("state_code", period) == StateCode.WV
        prepaid_only = spm_unit("phone_expense_is_prepaid_only", period)
        return spm_unit("has_phone_expense", period) & ~(west_virginia & prepaid_only)
