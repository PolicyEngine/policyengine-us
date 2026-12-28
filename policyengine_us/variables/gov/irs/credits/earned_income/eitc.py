from policyengine_us.model_api import *
from policyengine_us.tools.period_branch import temporary_override_branch
from policyengine_us.variables.gov.irs.credits.earned_income.eitc_phased_in import (
    phase_in,
)
from policyengine_us.variables.gov.irs.credits.earned_income.eitc_reduction import (
    phase_out,
)


def election_earnings(tax_unit, period, election_year):
    # Use both current spouses even if their dependency status changed.
    dependent = tax_unit.members("is_tax_unit_dependent", period)
    if (dependent == tax_unit.members("is_tax_unit_dependent", election_year)).all():
        return tax_unit("eitc_earned_income", election_year)
    with temporary_override_branch(
        tax_unit.simulation,
        "eitc_election",
        election_year,
        {"is_tax_unit_dependent": dependent},
    ) as branch:
        return branch.calculate("eitc_earned_income", election_year)


class eitc(Variable):
    value_type = float
    entity = TaxUnit
    definition_period = YEAR
    label = "Federal earned income credit"
    reference = "https://uscode.house.gov/us/usc/t26/s32/#a"
    unit = USD
    defined_for = "eitc_eligible"

    def formula(tax_unit, period, parameters):
        takes_up_eitc = tax_unit("takes_up_eitc", period)
        maximum = tax_unit("eitc_maximum", period)
        phased_in = tax_unit("eitc_phased_in", period)
        reduction = tax_unit("eitc_reduction", period)
        limitation = max_(0, maximum - reduction)
        credit = min_(phased_in, limitation)
        election_year = parameters(period).gov.irs.credits.eitc.election_year
        if election_year:
            # TCDTRA section 211 and ARPA section 9626 substitute only
            # earnings. Keep return-year AGI, rates, and eligibility.
            current = tax_unit("eitc_earned_income", period)
            prior = election_earnings(tax_unit, period, election_year)
            alternative = min_(
                phase_in(tax_unit, period, prior),
                max_(0, maximum - phase_out(tax_unit, period, prior)),
            )
            credit = where(prior > current, max_(credit, alternative), credit)
        # EITC is claimed on a filed federal return (26 USC § 32, Form
        # 1040 with Schedule EIC). Non-filers receive $0. We cannot use
        # `tax_unit_is_filer` directly because it depends on
        # `eligible_for_refundable_credits`, which reads `eitc` — a
        # circular reference. Instead, compose the filer condition from
        # its non-circular inputs.
        is_required = tax_unit("tax_unit_is_required_to_file", period)
        files_voluntarily = tax_unit("would_file_taxes_voluntarily", period)
        would_file_for_credits = tax_unit(
            "would_file_if_eligible_for_refundable_credit", period
        )
        is_filer = is_required | files_voluntarily | would_file_for_credits
        return credit * takes_up_eitc * is_filer
