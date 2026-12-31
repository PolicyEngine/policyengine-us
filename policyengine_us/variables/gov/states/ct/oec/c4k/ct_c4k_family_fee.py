from policyengine_core.periods import period as parse_period
from policyengine_us.model_api import *
from policyengine_us.tools.parameters import FIRST_MODELED_YEAR
from policyengine_us.variables.gov.hhs.hhs_smi import smi
from policyengine_us.variables.gov.states.ct.oec.c4k.ct_c4k_countable_income import (
    countable_income as countable_income_of,
    is_adult_or_known_parent,
)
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
        standard = spm_unit("ct_c4k_smi", period)
        return assessed_family_fee(spm_unit, period, standard, scale, legacy=True)

    def formula_2023_10_01(spm_unit, period, parameters):
        # The fee scale applies in the payment month, including the January
        # 2025 change for all families. The assessment fixes income and SMI.
        scale = parameters(period).gov.states.ct.oec.c4k.family_fee.rate
        fee = assessed_family_fee(
            spm_unit, period, spm_unit("ct_c4k_smi", period), scale
        )
        assessment_dates = spm_unit("ct_c4k_family_fee_assessment_date", period)
        assessment_months = assessment_dates.astype("datetime64[M]")
        # Dates outside model coverage follow the undated rules, including fall.
        first_month = np.datetime64(f"{FIRST_MODELED_YEAR}-01")
        assessment_months = np.where(
            assessment_months < first_month,
            np.datetime64(date.max, "M"),
            assessment_months,
        )
        current_month = np.datetime64(period.start.date, "M")
        # An undated family keeps September's standard unless it could
        # only qualify as a new applicant under the October limits.
        if period.start.month >= 10:
            september = parse_period(f"{period.start.year}-09")
            share = parameters(september).gov.states.ct.oec.c4k.income.initial_limit_smi
            september_smi = spm_unit("ct_c4k_smi", september)
            limit = monthly_smi_threshold_cents(september_smi, share)
            enrolled = add(spm_unit, period.this_year, ["is_enrolled_in_ccdf"]) > 0
            income = spm_unit("ct_c4k_countable_income", period)
            keep_prior = (assessment_months > current_month) & (
                enrolled | (income_cents(income) < limit)
            )
            fee = where(
                keep_prior,
                assessed_family_fee(spm_unit, period, september_smi, scale),
                fee,
            )

        for month in np.unique(assessment_months[assessment_months < current_month]):
            assessment = parse_period(str(month))
            standard = assessment_smi(spm_unit, period, assessment, parameters)
            income = spm_unit("ct_c4k_countable_income", assessment)
            prior_year = assessment.start.year < period.start.year
            if prior_year:
                # Missing CT or another unit's direct input can suppress the
                # calculation. Preserve this unit's own direct assessment.
                direct_zero = entered_zero(spm_unit, assessment)
                recover = (income == 0) & ~direct_zero
                if np.any(recover):
                    calculated = countable_income_of(spm_unit, assessment, parameters)
                    income = where(recover, calculated, income)
            assessed_fee = assessed_family_fee(
                spm_unit, assessment, standard, scale, countable_income=income
            )
            if prior_year:
                confirmed = spm_unit("ct_c4k_zero_income_at_assessment", period)
                missing = (income == 0) & ~(confirmed | direct_zero)
                assessed_fee = where(
                    missing,
                    assessed_family_fee(spm_unit, period, standard, scale),
                    assessed_fee,
                )
            fee = where(assessment_months == month, assessed_fee, fee)
        return fee


def entered_zero(spm_unit, assessment):
    # A stored array includes default zeros for units that supplied nothing.
    # The US builder retains the original entity records for YAML inputs too.
    simulation = spm_unit.simulation
    situation = (
        simulation.situation_input
        or getattr(simulation, "_ltss_builder_input", None)
        or {}
    )
    units = situation.get("spm_units", {})
    month = str(assessment)
    result = np.zeros(spm_unit.count, dtype=bool)
    if not units:
        return result
    for index, unit_id in enumerate(spm_unit.ids):
        income = units.get(unit_id, {}).get("ct_c4k_countable_income")
        if isinstance(income, dict):
            result[index] = income.get(month) == 0
    return result


def assessment_smi(spm_unit, period, assessment, parameters):
    standard = spm_unit("ct_c4k_smi", assessment)
    if assessment.start.year == period.start.year or np.all(standard > 0):
        return standard

    # CT may only be recorded in the payment year. Rebuild just the missing
    # standards using the same program year and rounding as ct_c4k_smi.
    prior_size = spm_unit("ct_c4k_family_size", assessment)
    size = where(prior_size > 0, prior_size, spm_unit("ct_c4k_family_size", period))
    year = assessment.start.year
    if assessment.start.date >= date(2023, 10, 1):
        start = year if assessment.start.month >= 10 else year - 1
        annual = smi(size, "CT", f"{start}-10-01", parameters)
        fallback = np.floor(np.nextafter(annual, np.inf))
    else:
        fallback = smi(size, "CT", assessment.this_year, parameters)
    return where(standard > 0, standard, fallback)


def assessed_family_fee(
    spm_unit, period, annual_smi, scale, legacy=False, countable_income=None
):
    if countable_income is None:
        countable_income = spm_unit("ct_c4k_countable_income", period)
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

    person = spm_unit.members
    earnings = add(
        person,
        period,
        ["employment_income", "self_employment_income", "farm_operations_income"],
    )
    member = person("ct_c4k_member", period)
    # Specified service work counts too, but a minor's only if they are known to
    # be the parent. Its loss doesn't cancel other pay.
    specified_service = person("sstb_self_employment_income", period) > 0
    has_earnings = (spm_unit.sum(member * earnings) > 0) | spm_unit.any(
        is_adult_or_known_parent(person, period) & specified_service
    )
    return where(has_earnings, countable_income * fee_rate, 0)
