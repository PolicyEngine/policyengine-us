from policyengine_us.model_api import *


def _separate_spouses(person, period):
    unit = person.marital_unit
    status = person.tax_unit("filing_status", period)
    separate_head = person("is_tax_unit_head", period) & (
        status == status.possible_values.SEPARATE
    )
    home = person.household.reference_entity.members_entity_id
    returns = person.tax_unit.reference_entity.members_entity_id
    # Core also infers pairs solely from SEPARATE status. Only a supplied
    # membership or affirmative cohabitation confirms a shared claim.
    sim = person.simulation
    situation = sim.situation_input or getattr(sim, "_ltss_builder_input", None) or {}
    listed = situation.get("marital_units") is not None
    together = unit.any(person.tax_unit("cohabitating_spouses", period))
    return (
        (unit.nb_persons() == 2)
        & (unit.sum(separate_head) == 2)
        & (unit.min(home) == unit.max(home))
        & (unit.min(returns) != unit.max(returns))
        & ~unit("marital_unit_lived_apart", period)
        & (listed | together)
    )


def _personal_exception(person, period, p):
    age = person("age", period.this_year)
    filing_status = person.tax_unit("filing_status", period)
    widowed = person("is_surviving_spouse", period) | (
        filing_status == filing_status.possible_values.SURVIVING_SPOUSE
    )
    widow_eligible = (age >= p.widow_age_threshold) & widowed
    disabled_eligible = (age >= p.disability_age_threshold) & person(
        "is_permanently_and_totally_disabled", period
    )
    return widow_eligible | disabled_eligible


class pa_property_tax_or_rent_rebate_claimant_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Qualifying claimant for the Pennsylvania Property Tax/Rent Rebate"
    definition_period = YEAR
    defined_for = StateCode.PA
    # Taxpayer Relief Act, section 1303, definition of claimant
    reference = "https://www.legis.state.pa.us/WU01/LI/LI/US/HTM/2006/1/0001..HTM"

    def formula(person, period, parameters):
        p = parameters(period).gov.states.pa.tax.property.property_tax_or_rent_rebate
        head_or_spouse = person("is_tax_unit_head_or_spouse", period)
        age = person("age", period.this_year)
        age_eligible = person.tax_unit.any(head_or_spouse & (age >= p.age_threshold))
        age_eligible |= _separate_spouses(person, period) & person.marital_unit.any(
            age >= p.age_threshold
        )
        return head_or_spouse & (age_eligible | _personal_exception(person, period, p))
