from policyengine_core.periods import period as parse_period
from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ct.oec.c4k.ct_c4k_smi import (
    income_cents,
    monthly_smi_threshold_cents,
)


class ct_c4k_family_fee(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.CT
    label = "Connecticut Care 4 Kids family fee"
    reference = (
        "https://eregulations.ct.gov/eRegsPortal/Browse/RCSA/Title_17bSubtitle_17b-749Section_17b-749-13/",
        "https://www.ctoec.org/care-4-kids-regulations/#parent-fee",
        "https://www.ctoec.org/forms-documents/c4k-annual-state-median-incomes-transmittal-fy-2025.pdf#page=2",
        "https://www.ctoec.org/wp-content/uploads/2024/10/Family-Fee-Transmittal-Update.pdf#page=2",
    )

    def formula(spm_unit, period, parameters):
        scale = parameters(period).gov.states.ct.oec.c4k.family_fee.rate
        return assessed_family_fee(spm_unit, period, period, scale, legacy=True)

    def formula_2024_10_01(spm_unit, period, parameters):
        # The fee scale applies in the payment month, including the January
        # 2025 change for all families. The assessment fixes income and SMI.
        scale = parameters(period).gov.states.ct.oec.c4k.family_fee.rate
        fee = assessed_family_fee(spm_unit, period, period, scale)
        assessment_dates = spm_unit("ct_c4k_family_fee_assessment_date", period)
        assessment_months = assessment_dates.astype("datetime64[M]")
        current_month = np.datetime64(period.start.date, "M")
        # An undated family keeps September's standard unless it could
        # only qualify as a new applicant under the October limits.
        if period.start.month >= 10:
            september = parse_period(f"{period.start.year}-09")
            share = parameters(september).gov.states.ct.oec.c4k.income.initial_limit_smi
            limit = monthly_smi_threshold_cents(
                spm_unit("ct_c4k_smi", september), share
            )
            enrolled = add(spm_unit, period.this_year, ["is_enrolled_in_ccdf"]) > 0
            income = spm_unit("ct_c4k_countable_income", period)
            keep_prior = (assessment_months > current_month) & (
                enrolled | (income_cents(income) < limit)
            )
            fee = where(
                keep_prior, assessed_family_fee(spm_unit, period, september, scale), fee
            )

        for month in np.unique(assessment_months[assessment_months < current_month]):
            assessment = parse_period(str(month))
            standard = assessment
            # The October 2023 chart first appears in January 2024 in the model.
            if date(2023, 10, 1) <= assessment.start.date < date(2024, 1, 1):
                standard = parse_period("2024-01")
            assessed_fee = assessed_family_fee(spm_unit, assessment, standard, scale)
            if assessment.start.year < period.start.year:
                # Prior-year wages can be missing. Keep a genuine unearned-only
                # assessment when any countable income was supplied.
                missing = spm_unit("ct_c4k_countable_income", assessment) == 0
                assessed_fee = where(
                    missing,
                    assessed_family_fee(spm_unit, period, standard, scale),
                    assessed_fee,
                )
            fee = where(assessment_months == month, assessed_fee, fee)
        return fee


def assessed_family_fee(spm_unit, period, standard, scale, legacy=False):
    countable_income = spm_unit("ct_c4k_countable_income", period)
    annual_smi = spm_unit("ct_c4k_smi", standard)
    if legacy:
        smi = annual_smi / MONTHS_IN_YEAR
        smi_ratio = np.divide(
            countable_income,
            smi,
            out=np.zeros_like(countable_income),
            where=smi > 0,
        )
        fee_rate = scale.calc(smi_ratio)
    else:
        cents = income_cents(countable_income)
        fee_rate = np.zeros_like(countable_income, dtype=np.float64)
        for share, rate in zip(scale.thresholds, scale.amounts):
            if not np.isfinite(share):
                continue
            threshold = monthly_smi_threshold_cents(annual_smi, share)
            fee_rate = where(cents >= threshold, rate, fee_rate)
        fee_rate = where(
            annual_smi > 0, fee_rate, scale.calc(np.zeros_like(annual_smi))
        )

    earned_income = add(
        spm_unit,
        period,
        ["employment_income", "self_employment_income", "farm_operations_income"],
    )
    return where(earned_income > 0, countable_income * fee_rate, 0)
