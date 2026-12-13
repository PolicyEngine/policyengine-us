from policyengine_us.model_api import *


class de_tanf_due_month_pregnant(Variable):
    value_type = bool
    entity = Person
    label = "Pregnant in the Delaware TANF due month"
    definition_period = MONTH
    reference = "https://archive.regulations.delaware.gov/AdminCode/title16/Department%20of%20Health%20and%20Social%20Services/Division%20of%20Social%20Services/Delaware%20Social%20Services%20Manual/3000.pdf#page=39"
    defined_for = StateCode.DE

    def formula(person, period, parameters):
        simulation = person.simulation
        if not has_input_for_period(simulation, "current_pregnancy_month", period):
            return False
        if has_input_for_period(
            simulation, "is_person_demographic_tanf_eligible", period
        ):
            return False

        p = parameters(period).gov.states.de.dhss.tanf.eligibility
        return person("is_pregnant", period.this_year) & (
            person("current_pregnancy_month", period) >= p.pregnancy_month
        )
