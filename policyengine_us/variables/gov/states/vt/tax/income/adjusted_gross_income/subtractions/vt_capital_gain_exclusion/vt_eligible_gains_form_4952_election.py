from policyengine_us.model_api import *


class vt_eligible_gains_form_4952_election(Variable):
    value_type = float
    entity = TaxUnit
    label = "Vermont Schedule IN-153 line 16 election on eligible gains"
    documentation = (
        "Enter IN-153 line 16, including zero, if Form 4952 reports interest "
        "on listed stock or other ineligible assets. Leave blank when all "
        "interest belongs to eligible assets. A blank or negative value uses "
        "line 7."
    )
    unit = USD
    definition_period = YEAR
    default_value = -1
    defined_for = StateCode.VT
    reference = (
        "https://tax.vermont.gov/sites/tax/files/documents/IN-153-2024.pdf#page=2"
    )
