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

        # Use reported tenant rent or subsidy. Calculating either through HUD
        # would depend on TCA itself, so use gross rent without those inputs.
        if has_input_for_period(simulation, "rent", year):
            tenant_rent = add(spm_unit, period, ["rent"])
        else:
            tenant_rent = add(spm_unit, period, ["pre_subsidy_rent"])
            if has_input_for_period(simulation, "housing_assistance", year):
                subsidy = spm_unit("housing_assistance", period, options=[DIVIDE])
                tenant_rent = max_(tenant_rent - subsidy, 0)
        # DCF 2420.0339 and 2420.0342: use the group's actual obligation
        # for the benefit month. An explicit zero differs from no report.
        if has_input_for_period(simulation, "fl_tca_housing_subsidy", period):
            monthly_subsidy = spm_unit("fl_tca_housing_subsidy", period)
            gross_rent = add(spm_unit, period, ["pre_subsidy_rent"])
            tenant_rent = where(
                monthly_subsidy >= 0, max_(gross_rent - monthly_subsidy, 0), tenant_rent
            )
        if has_input_for_period(simulation, "fl_tca_tenant_rent", period):
            monthly_rent = spm_unit("fl_tca_tenant_rent", period)
            tenant_rent = where(monthly_rent >= 0, monthly_rent, tenant_rent)

        # DCF 2420.0340 describes costs. Treat credits as zero cost
        # before combining obligations, including across members.
        mortgage = spm_unit("mortgage_payments", period, options=[DIVIDE])
        purchased_shelter = max_(tenant_rent, 0) + max_(mortgage, 0)
        taxes = spm_unit.members("real_estate_taxes", period, options=[DIVIDE])
        dues = spm_unit("homeowners_association_fees", period, options=[DIVIDE])
        insurance = spm_unit("homeowners_insurance", period, options=[DIVIDE])
        related_housing_costs = (
            spm_unit.sum(max_(taxes, 0)) + max_(dues, 0) + max_(insurance, 0)
        )
        monthly_shelter = where(
            purchased_shelter > 0, purchased_shelter + related_housing_costs, 0
        )
        # Compare the total in cents after prorating and summing housing costs.
        monthly_shelter = np.round(monthly_shelter, 2)

        # Determine unit size, capped at max in parameter table
        size = spm_unit("fl_tca_assistance_group_size", period)
        capped_size = min_(size, p.max_family_size)

        # Determine payment standard based on shelter tier
        threshold = p.shelter_cost_threshold
        shelter_status = spm_unit("fl_tca_shelter_status", period)
        statuses = shelter_status.possible_values
        housed = where(
            shelter_status == statuses.UNSPECIFIED,
            ~spm_unit.household("is_homeless", year),
            shelter_status == statuses.HOUSED,
        )
        zero_shelter = housed & (monthly_shelter == 0)
        low_shelter = housed & (monthly_shelter > 0) & (monthly_shelter <= threshold)

        return select(
            [zero_shelter, low_shelter],
            [
                p.payment_standard.zero_shelter[capped_size],
                p.payment_standard.low_shelter[capped_size],
            ],
            default=p.payment_standard.high_shelter[capped_size],
        )
