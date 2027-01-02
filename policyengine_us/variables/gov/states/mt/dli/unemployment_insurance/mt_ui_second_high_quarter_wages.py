from policyengine_us.model_api import *


class mt_ui_second_high_quarter_wages(Variable):
    documentation = """
    Wages paid in the quarter of the claim's applicable base period (standard
    or alternate) with the second-highest wages. See mt_ui_base_period_wages
    for the wages to enter: leave out those an earlier claim used, and include
    assigned federal service on a claim based on it. MCA 39-51-2201(1) sets one
    weekly benefit computation at 1.9% of the wages paid in the 2 calendar
    quarters in which wages were highest.

    It must be no more than the high quarter, and base period wages must lie
    between the two quarters' sum and the high quarter plus three times this
    amount. Otherwise no wage record fits the inputs and the weekly benefit
    amount is zero; when this input is positive, the claimant is also
    monetarily ineligible with no weeks of benefits. At zero, its default,
    eligibility and weeks check only that base period wages lie between the
    high quarter and four times it, but the weekly benefit amount stays zero
    unless base period wages equal the high quarter. A claimant paid in an
    earlier benefit year is then ineligible too, because the 39-51-2107 test
    needs a weekly benefit amount. Enter zero when all base period wages fall
    in one quarter.

    For a claim that continues past January 1, leave the new year out, and
    enter the day the benefit year began as a negative number. The amount then
    stays as it is. Without that day it grows with incomes. PolicyEngine cannot
    derive quarterly wages from annual data, so this is a direct input rather
    than a computed value; populate via test fixtures or reform. Defaults to
    zero, so it is inert in microsimulation until supplied.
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
        "https://mca.legmt.gov/bills/mca/title_0390/chapter_0510/part_0210/section_0070/0390-0510-0210-0070.html",
        # ARM 24.40.811
        "https://rules.mt.gov/browse/collections/aec52c46-128e-4279-9068-8af5d5432d74/policies/5d6c2530-31a0-4cb1-9d47-e132cc088188",
        "https://www.law.cornell.edu/uscode/text/5/8502",
        "https://www.law.cornell.edu/uscode/text/5/8521",
    )
