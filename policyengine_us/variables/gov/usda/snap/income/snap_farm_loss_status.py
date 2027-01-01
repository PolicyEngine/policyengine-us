from policyengine_us.model_api import *


class SNAPFarmLossStatus(Enum):
    NOT_ENTERED = "Not entered"
    QUALIFIES = "Qualifies"
    DOES_NOT_QUALIFY = "Does not qualify"


class snap_farm_loss_status(Variable):
    value_type = Enum
    possible_values = SNAPFarmLossStatus
    default_value = SNAPFarmLossStatus.NOT_ENTERED
    entity = Person
    label = "Whether SNAP lets this person's farm loss offset other income"
    definition_period = YEAR
    documentation = (
        "A farm loss qualifies when the farmer receives or expects at least $1,000 "
        "of annual gross proceeds from the farm. Survey data do not record this. Until "
        "it is entered for each member with a farm loss, except a pupil whose earnings "
        "are excluded, SNAP counts none of the household's farm profit, as income or "
        "for the 30-hour work exemption. A qualifying loss comes off the household's "
        "farm profit, down to zero. A loss that doesn't qualify takes nothing off. The "
        "entry counts only for the year it is entered for. The amount of the loss comes "
        "from snap_farm_operations_income. This has no effect on a person without a "
        "farm loss, or in a household without farm profit."
    )
    reference = (
        "https://uscode.house.gov/us/usc/t7/s2014/#d-9",
        "https://www.ecfr.gov/current/title-7/section-273.11#p-273.11(a)(2)(ii)",
    )

    def formula(person, period, parameters):
        # A formula stops one year's entry from carrying into later years.
        return person.filled_array(SNAPFarmLossStatus.NOT_ENTERED)
