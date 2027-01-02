from policyengine_us.model_api import *


class fl_sr_child_only_unit(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    default_value = False
    defined_for = StateCode.FL
    label = "Placed child in a Florida School Readiness child-only unit"
    documentation = (
        "Mark every child in the child-only unit placed with a relative or "
        "guardian. False means no confirmed placement. If another child in "
        "care is unmarked, the family income test and fee still apply."
    )
    reference = (
        # Florida CCDF State Plan section 2.2.6
        "https://cdn.fldoe.org/file/20628/2025-2027CCDFStatePlan.pdf",
        "https://www.elcduval.org/wp-content/uploads/2025/07/Rule-6M-4.400_Frequently-Asked-Questions.pdf",
    )


def child_only_members(spm_unit, period, parameters):
    """Return the placed members and their count, zero for a family assessment."""
    person = spm_unit.members
    year = period.this_year
    minor = person("is_child", year)
    marked = minor & person("fl_sr_child_only_unit", year)
    in_care = (person("childcare_attending_days_per_month", year) > 0) | (
        person("childcare_hours_per_day", year) > 0
    )
    mixed = spm_unit.any(minor & in_care & ~marked)
    active = parameters(period).gov.states.fl.doe.sr.in_effect
    members = marked & spm_unit.project(~mixed & active)
    return members, spm_unit.sum(members)
