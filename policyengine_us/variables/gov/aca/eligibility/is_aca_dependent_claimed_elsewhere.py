from policyengine_us.model_api import *


class is_aca_dependent_claimed_elsewhere(Variable):
    value_type = bool
    entity = Person
    label = "Listed ACA dependent claimed by another tax unit"
    definition_period = YEAR
    reference = "https://www.law.cornell.edu/cfr/text/26/1.36B-1#d_2"
    documentation = (
        "A listed dependent who is not a filer on this return and whose "
        "medicaid_claiming_tax_unit_id identifies another return in the "
        "simulation. Exclude this person from the listing return's "
        "premium tax credit family size and income "
        "while retaining their enrollment and premiums."
    )

    # The test of who has to file starts with the 2015 parameters.
    def formula_2015(person, period, parameters):
        return (
            person("is_tax_unit_dependent", period)
            & person("is_aca_tax_family_member", period)
            & ~person("is_aca_filer", period)
            & person("medicaid_has_known_claiming_tax_unit", period)
            & (
                person("medicaid_claiming_tax_unit_id", period)
                != person.tax_unit("tax_unit_id", period)
            )
        )
