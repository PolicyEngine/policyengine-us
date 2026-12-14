from policyengine_us.model_api import *


class ga_tanf_unborn_children_in_unit(Variable):
    value_type = int
    entity = SPMUnit
    label = "Georgia TANF unborn children in the assistance unit"
    definition_period = MONTH
    reference = (
        "https://pamms.dhs.ga.gov/dfcs/tanf/1205/",
        "https://pamms.dhs.ga.gov/dfcs/tanf/_attachments/cover-letter-mt-72.pdf#page=1",
        # O.C.G.A. 1-2-1(d), as amended by 2019 House Bill 481: an unborn
        # child is included in population based determinations.
        "https://www.legis.ga.gov/api/legislation/document/20192020/187013#page=3",
    )
    defined_for = StateCode.GA

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.ga.dfcs.tanf.assistance_unit
        person = spm_unit.members
        member = person("ga_tanf_is_assistance_unit_member", period)
        head_or_spouse = person("is_tax_unit_head_or_spouse", period.this_year)
        unborn = person("current_pregnancies", period.this_year)
        # Section 1205: the unit includes a pregnant member's unborn
        # children. It leaves out the unborn child of an ineligible
        # pregnant person only when she is not the head of household, so
        # the unborn child of a head or spouse outside the unit counts.
        in_unit = spm_unit.sum(unborn * (member | head_or_spouse))
        return in_unit * p.unborn_child_counted
