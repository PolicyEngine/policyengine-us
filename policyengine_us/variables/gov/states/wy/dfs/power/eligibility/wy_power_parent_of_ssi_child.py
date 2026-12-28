from policyengine_us.model_api import *


class wy_power_parent_of_ssi_child(Variable):
    value_type = bool
    entity = Person
    label = "Parent of a child who receives SSI under Wyoming POWER"
    definition_period = MONTH
    defined_for = StateCode.WY
    reference = (
        # Section 503, last paragraph.
        "https://dfs.wyo.gov/accordions/snap-and-power-policy-manual-500-extended-menu/",
        # W.S. 42-2-104(a) and (b).
        "https://wyoleg.gov/statutes/compress/title42.pdf#page=14",
    )

    def formula(person, period, parameters):
        year = period.this_year
        p = parameters(period).gov.hhs.tanf.cash.eligibility.age_limit
        student = person("is_in_secondary_school", year)
        age_limit = where(student, p.student, p.non_student)
        ssi_child = (person("age", year) < age_limit) & ~person(
            "wy_power_unit_member", period
        )
        filer = person("is_tax_unit_head_or_spouse", year)
        own_return = filer & person.tax_unit.any(ssi_child & ~filer)
        # A parent can also live with a child on somebody else's return.
        other_return = person("is_parent", year) & person.spm_unit.any(ssi_child)
        return own_return | other_return
