from policyengine_us.model_api import *


DAYS_PER_WEEK = 7


class ma_eaedc_standard_assistance(Variable):
    value_type = float
    entity = SPMUnit
    label = "Massachusetts EAEDC standard assistance"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.MA
    reference = (
        "https://www.mass.gov/doc/106-cmr-704-transitional-cash-assistance-program-financial-eligibility/download#page=23",
        "https://www.mass.gov/lists/emergency-aid-to-the-elderly-disabled-and-children-eaedc-grant-calculation",
    )

    def formula(spm_unit, period, parameters):
        caregiver_application = spm_unit.any(
            spm_unit.members("ma_eaedc_caregiver_applicant", period)
        )
        individual = spm_unit.members("ma_eaedc_individual_applicant", period)
        one_person_unit = caregiver_application | (spm_unit.sum(individual) == 1)
        n = where(one_person_unit, 1, spm_unit("spm_unit_size", period))
        living_arrangement = spm_unit("ma_eaedc_living_arrangement", period)
        p = parameters(period).gov.states.ma.dta.tcap.eaedc.standard_assistance.amount
        p1 = p.base[living_arrangement]
        pn = p.additional[living_arrangement]
        standard = p1 + pn * (n - 1)
        # Recover the approved rate in cents before the monthly conversion.
        daily_rate = spm_unit("ma_eaedc_rest_home_daily_rate", period).astype(
            np.float64
        )
        daily_rate_cents = np.rint(max_(daily_rate, 0) * 100)
        per_diem_cents = daily_rate_cents * DAYS_PER_WEEK * p.rest_home_weeks_per_month
        standard_cents = np.rint(standard * 100)
        # Round the monthly total before Core stores the result at single precision.
        rest_home_standard = np.rint(standard_cents + per_diem_cents) / 100

        tafdc_eligible = spm_unit("ma_tafdc_eligible", period)
        rest_home_rate_applies = (
            living_arrangement == living_arrangement.possible_values.E
        ) & ~tafdc_eligible
        return where(rest_home_rate_applies, rest_home_standard, standard)
