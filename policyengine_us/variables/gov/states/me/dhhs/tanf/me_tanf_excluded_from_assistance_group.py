from policyengine_us.model_api import *


class me_tanf_excluded_from_assistance_group(Variable):
    value_type = bool
    entity = Person
    label = "Excluded from the Maine TANF assistance group"
    documentation = (
        "Use for a relative applying for the child only or a recipient of "
        "Maine's State Supplement to SSI. Excludes the person and their own "
        "income from October 2019. Child support still counts, as does the "
        "income of an excluded adult without SSI married to a participating "
        "adult. The full income of a sanctioned single parent is not counted."
    )
    definition_period = MONTH
