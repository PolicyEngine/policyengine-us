from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.hi.bessd.ccap._exhibits_before_2020 import (
    exhibit_iii_share,
)
from policyengine_us.variables.gov.states.hi.bessd.ccap.hi_ccap_countable_income import (
    annual_income_cents,
    within_monthly_limit,
)


class hi_ccap_copay_rate(Variable):
    value_type = float
    entity = SPMUnit
    label = "Hawaii CCAP co-payment rate"
    definition_period = MONTH
    defined_for = StateCode.HI
    reference = (
        # PDF pages 35, 73
        "https://humanservices.hawaii.gov/bessd/files/2021/09/CHAPTER-17-798.3-Child-Care-Payments.pdf#page=35",
        "https://humanservices.hawaii.gov/bessd/files/2013/01/HAR-17-798.2-Child-Care-Services-Rules.pdf#page=52",
    )

    def formula(spm_unit, period, parameters):
        # January 2020 through August 2021 still uses an approximation.
        # The monthly model uses the rule in force on day one.
        p = parameters(period).gov.states.hi.bessd.ccap.copay
        countable_income = spm_unit("hi_ccap_countable_income", period)
        fpg = spm_unit("spm_unit_fpg", period)
        fpg_ratio = where(fpg > 0, countable_income / fpg, 0)
        rate = p.rate.calc(fpg_ratio)
        exhibits = parameters(period).gov.states.hi.bessd.ccap.exhibits_before_2020
        if exhibits.in_effect:
            return exhibit_iii_share(spm_unit, period, exhibits, rate)
        return rate

    def formula_2021_08_06(spm_unit, period, parameters):
        exhibit = parameters(period).gov.states.hi.bessd.ccap.exhibit_ii
        income = annual_income_cents(spm_unit, period, parameters)
        size = spm_unit("hi_ccap_family_size", period.this_year)

        table = np.asarray(exhibit.copay_band_tops, dtype=float)
        table_size = len(table)
        row = min_(max_(size, 1), table_size) - 1
        additional_people = max_(size - table_size, 0)
        band_tops = (
            table[row]
            + additional_people[:, None] * exhibit.additional_person_copay_band_tops
        )
        # Exhibit II step 3 applies only through the eligibility ceiling.
        # Extended bands can overlap, so select the first matching column.
        limit = spm_unit("hi_ccap_income_limit", period)
        in_band = within_monthly_limit(income[:, None], band_tops)
        rate = np.asarray(exhibit.copay_rates)[in_band.argmax(axis=1)]
        return where(within_monthly_limit(income, limit), rate, 0)
