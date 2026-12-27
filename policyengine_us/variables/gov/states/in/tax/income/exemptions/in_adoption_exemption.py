from policyengine_us.model_api import *


class in_adoption_exemption(Variable):
    value_type = float
    entity = TaxUnit
    label = "Indiana adoption exemption"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://iga.in.gov/laws/2026/ic/titles/6#6-3-1-3.5",  # (a)(5)(D)
        "https://www.in.gov/dor/files/ib117.pdf#page=5",
        "https://forms.in.gov/Download.aspx?id=17311#page=1",
    )
    defined_for = StateCode.IN

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states["in"].tax.income.exemptions.adoption
        person = tax_unit.members
        qualifying_child = person("in_is_qualifying_dependent_child", period)
        adopted = person("in_is_adopted_child_of_filer", period)
        # The amount is in addition to the additional dependent child
        # exemption (including the first-year amount) for the same child.
        count = tax_unit.sum(qualifying_child & adopted)
        return p.in_effect * count * p.amount
