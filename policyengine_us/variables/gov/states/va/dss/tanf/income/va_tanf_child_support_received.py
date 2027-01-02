from policyengine_us.model_api import *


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
        "Support for a child on SSI doesn't count. "
        "Use actual receipts when known, excluding support passed through "
        "or returned by DCSE that Virginia excludes from income. "
        "Otherwise, use the nonnegative monthly share of annual child support."
    )
    reference = (
        "https://www.dss.virginia.gov/media/vdss/benefit-programs/documents/tanfview/tanf/Chapter-300---Need-and-Amount-of-Assistance.pdf#page=61",
        # 305.4 F.2
        "https://www.dss.virginia.gov/media/vdss/benefit-programs/documents/tanfview/tanf/Chapter-300---Need-and-Amount-of-Assistance.pdf#page=73",
        # (C)
        "https://law.lis.virginia.gov/admincode/title22/agency40/chapter295/section30/",
    )

    def formula(spm_unit, period, parameters):
        return max_(add(spm_unit, period, ["child_support_received"]), 0)

    def formula_2003_01_01(spm_unit, period, parameters):
        person = spm_unit.members
        support = add(person, period, ["child_support_received"])
        member = person("va_tanf_unit_member", period)
        child = person("va_tanf_is_dependent_child", period)
        # An adult may collect the support of any child at home. It stays out only
        # if there are children and none of them is in the unit.
        none_in_unit = spm_unit.any(child) & ~spm_unit.any(child & member)
        counts = where(child, member, ~spm_unit.project(none_in_unit))
        return max_(spm_unit.sum(where(counts, support, 0)), 0)
