from policyengine_us.model_api import *


class dependent_unemployment_compensation_exclusion(Variable):
    value_type = float
    entity = Person
    label = "Unemployment compensation excluded on a dependent's own return"
    definition_period = YEAR
    unit = USD
    defined_for = "is_tax_unit_dependent"
    reference = (
        "https://www.law.cornell.edu/uscode/text/26/85#c",
        "https://www.irs.gov/pub/irs-prior/i1040gi--2020.pdf#page=88",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.irs.unemployment_compensation.exemption
        if not p.amount:
            return 0
        # The claimant's filing status depends on the relative income test.
        # Use only the dependent's own return to apply the 2020 exclusion.
        lives_with_spouse = person("dependent_lives_with_spouse", period)
        cutoff = where(lives_with_spouse, p.cutoff["SEPARATE"], p.cutoff["SINGLE"])
        eligible = person("dependent_taxable_uc_agi", period) < cutoff
        received = person("total_unemployment_compensation", period)
        return eligible * min_(max_(0, received), p.amount)
