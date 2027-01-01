from policyengine_us.model_api import *


class wa_pte_claimant(Variable):
    value_type = bool
    entity = Person
    label = "Claims the Washington senior and disabled persons property tax exemption for the reported residence"
    documentation = (
        "Optional. Enter true for the person who owns and occupies the "
        "residence and claims the exemption, whatever their role on the federal "
        "tax return: a parent whom an adult child claims as a dependent can be "
        "the claimant. The estimate and reported tier test that person's age, "
        "disability and veteran status, and wa_pte_owner_occupant describes that "
        "person's ownership and occupancy. If no one in the tax unit is entered, "
        "the estimate tests the head or a joint spouse. It does the same for an "
        "owner who is neither head, spouse nor dependent in the tax unit, so give "
        "that owner a tax unit of their own. For a dependent owner, "
        "identify a filing spouse or registered domestic partner with "
        "wa_pte_is_spouse_or_domestic_partner. Enter other occupying co-owners' "
        "disposable income in wa_pte_cotenant_disposable_income. An answer carries forward "
        "until one is entered for anyone in the same simulation."
    )
    definition_period = YEAR
    defined_for = StateCode.WA
    reference = "https://lawfilesext.leg.wa.gov/biennium/2023-24/Htm/Bills/Session%20Laws/House/1355-S.SL.htm"  # Former RCW 84.36.381(2)
