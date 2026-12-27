from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.fl.dcf.tanf._family import (
    birthday_month_is_in_doubt,
)


class fl_tca_assistance_group_size(Variable):
    value_type = int
    entity = SPMUnit
    label = "Florida TCA assistance group size"
    definition_period = MONTH
    reference = (
        "https://www.leg.state.fl.us/statutes/index.cfm?App_mode=Display_Statute&URL=0400-0499/0414/Sections/0414.095.html",
        "https://ffic.myflfamilies.com/manual/1410.pdf#page=54",
        "https://ffic.myflfamilies.com/manual/1410.pdf#page=62",
        "https://ffic.myflfamilies.com/manual/2200.pdf#page=27",
        "https://ffic.myflfamilies.com/manual/2200.pdf#page=29",
        "https://www.law.cornell.edu/regulations/florida/Fla-Admin-Code-Ann-R-65A-4-208",
    )
    documentation = """
    Without a minor child, only the person who qualifies because of pregnancy
    is in the group. DCF leaves the other parent out of it. The model keeps that
    group in a month in which only a birthday makes anybody a minor child, if the
    entries can fit two families: an SSI recipient is still counted, or one of
    several adults whom no minor child's parent id names. An entry of
    fl_tca_is_in_filing_unit settles that. With a minor child,
    the model counts everybody in the SPM unit except the people whom
    fl_tca_is_in_filing_unit leaves out. Florida also leaves out a parent who is
    an ineligible noncitizen and counts part of that parent's income, which the
    model doesn't do. In both cases the income of everybody else in the SPM unit
    counts, such as the income of a pregnant applicant's husband (DCF
    2220.0414.05). Assets and housing costs come from the whole SPM unit. That
    is wrong for an SSI recipient, whose assets DCF leaves out (2220.0409).
    """
    defined_for = StateCode.FL

    def formula(spm_unit, period, parameters):
        members = spm_unit.members
        in_unit = members("fl_tca_is_in_filing_unit", period)
        in_doubt = birthday_month_is_in_doubt(members, period, parameters, in_unit)
        has_child = spm_unit.any(members("fl_tca_minor_child", period) & ~in_doubt)
        pregnant = spm_unit.sum(members("fl_tca_pregnancy_eligible", period) & in_unit)
        pregnancy_only = ~has_child & (pregnant > 0)
        size = spm_unit("spm_unit_size", period.this_year) - spm_unit.sum(~in_unit)
        # The standards start at one person. With nobody left, fl_tca_eligible
        # is false.
        return where(pregnancy_only, pregnant, max_(size, 1))
