from policyengine_us.model_api import *


class ut_ui_quarters_with_wages(Variable):
    """Direct input of the number of standard base-period calendar quarters, from zero through four, in which wages were paid.

    DWS requires wages in at least two base-period quarters, a test that
    Utah Code § 35A-4-403(1)(f)(i) implies: base-period wages of at least 1.5
    times high-quarter wages need wages outside the high quarter.

    PolicyEngine cannot derive this claim-specific figure from annual data. It
    defaults to zero, so Utah UI remains inert in dataset runs unless supplied.
    """

    value_type = int
    entity = Person
    label = "Utah UI quarters with wages"
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.UT
    reference = (
        "https://le.utah.gov/xcode/Title35A/Chapter4/C35A-4-S403_2014040320140513.html",
        "https://jobs.utah.gov/ui/FAQ.html",
        "https://jobs.utah.gov/ui/jobseeker/claimantguide.pdf#page=8",
    )
