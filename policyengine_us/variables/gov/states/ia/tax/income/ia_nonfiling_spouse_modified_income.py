from policyengine_us.model_api import *


class ia_nonfiling_spouse_modified_income(Variable):
    value_type = float
    entity = TaxUnit
    label = "Iowa modified income of a nonfiling spouse"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.IA
    reference = "https://revenue.iowa.gov/media/4435/download?inline#page=7"
    documentation = (
        "Enter the spouse's net income from all sources, including Iowa's "
        "add-backs, when there is no linked separate return. Enter zero if "
        "the spouse had no income. The default represents unreported income. "
        "The amount counts for the low-income exemption and tax reduction. It "
        "does not make the filer eligible for the alternate tax, which needs "
        "both spouses' separate returns in the model."
    )
    default_value = np.inf
