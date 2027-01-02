from policyengine_us.model_api import *


class cohabitating_spouses(Variable):
    value_type = bool
    entity = TaxUnit
    definition_period = YEAR
    label = "Cohabitating spouses"
    documentation = (
        "Whether spouses in joint or separate tax units are cohabitating. For a "
        "couple listed together in a marital unit, Pennsylvania's Property "
        "Tax/Rent Rebate reads marital_unit_lived_apart instead of this entry. If "
        "no marital units are listed, false in every year doesn't separate two "
        "separate filers in one home for that rebate, because false is also the "
        "default. If they are not married to each other, list one marital unit "
        "per person. For spouses who lived apart all year, list one unit for both "
        "with marital_unit_lived_apart true."
    )
