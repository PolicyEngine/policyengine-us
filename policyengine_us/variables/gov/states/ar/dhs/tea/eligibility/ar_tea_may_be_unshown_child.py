from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ar.dhs.tea._ar_tea_family import (
    may_be_unshown_child,
)


class ar_tea_may_be_unshown_child(Variable):
    value_type = bool
    entity = Person
    label = "May be a child of an Arkansas TEA family without the entries showing it"
    documentation = (
        "Somebody under 18 outside the assistance unit, mostly with a return of their "
        "own. If the parent or caretaker in the unit is responsible for them, they belong "
        "to it. An id that names the parent, the parent's number of own children or a "
        "place on the caretaker's return shows that. If nobody in the home is responsible "
        "for them, enter false."
    )
    definition_period = MONTH
    defined_for = StateCode.AR
    reference = (
        # 20 CAR § 502-402(b)(3), PDF page 58.
        "https://webftp.blr.arkansas.gov/Home/FTPDocument?path=CAR%2FParts%2F20CARpt502.pdf#page=58",
        # 20 CAR § 502-402(f)(3)(B), PDF page 59.
        "https://webftp.blr.arkansas.gov/Home/FTPDocument?path=CAR%2FParts%2F20CARpt502.pdf#page=59",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ar.dhs.tea.eligibility
        return may_be_unshown_child(person, period, p)
