from policyengine_us.model_api import *


def counted_farm_loss(person, period):
    """Each person's monthly farm loss that can offset SNAP self-employment income.

    7 CFR 273.11(a)(2)(ii) lets a farmer with annual gross proceeds of at least
    $1,000 offset a loss. snap_farm_loss_qualifies says whether this one does, and
    is true unless entered. A pupil's farm income is excluded, so their loss is
    too. A person with SNAP farm profit has no loss, whatever Schedule F says.
    """
    loss = max_(-person("farm_operations_income", period), 0)
    has_profit = person("snap_farm_operations_income", period) > 0
    excluded_child = person("snap_excluded_child_earner", period)
    qualifies = person("snap_farm_loss_qualifies", period)
    return loss * qualifies * ~has_profit * ~excluded_child


class snap_farm_operations_income(Variable):
    value_type = float
    entity = Person
    definition_period = MONTH
    label = "SNAP farm operations income"
    documentation = (
        "Monthly profit from active farming that SNAP counts for this person. "
        "It is assumed to equal Schedule F profit (farm_operations_income) "
        "divided by 12. Where SNAP's own profit differs, enter that profit here: "
        "SNAP allows principal payments on farm property and equipment, which "
        "Schedule F doesn't deduct, and disallows depreciation, which it does. "
        "The figure counts as farm earnings for the 30-hour work exemption too. "
        "A farm loss is zero here, and snap_earned_income takes the Schedule F "
        "loss off the household's farm profit. Where that loss doesn't count for "
        "SNAP, set snap_farm_loss_qualifies to false. There is no entry for a "
        "SNAP loss of another size."
    )
    reference = (
        "https://uscode.house.gov/us/usc/t7/s2014/#d-9",
        "https://www.ecfr.gov/current/title-7/section-273.9#p-273.9(b)(1)(ii)",
        "https://www.ecfr.gov/current/title-7/section-273.11#p-273.11(a)(2)(i)",
        "https://www.ecfr.gov/current/title-7/section-273.11#p-273.11(a)(2)(ii)",
        "https://www.ecfr.gov/current/title-7/section-273.11#p-273.11(b)(1)",
        "https://www.ecfr.gov/current/title-7/section-273.11#p-273.11(b)(2)(iii)",
    )
    unit = USD

    def formula(person, period, parameters):
        # A loss is taken off the household's farm profit in snap_earned_income.
        # Its offset against other income isn't modeled yet (#9673).
        # Schedule F profit is already net of costs, so skip the state's
        # flat expense deduction. It can differ from SNAP net income both ways:
        # Schedule F deducts depreciation, disallowed by 273.11(b)(2)(iii),
        # but not principal payments on farm property and equipment, allowed
        # by 273.11(b)(1).
        return max_(person("farm_operations_income", period), 0)
