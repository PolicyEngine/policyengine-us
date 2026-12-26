from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._annual_input import (
    annual_input,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._monthly_input import (
    monthly_input,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._ssi_student_exclusion import (
    ssi_earned_in_month,
    ssi_student_exclusion,
)


class ssi_ineligible_child_allocation_monthly(Variable):
    value_type = float
    entity = Person
    label = "SSI ineligible child allocation"
    unit = USD
    documentation = (
        "The allocation SSI deducts for this child from an ineligible "
        "spouse's or parent's income before deeming it. Which claimants it "
        "applies to is decided where the allocations are summed."
    )
    definition_period = MONTH
    reference = (
        "https://www.law.cornell.edu/cfr/text/20/416.1142#a_1",
        "https://www.ecfr.gov/current/title-20/section-416.1163#p-416.1163(b)",
        "https://www.ecfr.gov/current/title-20/section-416.1161#p-416.1161(c)",
        "https://www.ecfr.gov/current/title-20/section-416.1165#p-416.1165(b)",
        "https://secure.ssa.gov/poms.nsf/lnx/0501320185",
    )

    def formula(person, period, parameters):
        return ssi_child_allocation(person, period, parameters)


def ssi_child_allocation(
    person,
    period,
    parameters,
    ineligible_child=None,
    *,
    base_amount=None,
    receives_public_assistance=None,
):
    """Apply the SSI allocation calculation to a program's sibling class."""
    # A state recomputing the allocation still honors a supplied month.
    if ineligible_child is not None or base_amount is not None:
        month = monthly_input(person, period, "ssi_ineligible_child_allocation_monthly")
        if month is not None:
            return month
    supplied = annual_input(person, period, "ssi_ineligible_child_allocation")
    if supplied is not None:
        return supplied / MONTHS_IN_YEAR

    if ineligible_child is None:
        ineligible_child = person("is_ssi_ineligible_child", period)
    # 416.1163(b) excludes children receiving public income maintenance.
    if receives_public_assistance is None:
        # TANF is public income maintenance under 416.1142(a)(1).
        in_oklahoma = person.household("state_code", period.this_year) == StateCode.OK
        receives_public_assistance = person(
            "ssi_receives_public_income_maintenance", period
        ) | (in_oklahoma & person("ok_ssp_included_in_tanf_benefit", period.this_year))
    allocated = ineligible_child & ~receives_public_assistance
    if base_amount is None:
        rates = parameters(period).gov.ssa.ssi.amount
        base_amount = rates.couple - rates.individual
    # SI 01320.185: apply only the student exclusion to sibling earnings,
    # regardless of disability. No general or earned exclusion applies.
    earned = max_(0, ssi_earned_in_month(person, period))
    unearned = max_(0, person("ssi_unearned_income", period))
    exclusion = ssi_student_exclusion(
        person,
        period,
        parameters,
        lambda month: person("ssi_student_earned_income", month),
        family_budget=True,
    )
    return allocated * max_(0, base_amount - (earned - exclusion + unearned))
