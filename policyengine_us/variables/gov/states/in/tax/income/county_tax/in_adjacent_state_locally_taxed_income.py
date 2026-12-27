from policyengine_us.model_api import *


class in_adjacent_state_locally_taxed_income(Variable):
    value_type = float
    entity = TaxUnit
    label = "Indiana income earned in an adjacent out-of-state county and taxed locally there"
    documentation = (
        "Adjusted gross income earned in a county of another state that is adjacent "
        "to the Indiana county of residence and subject to an income tax imposed by "
        "a county, city, town or other local government there. For Perry County "
        "residents these are Breckinridge, Hancock and Meade Counties, Kentucky "
        "(Schedule CT-40, line 5), before the tips and overtime adjustment."
    )
    definition_period = YEAR
    unit = USD
    reference = (
        "https://iga.in.gov/laws/2026/ic/titles/6#6-3.6-8-7",
        "https://forms.in.gov/Download.aspx?id=17279#page=1",
        "https://forms.in.gov/Download.aspx?id=17336#page=53",
    )
    defined_for = StateCode.IN
