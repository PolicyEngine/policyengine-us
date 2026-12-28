from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.va.dss.tanf.va_tanf_is_assistance_unit_member import (
    is_child,
)


class va_tanf_child_support_received(Variable):
    value_type = float
    entity = SPMUnit
    label = "Child support received for Virginia TANF"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.VA
    documentation = (
        "Child support received by the assistance unit in the month, "
        "without spousal support, which is alimony income. "
        "Use actual receipts when known, excluding support passed through "
        "or returned by DCSE that Virginia excludes from income. "
        "Otherwise, use the nonnegative monthly share of annual child support."
    )
    reference = "https://www.dss.virginia.gov/media/vdss/benefit-programs/documents/tanfview/tanf/Chapter-300---Need-and-Amount-of-Assistance.pdf#page=61"

    def formula(spm_unit, period, parameters):
        return max_(add(spm_unit, period, ["child_support_received"]), 0)

    def formula_2010_11(spm_unit, period, parameters):
        # Manual 305.4 E, p. 73. Support recorded for an adult belongs to
        # the child. Only an excluded child's own record identifies it as out.
        person = spm_unit.members
        member = person("va_tanf_is_assistance_unit_member", period)
        include = member | ~is_child(person, period, parameters)
        support = add(person, period, ["child_support_received"])
        return max_(spm_unit.sum(where(include, support, 0)), 0)
