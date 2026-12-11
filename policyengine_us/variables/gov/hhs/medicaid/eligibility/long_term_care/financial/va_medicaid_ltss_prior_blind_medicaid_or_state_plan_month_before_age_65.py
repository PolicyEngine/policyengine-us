from policyengine_us.model_api import *


class va_medicaid_ltss_prior_blind_medicaid_or_state_plan_month_before_age_65(Variable):
    value_type = bool
    entity = Person
    label = "Virginia Medicaid LTSS applicant received blind Medicaid or former Aid to the Blind for the month before age 65"
    definition_period = MONTH
    default_value = False
    documentation = (
        "Month-scoped indicator under Virginia DMAS M08 S0820.535 that a "
        "blind Medicaid LTSS applicant age 65 or older received Medicaid due "
        "to blindness (or received payments under a former State plan for "
        "aid to the blind) for the month before attaining age 65, qualifying "
        "for continued Blind Work Expenses (BWE) after age 65. SSI-only "
        "payment history without Medicaid due to blindness or former State "
        "plan aid to the blind does not satisfy DMAS S0820.535. A monthly "
        "formula resets this input to False in unspecified months."
    )
    reference = "https://www.dmas.virginia.gov/media/bzbpogf5/m08-1-1-26.pdf#page=96"

    def formula(person, period, parameters):
        return False
