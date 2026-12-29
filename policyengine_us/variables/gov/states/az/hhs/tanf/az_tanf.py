from policyengine_us.model_api import *


class az_tanf(Variable):
    value_type = float
    entity = SPMUnit
    label = "Arizona TANF"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://www.azleg.gov/ars/46/00207-01.htm",
        "https://apps.azsos.gov/public_services/Title_06/6-12.pdf#page=33",
    )
    defined_for = "az_tanf_eligible"

    def __init__(self, baseline_variable=None):
        super().__init__(baseline_variable)
        # A four-person A2 award can end in exactly half a cent.
        self.dtype = np.float64

    def formula(spm_unit, period, parameters):
        payment_standard = spm_unit("az_tanf_payment_standard", period)
        countable_income = spm_unit("az_tanf_countable_income", period)
        benefit = max_(payment_standard - countable_income, 0)
        # Cap benefit at payment standard to prevent negative income
        # from inflating benefits above the maximum.
        benefit = min_(benefit, payment_standard)
        mixed_status = spm_unit("az_tanf_immigration_excluded_members", period) > 0
        child_only = spm_unit.any(
            spm_unit.members("az_tanf_child_only_payment_member", period)
        )
        benefit = np.round(benefit, 6)
        award = where(mixed_status | child_only, np.floor(benefit), benefit)
        # R6-12-705(C) withholds payment without changing eligibility.
        p = parameters(period).gov.states.az.hhs.tanf
        minimum = getattr(p, "minimum_payment", 0)
        cents = np.rint(award.astype(np.float64) * 100)
        return where(cents >= minimum * 100, award, 0)
