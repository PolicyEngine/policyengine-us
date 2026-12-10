from policyengine_us.model_api import *


class pa_ui_credit_weeks(Variable):
    """Direct input for number of base-year calendar weeks with wages of at least 16 times the Pennsylvania minimum hourly wage under 43 P.S. § 753(g.1); only one credit week may be counted per calendar week. PolicyEngine cannot derive this claim-specific
    figure from annual data. It defaults to zero, so Pennsylvania UI is inert
    in dataset runs unless claim inputs are supplied.
    """

    value_type = int
    entity = Person
    label = "Pennsylvania UI credit weeks"
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.PA
    reference = (
        "https://www.pa.gov/content/dam/copapwp-pagov/en/dli/documents/uc/uc_law.pdf#page=15",
        "https://www.pacodeandbulletin.gov/Display/pabull?file=/secure/pabulletin/data/vol56/56-3/88.html",
    )
