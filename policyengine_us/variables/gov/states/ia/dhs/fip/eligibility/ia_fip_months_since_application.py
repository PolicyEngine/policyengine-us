from policyengine_us.model_api import *


class ia_fip_months_since_application(Variable):
    value_type = int
    entity = SPMUnit
    label = "Months since the Iowa FIP application"
    documentation = (
        "The number of months between the month of the unit's Iowa FIP application "
        "and the month being tested. Leave it at 0 when the unit applies in the "
        "month being tested. Enter 1 when the unit applied in the month before, for "
        "example a November 26 application tested for December. The resource test "
        "uses it to find the month before the month of application."
    )
    definition_period = MONTH
    reference = (
        "https://www.legis.iowa.gov/docs/iac/rule/441.41.26.pdf#page=1",
        "https://hhs.iowa.gov/sites/default/files/4-D.pdf#page=4",
    )

    def formula(spm_unit, period, parameters):
        return spm_unit.filled_array(0)
