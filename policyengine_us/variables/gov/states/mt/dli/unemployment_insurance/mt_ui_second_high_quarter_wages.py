from policyengine_us.model_api import *


class mt_ui_second_high_quarter_wages(Variable):
    """Wages paid in the quarter of the claim's applicable base period
    (standard or alternate; see mt_ui_base_period_wages) with the
    second-highest wages. MCA 39-51-2201(1) sets one weekly benefit
    computation at 1.9% of the wages paid in the 2 calendar quarters in which
    wages were highest. It must be no more than the high quarter, and base
    period wages must lie between the two quarters' sum and the high quarter
    plus three times this amount. Otherwise no wage record fits the inputs
    and the weekly benefit amount is zero; when this input is positive, the
    claimant is also monetarily ineligible with no weeks of benefits. At zero,
    its default, eligibility and weeks check only that base period wages lie
    between the high quarter and four times it, but the weekly benefit amount
    stays zero unless base period wages equal the high quarter. Enter zero
    when all base period wages fall in one quarter.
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
