from policyengine_us.model_api import *
from policyengine_core.periods import period as period_

WATCA_REFERENCES = [
    {
        "title": "Working Americans' Tax Cut Act",
        "href": "https://www.vanhollen.senate.gov/imo/media/doc/working_americans_tax_cut_act_bill_text.pdf",
    },
    {
        "title": "S. 4083 (119th Congress), Working Americans' Tax Cut Act, as introduced",
        "href": "https://www.govinfo.gov/content/pkg/BILLS-119s4083is/html/BILLS-119s4083is.htm",
    },
]


def create_watca() -> Reform:
    class watca_alternative_tax_magi(Variable):
        value_type = float
        entity = TaxUnit
        label = "WATCA alternative tax modified AGI"
        definition_period = YEAR
        unit = USD
        reference = WATCA_REFERENCES
        documentation = (
            "Section 1A(d): AGI + foreign income exclusions (sec 911, 931, 933) "
            "+ the filers' non-taxable Social Security. A tax unit dependent's "
            "benefits are the dependent's own and stay out."
        )

        def formula(tax_unit, period, parameters):
            exclusions = above_the_line(
                parameters,
                period,
                ["specified_possession_income", "puerto_rico_income"],
            )
            return add(
                tax_unit,
                period,
                [
                    "adjusted_gross_income",
                    "foreign_earned_income_exclusion",
                    *exclusions,
                    # Section 1A(d)(2): "the portion of the taxpayer's social
                    # security benefits (as defined in section 86(d)) which is
                    # not included in gross income under section 86".
                    "filer_social_security_excluded_from_agi",
                ],
            )

    class watca_surtax_magi(Variable):
        value_type = float
        entity = TaxUnit
        label = "WATCA surtax modified AGI"
        definition_period = YEAR
        unit = USD
        reference = WATCA_REFERENCES
        documentation = (
            "Section 59B(d): AGI - investment interest deduction (sec 163(d))."
        )

        def formula(tax_unit, period, parameters):
            agi = tax_unit("adjusted_gross_income", period)
            # Sec 163(d) limits the deduction to net investment income;
            # PolicyEngine does not yet model that limitation, so gross
            # investment interest expense is used as a proxy.
            investment_interest = add(tax_unit, period, ["investment_interest_expense"])
            return max_(0, agi - investment_interest)

    class watca_alternative_tax_eligible(Variable):
        value_type = bool
        entity = TaxUnit
        label = "Eligible for WATCA alternative maximum tax"
        definition_period = YEAR
        reference = WATCA_REFERENCES
        documentation = (
            "Section 1A(b): MAGI < 175% of exemption. Retains the reform's "
            "modeled actual-dependent-claim restriction, which is not stated "
            "in the cited bill's section 1A(b)(2)."
        )

        def formula(tax_unit, period, parameters):
            magi = tax_unit("watca_alternative_tax_magi", period)
            filing_status = tax_unit("filing_status", period)
            p = parameters(period).gov.contrib.congress.watca.cost_of_living_exemption
            exemption_amount = p.amount[filing_status]
            income_limit = exemption_amount * p.income_limit_multiple
            income_eligible = magi < income_limit
            person = tax_unit.members
            claimed = person("claimed_as_dependent_on_another_return", period)
            filer = person("is_tax_unit_head_or_spouse", period)
            not_dependent = ~tax_unit.any(claimed & filer)
            return income_eligible & not_dependent

    class watca_alternative_max_tax(Variable):
        value_type = float
        entity = TaxUnit
        label = "WATCA alternative maximum tax"
        definition_period = YEAR
        unit = USD
        reference = WATCA_REFERENCES
        documentation = (
            "Section 1A(a): 25.5% of MAGI above the cost of living exemption."
        )

        def formula(tax_unit, period, parameters):
            magi = tax_unit("watca_alternative_tax_magi", period)
            filing_status = tax_unit("filing_status", period)
            p = parameters(period).gov.contrib.congress.watca.cost_of_living_exemption
            exemption_amount = p.amount[filing_status]
            rate = p.alternative_tax_rate
            return max_(0, magi - exemption_amount) * rate

    class watca_millionaire_surtax(Variable):
        value_type = float
        entity = TaxUnit
        label = "WATCA millionaire surtax"
        definition_period = YEAR
        unit = USD
        reference = WATCA_REFERENCES
        documentation = (
            "Section 59B: Surtax on high income individuals based on modified AGI."
        )

        def formula(tax_unit, period, parameters):
            magi = tax_unit("watca_surtax_magi", period)
            p = parameters(period).gov.contrib.congress.watca.surtax
            filing_status = tax_unit("filing_status", period)
            # Sec 59B(c) specifies "joint return under section 6013".
            # Surviving spouse is treated as joint here, following common
            # IRS convention (sec 1(a)(2) treats surviving spouses as joint filers).
            joint = (filing_status == filing_status.possible_values.JOINT) | (
                filing_status == filing_status.possible_values.SURVIVING_SPOUSE
            )
            return where(
                joint,
                p.rate.joint.calc(magi),
                p.rate.single.calc(magi),
            )

    class income_tax_before_credits(Variable):
        value_type = float
        entity = TaxUnit
        definition_period = YEAR
        label = "income tax before credits"
        unit = USD

        def formula(tax_unit, period, parameters):
            standard_tax = tax_unit("income_tax_before_surtax", period)
            alternative_max = tax_unit("watca_alternative_max_tax", period)
            eligible = tax_unit("watca_alternative_tax_eligible", period)
            # The alternative max tax cap is not separately gated by
            # in_effect because this variable only exists when the reform
            # is loaded, which already requires in_effect = true.
            tax_after_cap = where(
                eligible,
                min_(standard_tax, alternative_max),
                standard_tax,
            )
            p = parameters(period).gov.contrib.congress.watca.surtax
            surtax = where(
                p.in_effect,
                tax_unit("watca_millionaire_surtax", period),
                0,
            )
            # Known limitation: Sec 59B(e)(3) says the surtax should not
            # be treated as tax for purposes of credits or AMT. Adding it
            # here (before credits) means credits could offset it.
            # Fixing this requires restructuring the tax computation chain.
            # Section 1A caps the tax imposed under section 1. The repayment
            # of excess advance premium tax credit is imposed by section
            # 36B(f)(2), so the cap leaves it in place.
            ptc_repayment = tax_unit("excess_advance_ptc_repayment", period)
            return tax_after_cap + surtax + ptc_repayment

    class reform(Reform):
        def apply(self):
            self.update_variable(watca_alternative_tax_magi)
            self.update_variable(watca_surtax_magi)
            self.update_variable(watca_alternative_tax_eligible)
            self.update_variable(watca_alternative_max_tax)
            self.update_variable(watca_millionaire_surtax)
            self.update_variable(income_tax_before_credits)

    return reform


def create_watca_reform(parameters, period, bypass: bool = False):
    if bypass is True:
        return create_watca()

    parameter = parameters.gov.contrib.congress.watca
    current_period = period_(period)
    reform_active = False

    for i in range(STRUCTURAL_REFORM_CHECK_YEARS):
        if parameter(current_period).in_effect:
            reform_active = True
            break
        current_period = current_period.offset(1, "year")

    if reform_active:
        return create_watca()
    else:
        return None


watca_reform_object = create_watca_reform(None, None, bypass=True)
