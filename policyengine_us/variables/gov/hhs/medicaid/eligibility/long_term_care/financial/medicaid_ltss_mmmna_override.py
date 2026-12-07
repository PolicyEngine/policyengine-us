from policyengine_us.model_api import *


class medicaid_ltss_mmmna_override(Variable):
    value_type = float
    entity = Person
    label = "Medicaid LTSS minimum monthly maintenance needs allowance override"
    unit = USD
    definition_period = MONTH
    default_value = -1
    documentation = (
        "Internal sparse per-person override populated from explicit "
        "medicaid_ltss_mmmna inputs (including simulation axes) so setting an "
        "MMMNA override for one applicant in a multi-person simulation does "
        "not zero out another applicant's modeled MMMNA. Defaults to -1 "
        "(use modeled formula). A monthly formula resets this input to -1 in "
        "unspecified months."
    )
    reference = "https://www.law.cornell.edu/uscode/text/42/1396r-5#d"

    def formula(person, period, parameters):
        return -1
