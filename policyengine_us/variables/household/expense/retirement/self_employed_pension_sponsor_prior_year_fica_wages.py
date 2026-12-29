from policyengine_us.model_api import *


class self_employed_pension_sponsor_prior_year_fica_wages(Variable):
    value_type = float
    entity = Person
    label = "Prior-year Social Security wages from the self-employed plan sponsor"
    unit = USD
    definition_period = YEAR
    default_value = -1
    documentation = (
        "Plan-specific wages for the Roth catch-up rule, including any wages "
        "the plan elects to aggregate. Enter zero if the sponsor paid no wages. "
        "A blank entry (-1) means no wages. New partners must report prior-year "
        "Social Security wages paid by the same firm here."
    )
    reference = (
        "https://www.govinfo.gov/content/pkg/FR-2025-09-16/pdf/2025-17865.pdf#page=26"
    )
