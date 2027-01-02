from policyengine_us.model_api import *
from policyengine_us.tools.own_entries import reported


class nj_ccap_activity_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for New Jersey CCAP based on activity requirements"
    definition_period = MONTH
    defined_for = StateCode.NJ
    reference = (
        # PDF pages 22, 35-37
        "https://www.childcarenj.gov/ChildCareNJ/media/media_library/CCDF_State_Plan_for_New_Jersey_FFY25-27.pdf#page=22",
        "https://www.govinfo.gov/content/pkg/CFR-2025-title45-vol1/xml/CFR-2025-title45-vol1-sec98-21.xml",
    )

    def formula(spm_unit, period, parameters):
        # Section 2.5 protects an existing authorization between determinations.
        active = spm_unit.members("nj_ccap_child_in_active_authorization", period)
        authorized = spm_unit.any(active)
        if use_earlier_estimate(period):
            if period.start.year < 2024:
                return meets_activity_requirements(spm_unit, period, parameters)
            # Do not extend payments at backdated rates to families who
            # failed the earlier activity test.
            authorized = authorized & meets_activity_requirements(
                spm_unit, period, parameters, pooled=True
            )
        return authorized | meets_activity_requirements(spm_unit, period, parameters)


def use_earlier_estimate(period):
    """Months under review without a contemporary CC-230 schedule."""
    return period.start.year in (2015, 2016, 2017, 2023) or (
        period.start.year == 2024 and period.start.month < 3
    )


def meets_activity_requirements(spm_unit, period, parameters, pooled=False):
    """Activity test for initial applications, renewals and new siblings."""
    p = parameters(period).gov.states.nj.njdhs.ccap.activity_requirements
    enrolled = spm_unit("nj_ccap_enrolled", period)
    person = spm_unit.members
    renewal_hours = p.weekly_hours_redetermination
    if period.start.year < 2024 and use_earlier_estimate(period):
        # Retain the former backdated 20-hour estimate before 2024.
        renewal_hours = parameters(
            "2024-10-01"
        ).gov.states.nj.njdhs.ccap.activity_requirements.weekly_hours_redetermination
    elif period.start.year == 2024 and period.start.month < 10:
        # The earlier estimate used the October standard all year. Keep it
        # for an unresolved shared bill or an unknown authorization status.
        # An explicit false identifies a renewal even in a mixed population.
        dependent = person("is_tax_unit_dependent", period.this_year)
        entered = reported(person, "nj_ccap_child_in_active_authorization", period)
        unknown = spm_unit.any(dependent) & ~spm_unit.any(dependent & entered)
        october = parameters(
            "2024-10-01"
        ).gov.states.nj.njdhs.ccap.activity_requirements
        renewal_hours = where(
            unknown | pooled, october.weekly_hours_redetermination, renewal_hours
        )
    min_hours = where(enrolled, renewal_hours, p.weekly_hours)
    is_head_or_spouse = person("is_tax_unit_head_or_spouse", period.this_year)
    hours_worked = person("weekly_hours_worked", period.this_year)
    meets_work_requirement = hours_worked >= spm_unit.project(min_hours)
    is_student = person("is_full_time_student", period.this_year)
    individually_eligible = meets_work_requirement | is_student
    # Each parent must independently qualify (N.J.A.C. 10:15-5.2).
    # Require at least one head/spouse in the unit so an SPM unit
    # containing only dependents does not vacuously pass.
    n_parents = spm_unit.sum(is_head_or_spouse)
    n_qualifying = spm_unit.sum(is_head_or_spouse & individually_eligible)
    all_parents_qualify = (n_parents >= 1) & (n_qualifying >= n_parents)
    # Fallback for non-derivable activities (TANF recipients,
    # CP&P cases, job training combos).
    fallback = spm_unit("meets_ccdf_activity_test", period.this_year)
    return all_parents_qualify | fallback
