from policyengine_us.model_api import *


class hi_ccap_asset_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Asset eligibility for Hawaii CCAP"
    definition_period = MONTH
    defined_for = StateCode.HI
    documentation = (
        "Apply the federal screen and Hawaii's household net asset test "
        "at determination. Hawaii excludes equity in the usual residence "
        "and one vehicle. Report a separate federal result when the generic "
        "asset balance does not represent federally countable assets."
    )
    reference = (
        "https://humanservices.hawaii.gov/bessd/files/2021/09/CHAPTER-17-798.3-Child-Care-Payments.pdf#page=19",
        "https://www.govinfo.gov/content/pkg/CFR-2025-title45-vol1/pdf/CFR-2025-title45-vol1-sec98-20.pdf#page=1",
    )

    def formula(spm_unit, period, parameters):
        reported = spm_unit("hi_ccap_eligibility_determination_date", period)
        # Without a determination for this certification, retain the
        # month-start estimate. Ignore future determinations.
        dates = np.where(
            reported <= np.datetime64(period.stop.date),
            reported,
            np.datetime64(period.start.date),
        )
        waived = spm_unit("hi_ccap_asset_test_waived", period)
        eligible = np.zeros(spm_unit.count, dtype=bool)
        for day in np.unique(dates):
            year = period.this_year.offset(day.item().year - period.start.year)
            federal = spm_unit("is_ccdf_asset_eligible", year)
            # Before HAR 17-798.3 took effect only the federal ceiling applied.
            result = federal
            # Core backfills the first parameter value into earlier months.
            if day >= np.datetime64("2021-08-06"):
                limit = parameters(str(day)).gov.states.hi.bessd.ccap.asset_limit
                assets = spm_unit.household("hi_ccap_countable_assets", year)
                result = federal & (waived | (assets < limit))
            eligible = where(dates == day, result, eligible)
        return eligible
