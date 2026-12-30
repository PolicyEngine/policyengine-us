from policyengine_us.model_api import *


class ma_commonhealth_child_nonqualified_prucol(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    defined_for = StateCode.MA
    label = "MassHealth has verified nonqualified PRUCOL status for this child"
    documentation = (
        "Report a Massachusetts finding of nonqualified residence under color "
        "of law. Undocumented status alone does not establish this finding."
    )
    reference = (
        "https://www.law.cornell.edu/regulations/massachusetts/130-CMR-504-003",
        # PDF pages 11-12
        "https://www.mass.gov/doc/130-cmr-505000-masshealth-coverage-types-5/download#page=11",
    )
