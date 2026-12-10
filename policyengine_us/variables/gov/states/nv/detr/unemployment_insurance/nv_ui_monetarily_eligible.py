from policyengine_us.model_api import *


class nv_ui_monetarily_eligible(Variable):
    """Nevada UI monetary eligibility under NRS 612.375(1)(d): within the base
    period the person has been paid wages (1) equal to or exceeding 1 1/2
    times the high quarter wages, or (2) in each of at least three of the four
    base period quarters.

    The high quarter is the base period quarter "in which the person's total
    wages were highest", so a person with base period wages has positive high
    quarter wages no greater than base period wages. Inputs that break this
    (high quarter wages of zero, or above base period wages) are treated as
    incomplete and fail both routes. NRS 612.375 sets no high quarter dollar
    minimum, so claimants with valid high quarter wages below $400 who pass
    either monetary test receive a $16 weekly benefit amount under
    NRS 612.340(1).

    The model computes this only for people in Nevada households. A claim
    filed from another state against Nevada wages (an interstate claim with
    Nevada as the liable state) is not modeled.
    """

    value_type = bool
    entity = Person
    label = "Monetarily eligible for Nevada Unemployment Insurance"
    definition_period = YEAR
    defined_for = StateCode.NV
    reference = "https://www.leg.state.nv.us/NRS/NRS-612.html#NRS612Sec375"

    def formula(person, period, parameters):
        p = parameters(period).gov.states.nv.detr.unemployment_insurance.eligibility
        high_quarter_wages = person("nv_ui_high_quarter_wages", period)
        base_period_wages = person("nv_ui_base_period_wages", period)
        quarters_with_wages = person("nv_ui_quarters_with_wages", period)
        # "has within his or her base period been paid wages from employers";
        # the highest quarter is positive and part of the base period total.
        # Candidate: us-nv:ui-high-quarter-minimum
        has_valid_wages = (high_quarter_wages > 0) & (
            high_quarter_wages <= base_period_wages
        )
        meets_multiple_test = (
            base_period_wages >= p.bpw_to_hqw_multiple * high_quarter_wages
        )
        meets_quarters_test = quarters_with_wages >= p.quarters_with_wages
        return has_valid_wages & (meets_multiple_test | meets_quarters_test)
