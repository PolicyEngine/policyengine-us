from policyengine_us.model_api import *


class mt_ui_high_quarter_wages(Variable):
    """Wages paid in the calendar quarter of the claim's applicable base
    period (standard or alternate; see mt_ui_base_period_wages) in which
    wages were highest. MCA 39-51-2105(1) compares base period wages with
    1 1/2 times this amount, 39-51-2201(1) adds it to the second-highest
    quarter for the 1.9% weekly benefit computation, and 39-51-2204 divides
    base period wages by it to find the weeks of benefits. It must be
    positive, no more than base period wages, and at least one-fourth of
    them, or the claimant is treated as monetarily ineligible. PolicyEngine
    cannot derive quarterly wages from annual data, so this is a direct input
    rather than a computed value; populate via test fixtures or reform.
    Defaults to zero, so it is inert in microsimulation until supplied.
    """

    value_type = float
    entity = Person
    label = "Montana UI high quarter wages"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.MT
    reference = (
        "https://mca.legmt.gov/bills/mca/title_0390/chapter_0510/part_0210/section_0050/0390-0510-0210-0050.html",
        "https://mca.legmt.gov/bills/mca/title_0390/chapter_0510/part_0220/section_0010/0390-0510-0220-0010.html",
        "https://mca.legmt.gov/bills/mca/title_0390/chapter_0510/part_0220/section_0040/0390-0510-0220-0040.html",
    )
