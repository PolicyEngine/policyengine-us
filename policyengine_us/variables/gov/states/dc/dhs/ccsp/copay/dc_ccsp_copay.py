from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.dc.dhs.ccsp.dc_ccsp_countable_income import (
    adjusted_standards,
    current_family_rules,
)
from policyengine_us.variables.gov.states.dc.dhs.ccsp.eligibility.dc_ccsp_eligible import (
    payment_children,
)
from policyengine_us.variables.gov.states.dc.dhs.ccsp.eligibility.qualified_activity_or_need.dc_ccsp_caregiver import (
    child_rule,
)


def _job_search_waiver(spm_unit, period, parameters):
    person = spm_unit.members
    waived = spm_unit.any(person("dc_ccsp_unemployment_job_search_eligible", period))
    # Manual §5.3 prohibits increases until redetermination. Each continuing
    # month links to the previous month, including the initial determination.
    continuing = ~waived
    while continuing.any():
        continuing = continuing & spm_unit.any(
            person("dc_ccsp_child_in_approved_period", period)
        )
        if not continuing.any():
            break
        period = period.offset(-1)
        eligibility = parameters(period).gov.states.dc.dhs.ccsp.eligibility
        if not eligibility.unemployment_compensation_qualifies:
            break
        prior_search = spm_unit.any(
            person("dc_ccsp_unemployment_job_search_eligible", period)
        )
        if (continuing & prior_search).any():
            waived = waived | (
                continuing & prior_search & spm_unit("dc_ccsp_eligible", period)
            )
            continuing = continuing & ~waived
    return waived


def scheduled_copay(spm_unit, period, parameters):
    p = parameters(period).gov.states.dc.dhs.ccsp.copay
    person = spm_unit.members
    waived = child_rule(
        person, period, "dc_ccsp_qualified_need_eligible", "dc_ccsp_child_need"
    )
    year = period.this_year
    waived = waived | person.tax_unit.any(
        person("is_enrolled_in_head_start", year)
        | person("is_experiencing_domestic_violence", year)
        | (
            person("dc_ccsp_caregiver", period)
            & person("is_in_substance_use_treatment_program", period)
        )
    )
    countable_income = spm_unit("dc_ccsp_countable_income", period)
    fpg = spm_unit("spm_unit_fpg", period)
    income_eligible = countable_income < fpg * p.exempted_rate
    standards = adjusted_standards(spm_unit, period, parameters)
    if standards is not None:
        changed, annual, guideline, _ = standards
        income_eligible = where(
            changed, annual < guideline * p.exempted_rate, income_eligible
        )
    job_search_exempt = _job_search_waiver(spm_unit, period, parameters)
    exempted_eligible = income_eligible | job_search_exempt

    fees = person("dc_ccsp_first_child_copay", period) + person(
        "dc_ccsp_second_child_copay", period
    )
    total_copay = spm_unit.sum(where(waived, 0, fees))

    return where(exempted_eligible, 0, total_copay)


def lowest_copay_since_approval(spm_unit, period, parameters):
    """This month's fee, or a lower one from earlier in the same approval.

    Manual section 5.3 bars a higher fee until redetermination and allows a lower
    one. The months count back only while every child who takes part is within an
    approved period, the family qualified, and the care stayed the same.
    """
    copay = scheduled_copay(spm_unit, period, parameters)
    continuing = copay > 0
    if not current_family_rules(period) or not continuing.any():
        return copay
    person = spm_unit.members
    child = payment_children(person, period)
    days = person("childcare_attending_days_per_month", period.this_year)
    full_time = person("dc_ccsp_is_full_time", period)
    month = period
    while True:
        approved = person("dc_ccsp_child_in_approved_period", month)
        continuing = continuing & spm_unit.all(approved | ~child)
        month = month.offset(-1)
        if not continuing.any() or not current_family_rules(month):
            return copay
        same_care = (
            person("childcare_attending_days_per_month", month.this_year) == days
        ) & (person("dc_ccsp_is_full_time", month) == full_time)
        continuing = (
            continuing
            & spm_unit("dc_ccsp_eligible", month)
            & spm_unit.all(same_care | ~child)
        )
        earlier = scheduled_copay(spm_unit, month, parameters)
        copay = where(continuing, min_(copay, earlier), copay)


class dc_ccsp_copay(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    label = "DC Child Care Subsidy Program (CCSP) copay"
    definition_period = MONTH
    reference = (
        "https://osse.dc.gov/sites/default/files/dc/sites/osse/publication/attachments/Sliding%20Fee%20Scale.pdf",
        # PDF pages 28-29
        "https://osse.dc.gov/sites/default/files/dc/sites/osse/publication/attachments/DC%20Child%20Care%20Subsidy%20Program%20Policy%20Manual.pdf#page=28",
    )
    defined_for = StateCode.DC

    def formula(spm_unit, period, parameters):
        return lowest_copay_since_approval(spm_unit, period, parameters)
