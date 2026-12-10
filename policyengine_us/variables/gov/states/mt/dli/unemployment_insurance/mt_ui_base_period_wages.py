from policyengine_us.model_api import *


class mt_ui_base_period_wages(Variable):
    """Total wages paid in the base period, the first 4 of the last 5
    completed calendar quarters before the benefit year (MCA 39-51-201(2)(a)).
    Used in the qualifying-wage tests (39-51-2105), the 1% weekly benefit
    computation (39-51-2201(1)) and the weeks-of-benefits ratio (39-51-2204).
    PolicyEngine cannot derive quarterly wages from annual data, so this is a
    direct input rather than a computed value; populate via test fixtures or
    reform. Defaults to zero, so it is inert in microsimulation until
    supplied.
    """

    value_type = float
    entity = Person
    label = "Montana UI base period wages"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.MT
    reference = (
        "https://mca.legmt.gov/bills/mca/title_0390/chapter_0510/part_0020/section_0010/0390-0510-0020-0010.html",
        "https://mca.legmt.gov/bills/mca/title_0390/chapter_0510/part_0210/section_0050/0390-0510-0210-0050.html",
        "https://mca.legmt.gov/bills/mca/title_0390/chapter_0510/part_0220/section_0010/0390-0510-0220-0010.html",
        "https://mca.legmt.gov/bills/mca/title_0390/chapter_0510/part_0220/section_0040/0390-0510-0220-0040.html",
    )
