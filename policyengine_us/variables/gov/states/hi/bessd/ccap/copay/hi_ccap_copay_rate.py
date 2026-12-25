from policyengine_us.model_api import *


class hi_ccap_copay_rate(Variable):
    value_type = float
    entity = SPMUnit
    label = "Hawaii CCAP co-payment rate"
    definition_period = MONTH
    defined_for = StateCode.HI
    reference = (
        # PDF pages 35, 73
        "https://humanservices.hawaii.gov/bessd/files/2021/09/CHAPTER-17-798.3-Child-Care-Payments.pdf#page=35",
        "https://humanservices.hawaii.gov/bessd/files/2013/01/HAR-17-798.2-Child-Care-Services-Rules.pdf#page=29",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.hi.bessd.ccap.copay
        countable_income = spm_unit("hi_ccap_countable_income", period)
        fpg = spm_unit("spm_unit_fpg", period)
        fpg_ratio = where(fpg > 0, countable_income / fpg, 0)
        return p.rate.calc(fpg_ratio)

    def formula_2021_08_06(spm_unit, period, parameters):
        exhibit = parameters(period).gov.states.hi.bessd.ccap.exhibit_ii
        income = spm_unit("hi_ccap_countable_income", period)
        size = spm_unit("hi_ccap_family_size", period.this_year)

        table = np.asarray(exhibit.copay_band_tops, dtype=float)
        table_size = len(table)
        row = min_(max_(size, 1), table_size) - 1
        additional_people = max_(size - table_size, 0)
        band_tops = (
            table[row]
            + additional_people[:, None] * exhibit.additional_person_copay_band_tops
        )
        # The first band that includes the income gives the largest reimbursement.
        # Above all printed tops, use the last printed rate.
        last_band = np.isfinite(band_tops).sum(axis=1) - 1
        in_band = income[:, None] <= band_tops
        band = where(in_band.any(axis=1), in_band.argmax(axis=1), last_band)
        return np.asarray(exhibit.copay_rates)[band]
