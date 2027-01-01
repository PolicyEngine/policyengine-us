from policyengine_us.model_api import *
from policyengine_us.tools.cash_assets import cash_assets_without
from policyengine_us.variables.gov.states.mo.dss.tanf.assistance_unit._mo_tanf_parent_links import (
    non_parent_caretaker,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    has_parent_ids,
)


class mo_tanf_countable_resources(Variable):
    value_type = float
    entity = SPMUnit
    label = "Missouri TANF countable resources"
    unit = USD
    definition_period = MONTH
    quantity_type = STOCK
    reference = (
        "https://www.law.cornell.edu/regulations/missouri/13-CSR-40-2-310",
        "https://dssmanuals.mo.gov/temporary-assistance-case-management/0210-005-10/",
        "https://dssmanuals.mo.gov/temporary-assistance-case-management/0210-005-35/",
        "https://revisor.mo.gov/main/OneSection.aspx?section=208.026",
    )
    defined_for = StateCode.MO

    def formula(spm_unit, period, parameters):
        # Per DSS Manual 0210.005.10, an SSI participant's resources are
        # excluded along with their needs and income ("Exclude the
        # expenses, income, and resources"). The excluded people's share is
        # subtracted from the unit aggregate rather than the total being
        # rebuilt from person-level values, so households that supply only
        # the spm_unit_cash_assets aggregate keep the aggregate behavior;
        # the exclusion activates when assets are attributed to people
        # through the person-level components of spm_unit_cash_assets.
        person = spm_unit.members
        excluding_benefit = person("mo_tanf_receives_excluding_benefit", period)
        # 13 CSR 40-2.310(3) counts the resources of a needy non-parent
        # caretaker relative or legal guardian only "if included in the
        # grant" (DSS Manual 0210.005.35: "If an NPCR is found to be needy
        # and is included in the assistance group, count the NPCR's
        # resources"). The caretaker's spouse is not a listed member, so
        # their resources are excluded in every case.
        npcr_family = person("mo_tanf_non_parent_caretaker_budget_member", period)
        member = person("mo_tanf_is_assistance_unit_member", period)
        # The same holds for a marked caretaker, and that caretaker's spouse,
        # when a parent in the home replaces them or they can't be paid. The
        # spouse can file separately.
        dependent_child = person("mo_tanf_dependent_child", period)
        marked = non_parent_caretaker(person, period, dependent_child)
        # A parent's or stepparent's savings count, so a couple whose unmarked
        # spouse is a parent is not a caretaker couple. An unmarked head or
        # spouse is presumed to be a parent of a child without parent ids, as
        # in mo_tanf_non_parent_caretaker.
        year = period.this_year
        unknown_child = dependent_child & ~has_parent_ids(person, year)
        presumed_parent = (
            person("is_tax_unit_head_or_spouse", year)
            & ~person("is_tax_unit_dependent", year)
            & person.tax_unit.any(unknown_child)
        )
        parent = person("mo_tanf_is_parent_of_dependent_child", year)
        with_parent = person.marital_unit.any(
            (parent | member | presumed_parent) & ~marked
        )
        marked_couple = person.marital_unit.any(marked) & ~with_parent
        # RSMo 208.026(7) disregards a new spouse's assets for six months.
        new_spouse = person("mo_tanf_new_spouse_income_and_assets_disregarded", period)
        excluded = (
            excluding_benefit | new_spouse | ((npcr_family | marked_couple) & ~member)
        )
        # This component list must mirror spm_unit_cash_assets.adds: the
        # subtraction assumes the person-level components sum to the unit
        # aggregate, so a divergence would under- or over-subtract.
        return cash_assets_without(
            spm_unit,
            year,
            excluded,
            ["bank_account_assets", "stock_assets", "bond_assets"],
        )
