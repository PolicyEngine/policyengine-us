from policyengine_us.model_api import *


class wa_pte_claimant(Variable):
    value_type = bool
    entity = Person
    label = "Claims the Washington senior and disabled persons property tax exemption for the reported residence"
    documentation = (
        "Optional. Enter true for the person who owns and occupies the "
        "residence and claims the exemption, whatever their role on the federal "
        "tax return: a parent whom an adult child claims as a dependent can be "
        "the claimant. The reported tier then tests only that person's age, "
        "disability and veteran status, and wa_pte_owner_occupant describes that "
        "person's ownership and occupancy. If no one in the tax unit is entered, "
        "the claimant is the sole member, the head or a joint spouse. The bill "
        "estimate uses a dependent claimant's income and medical costs in "
        "place of the filers' amounts, but still tests the filers' ages. "
        "If the head co-owns and occupies the home, enter their disposable "
        "income in wa_pte_cotenant_disposable_income. An answer carries forward "
        "until one is entered for anyone in the same simulation."
    )
    definition_period = YEAR
    defined_for = StateCode.WA
    reference = "https://lawfilesext.leg.wa.gov/biennium/2023-24/Htm/Bills/Session%20Laws/House/1355-S.SL.htm"  # Former RCW 84.36.381(2)
