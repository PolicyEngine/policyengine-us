from policyengine_us.model_api import *


class mt_ui_second_high_quarter_wages(Variable):
    """Wages paid in the base period quarter with the second-highest wages.
    MCA 39-51-2201(1) sets one weekly benefit computation at 1.9% of the
    wages paid in the 2 calendar quarters in which wages were highest.
    PolicyEngine cannot derive quarterly wages from annual data, so this is a
    direct input rather than a computed value; populate via test fixtures or
    reform. Defaults to zero, so it is inert in microsimulation until
    supplied.
    """

    value_type = float
    entity = Person
    label = "Montana UI second high quarter wages"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.MT
    reference = (
        "https://mca.legmt.gov/bills/mca/title_0390/chapter_0510/part_0220/section_0010/0390-0510-0220-0010.html",
    )
