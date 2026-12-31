from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.dc.dhs.tanf.dc_tanf_is_assistance_unit_member import (
    dc_tanf_parent_entries,
    dc_tanf_receives_ssi,
    dc_tanf_unrelated_child,
)


class dc_tanf_countable_disability_benefits(Variable):
    value_type = float
    entity = Person
    label = "Disability benefits counted by DC Temporary Assistance for Needy Families (TANF) and General Assistance for Children (GAC)"
    documentation = (
        "The part of disability_benefits that counts as unearned income. TANF "
        "counts it for a child, a parent and an adult who claims the children, "
        "unless the person gets SSI. It leaves out an adult who may be another "
        "relative, and two people who claim children on separate tax returns "
        "without entries that show one family. own_children_in_household or "
        "parent ids settle both. General Assistance for Children counts the "
        "child's own benefits."
    )
    unit = USD
    definition_period = MONTH
    reference = (
        "https://code.dccouncil.gov/us/dc/council/code/sections/4-205.05#(4)",
        "https://code.dccouncil.gov/us/dc/council/code/sections/4-205.15",
        # Part VI, Section 4.10 (Disability Benefits).
        "https://dhs.dc.gov/sites/default/files/dc/sites/dhs/page_content/attachments/ESA_Policy_Manual_Combined.pdf#page=261",
    )
    defined_for = StateCode.DC

    def formula(person, period, parameters):
        benefits = person("disability_benefits", period)
        if not np.any(benefits):
            return benefits
        home = person.spm_unit
        unrelated_child = dc_tanf_unrelated_child(person, period)
        related_child = person("dc_pap_eligible_child", period) & ~unrelated_child
        _, _, others_named, one_family = dc_tanf_parent_entries(
            person, period, related_child
        )
        # Another relative is in the unit only on request (4-205.15(d)), but the
        # model counts everybody at home. A relative's pension would come off the
        # family's payment, so it stays out unless the entries show a parent.
        relative = person("dc_tanf_is_possible_relative", period) | others_named
        # Two families in one home are two units, which the model pays as one.
        claims = person("is_tax_unit_head", period) & person.tax_unit.any(related_child)
        two_families = (home.sum(claims) > 1) & ~one_family
        # Without a child at home, a pregnancy makes the unit.
        filer = person("is_tax_unit_head_or_spouse", period)
        pregnant = filer & person("is_pregnant", period.this_year)
        expecting = filer & person.tax_unit.any(pregnant) & ~home.any(related_child)
        in_unit = (~relative & ~two_families) | expecting
        # An SSI recipient isn't in the unit (4-205.15(e)(1)).
        counts = (unrelated_child | in_unit) & ~dc_tanf_receives_ssi(person, period)
        return benefits * counts
