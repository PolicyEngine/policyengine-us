from policyengine_us.model_api import *


class vt_federally_excluded_section_1202_gain(Variable):
    value_type = float
    entity = TaxUnit
    label = "Vermont gain from qualified small business stock excluded federally"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.VT
    documentation = (
        "Gain of the head or spouse from qualified small business stock "
        "excluded from federal gross income under Section 1202(a). For 2026 "
        "and later, enter this amount here instead of in vt_other_additions."
    )
    reference = "https://legislature.vermont.gov/statutes/section/32/151/05811"
