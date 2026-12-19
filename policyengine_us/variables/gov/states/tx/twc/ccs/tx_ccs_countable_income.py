from policyengine_core.periods import period as to_period
from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period
from policyengine_us.variables.gov.states.tx.twc.ccs.tx_ccs_family_member import (
    ccs_head_or_spouse,
    ccs_teen_family_parents,
)
from policyengine_us.variables.gov.states.tx.twc.ccs.tx_ccs_school_attendance import (
    TXCCSSchoolAttendance,
)


class tx_ccs_countable_income(Variable):
    value_type = float
    entity = SPMUnit
    definition_period = MONTH
    label = "Texas Child Care Services countable income"
    reference = (
        "https://www.twc.texas.gov/sites/default/files/ogc/docs/rules-chapter-809-child-care-services-twc.pdf#page=28",
        "https://www.twc.texas.gov/sites/default/files/ogc/docs/fr-809-ch-rev-12-12-twc.pdf#page=21",
    )
    unit = USD
    defined_for = StateCode.TX

    def formula_2020_01_01(spm_unit, period, parameters):
        p = parameters(period).gov.states.tx.twc.ccs.income
        person = spm_unit.members
        year = period.this_year

        age = np.floor(person("age", year))
        school = person("tx_ccs_school_attendance", period)
        exclude_student_income = (
            (age >= p.student_income_exclusion.minimum_age)
            & (age <= p.student_income_exclusion.maximum_age)
            & (school != TXCCSSchoolAttendance.NONE)
            & is_household_child(person, year)
        )
        # We read the 2012 clarification as counting a teen parent's and
        # co-parent's/spouse's income on their own application. Other
        # dependent students in the family keep the exclusion.
        teen_applicant = person("tx_ccs_teen_parent_applicant", period)
        family_member = person("tx_ccs_family_member", period)
        teen_parent_member = ccs_teen_family_parents(person, period)
        count_member_income = where(
            person.spm_unit.any(teen_applicant),
            family_member & (teen_parent_member | ~exclude_student_income),
            ~exclude_student_income,
        )
        income = add(person, period, p.sources)
        return spm_unit.sum(where(count_member_income, income, 0))


def is_household_child(person, year):
    unspecified = np.asarray(dependency_unspecified(person, year), dtype=bool)
    dependent = person("is_tax_unit_dependent", year) & ~unspecified
    head_or_spouse = ccs_head_or_spouse(person, year)
    inferred_dependent = ~head_or_spouse & person.tax_unit.any(head_or_spouse)
    return dependent | (inferred_dependent & unspecified)


def _has_period_value(value, year):
    if value is None:
        return person.filled_array(False)
    if not isinstance(value, dict):
        return person.filled_array(True)
    target_year = year.start.year
    for key, item in value.items():
        if item is None:
            continue
        if key == target_year or str(key) == str(target_year):
            return person.filled_array(True)
        try:
            key_period = to_period(key)
        except Exception:
            continue
        if key_period.start.year == target_year:
            return person.filled_array(True)
    return False


def dependency_unspecified(person, year):
    # Core fills omitted rows with False when another person supplies a
    # dependency flag. Only infer a role for people who omitted theirs.
    simulation = person.simulation
    name = "is_tax_unit_dependent"
    if not has_input_for_period(simulation, name, year):
        return person.filled_array(True)
    situation = (
        getattr(simulation, "situation_input", None)
        or getattr(simulation, "_ltss_builder_input", None)
        or {}
    )
    people = situation.get("people", {})
    if not people or person.count % len(people):
        # A directly supplied array specifies a value for every person.
        return person.filled_array(False)
    omitted = [
        not _has_period_value(inputs.get(name), year) for inputs in people.values()
    ]
    if all(omitted):
        # The holder has an input for `year` (for example via set_input)
        # without matching situation_input entries, so every person was supplied.
        return person.filled_array(False)
    # Axes repeat the original people in order.
    return np.tile(omitted, person.count // len(people))
