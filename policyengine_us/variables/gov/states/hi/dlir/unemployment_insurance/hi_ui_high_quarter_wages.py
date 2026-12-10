from policyengine_us.model_api import *


class hi_ui_high_quarter_wages(Variable):
    """Wages for insured work paid in the calendar quarter of the base period
    in which such wages were highest, per HRS § 383-22(b). The base period is
    the first four of the last five completed calendar quarters before the
    benefit year (HRS § 383-1). PolicyEngine cannot derive quarterly wages
    from annual data, so this is a direct input rather than a computed value;
    populate via test fixtures or reform. Defaults to zero, so it is inert in
    microsimulation until supplied.
    """

    value_type = float
    entity = Person
    label = "Hawaii UI high quarter wages"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.HI
    reference = (
        # HRS § 383-22(b): weekly benefit amount from high-quarter wages
        "https://data.capitol.hawaii.gov/hrscurrent/Vol07_Ch0346-0398/HRS0383/HRS_0383-0022.htm",
        # HRS § 383-1: base period
        "https://data.capitol.hawaii.gov/hrscurrent/Vol07_Ch0346-0398/HRS0383/HRS_0383-0001.htm",
    )
