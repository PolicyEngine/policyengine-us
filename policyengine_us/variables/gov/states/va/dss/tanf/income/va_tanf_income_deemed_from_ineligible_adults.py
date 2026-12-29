from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.va.dss.tanf.va_tanf_grant_standard import (
    grant_standard,
)
from policyengine_us.variables.gov.states.va.dss.tanf.va_tanf_unit_member import (
    is_child,
    on_ssi,
)


# Virginia TANF Manual 305.4 F.2.c, PDF pages 82–83, dollars per worker per month.
_WORK_ALLOWANCE = 90


class va_tanf_income_deemed_from_ineligible_adults(Variable):
    value_type = float
    entity = SPMUnit
    label = "Income deemed from adults without eligible immigration status for Virginia TANF"
    definition_period = MONTH
    unit = USD
    defined_for = StateCode.VA
    documentation = (
        "The manual deems income from parents. Because parent links can be "
        "missing, treat every adult without eligible status who is neither a "
        "tax dependent nor an SSI recipient as a parent. Exclude child support "
        "received, deduct work allowances, the standard for nonmembers on "
        "those returns and support paid, then count the remainder in full."
    )
    reference = "https://www.dss.virginia.gov/media/vdss/benefit-programs/documents/tanfview/tanf/Chapter-300---Need-and-Amount-of-Assistance.pdf#page=82"

    # The model has grant standards, and so the allowance below, from 2015.
    def formula_2015(spm_unit, period, parameters):
        person = spm_unit.members
        member = person("va_tanf_unit_member", period)
        parent = (
            ~member & ~is_child(person, period, parameters) & ~on_ssi(person, period)
        )
        if not np.any(parent):
            return np.zeros(spm_unit.count)

        # Count each excluded person only once, even on a joint return.
        covered = ~member & person.tax_unit.any(parent)
        size = spm_unit.sum(covered).astype(int)
        allowance = grant_standard(spm_unit, period, parameters, size)
        earned = person("tanf_gross_earned_income", period)
        unearned = person("tanf_gross_unearned_income", period)
        support = add(person, period, ["child_support_received"])
        paid = add(person, period, ["child_support_expense", "alimony_expense"])
        net = max_(earned - _WORK_ALLOWANCE, 0) + unearned - support - paid
        return max_(spm_unit.sum(where(parent, net, 0)) - allowance, 0)
