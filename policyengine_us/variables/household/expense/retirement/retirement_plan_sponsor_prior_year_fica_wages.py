from policyengine_us.model_api import *


class retirement_plan_sponsor_prior_year_fica_wages(Variable):
    value_type = float
    entity = Person
    label = "Reported prior-year Social Security wages from the retirement plan sponsor"
    unit = USD
    definition_period = YEAR
    default_value = -1
    documentation = (
        "For the employer’s 401(k) and 403(b) plans only. "
        "Enter the sponsor's Social Security wages in the preceding calendar "
        "year, including any wages the plan elects to aggregate under the Roth "
        "catch-up rule. Use zero if the sponsor paid no wages and leave the "
        "default of -1 if the amount is unknown. If plans have different "
        "wages for this rule, enter plan-specific amounts."
    )
    reference = (
        "https://www.govinfo.gov/content/pkg/FR-2025-09-16/pdf/2025-17865.pdf#page=23"
    )
