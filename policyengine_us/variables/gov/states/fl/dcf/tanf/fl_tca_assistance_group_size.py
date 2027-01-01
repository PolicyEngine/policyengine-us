from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.fl.dcf.tanf._family import (
    birthday_month_is_in_doubt,
    is_outside_group,
    lives_with_no_relative,
    people_in_unit,
    with_linked_families,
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
        "https://ffic.myflfamilies.com/manual/2200.pdf#page=24",
        "https://ffic.myflfamilies.com/manual/2200.pdf#page=27",
        "https://ffic.myflfamilies.com/manual/2200.pdf#page=29",
        "https://www.law.cornell.edu/regulations/florida/Fla-Admin-Code-Ann-R-65A-4-208",
    )
    documentation = """
    Without a minor child, only the person who qualifies because of pregnancy is
    in the group. DCF leaves the other parent out of it. The model keeps that
    group in a month in which only a birthday makes anybody a minor child, if the
    entries can fit two families: the income of an SSI recipient still counts, or
    that of one of several adults whom no minor child's parent id names. An entry
    of fl_tca_is_in_filing_unit settles that. A child who lives with no relative
    (see fl_tca_eligible) doesn't count as a minor child here.

    With a minor child, the model counts everybody in the SPM unit except three
    kinds of people: those whom fl_tca_is_in_filing_unit leaves out, SSI
    recipients (DCF 2220.0409) and children past the age limit (2220.0404.01). A
    parent id or is_child_of_tax_head shows such a child. Age alone can't tell one
    from a second parent. If fl_tca_is_in_filing_unit is entered, only that variable
    decides. A group without members gets nothing. Florida also leaves out a parent
    who is an ineligible noncitizen and counts part of that parent's income, which
    the model doesn't do. If parent ids link a family between SPM units, one of them
    has the whole family (see fl_tca_is_in_filing_unit).

    In both cases the income of everybody else in the SPM unit counts, such as
    the income of a pregnant applicant's husband (DCF 2220.0414.05). DCF
    2220.0409 excludes SSI recipients' personal savings. A supplied SPM unit
    savings total counts in full because ownership is unknown. A linked family has the
    housing costs of each SPM unit that it comes from.
    """
    defined_for = StateCode.FL

    def formula(spm_unit, period, parameters):
        # Parent ids can link a family between SPM units (see family_units).
        spm_unit = with_linked_families(spm_unit, period, parameters)
        members = spm_unit.members
        in_unit = members("fl_tca_is_in_filing_unit", period)
        in_doubt = birthday_month_is_in_doubt(members, period, parameters, in_unit)
        minor_child = members("fl_tca_minor_child", period)
        unrelated = lives_with_no_relative(members, period, minor_child)
        has_child = spm_unit.any(minor_child & ~in_doubt & ~unrelated)
        pregnant = members("fl_tca_pregnancy_eligible", period)
        applicants = spm_unit.sum(pregnant & in_unit)
        # Without a minor child, a pregnant SSI recipient leaves nobody in the group.
        pregnancy_only = where(
            spm_unit.any(minor_child),
            ~has_child & (applicants > 0),
            spm_unit.any(pregnant),
        )
        outside = spm_unit.sum(is_outside_group(members, period, parameters))
        size = people_in_unit(spm_unit, period) - outside
        return where(pregnancy_only, applicants, max_(size, 0))
