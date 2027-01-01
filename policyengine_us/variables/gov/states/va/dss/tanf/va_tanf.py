from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.va.dss.tanf.va_tanf_grant_standard import (
    grant_standard,
)


def monthly_second_unit_size(spm_unit, period, parameters):
    year = period.this_year
    size = spm_unit("va_tanf_second_unit_size", year)
    if not np.any(size):
        return size
    person = spm_unit.members
    parent = person("va_tanf_in_second_unit", year) & ~person(
        "va_tanf_is_dependent_child", year.get_subperiods(MONTH)[-1]
    )
    limit = parameters(period).gov.states.va.dss.tanf.eligibility.age_limit.non_student
    age = person("age_in_month", period)
    birth = person("social_security_birth_month", year)
    # §302.8 A: split the month after the birthday unless it falls on
    # day 1. A missing day means day 2. Prefer an entered monthly age.
    before_birthday = (
        (person("age", year) == limit)
        & (birth >= period.start.month)
        & (birth <= 12)
        & ~person("medicaid_ltss_monthly_age_explicit_marker", period)
    )
    return where(spm_unit.any(parent & ((age < limit) | before_birthday)), 0, size)


class va_tanf(Variable):
    value_type = float
    entity = SPMUnit
    label = "VA TANF"
    unit = USD
    definition_period = MONTH
    defined_for = "va_tanf_eligibility"
    reference = (
        "https://www.dss.virginia.gov/media/vdss/benefit-programs/documents/tanfx2fview/tanf/Chapter-300---Need-and-Amount-of-Assistance.pdf#page=51",
        "https://www.dss.virginia.gov/media/vdss/benefit-programs/documents/tanfview/tanf/Chapter-500---Authorization-and-Payment.pdf#page=3",
    )

    def formula(spm_unit, period, parameters):
        # the calculated payment
        # Two-parent (TANF-UP) units get the TANF standards unless the
        # separate TANF-UP standards are in effect.
        p_up = parameters(period).gov.states.va.dss.tanf.payment.up_grant_standard
        up_tanf_eligibility = spm_unit("va_up_tanf_eligibility", period)
        uses_up_standards = up_tanf_eligibility & p_up.in_effect
        regular_grant = spm_unit("va_tanf_grant_standard", period)
        up_grant_standard = spm_unit("va_tanf_up_grant_standard", period)
        grant = where(uses_up_standards, up_grant_standard, regular_grant)
        countable_income = spm_unit("va_tanf_countable_income", period)
        payment = max_(grant - countable_income, 0)

        # compute the maximum payment
        p = parameters(period).gov.states.va.dss.tanf
        county = spm_unit.household("county_str", period)
        if_group3 = np.isin(county, p.localities.group3)
        # The separate TANF-UP schedule has only July 2020 values, which the
        # standard multiplier scales.
        p_up_base = parameters.gov.states.va.dss.tanf.payment.up_grant_standard(
            f"2020-10-01"
        )
        up_tanf_base_max = where(
            if_group3,
            p_up_base.group3.max,
            p_up_base.group2.max,
        )
        up_tanf_max = np.ceil(up_tanf_base_max * p.standard_multiplier)
        # The TANF maximum is the printed Section 304, Appendix 2 amount from
        # July 2020. Earlier periods scale the July 2020 maximum.
        tanf_base_max = where(
            if_group3,
            p.payment.grant_standard.group3.max,
            p.payment.grant_standard.group2.max,
        )
        tanf_max = np.ceil(tanf_base_max * min_(p.standard_multiplier, 1))
        maximum = where(uses_up_standards, up_tanf_max, tanf_max)

        # The payment is the budgetary deficiency adjusted to the next lower
        # dollar; no payment is made when it is under the minimum, but the
        # unit stays eligible (TANF Manual 502.1 A). Rounding to cents first
        # keeps float error from dropping a whole dollar.
        def payable(amount, cap):
            capped = np.floor(np.round(min_(amount, cap), 2))
            return where(capped >= p.minimum_payment, capped, 0)

        combined = payable(payment, maximum)
        if period.start < (2018, 10, 1):
            return combined
        second = monthly_second_unit_size(spm_unit, period, parameters)
        if not np.any(second):
            return combined
        # §302.8 B. Count support against one grant only. Without a
        # recipient, use the lower total after each grant's payment rules.
        first = spm_unit("va_tanf_unit_size", period) - second
        first_grant = grant_standard(spm_unit, period, parameters, first)
        second_grant = grant_standard(spm_unit, period, parameters, second)
        support = countable_income.astype(np.float64)
        separate = min_(
            payable(first_grant - support, tanf_max) + payable(second_grant, tanf_max),
            payable(first_grant, tanf_max) + payable(second_grant - support, tanf_max),
        )
        return where(second > 0, separate, combined)
