from policyengine_us.model_api import *


class tx_ccs_eligible_child(Variable):
    value_type = bool
    entity = Person
    label = "Texas CCS eligible child"
    definition_period = MONTH
    reference = "https://www.twc.texas.gov/sites/default/files/ogc/docs/rules-chapter-809-child-care-services-twc.pdf#page=24"
    defined_for = StateCode.TX

    def formula(person, period, parameters):
        is_dependent = person("is_tax_unit_dependent", period)
        # The children of a teen applicant are household dependents.
        teen_applicant = person("tx_ccs_teen_parent_applicant", period)
        teen_family = person.spm_unit.any(teen_applicant)
        child_in_family = where(
            teen_family, ~person.marital_unit.any(teen_applicant), is_dependent
        )
        in_family = person("tx_ccs_family_member", period)
        immigration_status_eligible = person(
            "is_citizen_or_legal_immigrant", period.this_year
        )
        return (
            ccs_child_age_eligible(person, period, parameters)
            & in_family
            & child_in_family
            & immigration_status_eligible
        )


def ccs_child_age_eligible(person, period, parameters):
    p = parameters(period).gov.states.tx.twc.ccs.age_threshold
    age = person("age", period.this_year)
    is_disabled = person("is_disabled", period)
    return age < where(is_disabled, p.disabled_child, p.child)
