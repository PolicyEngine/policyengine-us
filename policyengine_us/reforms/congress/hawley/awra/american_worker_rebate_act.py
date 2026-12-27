from policyengine_us.model_api import *
from policyengine_core.periods import period as period_
from policyengine_core.periods import instant


def create_american_worker_rebate_act() -> Reform:
    class american_worker_tax_rebate_eligible(Variable):
        value_type = bool
        entity = TaxUnit
        label = "American Worker Tax Rebate eligible"
        documentation = "Eligible for tax rebate under the American Worker Rebate Act."
        definition_period = YEAR

        def formula(tax_unit, period, parameters):
            person = tax_unit.members
            immigration_status = person("immigration_status", period)
            immigration_status_str = immigration_status.decode_to_str()
            eligible_immigration_statuses = parameters(
                period
            ).gov.contrib.congress.hawley.awra.eligible_immigration_statuses
            is_eligible_immigration_status = np.isin(
                immigration_status_str, eligible_immigration_statuses
            )
            head_or_spouse = person("is_tax_unit_head_or_spouse", period)
            meets_ctc_identification_requirements = person(
                "meets_ctc_identification_requirements", period
            )
            ineligible_head_or_spouse = head_or_spouse & ~(
                is_eligible_immigration_status & meets_ctc_identification_requirements
            )
            return ~tax_unit.any(ineligible_head_or_spouse)

    class american_worker_tax_rebate_base_amount(Variable):
        value_type = float
        entity = TaxUnit
        label = "American Worker Tax Rebate base amount"
        unit = USD
        documentation = (
            "Base amount of tax rebate under the American Worker Rebate Act."
        )
        definition_period = YEAR
        defined_for = "american_worker_tax_rebate_eligible"

        def formula(tax_unit, period, parameters):
            p = parameters(period).gov.contrib.congress.hawley.awra
            multiplier = where(
                tax_unit("tax_unit_is_joint", period),
                p.amount.joint_multiplier,
                1,
            )
            return multiplier * p.amount.non_joint

    class american_worker_tax_rebate(Variable):
        value_type = float
        entity = TaxUnit
        label = "American Worker Tax Rebate"
        unit = USD
        documentation = "Tax rebate amount under the American Worker Rebate Act."
        definition_period = YEAR
        defined_for = "american_worker_tax_rebate_eligible"

        def formula(tax_unit, period, parameters):
            total_amount = add(
                tax_unit,
                period,
                [
                    "american_worker_tax_rebate_base_amount",
                    "american_worker_tax_rebate_child_amount",
                ],
            )
            agi = tax_unit("adjusted_gross_income", period)
            filing_status = tax_unit("filing_status", period)
            p = parameters(period).gov.contrib.congress.hawley.awra
            agi_excess = max_(agi - p.phase_out.start[filing_status], 0)
            phase_out = agi_excess * p.phase_out.rate
            return max_(total_amount - phase_out, 0)

    class american_worker_tax_rebate_child_amount(Variable):
        value_type = float
        entity = Person
        label = "American Worker Tax Rebate child amount"
        unit = USD
        documentation = (
            "The tax rebate amount for children, under the American Worker Rebate Act."
        )
        definition_period = YEAR
        # The bill counts "qualifying children (within the meaning of section
        # 24(c))", so the CTC filer identification requirements do not apply;
        # american_worker_tax_rebate_eligible applies the bill's own rules.
        # The variable also applies the CTC child social security number rule
        # and the IRC 152(b)(1) dependent-filer rule.
        defined_for = "ctc_qualifying_child_ignoring_filer_identification"

        adds = ["gov.contrib.congress.hawley.awra.amount.non_joint"]

    def modify_parameters(parameters):
        # Add to the list in force, which an earlier reform may have changed.
        refundable = parameters.gov.irs.credits.refundable
        for year in range(2024, 2036):
            credits = refundable(f"{year}-01-01")
            if "american_worker_tax_rebate" not in credits:
                refundable.update(
                    start=instant(f"{year}-01-01"),
                    stop=instant(f"{year}-12-31"),
                    value=[*credits, "american_worker_tax_rebate"],
                )
        return parameters

    class reform(Reform):
        def apply(self):
            self.update_variable(american_worker_tax_rebate)
            self.update_variable(american_worker_tax_rebate_base_amount)
            self.update_variable(american_worker_tax_rebate_child_amount)
            self.update_variable(american_worker_tax_rebate_eligible)
            self.modify_parameters(modify_parameters)

    return reform


def create_american_worker_rebate_act_reform(parameters, period, bypass: bool = False):
    if bypass:
        return create_american_worker_rebate_act()

    p = parameters.gov.contrib.congress.hawley.awra

    reform_active = False
    current_period = period_(period)

    for i in range(STRUCTURAL_REFORM_CHECK_YEARS):
        if p(current_period).in_effect:
            reform_active = True
            break
        current_period = current_period.offset(1, "year")

    if reform_active:
        return create_american_worker_rebate_act()
    else:
        return None


american_worker_rebate_act = create_american_worker_rebate_act_reform(
    None, None, bypass=True
)
