from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._annual_input import (
    annual_input,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._ssi_student_exclusion import (
    ssi_student_earnings,
    ssi_student_exclusion,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_spouse_index,
)


class ssi_earned_income_deemed_from_ineligible_spouse_monthly(Variable):
    value_type = float
    entity = Person
    label = "SSI earned income (deemed from ineligible spouse)"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://www.law.cornell.edu/cfr/text/20/416.1163",
        "https://secure.ssa.gov/poms.nsf/lnx/0500820510",
    )

    def formula(person, period, parameters):
        supplied = annual_input(
            person, period, "ssi_earned_income_deemed_from_ineligible_spouse"
        )
        if supplied is not None:
            return supplied / MONTHS_IN_YEAR

        # First, determine unearned income from the ineligible spouse.
        # This is (a) in the law.
        spouse = _ssi_spouse_index(person, period)
        safe_spouse = np.maximum(spouse, 0)
        has_ineligible_spouse = (spouse >= 0) & person(
            "is_ssi_ineligible_spouse", period
        )[safe_spouse]
        unearned_income = person("ssi_unearned_income", period)
        ineligible_spousal_unearned_income = where(
            has_ineligible_spouse, unearned_income[safe_spouse], 0
        )
        earned_income = person("ssi_earned_income", period)
        ineligible_spousal_earned_income = where(
            has_ineligible_spouse, earned_income[safe_spouse], 0
        )

        # SI 00820.510 E.1 gives a student spouse a separate exclusion
        # even if the claimant is also a working student.
        student = ssi_student_earnings(person, period, parameters, earned_income)
        ineligible_spousal_earned_income -= ssi_student_exclusion(
            person,
            period,
            parameters,
            where(has_ineligible_spouse, student[safe_spouse], 0),
            deemor=True,
        )

        # Next, (b) determine and subtract allocations for ineligible children.
        child_allocations = person("ssi_spousal_deeming_child_allocations", period)
        # Child allocations are deducted from unearned income first - ensure we only deduct
        # the remaining allocations from earned income.
        remaining_child_allocations = max_(
            0, child_allocations - ineligible_spousal_unearned_income
        )
        return max_(0, ineligible_spousal_earned_income - remaining_child_allocations)
