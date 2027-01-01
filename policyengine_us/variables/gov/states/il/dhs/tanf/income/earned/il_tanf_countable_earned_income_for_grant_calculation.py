from datetime import date

from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.il.dhs.tanf.income.deductions.il_tanf_childcare_deduction import (
    il_tanf_use_family_care_budget,
)
from policyengine_us.variables.gov.states.il.dhs.tanf.assistance_unit.il_tanf_assistance_unit_fpg import (
    il_tanf_monthly_fpg,
)
from policyengine_us.variables.gov.states.il.dhs.tanf.assistance_unit.il_tanf_payment_eligible_requirements import (
    il_tanf_receives_ssi,
)
from policyengine_us.variables.gov.states.il.dhs.tanf.il_tanf_payment_level_for_initial_eligibility import (
    il_tanf_regional_with_adult_payment_level,
)
from policyengine_us.variables.gov.states.il.dhs.tanf.income.earned.il_tanf_countable_gross_earned_income import (
    il_tanf_budgeted_earnings,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
)


class il_tanf_countable_earned_income_for_grant_calculation(Variable):
    value_type = float
    entity = SPMUnit
    label = "Illinois Temporary Assistance for Needy Families (TANF) countable earned income for grant calculation"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://www.dhs.state.il.us/page.aspx?item=19815",  # WAG 25-06-03-a
        "https://www.dhs.state.il.us/page.aspx?item=15232",  # PM 08-01-02-c
        "https://www.dhs.state.il.us/page.aspx?item=15865",  # WAG 10-02-02-c
        "https://www.dhs.state.il.us/page.aspx?item=15864",
        "https://www.dhs.state.il.us/page.aspx?item=15882",
        "https://www.dhs.state.il.us/page.aspx?item=15884",  # PM 10-04-02
        "https://www.dhs.state.il.us/page.aspx?item=15885",
        "https://www.dhs.state.il.us/page.aspx?item=15745",  # PM 09-02-00
        "https://www.dhs.state.il.us/page.aspx?item=15868",
        "https://www.dhs.state.il.us/page.aspx?item=15870",  # WAG 10-02-04
        "https://www.dhs.state.il.us/page.aspx?item=15234",  # PM 08-01-02-d
    )
    defined_for = StateCode.IL

    def formula(spm_unit, period, parameters):
        countable_earnings, _, _ = il_tanf_grant_earnings_budget(
            spm_unit, period, parameters
        )
        return countable_earnings


def il_tanf_grant_earnings_budget(spm_unit, period, parameters):
    """Return countable earnings, unused diversion and the excluded parents."""
    p = parameters(period).gov.states.il.dhs.tanf

    countable_gross_earned_income = spm_unit(
        "il_tanf_countable_gross_earned_income", period
    )
    childcare_deduction = spm_unit("il_tanf_childcare_deduction", period)
    adjusted_earned_income = max_(
        countable_gross_earned_income - childcare_deduction, 0
    )

    person = spm_unit.members
    # Under 89 Ill. Adm. Code 112.130/112.150 and PM 04-01-04 / WAG 10-04-02,
    # SSI recipients are excluded from TANF need and diversion budgeting.
    receives_ssi = il_tanf_receives_ssi(person, period)
    outside = person("il_tanf_disability_excluded_parent", period)
    excluded_parent = (
        person("il_tanf_adult_in_filing_unit", period)
        & ~person("il_tanf_payment_eligible_parent", period)
        & ~receives_ssi
        & ~outside
    )
    gross_excluded_earnings = spm_unit.sum(
        excluded_parent * il_tanf_budgeted_earnings(person, period)
    )
    # Share the unit's childcare deduction by each group's share of wages.
    gross = countable_gross_earned_income
    excluded_share = min_(
        max_(gross_excluded_earnings, 0) / where(gross > 0, gross, 1), 1
    )
    excluded_earnings = excluded_share * adjusted_earned_income
    rate = p.income.disregard.rate
    # PM 08-01-02-c and -d exempt gross wages before deducting care.
    included_gross = max_(gross - max_(gross_excluded_earnings, 0), 0)
    included_care = childcare_deduction * (1 - excluded_share)
    disregard = rate * included_gross
    enrolled = spm_unit("is_tanf_enrolled", period)
    if period.start.date >= date(2010, 7, 1):
        # PM 08-01-02-c gives each worker a deduction. WAG 10-02-04
        # drops the cents from each deduction.
        earnings = il_tanf_budgeted_earnings(person, period)
        adult = person("il_tanf_adult_in_filing_unit", period) & ~outside
        worker_disregards = spm_unit.sum(
            (adult & ~excluded_parent) * np.floor(rate * max_(earnings, 0))
        )
        # Preserve the unit deduction for a gross override or a business loss.
        members_gross = spm_unit.sum(adult * earnings).astype(gross.dtype)
        unit_disregard = np.floor(disregard)
        enrolled_disregard = where(
            gross == members_gross,
            min_(worker_disregards, unit_disregard),
            unit_disregard,
        )
        # Applicants keep cents in the percentage exemption.
        disregard = where(enrolled, enrolled_disregard, disregard)
    countable_included = max_(included_gross - disregard - included_care, 0)
    included_earnings = adjusted_earned_income - excluded_earnings
    applicant_income = max_(included_earnings - rate * included_earnings, 0)
    countable_included = where(
        il_tanf_use_family_care_budget(spm_unit, period),
        applicant_income,
        countable_included,
    )

    # WAG 10-04-02 counts excluded dependents under 18 for diversion
    # without adding them to the payable assistance unit. PM 10-04-02 diverts
    # for a child "for whom the person is responsible". This reads PM 09-02-00,
    # which makes only parents responsible for a child's support, as leaving
    # out a foster child and that child's own child, unless a parent link
    # names the excluded wage earner as their parent. That is an interpretation.
    excluded_earner = excluded_parent & (
        person("il_tanf_gross_earned_income", period) > 0
    )
    first, second = co_resident_parent_indices(person, period)
    child_of_excluded_earner = ((first >= 0) & excluded_earner[first]) | (
        (second >= 0) & excluded_earner[second]
    )
    no_responsible_earner = (
        person("il_tanf_excluded_foster_child", period) & ~child_of_excluded_earner
    )
    excluded_child = (
        person("is_tax_unit_dependent", period)
        & (person("age_in_month", period) < p.age_threshold.minor_child)
        & ~person("il_tanf_payment_eligible_child", period)
        & ~receives_ssi
        & ~no_responsible_earner
    )
    excluded_count = spm_unit.sum(excluded_parent | excluded_child)
    unit_size = spm_unit("il_tanf_assistance_unit_size", period)
    combined_size = unit_size + excluded_count
    payment_level = p.payment_level
    regional_in_effect = getattr(payment_level, "regional_in_effect", None)
    if regional_in_effect is None:
        combined_payment = 0
    elif regional_in_effect:
        combined_payment = il_tanf_regional_with_adult_payment_level(
            spm_unit, period, payment_level.regional, combined_size
        )
    else:
        combined_fpg = il_tanf_monthly_fpg(spm_unit, period, parameters, combined_size)
        published_payment = payment_level.initial_eligibility_amount.calc(combined_size)
        combined_payment = where(
            published_payment > 0,
            published_payment,
            np.floor(payment_level.rate * combined_fpg + 0.5),
        )
    diversion = combined_payment * excluded_count / max_(combined_size, 1)
    countable_excluded = max_(excluded_earnings - diversion, 0)
    unused_share = max_(diversion - excluded_earnings, 0)
    return countable_included + countable_excluded, unused_share, excluded_parent
