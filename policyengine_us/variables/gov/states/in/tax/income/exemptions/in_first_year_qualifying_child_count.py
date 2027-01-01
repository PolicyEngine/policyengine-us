from policyengine_us.model_api import *


class in_first_year_qualifying_child_count(Variable):
    value_type = int
    entity = TaxUnit
    label = "Indiana first-year qualifying dependent child count"
    unit = "child"
    documentation = (
        "Number of qualifying children in the first taxable year in which the "
        "Indiana additional exemption is allowed for them."
    )
    definition_period = YEAR
    reference = "https://iga.in.gov/laws/2024/ic/titles/6#6-3-1-3.5"  # (a)(5)(A)
    defined_for = StateCode.IN

    adds = ["in_is_first_year_qualifying_child"]
