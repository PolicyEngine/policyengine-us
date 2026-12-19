from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._annual_input import (
    annual_input,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._working_student_exclusion import (
    working_student_exclusion_by_month,
)


class ssi_blind_or_disabled_working_student_exclusion_monthly(Variable):
    value_type = float
    entity = Person
    label = "SSI blind or disabled working student earned income exclusion (monthly)"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://www.ecfr.gov/current/title-20/section-416.1112#p-416.1112(c)(3)",
        "https://secure.ssa.gov/apps10/poms.nsf/lnx/0500820510",
    )
    documentation = "The exclusion for the month: the smaller of the month's earnings, the monthly amount, and what remains of the yearly amount after the earlier months of the calendar year (POMS SI 00820.510 B.5). Earnings are spread evenly over the year, so a student who earns more than the yearly amount uses it up in the first months of the year."

    def formula(person, period, parameters):
        supplied = annual_input(
            person, period, "ssi_blind_or_disabled_working_student_exclusion"
        )
        if supplied is not None:
            return supplied / MONTHS_IN_YEAR
        return working_student_exclusion_by_month(person, period, parameters)
