from policyengine_us.model_api import *


class mo_tanf_new_spouse_disregard_applies(Variable):
    value_type = bool
    entity = Person
    label = "Missouri TANF new-spouse disregard applies to this person"
    documentation = (
        "Set true for the new spouse in each benefit month that qualifies for "
        "the once-in-a-lifetime income and asset disregard. Missouri allows six "
        "months of cash benefit receipt when an active participant marries "
        "on or after August 28, 2015. In a two-parent case, flag both spouses "
        "when both received TA on the marriage date. Supply person-level cash "
        "assets so the budget can exclude the new spouse's share. "
        "Defaults to false."
    )
    definition_period = MONTH
    reference = (
        "https://revisor.mo.gov/main/OneSection.aspx?section=208.026",
        "https://dssmanuals.mo.gov/temporary-assistance-case-management/0210-015-30-22/",
    )
    defined_for = StateCode.MO
