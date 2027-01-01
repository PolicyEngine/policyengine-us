from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.nh.dhhs.ssp._nh_ssp_couple import (
    nh_ssp_spouse,
    spouse_value,
)


class nh_ssp_countable_income(Variable):
    value_type = float
    entity = Person
    label = "New Hampshire adult assistance group countable income"
    definition_period = MONTH
    unit = USD
    defined_for = StateCode.NH
    reference = "https://gc.nh.gov/rules/state_agencies/he-w600.html"
    documentation = "Income for the whole assistance group; a couple shares one grant."

    def formula(person, period, parameters):
        p = parameters(period).gov.states.nh.dhhs.ssp
        spouse = nh_ssp_spouse(person, period)
        couple = spouse >= 0
        size = person("nh_ssp_assistance_group_size", period)
        # A group larger than the person and any spouse includes an essential person.
        essential = size > 1 + couple
        eligible = person("nh_ssp_eligible", period)
        both_applicants = eligible & spouse_value(eligible, spouse, False)
        # NOTE: He-W 654.02(c)(1) and 601.04(m) count wages "prior to payroll
        # deductions", and He-W 600 excludes no cafeteria-plan salary reduction,
        # so pre-tax health premiums stay in the state's wage count. Federal SSI
        # excludes them (POMS SI 00820.102 C.2), and the ssi term keeps that.
        # He-W 654.01(b)-(c) floors net self-employment at zero before
        # adding wages. Add wages first when the business net is nonnegative
        # to preserve the order of the floating-point sum.
        sources = parameters(period).gov.ssa.ssi.income.sources.self_employment
        self_employment = add(person, period, sources)
        wages = person("employment_income", period)
        earned = max_(
            where(
                self_employment < 0,
                wages,
                add(person, period, ["employment_income", *sources]),
            ),
            0,
        )
        expenses = max_(person("nh_ssp_employment_expenses", period), 0)
        # With a nonapplicant spouse, combine earnings before the applicant's
        # category disregard under He-W 654.02(d)-(e).
        combined = couple & ~both_applicants
        earned = where(combined, earned + spouse_value(earned, spouse), earned)
        expenses = where(combined, expenses + spouse_value(expenses, spouse), expenses)
        blind = person("is_blind", period.this_year)
        blind_net = max_(earned - p.earned.blind_flat, 0) * (
            1 - p.earned.disregard_fraction
        )
        remaining = max_(earned - p.earned.aged_disabled_flat, 0)
        aged_disabled_net = max_(
            remaining
            - min_(
                remaining * p.earned.disregard_fraction,
                p.earned.aged_disabled_remainder_disregard_cap,
            )
            - max_(expenses, p.earned.minimum_employment_expenses),
            0,
        )
        net_earned = where(blind, blind_net, aged_disabled_net)
        net_earned = where(
            both_applicants, net_earned + spouse_value(net_earned, spouse), net_earned
        )
        # Adult Assistance Manual 411 counts dividends and interest paid to the
        # person as unearned income, although SSI excludes them.
        # NOTE: He-W 654.04(b)(5) treats automatically reinvested dividends
        # and interest added to an account as a resource; the inputs do not
        # separate those, so all of it is counted.
        unearned = max_(person("ssi_gross_unearned_income", period), 0) + person(
            "ssi", period
        )
        # Blind children use the parental allocation in He-W 652.03(f)-(g),
        # with siblings limited to those He-W 652.03(h)(1) allows.
        # NOTE: that term uses SSI's earned income, so the parents' pre-tax
        # health premiums are excluded there; 652.03(f)(2) names no such exclusion.
        unearned = unearned + person(
            "nh_ssp_unearned_income_deemed_from_ineligible_parent", period
        )
        unearned = unearned + spouse_value(unearned, spouse)
        other = max_(person("nh_ssp_other_income_deductions", period), 0)
        other = other + spouse_value(other, spouse)
        essential_income = max_(
            person("nh_ssp_essential_person_countable_income", period), 0
        )
        unearned = unearned + essential * max_(
            essential_income, spouse_value(essential_income, spouse)
        )
        disregard = p.standard_disregard[size]
        return max_(net_earned + unearned - disregard - other, 0)
