from policyengine_us.model_api import *


def qualifying_farm_loss(person, period):
    """Each person's monthly farm loss that offsets SNAP self-employment income.

    7 CFR 273.11(a)(2)(ii) lets a farmer with annual gross proceeds of at least
    $1,000 offset a loss. A pupil's farm income is excluded, so their loss is too.
    """
    loss = max_(-person("snap_farm_operations_income", period), 0)
    status = person("snap_farm_loss_status", period)
    excluded_child = person("snap_excluded_child_earner", period)
    return loss * (status == status.possible_values.QUALIFIES) * ~excluded_child


class snap_counted_farm_profit(Variable):
    value_type = float
    entity = Person
    definition_period = MONTH
    label = "SNAP farm profit"
    documentation = (
        "This person's own SNAP farm profit: snap_farm_operations_income where it is "
        "above zero. snap_earned_income takes the household's qualifying farm losses "
        "off its farm profit."
    )
    reference = (
        "https://uscode.house.gov/us/usc/t7/s2014/#d-9",
        "https://www.ecfr.gov/current/title-7/section-273.11#p-273.11(a)(2)(i)",
    )
    unit = USD

    def formula(person, period, parameters):
        return max_(person("snap_farm_operations_income", period), 0)
