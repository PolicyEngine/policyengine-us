from policyengine_us.model_api import *


class is_inferred_minor_federal_filer(Variable):
    value_type = bool
    entity = Person
    label = "Inferred minor filer for federal return calculations"
    definition_period = YEAR
    documentation = (
        "Identifies the oldest available minor on a return with no adult or "
        "supplied head. This does not change the tax-unit roles used by "
        "benefit programs."
    )

    def formula(person, period, parameters):
        tax_unit = person.tax_unit
        head = person("is_tax_unit_head", period)
        spouse = person("is_tax_unit_spouse", period)
        dependent = person("is_tax_unit_dependent", period)
        adult = ~person("is_child", period)
        candidates = ~tax_unit.any(head | adult) & ~spouse & dependent
        if not candidates.any():
            return candidates

        # Read the calculated roles above so late inputs invalidate this result.
        simulation = person.simulation
        if has_input_for_period(
            simulation, "is_tax_unit_head", period
        ) or has_input_for_period(simulation, "is_tax_unit_dependent", period):
            return np.zeros_like(candidates)

        # Person order within the tax unit breaks equal-age ties.
        age = person("age", period)
        return person.get_rank(tax_unit, -age, candidates) == 0
