from policyengine_us.model_api import *


class wy_ui_base_period_wages(Variable):
    """Direct input of the total wages payable for insured work in the base period.

    PolicyEngine cannot derive this claim-level figure from annual data, so it
    defaults to zero and must be supplied by the household calculator.

    For a claim that continues past January 1, leave the new year out, and
    enter the day the benefit year began as a negative number. The amount then
    stays as it is. Without that day it grows with incomes.
    """

    value_type = float
    entity = Person
    label = "Wyoming UI base period wages"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.WY
    reference = ("https://wyoleg.gov/statutes/compress/title27.pdf#page=40",)
