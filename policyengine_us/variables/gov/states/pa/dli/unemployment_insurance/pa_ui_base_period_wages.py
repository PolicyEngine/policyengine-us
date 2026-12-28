from policyengine_us.model_api import *


class pa_ui_base_period_wages(Variable):
    """Direct input of total base-year wages under Pennsylvania Unemployment Compensation Law §§ 401(a) and 404(c) (43 P.S. §§ 801(a), 804(c)).

    Enter all wages paid for employment in the base year, the first four of
    the last five completed calendar quarters before the benefit year
    (§ 4(a)), the highest quarter included. Section 404(c) compares this
    total with the benefit table's qualifying wages, and § 401(a)(2) requires
    37% of it outside the highest quarter. For example, base-year quarters
    that paid $7,500, $4,000, $300 and $200 give $12,000 here and $7,500 in
    pa_ui_high_quarter_wages. Enter standard base-year wages; the alternate
    base year for a work-related injury is not modeled.

    PolicyEngine cannot derive this claim-specific figure from annual data. It
    defaults to zero, so Pennsylvania UI is inert in dataset runs unless it is
    supplied.
    """

    value_type = float
    entity = Person
    label = "Pennsylvania UI base period wages"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.PA
    reference = (
        "https://www.pa.gov/content/dam/copapwp-pagov/en/dli/documents/uc/uc_law.pdf#page=15",
        "https://www.pa.gov/content/dam/copapwp-pagov/en/dli/documents/uc/uc_law.pdf#page=119",
        "https://www.pa.gov/content/dam/copapwp-pagov/en/dli/documents/uc/uc_law.pdf#page=133",
    )
