from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.hi.dhs.tanf._home import has_relative_at_home

# Modeling assumption for units without parent information, not a legal age limit.
ASSUMED_PARENT_AGE_GAP = 12


class hi_tanf_independent_minor_parent(Variable):
    value_type = bool
    entity = Person
    label = "Hawaii TANF independent minor parent"
    definition_period = MONTH
    # HAR 17-656.1-2
    reference = (
        "https://humanservices.hawaii.gov/wp-content/uploads/2018/09/656.1.pdf#page=5"
    )
    defined_for = StateCode.HI
    documentation = (
        "A parent under 18 who heads the household or is the head's spouse. By "
        "default, there must be no other adult relative at home except a spouse. "
        "With no adult, known parent or answer for the oldest minor, that minor stands for "
        "the parent when another child is at least 12 years younger."
    )

    def formula(person, period, parameters):
        age = person("age_in_month", period)
        adult = age >= 18
        other_adults = has_relative_at_home(person, adult)
        parent = person("is_parent", period.this_year)
        simulation = person.simulation
        holder = simulation.get_holder("is_parent")
        answered = np.zeros_like(parent)
        if period.this_year in holder.get_input_periods(simulation.branch_name):
            # A situation can supply an answer for only some people.
            people = (simulation.situation_input or {}).get("people", {})
            entries = [
                str(period.this_year) in row.get("is_parent", {})
                for row in people.values()
            ]
            answered[:] = np.resize(entries, parent.shape) if any(entries) else True
        inferred_parent = (
            ~answered
            & ~person.spm_unit.any(adult | parent)
            & (age == person.spm_unit.max(age))
            & (age - person.spm_unit.min(age) >= ASSUMED_PARENT_AGE_GAP)
        )
        return (age < 18) & ~other_adults & (parent | inferred_parent)
