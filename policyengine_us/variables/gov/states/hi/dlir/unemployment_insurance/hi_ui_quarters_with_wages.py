from policyengine_us.model_api import *


class hi_ui_quarters_with_wages(Variable):
    """Number of base-period calendar quarters in which wages for insured
    work were paid, used in the HRS § 383-29(a)(5) two-quarter test.
    PolicyEngine cannot derive quarterly wages from annual data, so this is a
    direct input rather than a computed value; populate via test fixtures or
    reform. Defaults to zero, so it is inert in microsimulation until
    supplied.
    """

    value_type = int
    entity = Person
    label = "Hawaii UI base period quarters with wages"
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.HI
    reference = (
        "https://data.capitol.hawaii.gov/hrscurrent/Vol07_Ch0346-0398/HRS0383/HRS_0383-0029.htm",
    )
