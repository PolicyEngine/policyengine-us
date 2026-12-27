from policyengine_us.model_api import *


def snap_farm_loss(person, period):
    """Each person's monthly farm loss, before asking whether it qualifies.

    A pupil's farm income is excluded, and an ineligible student's income doesn't
    count at all (7 CFR 273.11(d)), so their losses don't either.
    """
    loss = max_(-person("snap_farm_operations_income", period), 0)
    excluded_child = person("snap_excluded_child_earner", period)
    ineligible_student = person("is_snap_ineligible_student", period)
    return loss * ~excluded_child * ~ineligible_student


def qualifying_farm_loss(person, period):
    """Each person's monthly farm loss that offsets SNAP self-employment income.

    7 CFR 273.11(a)(2)(ii) lets a farmer with annual gross proceeds of at least
    $1,000 offset a loss.
    """
    status = person("snap_farm_loss_status", period)
    return snap_farm_loss(person, period) * (status == status.possible_values.QUALIFIES)


class snap_counted_farm_profit(Variable):
    value_type = float
    entity = Person
    definition_period = MONTH
    label = "SNAP farm profit counted in the household"
    documentation = (
        "This person's SNAP farm profit (snap_farm_operations_income above zero), or "
        "zero while a member of the household has a farm loss and snap_farm_loss_status doesn't "
        "say whether it qualifies. Without that answer, counting the profit could "
        "leave out a loss that SNAP allows."
    )
    reference = (
        "https://uscode.house.gov/us/usc/t7/s2014/#d-9",
        "https://www.ecfr.gov/current/title-7/section-273.11#p-273.11(a)(2)(i)",
        "https://www.ecfr.gov/current/title-7/section-273.11#p-273.11(a)(2)(ii)",
    )
    unit = USD

    def formula(person, period, parameters):
        status = person("snap_farm_loss_status", period)
        open_loss = (snap_farm_loss(person, period) > 0) & (
            status == status.possible_values.NOT_ENTERED
        )
        household_has_open_loss = person.spm_unit.any(open_loss)
        profit = max_(person("snap_farm_operations_income", period), 0)
        return profit * ~household_has_open_loss
