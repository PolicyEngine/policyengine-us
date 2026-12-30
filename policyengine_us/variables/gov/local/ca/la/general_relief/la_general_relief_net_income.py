from policyengine_us.model_api import *
from policyengine_us.variables.gov.local.ca.la.general_relief.la_general_relief_gross_income import (
    annual_income,
    dollars,
    income_members,
)


def annual_earnings(person, year):
    return (
        max_(dollars(person("irs_employment_income", year)), 0)
        + max_(dollars(person("self_employment_income", year)), 0)
        + max_(dollars(person("sstb_self_employment_income", year)), 0)
    )


def withholding(spm_unit, year, earnings):
    # Reconcile to the supplied SPM total. A return with a sole earner
    # identifies whose pay was withheld. Never split a joint total by wages.
    person = spm_unit.members
    tax = person.tax_unit
    amount = (
        dollars(tax("employee_payroll_tax", year))
        + dollars(tax("state_withheld_income_tax", year))
        + dollars(tax("income_tax_before_credits", year))
        - dollars(tax("excess_advance_ptc_repayment", year))
    )
    sole = tax.sum(earnings > 0) == 1
    owner = where(sole, earnings > 0, person("is_tax_unit_head", year))
    total = dollars(spm_unit("spm_unit_paycheck_withholdings", year))
    matches = abs(spm_unit.sum(owner * amount) - total) < 0.005
    only_earner = spm_unit.project(spm_unit.sum(earnings > 0) == 1) & (earnings > 0)
    assigned = where(
        spm_unit.project(matches), owner * amount, only_earner * spm_unit.project(total)
    )
    return (
        assigned,
        total - spm_unit.sum(assigned),
        where(sole | only_earner, assigned, 0),
    )


def spouse_excess(spm_unit, month, parameters, annual, assigned, responsible):
    # Responsible-relative rule. Unused budget cannot offset applicant income.
    budget = parameters(month).gov.local.ca.la.general_relief.amount.single
    return spm_unit.sum(responsible * max_((annual - assigned) / 12 - budget, 0))


class la_general_relief_net_income(Variable):
    value_type = float
    unit = USD
    entity = SPMUnit
    label = "Net Income under the Los Angeles County General Relief after state and federal deductions"
    definition_period = YEAR
    defined_for = "in_la"
    reference = "https://drive.google.com/file/d/1Oc7UuRFxJj-eDwTeox92PtmRVGnG9RjW/view?usp=sharing"

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        gross = dollars(spm_unit("la_general_relief_gross_income", period))
        annual = annual_income(person, period, parameters)
        assigned, unallocated, _ = withholding(
            spm_unit, period, annual_earnings(person, period)
        )
        net = gross - unallocated
        for month in period.get_subperiods(MONTH):
            included, responsible = income_members(spm_unit, month)
            net -= spm_unit.sum((included & ~responsible) * assigned) / 12
            net -= spm_unit.sum(responsible * annual) / 12
            net += spouse_excess(
                spm_unit, month, parameters, annual, assigned, responsible
            )
        return max_(net, 0)
