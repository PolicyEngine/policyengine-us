from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ar.dhs.tea._ar_tea_family import (
    support_through_ssi_parent,
)


class ar_tea_child_support_through_ssi_parent(Variable):
    value_type = float
    entity = Person
    label = "Child support that a parent on SSI receives for an Arkansas TEA child"
    unit = USD
    definition_period = MONTH
    documentation = (
        "A parent on SSI is outside the assistance unit, and the parent's own income "
        "doesn't count. Child support is for the children, so the part for a child in "
        "the unit counts as that child's income. The rules don't say how to divide one "
        "payment between children. The model assumes equal parts for the parent's "
        "children under 18, and the part of a child on SSI doesn't count. To enter "
        "another division, enter each child's support on the child."
    )
    defined_for = "ar_tea_qualifying_child"
    reference = (
        # 20 CAR §§ 502-504(a) and (c)(5), PDF page 105.
        "https://webftp.blr.arkansas.gov/Home/FTPDocument?path=CAR%2FParts%2F20CARpt502.pdf#page=105",
        # 20 CAR § 502-311(a), PDF pages 43-44.
        "https://webftp.blr.arkansas.gov/Home/FTPDocument?path=CAR%2FParts%2F20CARpt502.pdf#page=43",
        # 20 CAR § 502-506(a)(1), PDF page 108.
        "https://webftp.blr.arkansas.gov/Home/FTPDocument?path=CAR%2FParts%2F20CARpt502.pdf#page=108",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ar.dhs.tea
        if not p.payment_standard.excludes_ssi_recipients:
            return 0
        support = person("child_support_received", period)
        return support_through_ssi_parent(person, period, support, p.eligibility)
