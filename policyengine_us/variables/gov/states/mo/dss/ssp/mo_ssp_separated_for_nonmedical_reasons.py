from policyengine_us.model_api import *


class mo_ssp_separated_for_nonmedical_reasons(Variable):
    value_type = bool
    entity = Person
    label = "Missouri SSP claimant lives apart from spouse for reasons other than medical or nursing care"
    definition_period = MONTH
    defined_for = StateCode.MO
    documentation = (
        "Enter true if the claimant and spouse live in separate homes for any "
        "reason other than medical or nursing home care. If omitted, they share "
        "the couple resource limit, as spouses separated for care do."
    )
    reference = (
        "https://revisor.mo.gov/main/OneSection.aspx?section=208.010",
        "https://dssmanuals.mo.gov/december-1973-eligibility-requirements/1035-000-00/1035-005-00/",
    )
