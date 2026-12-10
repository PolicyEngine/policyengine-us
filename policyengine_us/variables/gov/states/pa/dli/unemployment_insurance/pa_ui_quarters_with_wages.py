from policyengine_us.model_api import *


class pa_ui_quarters_with_wages(Variable):
    """Direct input for number of standard-base-year quarters with wages; retained as a direct quarterly input, although present-law eligibility uses the outside-high-quarter wage amount rather than a quarter count. PolicyEngine cannot derive this claim-specific
    figure from annual data. It defaults to zero, so Pennsylvania UI is inert
    in dataset runs unless claim inputs are supplied.
    """

    value_type = int
    entity = Person
    label = "Pennsylvania UI quarters with wages"
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.PA
    reference = (
        "https://www.pa.gov/content/dam/copapwp-pagov/en/dli/documents/uc/uc_law.pdf#page=15",
        "https://www.pacodeandbulletin.gov/Display/pabull?file=/secure/pabulletin/data/vol56/56-3/88.html",
    )
