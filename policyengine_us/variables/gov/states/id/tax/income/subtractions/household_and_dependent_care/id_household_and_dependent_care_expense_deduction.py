from policyengine_us.model_api import *
from policyengine_us.tools.own_entries import reported
from policyengine_us.variables.gov.irs.credits.cdcc.cdcc_limit import credit_exclusion


class id_household_and_dependent_care_expense_deduction(Variable):
    value_type = float
    entity = TaxUnit
    label = "Idaho household and dependent care expense deduction"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.ID
    reference = (
        # Idaho Code 63-3022D: for an individual who maintains a household that
        # includes one or more qualifying individuals under IRC 21(b)(1).
        "https://legislature.idaho.gov/statutesrules/idstat/Title63/T63CH30/SECT63-3022D/",
        # IRC 21(b)(1).
        "https://www.govinfo.gov/content/pkg/USCODE-2024-title26/html/USCODE-2024-title26-subtitleA-chap1-subchapA-partIV-subpartA-sec21.htm",
        "https://tax.idaho.gov/wp-content/uploads/forms/EIN00046/EIN00046_03-02-2026.pdf#page=44",
    )

    def formula(tax_unit, period, parameters):
        p = parameters(
            period
        ).gov.states.id.tax.income.deductions.dependent_care_expenses
        # Idaho Code §63-3022D adopts the IRC §21(b)(2) employment-related
        # expense definition, which covers childcare plus care for a disabled
        # adult qualifying individual (care_expenses). A qualifying adult
        # does not make child-only daycare a qualifying expense when the
        # child fails the dependent-taxpayer test.
        childcare = tax_unit("cdcc_qualifying_childcare_expenses", period)
        adult_care = add(tax_unit, period, ["care_expenses"])
        expenses = childcare + adult_care
        # In 2023 Idaho implemented an increased cap independent of the number of children
        limit = max_(tax_unit("id_cdcc_limit", period), p.cap)
        # Form 39R Line 6 worksheet line 4: the operative cap is reduced by the
        # IRC § 129 employer-provided dependent care benefits ("excluded
        # benefits from Part III of Form 2441"), mirroring the § 21(c) reduction
        # the federal credit's base applies.
        exclusion = credit_exclusion(tax_unit, period, parameters)
        limit = max_(limit - exclusion, 0)
        # Worksheet line 1 also excludes employer-paid or untaxed amounts.
        # Form 2441 line 16 can include employer-paid care outside the bill.
        # Only the part of the exclusion in the bill reduces line 1.
        name = "dependent_care_assistance_qualified_expenses"
        outside = where(
            reported(tax_unit, name, period),
            max_(0, max_(0, tax_unit(name, period)) - expenses),
            0,
        )
        overlap = max_(0, exclusion - outside)
        eligible_capped_expenses = min_(max_(expenses - overlap, 0), limit)
        # The deduction needs a household member who is an IRC 21(b)(1)
        # qualifying individual. A child under 13 is not one when the filer
        # (or, if joint, either spouse) can be claimed as a dependent; a
        # disabled dependent or spouse still is.
        has_qualifying_individual = tax_unit("count_cdcc_eligible", period) > 0
        # cap further to the lowest earnings between the taxpayer and spouse
        return has_qualifying_individual * min_(
            eligible_capped_expenses,
            tax_unit("min_head_spouse_earned", period),
        )
