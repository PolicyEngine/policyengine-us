from policyengine_us.model_api import *


class il_ui_high_quarter_wages(Variable):
    """Insured wages paid in the highest-wage quarter of the regular base period.

    This is a direct input that PolicyEngine cannot derive from annual data.
    Like base-period wages, it leaves out wages already used to establish a
    prior claim on which benefits were paid (820 ILCS 405/237(A)).
    """

    value_type = float
    entity = Person
    label = "Illinois UI high quarter wages"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.IL
    reference = (
        "https://ftp.ilga.gov/ILCS/Ch%200820/Act%200405/082004050K237.html",
        "https://ftp.ilga.gov/ILCS/Ch%200820/Act%200405/082004050K401.html",
        "https://ftp.ilga.gov/ILCS/Ch%200820/Act%200405/082004050K500.html",
    )
