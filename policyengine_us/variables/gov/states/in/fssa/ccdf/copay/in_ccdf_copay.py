from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)
from importlib import import_module

# The state directory is a Python keyword.
schedule = import_module(
    "policyengine_us.variables.gov.states.in.fssa.ccdf.copay.in_ccdf_copay_at_assessment"
)


def assessed_fee(spm_unit, month, parameters, dates):
    name = "in_ccdf_copay_at_assessment"
    fee = spm_unit(name, month)
    supplied = reported(spm_unit, name, month)
    # A supplied array replaces the formula for every unit, even blank rows.
    if np.any(supplied) and not np.all(supplied):
        calculate = (
            schedule.table_copay
            if month.start.date >= date(2026, 4, 5)
            else schedule.copay_by_guideline_ratio
        )
        # Keep the assessment variable's Indiana restriction when calling
        # its calculation directly for a missing row.
        indiana = spm_unit.household("state_code", month.this_year) == StateCode.IN
        fee = where(~supplied & indiana, calculate(spm_unit, month, parameters), fee)
    # April's monthly formula uses April 1. Only a dated assessment can
    # select the schedule that began partway through the month.
    if str(month) == "2026-04":
        new = (dates >= np.datetime64("2026-04-05")) & (
            dates <= np.datetime64("2026-04-30")
        )
        if np.any(new & ~supplied):
            fee = where(
                new & ~supplied, schedule.table_copay(spm_unit, month, parameters), fee
            )
    return fee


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

    def formula_2026_04_01(spm_unit, period, parameters):
        dates = spm_unit("in_ccdf_copay_assessment_date", period)
        copay = assessed_fee(spm_unit, period, parameters, dates)
        if str(period) == "2026-04":
            return copay
        current_month = np.datetime64(period.start.date, "M")
        assessment_months = dates.astype("datetime64[M]")
        supplied = reported(spm_unit, "in_ccdf_copay_at_assessment", period)
        # Use the income, family size and schedule from the last assessment.
        for month in np.unique(assessment_months[assessment_months < current_month]):
            assessment = to_period(str(month))
            assessed_copay = assessed_fee(spm_unit, assessment, parameters, dates)
            year = assessment.this_year
            recorded = (spm_unit.household("state_code", year) == StateCode.IN) & (
                spm_unit("spm_unit_size", year) > 0
            )
            # A recorded assessment, even a free one, takes precedence.
            use_prior = (assessment_months == month) & (recorded | ~supplied)
            copay = where(use_prior, assessed_copay, copay)
        return copay
