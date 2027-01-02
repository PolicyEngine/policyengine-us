from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._annual_input import (
    annual_input,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._apply_ssi_exclusions import (
    _apply_ssi_exclusions,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._monthly_input import (
    monthly_input,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income.ism.ssi_in_kind_support_and_maintenance_monthly import (
    ssi_own_shelter_support_value,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income.ism.ssi_pmv_applies import (
    ssi_own_support_counts,
)


def pa_ssp_own_countable_income(
    person, period, parameters, counts_in_kind_support=True
):
    """One person's SSI countable income without the spouse's, in float64.

    This is the month's budget times twelve. The student exclusion and in-kind
    support can differ between months, and yearly amounts keep their cents.
    Medicaid's tests leave in-kind support out where the state's rules do. The
    supplement counts it.
    """
    year = period.this_year

    def supplied(name):
        amount = annual_input(person, period, name)
        return amount if amount is None else np.round(amount.astype(float), 2)

    entered = supplied("ssi_countable_income")
    if entered is not None:
        return entered

    ssi = parameters(period).gov.ssa.ssi
    sources = parameters(year).gov.ssa.ssi.income.sources.unearned
    if supplied("ssi_unearned_income") is not None:
        sources = ["ssi_unearned_income"]
    # Round each source's stored yearly amount to its cents before adding.
    earned, *unearned = [
        np.round(add(person, year, [source]).astype(float), 2)
        for source in ["ssi_earned_income", *sources]
    ]
    earned = max_(earned, 0)

    # POMS SI 00820.510 E.2 shares one exclusion between an eligible couple.
    # An individual has the whole monthly and yearly amount.
    excluded = supplied("ssi_blind_or_disabled_working_student_exclusion")
    if excluded is None:
        p = ssi.income.exclusions.blind_or_disabled_working_student
        student = person(
            "is_ssi_blind_or_disabled_working_student_exclusion_eligible", year
        )
        monthly = min_(earned / MONTHS_IN_YEAR, p.amount)
        left = max_(p.cap - monthly * (period.start.month - 1), 0)
        excluded = student * min_(monthly, left) * MONTHS_IN_YEAR

    # 20 CFR 416.1140: one third of the individual rate plus the general
    # exclusion, or the actual value if lower. POMS SI 00835.901 lists cents.
    in_kind = supplied("ssi_in_kind_support_and_maintenance")
    if in_kind is None:
        presumed = np.round(
            ssi.amount.individual * ssi.income.ism.pmv_fbr_fraction
            + ssi.income.exclusions.general,
            2,
        )
        # 20 CFR 416.1147(c) counts help to either spouse for both only while
        # they are an eligible couple. An individual counts their own.
        helped = monthly_input(person, period, "ssi_pmv_applies")
        if helped is None:
            helped = ssi_own_support_counts(person, period, parameters)
        actual = ssi_own_shelter_support_value(person, period).astype(float)
        value = where(actual > 0, min_(presumed, actual), presumed)
        in_kind = helped * np.round(value * MONTHS_IN_YEAR, 2)
    in_kind = in_kind * counts_in_kind_support

    # Halving earnings leaves half cents.
    return np.round(
        _apply_ssi_exclusions(
            max_(earned - excluded, 0),
            np.sum(unearned, axis=0) + in_kind,
            parameters,
            period,
        ),
        3,
    )
