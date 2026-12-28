from policyengine_us.model_api import *


class dc_gac_mandatory_payroll_deductions(Variable):
    value_type = float
    entity = Person
    label = "DC GAC child's mandatory payroll deductions for the month"
    definition_period = MONTH
    reference = "https://code.dccouncil.gov/us/dc/council/code/sections/4-205.05a#(f)"
    unit = USD
    documentation = "Supply total mandatory deductions from the month's pay when known. The default estimates ordinary employee Social Security and Medicare on modeled covered wages."
    defined_for = "dc_gac_eligible_child"

    def formula(person, period, parameters):
        p = parameters(period).gov.irs.payroll
        wages = person("dc_gac_monthly_wages", period)
        exempt = person("fica_pre_tax_contributions", period)
        covered_wages = max_(wages - exempt, 0)
        return covered_wages * (
            getattr(p.social_security.rate, "employee", 0)
            + getattr(p.medicare.rate, "employee", 0)
        )
