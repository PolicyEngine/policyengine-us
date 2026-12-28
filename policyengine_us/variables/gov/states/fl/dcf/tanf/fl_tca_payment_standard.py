from policyengine_us.model_api import *


class fl_tca_payment_standard(Variable):
    value_type = float
    entity = SPMUnit
    label = "Florida TCA payment standard"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://www.leg.state.fl.us/statutes/index.cfm?App_mode=Display_Statute&URL=0400-0499/0414/Sections/0414.095.html",
        "https://ffic.myflfamilies.com/manual/2400.pdf#page=29",
    )
    defined_for = StateCode.FL

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.fl.dcf.tanf
        year = period.this_year
        simulation = spm_unit.simulation

        # Compare annual cents so prorating never rounds a positive cost
        # down to zero or a cost above the threshold down to the threshold.
        def cents(amount):
            return np.rint(amount.astype(np.float64) * 100)

        # DCF 2420.0339 and 2420.0342. Use gross rent unless the family
        # reports a subsidy or tenant obligation for this specific month.
        # The period checks prevent carryover. Other families keep the -1
        # default, so one family's report cannot override another's rent.
        gross_rent = spm_unit.sum(cents(spm_unit.members("pre_subsidy_rent", year)))
        tenant_rent = gross_rent
        if has_input_for_period(simulation, "fl_tca_housing_subsidy", period):
            subsidy = spm_unit("fl_tca_housing_subsidy", period)
            tenant_rent = where(
                subsidy >= 0, tenant_rent - cents(subsidy) * MONTHS_IN_YEAR, tenant_rent
            )
        # Entered rent is already net of subsidy. Never request calculated
        # rent here, since it depends on housing assistance.
        if has_input_for_period(simulation, "rent", year):
            reported_rent = spm_unit.sum(cents(spm_unit.members("rent", year)))
            # DCF 2420.0342. Allocate only the remaining net rent to
            # unreported months, allowing one cent of rounding per report.
            report_count = 0
            for month in year.get_subperiods(MONTH):
                if has_input_for_period(simulation, "fl_tca_tenant_rent", month):
                    amount = spm_unit("fl_tca_tenant_rent", month)
                    report_count = report_count + (amount >= 0)
                    reported_rent = reported_rent - max_(cents(amount), 0)
            remaining_months = max_(MONTHS_IN_YEAR - report_count, 1)
            # Keep annual cents for the shelter threshold comparison.
            reported_rent = where(
                reported_rent > report_count,
                reported_rent * MONTHS_IN_YEAR / remaining_months,
                0,
            )
            tenant_rent = where(gross_rent == 0, reported_rent, tenant_rent)
        if has_input_for_period(simulation, "fl_tca_tenant_rent", period):
            rent = spm_unit("fl_tca_tenant_rent", period)
            tenant_rent = where(rent >= 0, cents(rent) * MONTHS_IN_YEAR, tenant_rent)

        # DCF 2420.0340. Interest is part of the mortgage payment.
        # Tenure establishes an obligation without imputing a payment.
        interest = spm_unit.members("home_mortgage_interest", year)
        mortgage = max_(
            cents(spm_unit("mortgage_payments", year)),
            spm_unit.sum(max_(cents(interest), 0)),
        )
        purchased_shelter = max_(tenant_rent, 0) + mortgage
        tenure = spm_unit.household("tenure_type", year)
        unit_tenure = spm_unit("spm_unit_tenure_type", year)
        balance = spm_unit.members.tax_unit("first_home_mortgage_balance", year)
        has_mortgage = (
            (tenure == tenure.possible_values.OWNED_WITH_MORTGAGE)
            | (unit_tenure == unit_tenure.possible_values.OWNER_WITH_MORTGAGE)
            | spm_unit.any(balance > 0)
        )

        # Credits cannot cancel another cost or another member's taxes.
        taxes = cents(spm_unit.members("real_estate_taxes", year))
        dues = cents(spm_unit("homeowners_association_fees", year))
        insurance = cents(spm_unit("homeowners_insurance", year))
        related_housing_costs = (
            spm_unit.sum(max_(taxes, 0)) + max_(dues, 0) + max_(insurance, 0)
        )
        annual_shelter = where(
            (purchased_shelter > 0) | has_mortgage,
            purchased_shelter + related_housing_costs,
            0,
        )

        # Determine unit size, capped at max in parameter table
        size = spm_unit("fl_tca_assistance_group_size", period)
        # Appendix A-5 starts at one half. The model tables start at one.
        # An empty group gets no payment.
        capped_size = np.clip(size, 1, p.max_family_size)

        # Determine payment standard based on shelter tier
        threshold = np.floor(p.shelter_cost_threshold * MONTHS_IN_YEAR * 100)
        housed = ~spm_unit.household("is_homeless", year)
        if has_input_for_period(simulation, "fl_tca_shelter_status", period):
            shelter_status = spm_unit("fl_tca_shelter_status", period)
            statuses = shelter_status.possible_values
            housed = where(
                shelter_status == statuses.UNSPECIFIED,
                housed,
                shelter_status == statuses.HOUSED,
            )
        zero_shelter = housed & (annual_shelter == 0)
        low_shelter = housed & (annual_shelter > 0) & (annual_shelter <= threshold)

        return select(
            [size == 0, zero_shelter, low_shelter],
            [
                0,
                p.payment_standard.zero_shelter[capped_size],
                p.payment_standard.low_shelter[capped_size],
            ],
            default=p.payment_standard.high_shelter[capped_size],
        )
