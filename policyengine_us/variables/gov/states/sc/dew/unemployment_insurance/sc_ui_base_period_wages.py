from policyengine_us.model_api import *


class sc_ui_base_period_wages(Variable):
    documentation = """
    Insured-work wages paid during the first four of the last five completed
    calendar quarters preceding the benefit year (S.C. Code § 41-27-150(A)).
    The model uses them for the base-period wage tests (§ 41-27-310) and the
    maximum benefit amount (§ 41-35-50).
    - Several employers: add up the pay from all covered employers. Only
      unemployment_insurance_insured_wages_since_prior_benefit_year is limited
      to one employer.
    - Wages an earlier claim used: leave out pay from any calendar quarter in
      the base period of an earlier claim that set up a benefit year, whether
      or not that claim paid anything. Those wages "must not be available for
      use in qualifying for a subsequent benefit year" (§ 41-27-150(C)). This
      comes up mostly when the earlier claim used the alternate base period.
      The section speaks only of "qualifying", so leaving these wages out of
      the weekly and maximum benefit amounts too is the model's choice.
    - Other pay from before an earlier benefit year began: include it if it
      falls in this base period, even though it does not count toward the
      § 41-35-50 test of wages since that year began.
    - Federal service: on a claim based on federal civilian or military
      service, include the service assigned to South Carolina. sc_ui says which
      military amount to enter.
    - For a claim that continues past January 1, leave the new year out, and
      enter the day the benefit year began as a negative number. The amount
      then stays as it is. Without that day it grows with incomes, which can
      change the wage tests and the maximum benefit amount.

    PolicyEngine cannot derive base-period wages from annual data, so this is a
    direct input. It defaults to zero.
    """

    value_type = float
    entity = Person
    label = "South Carolina UI base period wages"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.SC
    reference = (
        "https://www.scstatehouse.gov/code/t41c027.php",
        "https://www.scstatehouse.gov/code/t41c035.php",
        "https://www.scstatehouse.gov/code/t41c029.php",
    )
