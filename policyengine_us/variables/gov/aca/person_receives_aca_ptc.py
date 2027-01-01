from policyengine_us.model_api import *


class person_receives_aca_ptc(Variable):
    value_type = bool
    entity = Person
    label = "Person receives ACA premium tax credit"
    documentation = (
        "Whether a person is in the ACA coverage family "
        "(is_aca_coverage_family_member) of a tax unit that receives a positive "
        "used premium tax credit (used_aca_ptc > 0). Includes enrolled fourth "
        "and later children covered under the policy who pay no marginal "
        "age-rated premium, and excludes enrollees outside the tax family "
        "(such as a claimable spouse)."
    )
    definition_period = YEAR
    reference = (
        "https://www.law.cornell.edu/cfr/text/26/1.36B-3#b_2",
        "https://www.cms.gov/files/document/2023-public-use-files-faqs.pdf#page=7",
    )

    def formula(person, period, parameters):
        return False

    def formula_2014(person, period, parameters):
        return person("is_aca_coverage_family_member", period) & (
            person.tax_unit("used_aca_ptc", period) > 0
        )
