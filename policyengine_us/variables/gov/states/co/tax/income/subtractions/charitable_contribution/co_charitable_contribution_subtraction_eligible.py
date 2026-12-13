from policyengine_us.model_api import *


class co_charitable_contribution_subtraction_eligible(Variable):
    value_type = bool
    entity = TaxUnit
    label = "Eligible for the Colorado charitable contribution subtraction"
    definition_period = YEAR
    reference = (
        "https://tax.colorado.gov/sites/tax/files/documents/DR0104AD_2022.pdf#page=1",
        "https://tax.colorado.gov/sites/tax/files/documents/DR_104_Book_2022.pdf#page=12",
        "https://www.sos.state.co.us/CCR/GenerateRulePdf.do?fileName=1+CCR+201-2&ruleVersionId=11214#page=15",
        "https://www.sos.state.co.us/CCR/GenerateRulePdf.do?fileName=1%20CCR%20201-2&ruleVersionId=12424#page=23",
        # 1 CCR 201-2, Rule 39-22-104(4)(m)(1)
    )
    defined_for = StateCode.CO

    def formula(tax_unit, period, parameters):
        filing_status = tax_unit("filing_status", period)
        joint = filing_status == filing_status.possible_values.JOINT
        person = tax_unit.members
        head = person("is_tax_unit_head", period)
        joint_spouse = tax_unit.project(joint) & person("is_tax_unit_spouse", period)
        dependent = person("is_tax_unit_dependent", period)
        one_person = tax_unit.nb_persons() == 1
        filers = ((head | joint_spouse) & ~dependent) | tax_unit.project(one_person)
        missing_head = ~tax_unit.any(head) & ~one_person
        if missing_head.any():
            # Match the federal non-itemizer deduction's fallback for unassigned filers.
            candidates = tax_unit.project(missing_head) & ~joint_spouse
            simulation = person.simulation
            holder = simulation.get_holder("is_tax_unit_dependent")
            if not holder.is_derived(period, simulation.branch_name):
                candidates &= ~dependent
            filers |= person.get_rank(tax_unit, -person("age", period), candidates) == 0

        # Rule (1)(a) excludes filers claimable as dependents, even if
        # they qualify for a limited federal standard deduction.
        claimable = person("claimable_as_dependent_on_another_return", period)
        dependent_elsewhere = tax_unit.any(filers & claimable)
        # Rule (1)(b) excludes separate filers whose spouse itemizes.
        spouse_itemizes = (filing_status == filing_status.possible_values.SEPARATE) & (
            tax_unit("separate_filer_itemizes", period)
        )
        return (
            ~tax_unit("tax_unit_itemizes", period)
            & ~dependent_elsewhere
            & ~spouse_itemizes
        )
