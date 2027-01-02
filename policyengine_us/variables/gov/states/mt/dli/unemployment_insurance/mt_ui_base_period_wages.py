from policyengine_us.model_api import *


class mt_ui_base_period_wages(Variable):
    documentation = """
    Total wages paid in the claim's applicable base period (MCA
    39-51-201(2)): the standard base period, the first 4 of the last 5
    completed calendar quarters before the benefit year, or, when those wages
    do not qualify under 39-51-2105, the alternate base period of the 4 most
    recently completed calendar quarters. The caller supplies the applicable
    period's wages; the model does not choose between the two. With $31,000
    in the newest completed quarter and nothing in the standard period, the
    alternate period qualifies for $589 a week and a $4,712 maximum. The same
    base period must underlie mt_ui_high_quarter_wages and
    mt_ui_second_high_quarter_wages, and these rules apply to all three.
    - Count wages paid: 39-51-2105 requires that the individual "must have been
      paid" the qualifying wages. ARM 24.40.809(3) lets DLI consider unpaid
      wages in some cases; the model does not (see mt_ui).
    - Leave out wages that an earlier claim used to set up a benefit year, in
      Montana or any other state (ARM 24.40.811(1)(b)). The model reads that to
      hold even if the earlier claim paid nothing. Whether wages used only by a
      claim that was later canceled are left out is not settled; the model's
      choice is to count them.
    - On a claim based on federal civilian or military service, include the
      service assigned to Montana. mt_ui says which military amount to enter.
    - For a claim that continues past January 1, leave the new year out, and
      enter the day the benefit year began as a negative number. The amount
      then stays as it is. Without that day it grows with incomes.

    Used in the qualifying-wage tests (39-51-2105), the 1% weekly benefit
    computation (39-51-2201(1)) and the weeks-of-benefits ratio (39-51-2204).
    PolicyEngine cannot derive quarterly wages from annual data, so this is a
    direct input rather than a computed value; populate via test fixtures or
    reform. Defaults to zero, so it is inert in microsimulation until supplied.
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
        "https://uid.dli.mt.gov/_docs/claims-processing/claimant-handbook.pdf#page=8",
        # ARM 24.40.809 and 24.40.811
        "https://rules.mt.gov/browse/collections/aec52c46-128e-4279-9068-8af5d5432d74/policies/81292f4b-e5e2-4bc0-a360-74855a1b7ee9",
        "https://rules.mt.gov/browse/collections/aec52c46-128e-4279-9068-8af5d5432d74/policies/5d6c2530-31a0-4cb1-9d47-e132cc088188",
        "https://www.law.cornell.edu/uscode/text/5/8502",
        "https://www.law.cornell.edu/uscode/text/5/8521",
    )
