from policyengine_us.model_api import *


class hi_ui_base_period_wages(Variable):
    """Total wages for insured work paid during the base period, used in the
    HRS § 383-29(a)(5) test of at least 26 times the weekly benefit amount.
    The base period is the first four of the last five completed calendar
    quarters before the benefit year (HRS § 383-1); wages are defined in HRS
    § 383-10. PolicyEngine cannot derive quarterly wages from annual data, so
    this is a direct input rather than a computed value; populate via test
    fixtures or reform. Defaults to zero, so it is inert in microsimulation
    until supplied.
    """

    value_type = float
    entity = Person
    label = "Hawaii UI base period wages"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.HI
    reference = (
        # HRS § 383-29(a)(5): base period wages test
        "https://data.capitol.hawaii.gov/hrscurrent/Vol07_Ch0346-0398/HRS0383/HRS_0383-0029.htm",
        # HRS § 383-1: base period
        "https://data.capitol.hawaii.gov/hrscurrent/Vol07_Ch0346-0398/HRS0383/HRS_0383-0001.htm",
        # HRS § 383-10: wages
        "https://data.capitol.hawaii.gov/hrscurrent/Vol07_Ch0346-0398/HRS0383/HRS_0383-0010.htm",
    )
