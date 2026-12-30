from policyengine_us.model_api import *
from policyengine_us.variables.gov.usda.snap.income.deductions.shelter.snap_energy_assistance_helpers import (
    own_entries,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    is_parent_of_child_in_spm_unit,
)


class al_ccsp_outside_family(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    default_value = False
    label = "Adult documented as outside the Alabama CCSP family"
    documentation = (
        "Set only for a nonparticipating adult outside the program family. "
        "Leave false for caregivers acting in place of parents and for unknown roles."
    )
    defined_for = StateCode.AL
    reference = "https://dhr.alabama.gov/wp-content/uploads/2023/04/2025-2027-CCDF-State-Plan-with-Approval-Letter.pdf#page=26"


def outside_family(person, period):
    marked = person("al_ccsp_outside_family", period)
    if not np.any(marked):
        return marked
    year = period.this_year
    child = person("is_child", year)
    caregiver = is_parent_of_child_in_spm_unit(person, year, child) | person(
        "is_grandparent_raising_grandchild", year
    )
    spouse = (person.marital_unit.nb_persons() == 2) & person.marital_unit.any(
        caregiver
    )
    return marked & ~child & ~caregiver & ~spouse


def assessed(spm_unit, name, period):
    # Core pads other families with zeros when only one reports an assessment.
    if not has_input_for_period(spm_unit.simulation, name, period):
        return False
    rows = own_entries(spm_unit, name, [period])
    if rows is None:  # A direct array covers every family.
        return True
    return np.array([value is not None for (value,) in rows])


def family_size(spm_unit, period):
    year = period.this_year
    excluded = spm_unit.sum(outside_family(spm_unit.members, period))
    return where(
        assessed(spm_unit, "spm_unit_size", year),
        spm_unit("spm_unit_size", year),
        spm_unit.nb_persons() - excluded,
    )


def annual_income_cents(spm_unit, period, parameters):
    person = spm_unit.members
    sources = parameters(period).gov.states.al.dhr.ccsp.income.countable_income.sources
    cents = np.zeros(person.count, dtype=np.float64)
    for source in sources:
        if source in ("ssi", "al_ssp"):
            monthly = person(source, period).astype(np.float64)
            cents += np.rint(monthly * 100) * MONTHS_IN_YEAR
        else:
            annual = person(source, period.this_year).astype(np.float64)
            cents += np.rint(annual * 100)
    return spm_unit.sum(where(outside_family(person, period), 0, cents))


class al_ccsp_countable_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Alabama CCSP countable monthly gross income"
    definition_period = MONTH
    unit = USD
    defined_for = StateCode.AL
    reference = "https://dhr.alabama.gov/wp-content/uploads/2023/04/2025-2027-CCDF-State-Plan-with-Approval-Letter.pdf#page=26"

    def formula(spm_unit, period, parameters):
        return annual_income_cents(spm_unit, period, parameters) / (
            100 * MONTHS_IN_YEAR
        )
