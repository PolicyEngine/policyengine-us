from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.tax_unit_fpg import fpg


class tx_chip_premium(Variable):
    value_type = float
    entity = TaxUnit
    label = "Texas CHIP enrollment fee"
    unit = USD
    documentation = (
        "Annual Texas CHIP enrollment fee. One fee per household, tiered by "
        "modified adjusted gross income as a fraction of the federal poverty "
        "line. Families with at least one CHIP-eligible member pay the fee."
    )
    definition_period = YEAR
    defined_for = StateCode.TX
    reference = (
        "https://fhb.hhs.texas.gov/handbooks/texas-works-handbook/d-1820-enrollment-fees",
        "https://www.hhs.texas.gov/sites/default/files/documents/chip-state-plan.pdf#page=136",
    )

    def formula(tax_unit, period, parameters):
        has_chip_member = add(tax_unit, period, ["is_chip_eligible"]) > 0
        income_level = tax_unit("tax_unit_medicaid_income_level", period)
        p = parameters(period).gov.states.tx.hhs.chip.enrollment_fee

        # The income and guideline behind tax_unit_medicaid_income_level. A
        # level that isn't their ratio was entered directly.
        magi = tax_unit("medicaid_magi", period)
        size = add(tax_unit, period, ["current_pregnancies"]) + tax_unit(
            "tax_unit_size", period
        )
        state_group = tax_unit.household("state_group_str", period)
        guideline = fpg(size, state_group, period, parameters).astype(np.float64)
        entered_level = (magi / guideline).astype(np.float32) != income_level

        # Core stores amounts in 32 bits, so a stored total can stand for a
        # cent on either side. Where MAGI is only the members' gross income,
        # add that up in 64 bits, each person's amount to the cent. A stored
        # amount shows its own cent below $131,072, or below $65,536 if it
        # was added up from several sources.
        person = tax_unit.members
        gross = person("irs_gross_income", period)
        only_wages = gross == person("employment_income", period)
        shows_cent = np.spacing(gross) < where(only_wages, 0.01, 0.005)
        is_gross_income = tax_unit.sum(gross).astype(np.float32) == magi
        to_the_cent = is_gross_income & tax_unit.all(shows_cent)
        income = where(
            to_the_cent,
            tax_unit.sum(np.round(gross.astype(np.float64), 2)),
            magi.astype(np.float64),
        )
        # The most a stored total of whole-cent amounts is off by: half a
        # step for the total and up to one step for the amounts added up.
        margin = where(to_the_cent, 0.001, 1.5 * np.spacing(magi))

        fee = 0
        for threshold, amount in zip(p.thresholds, p.amounts):
            # D-1820 includes each tier's upper limit, so the next fee starts
            # a cent above the limit in dollars and cents.
            limit = np.floor(np.round(guideline * threshold * 100, 4)) / 100
            above = income > limit + margin
            within = income < limit + 0.01 - margin
            # If the stored total can stand for a cent on either side of the
            # limit, the stored ratio decides.
            pays = where(
                above == within, income_level.astype(np.float64) >= threshold, above
            )
            # Compare an entered level at its stored precision, so that
            # exactly 151% or 186% stays in the lower tier.
            pays = where(entered_level, income_level > np.float32(threshold), pays)
            fee = where(pays, amount, fee)
        return has_chip_member * fee
