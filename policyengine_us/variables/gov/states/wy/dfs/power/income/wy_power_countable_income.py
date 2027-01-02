from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.wy.dfs.power.eligibility.wy_power_unit_member import (
    _budget_grandparent,
    _dependent_child,
    _grown_child_with_other_adult,
    _receives_ssi,
)


class wy_power_countable_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Wyoming POWER countable income"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://dfs.wyo.gov/accordions/snap-and-power-policy-manual-900-extended-menu/",
        "https://dfs.wyo.gov/accordions/snap-and-power-policy-manual-1100-extended-menu/",
        "https://wyoleg.gov/statutes/compress/title42.pdf#page=5",
    )
    defined_for = StateCode.WY

    # Per Section 1101: Countable income = Countable earned + Gross unearned
    def formula(spm_unit, period, parameters):
        earned = spm_unit("wy_power_countable_earned_income", period)
        member = spm_unit.members("wy_power_unit_member", period)
        unearned = spm_unit.members("wy_power_gross_unearned_income", period)
        # Sections 901 and 1101(F)(4): support for a member counts even
        # when paid to an adult on SSI. With a child on SSI the recipient
        # alone cannot tell us which child the payment supports.
        person = spm_unit.members
        child = _dependent_child(person, period, parameters)
        ssi = _receives_ssi(person, period)
        likely = spm_unit.project(~spm_unit.any(child & ssi)) & (
            person("age_in_month", period) >= 18
        )
        # An answer that names a member settles whom the payment supports.
        beneficiary = person("wy_power_child_support_beneficiary", period)
        named = beneficiary == beneficiary.possible_values.MEMBER
        nonmember = beneficiary == beneficiary.possible_values.NONMEMBER
        excluded = nonmember & _grown_child_with_other_adult(person, period, parameters)
        counted = (named | likely) & ssi & ~member & ~excluded
        support = person("child_support_received", period)
        ordinary = (
            earned
            + spm_unit.sum(unearned * member)
            + spm_unit.any(child & member) * spm_unit.sum(support * counted)
        )
        grandparent = _budget_grandparent(person, period, parameters) & ~member
        if not np.any(grandparent):
            return ordinary
        # §1101(B): the grandparent has a separate disregard and the
        # shelter-qualified allowance for one, even though code M applies.
        p = parameters(period).gov.states.wy.dfs.power
        allowance = p.payment_standard.shelter_qualified["1"]
        # Recover annual cents before prorating each person's wages. Do
        # not round a fractional monthly share or the resulting benefit.
        annual = person("employment_income_before_lsr", period.this_year)
        wages = np.rint(annual.astype(np.float64) * 100) / (100 * MONTHS_IN_YEAR)
        excess = max_(wages - p.income.disregard.individual - allowance, 0)
        return ordinary + spm_unit.sum(where(grandparent, excess, 0))
