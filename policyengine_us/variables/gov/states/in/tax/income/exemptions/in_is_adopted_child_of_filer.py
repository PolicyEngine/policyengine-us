from policyengine_us.model_api import *


class in_is_adopted_child_of_filer(Variable):
    value_type = bool
    entity = Person
    label = "Adopted child of a filer for the Indiana adopted child exemption"
    documentation = (
        "Whether the person is an adopted child of the head or, on a joint "
        "return, the spouse, by an adoption finalized before the end of the "
        "year. The year of adoption does not matter. Defaults to "
        "adopted_this_year; set this to true for a child adopted in an "
        "earlier year. Set it to false when no filer on this return is an "
        "adoptive parent, such as a biological parent who files separately "
        "from the stepparent who adopted the child."
    )
    definition_period = YEAR
    reference = (
        "https://iga.in.gov/laws/2026/ic/titles/6#6-3-1-3.5",  # (a)(5)(D)(i)
        "https://www.in.gov/dor/files/ib117.pdf#page=5",
        "https://forms.in.gov/Download.aspx?id=17336#page=26",
    )
    defined_for = StateCode.IN

    def formula(person, period, parameters):
        return person("adopted_this_year", period)
