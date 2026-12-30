from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.vt.dcf.ccfap.vt_ccfap_child_bill import (
    reports_childcare_charge,
)


class pa_ccw(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    label = "Pennsylvania Child Care Works benefit amount"
    definition_period = MONTH
    defined_for = "pa_ccw_eligible"
    reference = (
        "https://www.pacodeandbulletin.gov/secure/pacode/data/055/chapter3042/055_3042.pdf#page=10",
        "https://www.pacodeandbulletin.gov/secure/pacode/data/055/chapter3042/055_3042.pdf#page=32",
        "https://www.pa.gov/content/dam/copapwp-pagov/en/dhs/documents/docs/documents/ocdel/c_263528.pdf#page=4",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.pa.dhs.ccw
        copay = spm_unit("pa_ccw_copay", period)
        maximum_monthly_payment = add(
            spm_unit, period, ["pa_ccw_maximum_monthly_payment"]
        )
        pre_subsidy_childcare_expenses = spm_unit(
            "spm_unit_pre_subsidy_childcare_expenses", period
        )
        capped_expenses = min_(pre_subsidy_childcare_expenses, maximum_monthly_payment)
        year = period.this_year
        charge_name = "pre_subsidy_childcare_expenses"
        person = spm_unit.members
        # Manual 305.4.1: the lesser of the provider's rate and the MCCA, for
        # each child. The first whole month under Chapter 3042 is January 2024.
        # An equal split of the family's bill says nothing about one child.
        if period.start.year >= 2024 and has_input_for_period(
            person.simulation, charge_name, year
        ):
            charges = np.rint(person(charge_name, year).astype(np.float64) * 100)
            bill = spm_unit("spm_unit_pre_subsidy_childcare_expenses", year)
            total = np.rint(bill.astype(np.float64) * 100)
            in_care = person("pa_ccw_eligible_child", year) & (
                person("childcare_attending_days_per_month", year) > 0
            )
            # Inputs span all families. Each family is judged by its own.
            known = (
                (total > 0)
                & (spm_unit.sum(charges) == total)
                & spm_unit.all(
                    where(in_care, reports_childcare_charge(person, year), charges == 0)
                )
            )
            maximum = person("pa_ccw_maximum_monthly_payment", period)
            covered = spm_unit.sum(min_(charges / 100 / MONTHS_IN_YEAR, maximum))
            capped_expenses = where(
                known, min_(capped_expenses, covered), capped_expenses
            )
        benefit = max_(capped_expenses - copay, 0)
        min_monthly_payment = p.min_dept_payment * WEEKS_IN_YEAR / MONTHS_IN_YEAR
        return where(benefit >= min_monthly_payment, benefit, 0)
