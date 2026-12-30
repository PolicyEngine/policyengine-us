from policyengine_us.model_api import *
from policyengine_us.tools.parameters import FIRST_MODELED_YEAR
from policyengine_us.variables.gov.states.dc.dhs.gac.dc_gac_countable_resources import (
    dc_cash_assets,
)
from policyengine_us.variables.gov.states.dc.dhs.tanf.dc_tanf_countable_resources import (
    deemed_savings_mask,
)
from policyengine_us.variables.gov.states.dc.dhs.tanf.dc_tanf_is_assistance_unit_member import (
    dc_tanf_receives_ssi,
    dc_tanf_unrelated_child,
)
from policyengine_us.variables.gov.states.dc.dhs.tanf.income.dc_tanf_countable_income import (
    deemed_parent_wages,
)
from policyengine_us.variables.gov.states.dc.dhs.tanf.eligibility.dc_tanf_resources_eligible import (
    meets_dc_resource_limit,
)


class dc_tanf_is_working(Variable):
    value_type = bool
    entity = Person
    label = "Person is working under the work requirement for DC Temporary Assistance for Needy Families (TANF)"
    definition_period = MONTH
    reference = (
        "https://code.dccouncil.gov/us/dc/council/code/sections/4-205.19b",
        "https://code.dccouncil.gov/us/dc/council/code/sections/4-205.19b#(a)(2)",
    )
    defined_for = StateCode.DC

    def formula(person, period, parameters):
        p = parameters(period).gov.states.dc.dhs.tanf.work_requirement.required_hours
        weekly_hours_worked = person("weekly_hours_worked", period.this_year)
        age = person("age_in_month", period)
        # For single parent with a child under 6, work 20 hours pr week
        # For single parent with a child at 6 or older, work 30 hours pr week
        spm_unit = person.spm_unit
        is_youngest_member = person.get_rank(spm_unit, age, spm_unit) == 0
        youngest_age = spm_unit.sum(is_youngest_member * age)
        # For 2-parent, work 35 hours pr week (combined)
        # Or 55 hours per week if family receives federally-funded childcare and
        # no adult has a disability (not modeled)
        # A parent on SSI isn't in the TANF unit. So for the other parent, a parent
        # on SSI counts neither as a second parent nor for the hours. Someone who
        # is no parent, such as a grown child, is tested on the hours of all
        # parents in the home, on SSI or not.
        is_parent = person("is_tax_unit_head_or_spouse", period)
        is_member = person("dc_tanf_is_assistance_unit_member", period)
        is_parent_in_unit = is_parent & is_member
        # For a parent who is alone in the unit because of that, an unrelated child
        # at home doesn't count as a young child once the family is enrolled.
        applicant = ~spm_unit("is_tanf_enrolled", period)
        only_parent = is_parent_in_unit & (
            spm_unit.sum(is_parent) > spm_unit.sum(is_parent_in_unit)
        )
        unrelated_child = dc_tanf_unrelated_child(person, period)
        youngest_own_age = spm_unit.min(where(unrelated_child, np.inf, age))
        single_parent_requirement = weekly_hours_worked >= p.single_parent.amount.calc(
            where(only_parent & ~applicant, youngest_own_age, youngest_age)
        )
        parents = where(
            is_parent, spm_unit.sum(is_parent_in_unit), spm_unit.sum(is_parent)
        )
        combined_parent_hours = where(
            is_parent,
            spm_unit.sum(is_parent_in_unit * weekly_hours_worked),
            spm_unit.sum(is_parent * weekly_hours_worked),
        )
        two_parent_requirement = combined_parent_hours >= p.two_parents.amount
        if period.start.year < FIRST_MODELED_YEAR:
            # The original hours test needs neither savings nor grant amounts.
            return where(
                parents > 1,
                two_parent_requirement,
                weekly_hours_worked >= p.single_parent.amount.calc(youngest_age),
            )
        # The Code asks an applicant for no hours of work (4-205.19b(a)(2)). So the
        # hours of all parents at home, on SSI or not, are still enough before the
        # family is enrolled. But savings of a parent on SSI count (4-205.11(b)), and
        # a family that is over the limit with them gets nothing.
        all_parents_work = (spm_unit.sum(is_parent) > 1) & (
            spm_unit.sum(is_parent * weekly_hours_worked) >= p.two_parents.amount
        )
        outside_on_ssi = is_parent & ~is_member & dc_tanf_receives_ssi(person, period)
        accounts = dc_cash_assets(person, period)
        savings = spm_unit("dc_tanf_countable_resources", period) + spm_unit.sum(
            accounts * (outside_on_ssi & ~deemed_savings_mask(person, period, accounts))
        )
        within_limit = meets_dc_resource_limit(
            spm_unit, period, parameters, is_member, savings
        )
        # A separate filer claiming only an unrelated child cannot use
        # the SSI parent's hours without evidence of shared parenthood.
        separate_filer = (
            is_parent_in_unit
            & person.tax_unit.any(unrelated_child)
            & person("dc_tanf_is_possible_relative", period)
        )
        all_parents_work = all_parents_work & ~spm_unit.any(separate_filer)
        deemed = spm_unit.sum(deemed_parent_wages(person, period, parameters))
        affordable = deemed <= spm_unit("dc_tanf_standard_payment", period)
        return where(
            parents > 1,
            two_parent_requirement,
            single_parent_requirement,
        ) | (applicant & is_parent & all_parents_work & within_limit & affordable)
