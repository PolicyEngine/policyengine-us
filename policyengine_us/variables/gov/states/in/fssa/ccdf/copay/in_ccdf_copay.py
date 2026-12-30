from policyengine_us.model_api import *


class in_ccdf_copay(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    label = "Indiana CCDF copayment"
    definition_period = MONTH
    defined_for = "in_ccdf_eligible"
    reference = (
        "https://www.in.gov/fssa/carefinder/files/CCDF-Policy-Manual.pdf#page=44",
        "https://secure.in.gov/fssa/carefinder/files/ACF-118CCDF-FFY2025-2027IndianaAmendment.pdf#page=41",
    )

    def formula(spm_unit, period, parameters):
        return spm_unit("in_ccdf_copay_at_assessment", period)

    def formula_2026_04_05(spm_unit, period, parameters):
        copay = spm_unit("in_ccdf_copay_at_assessment", period)
        current_month = np.datetime64(period.start.date, "M")
        assessment_months = spm_unit("in_ccdf_copay_assessment_date", period).astype(
            "datetime64[M]"
        )
        # Use the income, family size and schedule from the last assessment.
        for month in np.unique(assessment_months[assessment_months < current_month]):
            assessed_copay = spm_unit("in_ccdf_copay_at_assessment", str(month))
            copay = where(assessment_months == month, assessed_copay, copay)
        return copay
