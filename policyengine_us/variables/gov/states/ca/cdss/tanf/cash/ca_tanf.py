from policyengine_us.model_api import *


class ca_tanf(Variable):
    value_type = float
    entity = SPMUnit
    label = "California CalWORKs Cash Benefit"
    unit = USD
    definition_period = YEAR
    defined_for = "ca_tanf_eligible"
    reference = "https://www.cdss.ca.gov/ord/entres/getinfo/pdf/23EAS.pdf#page=20"

    def formula(spm_unit, period, parameters):
        # Income is deducted from the maximum aid payment plus the pregnancy
        # special need (WIC 11450(a)(1); MPP 44-315.46).
        maximum_payment = add(
            spm_unit,
            period,
            ["ca_tanf_maximum_payment", "ca_tanf_pregnancy_special_need"],
        )
        countable_income = spm_unit("ca_tanf_countable_income_recipient", period)
        # SSI/SSP recipients are excluded from the AU (MPP 82-832.1(d)), so
        # they are left out of both sides of the immigration proration.
        person = spm_unit.members
        is_member = person("ca_tanf_is_assistance_unit_member", period)
        immigration_eligible = person(
            "ca_tanf_immigration_status_eligible_person", period
        )
        eligible_members = spm_unit.sum(immigration_eligible & is_member)
        au_size = spm_unit("ca_tanf_assistance_unit_size", period)
        prorated_fraction = np.zeros_like(au_size, dtype=float)
        mask = au_size != 0
        prorated_fraction[mask] = eligible_members[mask] / au_size[mask]
        benefit = max_(maximum_payment - countable_income, 0)
        # Cap benefit at maximum payment to prevent negative income
        # from inflating benefits above the maximum.
        capped_benefit = min_(benefit, maximum_payment)
        return prorated_fraction * capped_benefit
