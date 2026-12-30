from policyengine_us.model_api import *


def snap_farm_loss(person, period):
    """Each person's monthly farm loss, before asking whether it qualifies.

    A pupil's farm income is excluded, so their loss is too. An ineligible college
    student's loss doesn't count either (7 CFR 273.11(d)), but who that is can depend
    on earned income (meets_snap_parent_exception). So a student's loss needs
    snap_farm_loss_status, like any other member's.
    """
    loss = max_(-person("snap_farm_operations_income", period), 0)
    excluded_child = person("snap_excluded_child_earner", period)
    return loss * ~excluded_child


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
        income = person("snap_farm_operations_income", period)
        profit = max_(income, 0)
        # Ask about losses only where a household has a profit too. Weekly earnings are
        # calculated for years before the model's college student rules start.
        profit_in_household = person.spm_unit.any(profit > 0)
        if not np.any(profit_in_household & (income < 0)):
            return profit
        status = person("snap_farm_loss_status", period)
        open_loss = (snap_farm_loss(person, period) > 0) & (
            status == status.possible_values.NOT_ENTERED
        )
        return profit * ~person.spm_unit.any(open_loss)
