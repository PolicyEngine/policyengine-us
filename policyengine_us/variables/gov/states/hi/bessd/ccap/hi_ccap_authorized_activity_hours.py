from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.hi.bessd.ccap.eligibility.hi_ccap_activity_eligible import (
    activity_caretakers,
    dependent_caretakers,
    enrolled,
)


class hi_ccap_authorized_activity_hours(Variable):
    value_type = float
    entity = SPMUnit
    unit = "hour"
    label = "Hawaii CCAP authorized monthly activity hours"
    definition_period = MONTH
    defined_for = StateCode.HI
    reference = (
        "https://humanservices.hawaii.gov/bessd/files/2013/01/HAR-17-798.2-Child-Care-Services-Rules.pdf#page=29",
        "https://humanservices.hawaii.gov/bessd/files/2021/09/CHAPTER-17-798.3-Child-Care-Payments.pdf#page=35",
    )

    def formula(spm_unit, period, parameters):
        filers = spm_unit.members("is_tax_unit_head_or_spouse", period.this_year)
        return authorized_hours(spm_unit, period, filers)

    def formula_2021_08_06(spm_unit, period, parameters):
        caretakers = activity_caretakers(spm_unit, period.this_year, parameters)
        dependents = dependent_caretakers(spm_unit, period.this_year, parameters)
        # A working minor parent caps hours when every child in care is theirs.
        # Study hours are unavailable even when a student also works.
        person = spm_unit.members
        limit = parameters(period).gov.states.hi.bessd.ccap.age.minor_age_limit
        minor_parent = dependents & (person("age", period.this_year) < limit)
        student = enrolled(person, period, minor_parent)
        # An entered family without a filer puts its dependent adults in
        # caretakers too. Keep the work cap for heads and spouses.
        filer = spm_unit.members("is_tax_unit_head_or_spouse", period.this_year)
        binding = (caretakers | dependents) & (filer | ~student)
        return authorized_hours(spm_unit, period, binding)


def authorized_hours(spm_unit, period, is_caretaker):
    person = spm_unit.members
    # HAR 17-798.2-14(b)(1): the child care allowance uses the lesser of the
    # caretaker's activity hours and the child care hours needed. Employed
    # caretakers cap the tier by their work hours; non-work activities
    # (school, disability, protective services) have no tracked hour count,
    # so they are non-binding (np.inf). For two-parent units the binding
    # constraint is the caretaker with the fewest hours, analogous to NH
    # CCAP He-C 6910.07(p). Use the pre-labor-supply-response hours to avoid
    # a circular dependency with behavioral responses.
    weekly_hours = person("weekly_hours_worked_before_lsr", period.this_year)
    is_employed = weekly_hours > 0
    caretaker_weekly_hours = where(is_employed, weekly_hours, np.inf)
    binding_weekly_hours = spm_unit.min(
        where(is_caretaker, caretaker_weekly_hours, np.inf)
    )
    return binding_weekly_hours * (WEEKS_IN_YEAR / MONTHS_IN_YEAR)
