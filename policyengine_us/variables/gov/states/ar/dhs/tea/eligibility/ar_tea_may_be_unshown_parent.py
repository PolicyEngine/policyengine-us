from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ar.dhs.tea._ar_tea_family import (
    may_be_unshown_parent,
)


class ar_tea_may_be_unshown_parent(Variable):
    value_type = bool
    entity = Person
    label = "May be a parent of an Arkansas TEA child without the entries showing it"
    documentation = (
        "Somebody outside the assistance unit who is old enough to be the parent whom a "
        "child's parent ids leave out. Or a person who is older than the child and reports "
        "an own child that nothing else in the entries shows. A parent would belong to the "
        "unit. Both ids of the child settle it."
    )
    definition_period = MONTH
    defined_for = StateCode.AR
    # 20 CAR § 502-402(b)(1), PDF page 58.
    reference = "https://webftp.blr.arkansas.gov/Home/FTPDocument?path=CAR%2FParts%2F20CARpt502.pdf#page=58"

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ar.dhs.tea.eligibility
        return may_be_unshown_parent(person, period, p)
