from policyengine_us.model_api import *


class aca_tax_family_size(Variable):
    value_type = int
    entity = TaxUnit
    label = "Premium tax credit tax family size"
    definition_period = YEAR
    reference = (
        "https://uscode.house.gov/us/usc/t26/s36B/#d-1",
        "https://www.law.cornell.edu/cfr/text/26/1.36B-1#d",
        "https://www.irs.gov/pub/irs-prior/i8962--2025.pdf#page=8",
    )
    documentation = (
        "Form 8962 line 1: the number of people in the premium tax credit "
        "tax family. From 2015 it leaves out listed dependents claimed by "
        "another known tax unit, and it includes dependents linked from other "
        "tax units, unless one of the people whom the tax unit claims there "
        "shows a sign of a spouse or the tax unit lists somebody, neither a "
        "filer nor a dependent, whom another one claims. "
        "It excludes a filer who "
        "can be claimed as a dependent on another return, and is "
        "0 when every filer can be (no applicable taxpayer). The shared "
        "tax_unit_size is unchanged."
    )

    adds = ["is_aca_tax_family_member", "aca_dependents_in_other_tax_units"]
    subtracts = ["is_aca_dependent_claimed_elsewhere"]
