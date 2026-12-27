from policyengine_us.model_api import *


class snap_farm_loss_qualifies(Variable):
    value_type = bool
    entity = Person
    label = "Farm loss can offset other income for SNAP"
    definition_period = YEAR
    default_value = True
    documentation = (
        "Whether SNAP lets this person's farm loss offset other income. It does "
        "when the farmer receives or expects at least $1,000 of annual gross "
        "proceeds from the farm. Survey data do not record this, so it defaults to "
        "true. Set it to false when the farm's gross proceeds are lower, or when "
        "SNAP's own figures show no loss although Schedule F does. It has no effect "
        "on a person without a farm loss."
    )
    reference = (
        "https://uscode.house.gov/us/usc/t7/s2014/#d-9",
        "https://www.ecfr.gov/current/title-7/section-273.11#p-273.11(a)(2)(ii)",
    )
