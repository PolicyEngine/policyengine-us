from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.dc.dhs.ccsp.dc_ccsp_countable_income import (
    current_family_rules,
)
from policyengine_us.variables.gov.states.dc.dhs.ccsp.eligibility.qualified_activity_or_need.dc_ccsp_caregiver import (
    child_rule,
)


class dc_ccsp(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    label = "DC Child Care Subsidy Program (CCSP) benefit amount"
    definition_period = MONTH
    reference = "https://osse.dc.gov/subsidy"
    defined_for = "dc_ccsp_eligible"

    def formula(spm_unit, period, parameters):
        copay = spm_unit("dc_ccsp_copay", period)
        person = spm_unit.members
        maximum = person("dc_ccsp_maximum_subsidy_amount", period)
        payable = child_rule(
            person, period, "dc_ccsp_eligible", "dc_ccsp_payable_child"
        )
        maximum_payment = spm_unit.sum(where(payable, maximum, 0))
        pre_subsidy_childcare_expense = spm_unit(
            "spm_unit_pre_subsidy_childcare_expenses", period
        )
        capped_expense = min_(pre_subsidy_childcare_expense, maximum_payment)
        year = period.this_year
        charge_name = "pre_subsidy_childcare_expenses"
        # A calculated equal split supplies no evidence about individual bills.
        if current_family_rules(period) and has_input_for_period(
            person.simulation, charge_name, year
        ):
            attending = person("childcare_attending_days_per_month", year) > 0
            partial = spm_unit.any(attending & payable) & spm_unit.any(
                attending & ~payable
            )
            reported = person(charge_name, year)
            charges = np.rint(reported.astype(np.float64) * 100)
            bill = spm_unit("spm_unit_pre_subsidy_childcare_expenses", year)
            total = np.rint(bill.astype(np.float64) * 100)
            # Inputs span the population. Reconcile every family separately.
            # A reported free place is +0. Omitted charges default to -0.
            itemized = spm_unit.any(attending & (charges > 0))
            complete = (
                itemized
                & spm_unit.all(
                    where(
                        attending,
                        person("is_child", year) & ~np.signbit(reported),
                        charges == 0,
                    )
                )
                & (spm_unit.sum(charges) == total)
            )
            covered = spm_unit.sum(where(payable, charges, 0)) / 100 / 12
            capped_expense = where(
                partial & complete, min_(capped_expense, covered), capped_expense
            )
        return max_(capped_expense - copay, 0)
