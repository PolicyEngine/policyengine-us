from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.income._couple_standard import (
    couple_budget_total,
    spouses_split_by_facility,
)
from policyengine_us.variables.gov.hhs.medicaid.income.deemed.from_ineligible_parent._medicaid_parental_deeming import (
    medicaid_parental_deeming_children,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._annual_input import (
    annual_input,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._ssi_countable_income import (
    ssi_countable_income,
)


class is_medically_needy_for_medicaid(Variable):
    value_type = bool
    entity = Person
    label = "Medically needy"
    documentation = (
        "First-pass Medicaid medically needy/spenddown eligibility. This "
        "models aged, blind, and disabled people in states with a medically "
        "needy pathway for their category; applies state income and asset "
        "limits; and subtracts modeled medical expenses from countable income. "
        "It does not model non-ABD medically needy groups, state budget-period "
        "timing, anticipated-expense rules, or state-specific spenddown "
        "administration beyond the annual expense proxy."
    )
    definition_period = YEAR
    reference = (
        "https://www.ecfr.gov/current/title-42/chapter-IV/subchapter-C/part-435/subpart-D",
        "https://www.ecfr.gov/current/title-42/section-435.602#p-435.602(a)(2)(i)",
        "https://www.ecfr.gov/current/title-42/section-435.831#p-435.831(d)",
        "https://www.ecfr.gov/current/title-42/section-435.845#p-435.845(a)",
        "https://www.ecfr.gov/current/title-20/section-416.1202#p-416.1202(b)",
    )

    def formula(person, period, parameters):
        in_category = person("is_in_medicaid_medically_needy_category", period)
        is_aged_blind_or_disabled = person("is_ssi_aged_blind_disabled", period)
        personal_income = person("ssi_countable_income", period)
        state = person.household("state_code_str", period)
        if np.any(state == "VA"):
            children = (state == "VA") & medicaid_parental_deeming_children(
                person, period, state
            )
            if (
                np.any(children)
                and annual_input(person, period, "ssi_countable_income") is None
            ):
                # M0530.302 uses Virginia's deemed income before applying
                # the child's income exclusions and measuring spenddown.
                va_income = sum(
                    ssi_countable_income(
                        person,
                        month,
                        parameters,
                        person(
                            "medicaid_optional_senior_or_disabled_unearned_income_deemed_from_ineligible_parent_monthly",
                            month,
                        ),
                    )
                    for month in period.get_subperiods(MONTH)
                )
                personal_income = where(children, va_income, personal_income)
        medical_expenses = person("medicaid_medically_needy_medical_expenses", period)
        # A child's resources include the excess of ineligible parents'
        # resources (20 CFR 416.1202(b)). A child whose own resources
        # exceed the SSI limit or who fails SSI's immigration test receives
        # no deemed resources.
        personal_assets = person("ssi_countable_resources", period) + person(
            "ssi_resources_deemed_from_ineligible_parent", period.first_month
        )
        # SSI financial responsibility rules (42 CFR 435.602): the unit is
        # the individual or the married couple, plus parents for a child,
        # not the tax filing unit.
        marital_unit = person.marital_unit
        parental_expense_share = person(
            "medicaid_parental_medical_expense_share", period
        )
        uses_couple_standard = person(
            "medicaid_medically_needy_uses_couple_standard", period
        )
        # 42 CFR 435.831(d) also deducts a spouse's expenses when the spouse's
        # income is not counted, unless a facility splits the couple. A
        # couple's totals leave out an unrelated member of a default marital
        # unit, whose income ssi_countable_income also leaves out, and that
        # member's own budget leaves out the couple.
        expenses = where(
            spouses_split_by_facility(person, period),
            medical_expenses,
            couple_budget_total(person, period, medical_expenses),
        )
        unit_income = personal_income + person(
            "medicaid_medically_needy_income_from_spouse", period
        )
        income = (
            where(
                uses_couple_standard,
                couple_budget_total(person, period, unit_income),
                unit_income,
            )
            - expenses
            - where(
                uses_couple_standard,
                couple_budget_total(person, period, parental_expense_share),
                parental_expense_share,
            )
        )
        assets = marital_unit.sum(personal_assets)
        ma = parameters(period).gov.hhs.medicaid
        mn = ma.eligibility.categories.medically_needy
        is_joint = marital_unit.nb_persons() == 2
        income_limit = person("medicaid_medically_needy_income_limit", period)
        asset_limit = where(
            is_joint,
            mn.limit.assets.couple[state],
            mn.limit.assets.individual[state],
        )
        under_limits = (income <= income_limit) & (assets <= asset_limit)
        other_categories = [
            category
            for category in ma.eligibility.categories.covered
            if category != "is_medically_needy_for_medicaid"
        ]
        not_in_other_pathway = add(person, period, other_categories) == 0
        return (
            is_aged_blind_or_disabled
            & in_category
            & not_in_other_pathway
            & under_limits
        )
