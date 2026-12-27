from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ca.cdss.tanf.cash.eligibility._parents import (
    calworks_parents,
)


class ca_tanf_has_other_adult(Variable):
    value_type = bool
    entity = SPMUnit
    label = "CalWORKs unit counts an adult who isn't a child's parent or that parent's spouse"
    documentation = (
        "The model counts everyone in the family unit who isn't on SSI. The manual "
        "leaves out a grandparent, a grown child or a friend of the parent (MPP "
        "82-820.3), and the father of an unborn child without another child in the "
        "unit (MPP 82-832.1(c)). So the maximum aid payment of such a unit is too "
        "high already. Its grant doesn't get an increase during the year. Parent ids "
        "name the parents. Without ids, the only adult or married couple in the "
        "child's tax unit counts as the parents. Two unmarried parents need ids. If "
        "only their ages suggest a couple and the two are at least 15 years apart, one "
        "can be the other's parent, so that unit counts another adult too. So does one "
        "in which the two have the same parent id: they are siblings."
    )
    definition_period = YEAR
    defined_for = StateCode.CA
    reference = (
        "https://www.cdss.ca.gov/ord/entres/getinfo/pdf/23EAS.pdf#page=16",
        "https://www.cdss.ca.gov/ord/entres/getinfo/pdf/23EAS.pdf#page=20",
        "https://www.cdss.ca.gov/ord/entres/getinfo/pdf/23EAS.pdf#page=25",
    )

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        adult, parent, may_be_parent = calworks_parents(spm_unit, period, parameters)
        is_member = person("ca_tanf_is_assistance_unit_member", period)
        return spm_unit.any(adult & (is_member | may_be_parent) & ~parent)
