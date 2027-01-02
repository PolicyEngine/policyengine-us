from policyengine_us.model_api import *
from policyengine_us.variables.gov.fcc.lifeline.is_lifeline_categorically_eligible import (
    other_lifeline_programs,
)


class lifeline_tanf_report_months(Variable):
    value_type = int
    default_value = 12
    entity = SPMUnit
    definition_period = YEAR
    label = "Months of Lifeline coverage based on reported TANF"
    documentation = "Twelve unless monthly TANF receipt alone determines coverage."
    reference = [
        "https://www.govinfo.gov/content/pkg/CFR-2015-title47-vol3/pdf/CFR-2015-title47-vol3-sec54-409.pdf",
        "https://www.govinfo.gov/content/pkg/FR-2016-05-24/pdf/2016-11284.pdf",
    ]

    def formula_2015(spm_unit, period, parameters):
        programs = parameters(period).gov.fcc.lifeline.categorical_eligibility
        full_year = np.full(spm_unit.count, MONTHS_IN_YEAR, dtype=int)
        if "receives_tanf" not in programs:
            return full_year

        tribal = spm_unit.household("is_on_tribal_land", period)
        months = np.zeros(spm_unit.count, dtype=int)
        any_report = np.zeros(spm_unit.count, dtype=bool)
        previous = False
        for month in period.get_subperiods(MONTH):
            receipt = spm_unit("receives_tanf", month)
            any_report |= receipt
            listed = (
                "receives_tanf"
                in parameters(month).gov.fcc.lifeline.categorical_eligibility
            )
            # 81 FR 33026, para. 145: existing subscribers retain coverage
            # until recertification. Use November receipt for prior enrollment.
            continuing = previous & (
                month.start.year == 2016 and month.start.month == 12
            )
            months += receipt & (tribal | listed | continuing)
            previous = receipt

        if not any_report.any():
            return full_year
        independent = spm_unit(
            "is_lifeline_income_eligible", period
        ) | other_lifeline_programs(spm_unit, period, parameters)
        return where(any_report & ~independent, months, MONTHS_IN_YEAR)
