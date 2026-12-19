from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._annual_input import (
    annual_input,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._ssi_student_exclusion import (
    ssi_earned_in_month,
    ssi_student_exclusion,
)


class ssi_blind_or_disabled_working_student_exclusion_monthly(Variable):
    value_type = float
    entity = Person
    label = "SSI working student earned income exclusion in the month"
    unit = USD
    definition_period = MONTH
    reference = "https://secure.ssa.gov/poms.nsf/lnx/0500820510"

    def formula(person, period, parameters):
        supplied = annual_input(
            person, period, "ssi_blind_or_disabled_working_student_exclusion"
        )
        if supplied is not None:
            return supplied / MONTHS_IN_YEAR

        eligible = person(
            "is_ssi_blind_or_disabled_working_student_exclusion_eligible",
            period.this_year,
        )
        return ssi_student_exclusion(
            person,
            period,
            parameters,
            lambda month: where(
                eligible, max_(0, ssi_earned_in_month(person, month)), 0
            ),
        )
