from policyengine_us.model_api import *


class is_ssi_eligible_spouse(Variable):
    value_type = bool
    entity = Person
    label = "Is an SSI-eligible spouse"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://uscode.house.gov/us/usc/t42/s1382c/#b",
        "https://www.law.cornell.edu/cfr/text/20/416.1801#c",
    )

    def formula(person, period, parameters):
        # The joint claim tests both spouses' age, blindness or disability
        # and citizenship or qualified-noncitizen status before this role test.
        # A married couple with no tax-unit spouse role has no member
        # carrying the eligible-spouse label.
        spouse = person("is_tax_unit_spouse", period)
        return spouse & person("ssi_claim_is_joint", period)
