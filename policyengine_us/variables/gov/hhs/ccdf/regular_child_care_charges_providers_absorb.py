from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.ccdf.child_care_charges_providers_absorb import (
    listed_amounts,
)

# The part of each program's write-off that covers child care other than
# after-school care.
REGULAR_CARE_WRITE_OFFS = {
    "co_child_care_subsidies": "co_ccap_childcare_charges_above_rate",
    "dc_child_care_subsidies": "dc_ccsp_charges_above_rate",
    "oh_child_care_subsidies": "oh_ccap_charges_above_rate",
}


class regular_child_care_charges_providers_absorb(Variable):
    value_type = float
    entity = SPMUnit
    definition_period = YEAR
    label = "Child care charges providers absorb under subsidy rules, without after-school care"
    documentation = (
        "The part of child_care_charges_providers_absorb that comes off a "
        "bill for child care alone. childcare_expenses leaves after-school "
        "care out, so an after-school charge a provider absorbs can't lower "
        "it."
    )
    unit = USD

    def formula(spm_unit, period, parameters):
        return listed_amounts(spm_unit, period, parameters, REGULAR_CARE_WRITE_OFFS)
