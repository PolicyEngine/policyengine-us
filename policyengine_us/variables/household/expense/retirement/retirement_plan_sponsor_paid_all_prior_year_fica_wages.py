from policyengine_us.model_api import *


class retirement_plan_sponsor_paid_all_prior_year_fica_wages(Variable):
    value_type = bool
    entity = Person
    label = "The employer plan sponsor paid all prior-year Social Security wages"
    definition_period = YEAR
    documentation = (
        "Count only wages subject to Social Security tax. Public employees "
        "whose pay is exempt should leave this unset and enter zero for "
        "the plan sponsor’s wages. "
        "Set when all prior-year payroll wages are attributable to the "
        "contributing 401(k) or 403(b) sponsor under the Roth catch-up rule. "
        "If both plans are used, set only when the same wages apply to both. "
        "This allows payroll wages to fill in when no sponsor wages are reported. "
        "Report any wages attributable to a self-employed plan separately."
    )
    reference = (
        "https://www.govinfo.gov/content/pkg/FR-2025-09-16/pdf/2025-17865.pdf#page=26"
    )
