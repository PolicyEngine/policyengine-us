from policyengine_us.model_api import *


class person_receives_aca(Variable):
    value_type = bool
    entity = Person
    label = "Person receives ACA"
    documentation = (
        "Whether a person is eligible for ACA premium tax credits and is in a "
        "tax unit that takes up Marketplace coverage (either subsidized or, "
        "when takes_up_unsubsidized_aca_marketplace is True, unsubsidized)."
    )
    definition_period = YEAR
    defined_for = "is_aca_ptc_eligible"

    def formula(person, period, parameters):
        takes_up_sub = person.tax_unit("takes_up_aca_if_eligible", period)
        takes_up_unsub = person.tax_unit(
            "takes_up_unsubsidized_aca_marketplace", period
        )
        if (takes_up_unsub | ~takes_up_sub).all():
            return takes_up_sub
        return takes_up_sub & (
            takes_up_unsub | person.tax_unit("enrolls_in_aca_marketplace", period)
        )
