from policyengine_us.model_api import *


class dc_tanf_is_assistance_unit_member(Variable):
    value_type = bool
    entity = Person
    label = "Member of the DC Temporary Assistance for Needy Families (TANF) assistance unit"
    definition_period = MONTH
    reference = (
        "https://code.dccouncil.gov/us/dc/council/code/sections/4-205.15#(e)(1)",
        "https://code.dccouncil.gov/us/dc/council/code/sections/4-205.05a#(a)",
        "https://dhs.dc.gov/sites/default/files/dc/sites/dhs/page_content/attachments/ESA_Policy_Manual_Combined.pdf#page=101",
    )
    defined_for = StateCode.DC

    def formula(person, period, parameters):
        # D.C. Code 4-205.15(e)(1) excludes "an individual who receives SSI
        # benefits", a parent or a child. Reported receipt counts too, because
        # the model can work out $0 for someone who gets SSI.
        receives_ssi = (person("ssi", period) > 0) | person("receives_ssi", period)
        # General Assistance for Children has an assistance unit of its own.
        gac_child = person("dc_gac_eligible_child", period)
        # A parent is in the unit. A grown child or another relative isn't, but the
        # model counts them. For somebody without a child on their own tax return,
        # only is_parent (own_children_in_household or a parent id) tells which.
        home = person.spm_unit
        child = person("dc_pap_eligible_child", period)
        head_or_spouse = person("is_tax_unit_head_or_spouse", period)
        caretaker = head_or_spouse & person.tax_unit.any(child)
        unknown = ~child & ~caretaker & ~person("is_parent", period)
        # Until that is entered, people on SSI stay in the unit if the income of
        # either one, or the hours of the person on SSI, can change the grant.
        # Otherwise a relative's wages would count against a smaller payment.
        income = add(
            person,
            period,
            [
                "dc_tanf_earned_income_after_disregard_person",
                "dc_tanf_gross_unearned_income",
            ],
        )
        hours = person("weekly_hours_worked", period.this_year)
        matters = (receives_ssi & ((income > 0) | (hours > 0))) | (
            unknown & (income > 0)
        )
        # The same goes for child support above the disregard, if the person on
        # SSI who receives it may be no parent of the children at home.
        p = parameters(period).gov.states.dc.dhs.tanf.income.deductions
        support = add(person, period, ["child_support_received"])
        support_unknown = unknown & receives_ssi & (support > p.child_support)
        unsettled = home.any(child) & (
            (home.any(unknown & ~receives_ssi) & home.any(matters))
            | home.any(support_unknown)
        )
        return (~receives_ssi | unsettled) & ~gac_child
