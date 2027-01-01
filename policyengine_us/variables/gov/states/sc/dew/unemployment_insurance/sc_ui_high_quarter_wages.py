from policyengine_us.model_api import *


class sc_ui_high_quarter_wages(Variable):
    documentation = """
    Insured-work wages paid in the highest-earning quarter of the standard base
    period (S.C. Code §§ 41-27-140, 41-27-150(A) and 41-27-310). The model uses
    them for the weekly benefit amount and the base-period wage tests.
    - Several employers: add up the pay from all covered employers in that
      quarter. Only
      unemployment_insurance_insured_wages_since_prior_benefit_year is limited
      to one employer.
    - Wages an earlier claim used: do not use a calendar quarter in the base
      period of an earlier claim that set up a benefit year, whether or not
      that claim paid anything (§ 41-27-150(C)). Enter the highest of the
      quarters that are left. sc_ui_base_period_wages says more.
    - Other pay from before an earlier benefit year began: include it if it
      falls in this quarter, even though it does not count toward the
      § 41-35-50 test of wages since that year began.
    - Federal service: on a claim based on federal civilian or military
      service, include the service assigned to South Carolina. sc_ui says which
      military amount to enter.
    - For a claim that continues past January 1, leave the new year out, and
      enter the day the benefit year began as a negative number. The amount
      then stays as it is. Without that day it grows with incomes, which can
      raise the weekly benefit amount.

    PolicyEngine cannot derive quarterly wages from annual data, so this is a
    direct input. It defaults to zero.
    """

    value_type = float
    entity = Person
    label = "South Carolina UI high quarter wages"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.SC
    reference = (
        "https://www.scstatehouse.gov/code/t41c027.php",
        "https://www.scstatehouse.gov/code/t41c029.php",
        "https://www.scstatehouse.gov/code/t41c035.php",
    )
