from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ca.ca_foster_care_minor_dependent import (
    dependent_status,
)
from policyengine_us.variables.gov.states.ca.ca_foster_care_placement_type import (
    effective_placement,
    allows_dependent_payment,
)


class ca_la_expectant_parent_payment_eligible(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    reference = (
        "https://leginfo.legislature.ca.gov/faces/codes_displaySection.xhtml?lawCode=WIC&sectionNum=11465.",
        "https://www.cdss.ca.gov/Portals/9/Additional-Resources/Letters-and-Notices/ACLs/2021/21-123.pdf",
        "https://cdss.ca.gov/Portals/9/Additional-Resources/Letters-and-Notices/CFLs/2022/21-22_74.pdf#page=3",
    )
    label = "Eligible for the California expectant parent payment"
    defined_for = StateCode.CA

    def formula(person, period, parameters):
        pregnancy_month = person("current_pregnancy_month", period)
        cdss = parameters(period).gov.states.ca.cdss
        p = cdss.expectant_parent_payment
        eligible_based_on_pregnancy_month = (
            pregnancy_month >= p.pregnancy_month.min
        ) & (pregnancy_month <= p.pregnancy_month.max)
        placement = effective_placement(person, period, parameters, infant=False)
        dependent = dependent_status(person, period, parameters)
        return (
            p.in_effect
            & dependent
            & allows_dependent_payment(placement, cdss.infant_supplement.arc_eligible)
            & eligible_based_on_pregnancy_month
        )
