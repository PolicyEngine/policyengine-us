from policyengine_us.model_api import *
from policyengine_us.tools.geography.county_helpers import county_has_state_suffix


class vt_renter_credit(Variable):
    value_type = float
    entity = TaxUnit
    label = "Vermont renter credit"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://legislature.vermont.gov/statutes/section/32/154/06066",  # (b)(1)(E), (b)(2), (c)(2)
        "https://law.justia.com/codes/vermont/2022/title-32/chapter-154/section-6066/",  # b
        "https://tax.vermont.gov/sites/tax/files/documents/Income%20Booklet-2022.pdf#page=35",
        # the formula used in this file is based on the excel sheet provided on the official Vermont government website
        "https://tax.vermont.gov/individuals/renter-credit/calculator-and-credit-amounts",  # link for the excel sheet
    )
    defined_for = "vt_renter_credit_eligible"

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states.vt.tax.income.credits.renter
        # The tables run through family size 8; larger households use the
        # 8-person values, as in the Department of Taxes' renter credit
        # calculator.
        tax_unit_size = tax_unit("tax_unit_size", period)
        size = min_(tax_unit_size, p.max_household_size).astype(int)
        # defined_for masks the output but does not stop the formula from
        # running over every household, so non-Vermont households and Vermont
        # households with unknown or another state's counties use Addison
        # before indexing the county-keyed tables, which would otherwise raise
        # ParameterNotFoundError.
        county = tax_unit.household("county_str", period)
        in_vt = tax_unit.household("state_code_str", period) == "VT"
        safe_county = where(
            in_vt & county_has_state_suffix(county, "VT"),
            county,
            "ADDISON_COUNTY_VT",
        )
        # 32 V.S.A. 6066(b)(2): the fair market rent is for "a number of
        # bedrooms equal to the number of personal exemptions" under
        # 5811(21)(C), which allows none for a filer who can be claimed as a
        # dependent and no dependents on a return where either filer can be.
        exemptions = clip(tax_unit("exemptions_count", period), 0, 8)
        # locate the values by family size and county
        full_credit_income_limit = p.income_limit_ami.thirty_percent[size][safe_county]
        partial_credit_income_limit = p.income_limit_ami.fifty_percent[size][
            safe_county
        ]
        fmr = p.fair_market_rent[exemptions][safe_county]
        has_housing_assistance = tax_unit.spm_unit("housing_assistance", period) > 0
        prorate = np.zeros(tax_unit.count, dtype=bool)
        share_of_year = 1
        reported_period = p.reported_rental_period
        if reported_period.in_effect:
            months_rented = tax_unit("vt_renter_credit_months_rented", period)
            prorate = (months_rented >= 0) & ~has_housing_assistance
            share_of_year = where(prorate, months_rented / MONTHS_IN_YEAR, 1)
            # 6066(b)(1) says the credit itself may not exceed the maximum, so
            # the months and the income phase-out apply to HUD's rent before the
            # cap. The shared-home reduction below still follows the cap, as it
            # does for claims that don't report the months. Through 2025,
            # fair_market_rent holds Chittenden's three- and four-bedroom rents
            # at the amount where 10% reaches the cap, so use HUD's own. The
            # lookup uses four bedrooms for larger tax units.
            chittenden_fmr = reported_period.chittenden_fair_market_rent[
                clip(exemptions, 3, 4)
            ]
            fmr = where(
                prorate & (safe_county == "CHITTENDEN_COUNTY_VT") & (exemptions >= 3),
                chittenden_fmr,
                fmr,
            )
        # The department rounds the credit amount to whole dollars, half up,
        # before applying the income phase-out: its 2021 calculator computes
        # ROUND(FMR * 12 * 10%, 0), and its published tables are whole dollars.
        base_credit_amount = np.floor(fmr * MONTHS_IN_YEAR * p.fmr_rate + 0.5)
        full_credit_unsubsidized = base_credit_amount * share_of_year

        # Compute what the spreadsheet calls the "percent rebate claimable"
        vt_renter_credit_income = tax_unit("vt_renter_credit_income", period)
        income_diff = partial_credit_income_limit - vt_renter_credit_income
        income_threshold_diff = partial_credit_income_limit - full_credit_income_limit
        percent_rebate_claimable = income_diff / income_threshold_diff
        # Multiply before dividing so whole-dollar inputs preserve exact
        # half-dollar credits instead of floating-point values just below them.
        annual_partial_credit = income_diff * base_credit_amount / income_threshold_diff
        # The 2025 calculator (Calculator!G17) rounds the year's credit to whole
        # dollars before it multiplies by the months over 12.
        partial_credit_unsubsidized = share_of_year * where(
            prorate, np.floor(annual_partial_credit + 0.5), annual_partial_credit
        )
        # If shared residence, reduce by a given fraction.
        shared_rent = tax_unit("rent_is_shared_with_another_tax_unit", period)
        shared_residence_reduction = shared_rent * p.shared_residence_reduction
        # if subsidized, get base credit
        rent_amount = add(tax_unit, period, ["rent"])
        base_credit_subsidized = rent_amount * p.fmr_rate

        # income > partial credit income limit, then credit is 0
        # income < full credit income limit, then credit is fair market rent
        # income is between partial credit income limit and full credit income limit:
        ## if no subsidized: (partial credit income limit - income)/(partial credit income limit - full credit income limit) * fair market rent
        ## if subsidized: (partial credit income limit - income)/(partial credit income limit - full credit income limit) * actual pay rent amount * rent rate
        # for all of the above situations, multiply by the share rent rate if the the rental unit was shared
        high_income = vt_renter_credit_income > partial_credit_income_limit
        low_income = vt_renter_credit_income < full_credit_income_limit
        mid_income = ~(high_income | low_income)
        credit_value = select(
            [
                low_income & ~has_housing_assistance,
                low_income & has_housing_assistance,
                mid_income & ~has_housing_assistance,
                mid_income & has_housing_assistance,
            ],
            [
                full_credit_unsubsidized,
                base_credit_subsidized,
                partial_credit_unsubsidized,
                percent_rebate_claimable * base_credit_subsidized,
            ],
            default=0,
        )
        # The renter credit may not exceed the statutory maximum (32 V.S.A.
        # 6066(b)(1)). Act 169 raises it only for taxable year 2026
        # (claim year 2027).
        capped_credit = min_(credit_value, p.max_credit)
        unrounded = capped_credit * (1 - shared_residence_reduction)
        # 6066(c)(2): the claimant "may not be a person claimed as a dependent
        # by any taxpayer", an actual claim. On a joint return either spouse
        # may be the claimant, so only a return on which every filer is
        # claimed loses it.
        person = tax_unit.members
        filer = person("is_tax_unit_head_or_spouse", period)
        claimed = person("claimed_as_dependent_on_another_return", period)
        claimant_eligible = tax_unit.any(filer & ~claimed)
        # The department calculators use ROUND(..., 0): Calculator!G16 in
        # 2021-2022 and Calculator!G17 in 2023-2025. Credits are nonnegative,
        # so floor(x + 0.5) matches their half-up rounding at exact ties.
        return claimant_eligible * np.floor(unrounded + 0.5)
