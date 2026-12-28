from policyengine_us.model_api import *


class ma_tafdc_eligible_infant(Variable):
    value_type = bool
    entity = Person
    label = "Massachusetts Temporary Assistance for Families with Dependent Children (TAFDC) eligible infant"
    definition_period = YEAR
    reference = (
        "https://www.mass.gov/doc/chapter-705-related-benefits-0/download#page=9"
    )
    defined_for = StateCode.MA

    def formula(person, period, parameters):
        # Monthly age is used to determine the age of the infant
        age = person("age_in_month", period)
        p = parameters(period).gov.states.ma.dta.tcap.tafdc.eligibility.age_limit
        related = person("ma_tafdc_caretaker_relationship_eligible", period)
        return (age < p.infant) & related
