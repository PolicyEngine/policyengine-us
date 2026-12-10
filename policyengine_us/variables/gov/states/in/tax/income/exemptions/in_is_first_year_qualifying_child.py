from policyengine_us.model_api import *


class in_is_first_year_qualifying_child(Variable):
    value_type = bool
    entity = Person
    label = "Indiana first-year qualifying dependent child for the additional exemption"
    definition_period = YEAR
    reference = (
        "https://iga.in.gov/laws/2024/ic/titles/6#6-3-1-3.5",  # (a)(5)(A)
        "https://www.in.gov/dor/files/ib117.pdf#page=4",
    )
    defined_for = StateCode.IN

    def formula(person, period, parameters):
        p = (
            parameters(period)
            .gov.states["in"]
            .tax.income.exemptions.additional.first_year
        )
        qualifying_child = person("in_is_qualifying_dependent_child", period)
        # The larger amount applies in the first taxable year in which any
        # taxpayer could claim the additional exemption for the child. The
        # model has no record of earlier claims, so a child under one at the
        # end of the year, born during the year, stands in for that first
        # year. Other first years, such as some adoptions, come from an input.
        born_this_year = person("age", period) < 1
        other_reason = person("in_is_first_year_child_other_reason", period)
        return p.in_effect & qualifying_child & (born_this_year | other_reason)
