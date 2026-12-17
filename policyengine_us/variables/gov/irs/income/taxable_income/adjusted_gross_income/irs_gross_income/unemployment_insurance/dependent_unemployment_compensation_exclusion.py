from policyengine_us.model_api import *


class dependent_unemployment_compensation_exclusion(Variable):
    value_type = float
    entity = Person
    label = "Unemployment excluded from dependent gross income for an ancestor"
    documentation = """
    IRC 85(c) applies to all qualifying recipients. The dependent gross
    income calculation currently implements it only for identified parents
    and grandparents, who must qualify through the relative income test.
    """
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
        ancestor = person("is_parent_or_grandparent_of_filer_or_spouse", period)
        if not np.any(ancestor):
            return 0
        # The claimant's filing status depends on the relative income test.
        # Use only the dependent's own return to apply the 2020 exclusion.
        lives_with_spouse = person("dependent_lives_with_spouse", period)
        cutoff = where(lives_with_spouse, p.cutoff["SEPARATE"], p.cutoff["SINGLE"])
        eligible = person("dependent_taxable_uc_agi", period) < cutoff
        received = person("total_unemployment_compensation", period)
        return (ancestor & eligible) * min_(max_(0, received), p.amount)
