from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._annual_input import (
    annual_input,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._ssi_student_exclusion import (
    ssi_student_exclusion,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income.deemed.from_ineligible_spouse._spouse_income_after_support import (
    ineligible_spouse_income_after_support,
)


class ssi_earned_income_deemed_from_ineligible_spouse_monthly(Variable):
    value_type = float
    entity = Person
    label = "SSI earned income (deemed from ineligible spouse)"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://www.law.cornell.edu/cfr/text/20/416.1163",
        "https://www.law.cornell.edu/cfr/text/20/416.1161#a_10",
        "https://secure.ssa.gov/poms.nsf/lnx/0500820510",
    )

    def formula(person, period, parameters):
        supplied = annual_input(
            person, period, "ssi_earned_income_deemed_from_ineligible_spouse"
        )
        if supplied is not None:
            return supplied / MONTHS_IN_YEAR

        # First, (a) determine the ineligible spouse's income, less the
        # support the spouse pays (416.1161(a)(10)).
        (
            ineligible_spousal_unearned_income,
            ineligible_spousal_earned_income,
        ) = ineligible_spouse_income_after_support(person, period)

        # SI 00820.510 E.1 gives a student spouse a separate exclusion
        # even if the claimant is also a working student.
        student_exclusion = ssi_student_exclusion(
            person,
            period,
            parameters,
            lambda month: person("ssi_ineligible_spouse_student_earned_income", month),
            deemor=True,
        )
        ineligible_spousal_earned_income = max_(
            0, ineligible_spousal_earned_income - student_exclusion
        )

        # Next, (b) determine and subtract allocations for ineligible children.
        child_allocations = person("ssi_spousal_deeming_child_allocations", period)
        # Child allocations are deducted from unearned income first - ensure we only deduct
        # the remaining allocations from earned income.
        remaining_child_allocations = max_(
            0, child_allocations - ineligible_spousal_unearned_income
        )
        return max_(0, ineligible_spousal_earned_income - remaining_child_allocations)
