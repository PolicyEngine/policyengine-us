from policyengine_us.model_api import *


class al_ui_base_period_wages(Variable):
    """Direct input: total wages for insured work paid in the base period,
    the first four of the last five completed calendar quarters before the
    benefit year (Ala. Code § 25-4-1). The total includes the high and
    second-high quarters: with quarters of $5,200, $5,200, $3,000 and $2,200,
    enter $15,600 here, $5,200 as high-quarter wages and $5,200 as
    second-high-quarter wages.

    PolicyEngine cannot derive this claim-specific figure from annual data.
    The default of zero fails monetary eligibility.
    """

    value_type = float
    entity = Person
    label = "Alabama UI base period wages"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.AL
    reference = (
        "https://alaleg.gov/code-of-alabama?section=25-4-1",
        "https://alaleg.gov/code-of-alabama?section=25-4-77",
    )
