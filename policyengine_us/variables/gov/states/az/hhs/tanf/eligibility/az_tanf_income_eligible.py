from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.tax_unit_fpg import fpg


def _needy_family_limit(spm_unit, period, parameters):
    p = parameters(period).gov.states.az.hhs.tanf.income.fpg_limit
    # The guideline for an October–September schedule is set in its first year.
    guideline_date = period.start.offset(1 - p.guideline_start_month, "month")
    size = spm_unit("spm_unit_size", period.this_year)
    state_group = spm_unit.household("state_group_str", period.this_year)
    rate = spm_unit("az_tanf_fpg_rate", period)
    listed_size = min_(size, p.last_listed_family_size)
    annual_guideline = fpg(listed_size, state_group, guideline_date, parameters)
    annual_increment = parameters(guideline_date).gov.hhs.fpg.additional_person[
        state_group
    ]
    monthly_limit = np.ceil(annual_guideline * rate / MONTHS_IN_YEAR)
    monthly_increment = np.ceil(annual_increment * rate / MONTHS_IN_YEAR)
    return monthly_limit + monthly_increment * (size - listed_size)


class az_tanf_income_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Arizona TANF income eligible"
    definition_period = MONTH
    reference = (
        "https://www.azleg.gov/ars/46/00292.htm",
        "https://dbmefaapolicy.azdes.gov/Archived_Policy/baggage/FAA5.F03A_CAPaymentStandardTest_Revision47.pdf#page=1",
        "https://dbmefaapolicy.azdes.gov/Archived_Policy/baggage/FAA5.I02A_CABenefitDetermination_Revision51.pdf#page=2",
        "https://dbmefaapolicy.azdes.gov/FAA6/CA_Needy_Family_Test_Income_Standards_(100_.html",
        "https://dbmefaapolicy.azdes.gov/FAA6/CA_Needy_Family_Test_Income_Standards_(130_.html",
    )
    defined_for = StateCode.AZ

    def formula(spm_unit, period, parameters):
        countable_income = spm_unit("az_tanf_countable_income", period)
        monthly_fpg = spm_unit("spm_unit_fpg", period)
        payment_standard = spm_unit("az_tanf_payment_standard", period)

        # Test 1: Needy family test (income <= FPG rate * FPG)
        fpg_rate = spm_unit("az_tanf_fpg_rate", period)
        needy_family_test = countable_income <= fpg_rate * monthly_fpg

        # Test 2: Payment standard test (income <= payment standard)
        payment_income = spm_unit("az_tanf_payment_countable_income", period)
        payment_standard_test = payment_income <= payment_standard

        return needy_family_test & payment_standard_test

    def formula_2015_10_01(spm_unit, period, parameters):
        countable_income = spm_unit("az_tanf_countable_income", period)
        payment_income = spm_unit("az_tanf_payment_countable_income", period)
        payment_standard = spm_unit("az_tanf_payment_standard", period)
        needy_family_limit = _needy_family_limit(spm_unit, period, parameters)
        return (countable_income <= needy_family_limit) & (
            payment_income <= payment_standard
        )

    def formula_2019_06_01(spm_unit, period, parameters):
        # The June 2019 archive already requires a cent of unrounded net need.
        countable_income = spm_unit("az_tanf_countable_income", period)
        payment_income = spm_unit("az_tanf_payment_countable_income", period)
        payment_standard = spm_unit("az_tanf_payment_standard", period)
        needy_family_limit = _needy_family_limit(spm_unit, period, parameters)
        # Compare dollar amounts at the same precision so an exact cent qualifies.
        maximum_payment_income = (payment_standard.astype(np.float64) - 0.01).astype(
            payment_income.dtype
        )
        return (countable_income <= needy_family_limit) & (
            payment_income <= maximum_payment_income
        )
