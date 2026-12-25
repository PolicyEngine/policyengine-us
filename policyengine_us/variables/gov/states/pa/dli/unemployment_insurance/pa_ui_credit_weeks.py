from policyengine_us.model_api import *


class pa_ui_credit_weeks(Variable):
    """Direct input of the claimant's base-year credit weeks under Pennsylvania Unemployment Compensation Law § 4(g.1) (43 P.S. § 753(g.1)).

    A credit week is a calendar week in the base year with remuneration of at
    least 16 times the Pennsylvania minimum hourly wage (§ 4(g.1)(2)), $116 at
    the $7.25 minimum wage L&I applies; only one credit week counts for any
    one calendar week. Section 404(c) requires at least 18 and counts up to
    26. For example, a claimant paid $116 or more in each of 30 base-year
    weeks enters 30, and the model counts 26.

    PolicyEngine cannot derive this claim-specific figure from annual data. It
    defaults to zero, so Pennsylvania UI is inert in dataset runs unless it is
    supplied.
    """

    value_type = int
    entity = Person
    label = "Pennsylvania UI credit weeks"
    unit = "week"
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.PA
    reference = (
        "https://www.pa.gov/content/dam/copapwp-pagov/en/dli/documents/uc/uc_law.pdf#page=16",
        "https://www.pa.gov/content/dam/copapwp-pagov/en/dli/documents/uc/uc_law.pdf#page=133",
        "https://www.pa.gov/agencies/dli/resources/for-claimants-workers/benefits-information/benefit-guide/eligibility-information.html",
    )
