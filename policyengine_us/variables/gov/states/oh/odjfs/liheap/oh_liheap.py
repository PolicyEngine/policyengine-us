from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.tax_unit_fpg import fpg


class oh_liheap(Variable):
    value_type = float
    entity = SPMUnit
    definition_period = YEAR
    unit = USD
    label = "Ohio HEAP regular heating assistance"
    defined_for = "oh_liheap_eligible"
    reference = (
        # Final 2021 workbook.
        # PDF pages 1, 8-11, 15-16, 19-20
        "https://liheapch.acf.gov/sites/default/files/webfiles/docs/OH_BenefitMatrix_2022.pdf#page=1",
        # Factors, counties and formula.
        # PDF pages 1, 8-11, 15-16, 19-20, 29
        "https://liheapch.acf.gov/docs/2024/benefits-matricies/OH_BenefitMatrix_2024.pdf#page=1",
        # 2024 and 2025 draft workbook covers.
        "https://liheapch.acf.gov/docs/2025/benefits-matricies/OH_BenefitMatrix_2025.pdf#page=1",
        "https://liheapch.acf.gov/docs/2026/benefits-matricies/OH_BenefitMatrix_2026.pdf#page=1",
        # January 2025 customer FAQ, question 2: 75% PIPP reduction.
        "https://wofb.org/wp-content/uploads/2025/01/ATTACHMENT-2025-5-HEAP-FAQ-for-Customers.pdf#page=1",
        # Full FY2026 matrix workbook (draft, October 22, 2025).
        "https://liheapch.acf.gov/docs/2027/benefits-matrices/OH_BenefitMatrix_2027.xlsx",
        # FY2027 plan, revision 1, items 2.5-2.6: decreased PIPP Plus
        # amounts and the FY2026 matrix range.
        "https://dam.assets.ohio.gov/image/upload/jfs.ohio.gov/Energy%20and%20Community%20Assistance/DETAILED_MODEL_PLAN_LIHEAP__10_01_2026.pdf#page=10",
        # Sections E-1, E-2, E-2.10 and E-4: income, disability and heating facts.
        # PDF pages 5-6, 10-12
        "https://irp.cdn-website.com/aa88b0b1/files/uploaded/2022-24%20ATTACHMENT%202022-2023%20EAP%20Guidelines%20%281%29.pdf#page=5",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.oh.odjfs.liheap
        payment = p.payment
        size = spm_unit("oh_liheap_household_size", period)
        guideline = fpg(
            max_(size, 1),
            spm_unit.household("state_group_str", period),
            period,
            parameters,
            year_lag=p.eligibility.fpg_year_lag,
        )
        income = spm_unit("oh_liheap_countable_income", period)
        poverty_percentage = 100 * np.clip(
            income / guideline,
            payment.formula.minimum_poverty_ratio,
            payment.formula.maximum_poverty_ratio,
        )
        # The final 2021 and 2023 and the FY2026 regional tables label their
        # terminal row 150+; eligibility can extend to 175%, but payments stop
        # decreasing at 150%. The 2024-2025 coefficients are estimates from the
        # draft covers. The 2026 coefficients are from the full FY2026 matrix
        # and carry into 2027 until Ohio issues a final FY2027 matrix.
        # The FY2026 workbook's income tables (3A and 3B) list households of
        # eight or more by percent of state median income; the formula uses
        # percent of poverty for every size.
        # Annual income approximates the favorable 30-day/12-month comparison.
        # Guidelines still follow the requested year and state lag.
        base = max_(
            payment.formula.intercept - payment.formula.slope * poverty_percentage,
            0,
        )
        heating_type = spm_unit("heating_type", period)
        fuel = heating_type.possible_values
        fuel_ratio = select(
            [
                (heating_type == fuel.NATURAL_GAS) | (heating_type == fuel.ELECTRICITY),
                (heating_type == fuel.PROPANE)
                | (heating_type == fuel.FUEL_OIL)
                | (heating_type == fuel.KEROSENE),
                (heating_type == fuel.COAL) | (heating_type == fuel.WOOD),
            ],
            [
                payment.fuel_cost_ratio.gas_electricity,
                payment.fuel_cost_ratio.bulk_fuel,
                payment.fuel_cost_ratio.coal_wood,
            ],
            default=0,
        )
        county = spm_unit.household("county_str", period)
        regional = payment.regional
        regional_factor = select(
            [
                np.isin(county, regional.northern_counties),
                np.isin(county, regional.southern_counties),
                np.isin(county, regional.central_counties),
            ],
            [1 + regional.adjustment, 1 - regional.adjustment, 1],
            default=0,
        )
        targeting = payment.targeted
        age = spm_unit.members("age", period)
        # is_disabled approximates verified permanent and total disability.
        targeted_member = (age >= targeting.elderly_age) | spm_unit.members(
            "is_disabled", period
        )
        if targeting.young_child_in_effect:
            targeted_member = targeted_member | (age <= targeting.young_child_age)
        targeted = spm_unit.any(targeted_member)
        multiplier = where(targeted, targeting.multiplier, 1)
        central_award = base * fuel_ratio
        award = central_award * regional_factor * multiplier
        # The workbook PIPP tables (2021, 2023 and FY2026, Tables 2A-2C) subtract 75%
        # of the central, non-targeted award for the same fuel and poverty
        # level from the regional and targeted award. A central non-targeted
        # PIPP household therefore keeps 25%; northern and targeted PIPP
        # households keep more than 25% of their own award. The central
        # targeted oil/kerosene and coal/wood PIPP columns instead print 25% of
        # the targeted award; propane, with the same fuel ratio, follows the
        # offset, so the offset applies to every fuel here.
        pipp_reduction = where(
            spm_unit("oh_pipp_plus_enrolled", period),
            payment.pipp_plus.reduction_rate * central_award,
            0,
        )
        # Unpriced fuel or an explicit UNKNOWN or non-Ohio county returns an
        # unsupported zero, not a finding of legal ineligibility: SOLAR and OTHER have no workbook
        # column, and UNSPECIFIED pays $0 (see #9754 for the default fuel).
        # An omitted county cannot be detected: the county input then defaults
        # to the state's alphabetically first county, Adams, a southern county,
        # so the estimate uses the 6% southern reduction.
        # The workbooks print four-decimal coefficients. With the printed 2021
        # slope and fuel ratios, 36 of the 2,424 printed 2021 non-PIPP cells,
        # spread across every fuel group, differ by $1; with the printed 2023
        # gas ratio, 19 of the 2,424 printed 2023 non-PIPP cells, all gas and
        # electricity, do. All 2,424 FY2026 non-PIPP cells match. Final half-up
        # rounding matches the other printed fuel calculations; do not round a
        # component before the regional and targeted adjustments or the PIPP
        # reduction. An unsupported zero award stays zero for PIPP households.
        return np.floor(max_(award - pipp_reduction, 0) + 0.5)
