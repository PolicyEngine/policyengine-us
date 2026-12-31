from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._ssi_student_exclusion import (
    ssi_earned_in_month,
    ssi_student_earnings,
)


class ssi_student_earned_income(Variable):
    value_type = float
    entity = Person
    label = "SSI earned income of a student young enough for the student exclusion"
    unit = USD
    definition_period = MONTH
    documentation = (
        "Zero for anyone else. The student exclusion's yearly limit reads "
        "every earlier month, so each month is calculated once here."
    )
    reference = "https://secure.ssa.gov/poms.nsf/lnx/0500820510"

    def formula(person, period, parameters):
        earned = ssi_earned_in_month(person, period)
        return ssi_student_earnings(person, period, parameters, earned)
