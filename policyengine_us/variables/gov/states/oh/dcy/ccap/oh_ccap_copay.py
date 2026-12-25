from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.oh.dcy.ccap.eligibility.oh_ccap_fpg import (
    monthly_fpg_ceiling,
)


class oh_ccap_copay(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    label = "Ohio CCAP family copayment"
    definition_period = MONTH
    defined_for = StateCode.OH
    reference = (
        "https://codes.ohio.gov/assets/laws/administrative-code/authenticated/5180/6/1/5180$6-1-05_20260801.pdf#page=2",
        "https://dam.assets.ohio.gov/image/upload/childrenandyouth.ohio.gov/For%20Partners/Rules%20and%20Resources/2025/PL_21.pdf#page=4",
        "https://dam.assets.ohio.gov/image/upload/childrenandyouth.ohio.gov/For%20Partners%20and%20Providers/Rules%20and%20Resources/2026/PL_45.pdf#page=4",
        "https://codes.ohio.gov/assets/laws/administrative-code/authenticated/5180/2/16/5180$2-16-05_20221211.pdf",
        "https://codes.ohio.gov/assets/laws/administrative-code/pdfs/5180/2/16/5180$2-16-05_PH_FF_A_APP5_20221201_0903.pdf",
    )

    def formula(spm_unit, period, parameters):
        # 5180:2-16-05(B): the copayment is computed from the family's
        # poverty-band maximum income, not its actual income.
        p = parameters(period).gov.states.oh.dcy.ccap.copay
        # oh_ccap_fpg is the October-vintage monthly FPG per PL 21.
        fpg_monthly = spm_unit("oh_ccap_fpg", period)
        countable_income = spm_unit("oh_ccap_countable_income", period)
        # Net losses are already floored per person in
        # oh_ccap_countable_income; this floor defensively covers any other
        # negative income so it cannot produce a negative copayment.
        monthly_income = max_(countable_income, 0)
        # (B)(1)-(4): annualizing both amounts leaves the ratio unchanged.
        # Compare income directly to the lower band's inclusive dollar
        # endpoint so even a cent above it moves to the next band.
        increment = p.rounding_increment
        ratio = monthly_income.astype(np.float64) / where(
            fpg_monthly > 0, fpg_monthly, 1
        )
        lower_band = np.floor(ratio / increment)
        lower_max = monthly_fpg_ceiling(fpg_monthly, lower_band * increment)
        rounded_ratio = (lower_band + (monthly_income > lower_max)) * increment
        band_max_monthly_income = monthly_fpg_ceiling(fpg_monthly, rounded_ratio)
        # (B)(5): multiply the band-maximum monthly income by the copay
        # multiplier, round to the nearest dollar, annualize, and divide by
        # the number of weeks in the state fiscal year for the weekly copay.
        multiplier = p.multiplier.calc(rounded_ratio)
        # Round directly to dollars. Move one floating-point step toward
        # positive infinity to restore exact half ties lost in multiplication.
        product = band_max_monthly_income * multiplier
        rounded_copay = np.floor(np.nextafter(product, np.inf) + 0.5)
        weekly_copay = rounded_copay * MONTHS_IN_YEAR / p.weeks_in_fiscal_year
        # (A)(3)(a): families at or below 100% FPG have a zero copayment;
        # per the PL 21 desk aid the 100% standard is the ceiled dollar
        # amount.
        waiver_income_limit = monthly_fpg_ceiling(fpg_monthly, p.fpl_waiver_threshold)
        weekly_copay = where(monthly_income <= waiver_income_limit, 0, weekly_copay)
        # The model assumes one family care arrangement and retains the
        # pre-distribution family copay.
        # Convert the weekly copay to a monthly amount for the MONTH-period
        # benefit (WEEKS_IN_YEAR weeks per year, MONTHS_IN_YEAR months).
        monthly_copay = weekly_copay * WEEKS_IN_YEAR / MONTHS_IN_YEAR
        protective = spm_unit("oh_ccap_protective_care", period)
        is_homeless = spm_unit.household("is_homeless", period.this_year)
        return where(protective | is_homeless, 0, monthly_copay)
