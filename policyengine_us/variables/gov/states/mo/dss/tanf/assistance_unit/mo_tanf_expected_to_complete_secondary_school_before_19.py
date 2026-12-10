from policyengine_us.model_api import *


class mo_tanf_expected_to_complete_secondary_school_before_19(Variable):
    value_type = bool
    entity = Person
    label = "Expected to complete secondary school before age 19 for Missouri TANF"
    documentation = (
        "Whether the child is reasonably expected to finish secondary "
        "school or equivalent vocational or technical training before "
        "their 19th birthday."
    )
    definition_period = YEAR
    reference = "https://revisor.mo.gov/main/OneSection.aspx?section=208.040"
    defined_for = StateCode.MO
