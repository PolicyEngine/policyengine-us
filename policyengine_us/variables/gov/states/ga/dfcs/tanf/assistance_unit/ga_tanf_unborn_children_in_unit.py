from policyengine_us.model_api import *


class ga_tanf_unborn_children_in_unit(Variable):
    value_type = int
    entity = SPMUnit
    label = "Georgia TANF unborn children in the assistance unit"
    definition_period = MONTH
    reference = (
        "https://pamms.dhs.ga.gov/dfcs/tanf/1205/",
        "https://pamms.dhs.ga.gov/dfcs/tanf/1310/",
        "https://pamms.dhs.ga.gov/dfcs/tanf/1392/",
        "https://pamms.dhs.ga.gov/dfcs/tanf/_attachments/cover-letter-mt-72.pdf#page=1",
        # PDF pages 1-2
        "https://pamms.dhs.ga.gov/dfcs/tanf/_attachments/cover-letter-mt-79.pdf#page=1",
        # O.C.G.A. 1-2-1(d), as amended by 2019 House Bill 481: an unborn
        # child is included in population based determinations.
        "https://www.legis.ga.gov/api/legislation/document/20192020/187013#page=3",
    )
    defined_for = StateCode.GA

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.ga.dfcs.tanf.assistance_unit
        person = spm_unit.members
        unborn = person("current_pregnancies", period.this_year)
        if p.ineligible_non_head_unborn_child_excluded:
            # MT 79 added this exclusion in February 2025. Use the tax
            # unit head and spouse as proxies for the head of household.
            member = person("ga_tanf_is_assistance_unit_member", period)
            head_or_spouse = person("is_tax_unit_head_or_spouse", period.this_year)
            # Sections 1205 and 1392 treat SSI receipt separately from
            # ineligibility. A separate citizenship failure still applies.
            receives_ssi = (person("ssi", period) > 0) | person("receives_ssi", period)
            meets_citizenship = person(
                "ga_tanf_immigration_status_eligible_person", period
            )
            ssi_only = receives_ssi & meets_citizenship
            # Someone left out because her own child is not deprived is not
            # the head of household.
            left_out = person("ga_tanf_is_deprivation_excluded", period)
            unborn = unborn * (member | ((head_or_spouse | ssi_only) & ~left_out))
        return spm_unit.sum(unborn) * p.unborn_child_counted
